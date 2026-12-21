"""Stage C executors (execution layer). Each takes one job and returns {"status", "outputs", "log", "note"}.

  dry       print the command, touch nothing
  local     run the command on this machine (Blender on the PC GPU, ffmpeg)
  colab     one Colab GPU through tools/colab_cgi.sh (Google Colab CLI; WSL on Windows); stops the session it started
            Supports 3 payload transfer modes (cfg.colab.transfer_mode):
              - "drive":  stage payloads on Google Drive (G:\\マイドライブ / drive_root), send tiny refs only
              - "pull":   send a tiny JSON manifest (<4 KB); Colab clones repo + pulls Blender (tools/colab_pull_job.sh)
              - "direct": direct `colab upload` (fast for tiny payloads <=1 MB; avoids the 5.8 MB hang)
              - "auto":   (default) pull for render.beauty when pull_repo_url is set; drive for payloads >1 MB when
                          drive_root exists; otherwise direct
  kaggle    pluggable Kaggle GPU stub/config contract (requires user kaggle.json or env vars; never stores keys)
  openclaw  send the job to an OpenClaw agent through the gateway's OpenAI-compatible HTTP API; the agent runs it
            (with the same command line), fixes what breaks, and answers with a JSON report that we then verify
"""
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

from . import commands
from .core import REPO, extract_json, slug

DIRECT_UPLOAD_MAX_BYTES = 1_048_576  # 1 MB: 5.8 MB direct `colab upload` hung >9 min (2026-12-20)
HEAVY_LOCAL_KINDS = {
    "render.beauty", "render.beauty.realistic", "render.layer", "render.hollywood",
    "upscale", "fluid.bake",
    "ai3d.blockout", "ai3d.mesh", "ai3d.clean", "ai3d.pipeline",
}
_SECRET_KEY_RE = re.compile(r"(api[_-]?key|token|secret|password|credential)", re.I)


def no_local_compute_enabled(cfg=None):
    """Return True when heavy jobs must NEVER execute on the local PC."""
    env_val = os.environ.get("SFCP_NO_LOCAL_COMPUTE", "").strip().lower()
    if env_val in ("1", "true", "yes", "on"):
        return True
    if env_val in ("0", "false", "no", "off"):
        return False
    return bool((cfg or {}).get("no_local_compute", False))


def _strip_secrets(obj):
    if isinstance(obj, dict):
        return {k: _strip_secrets(v) for k, v in obj.items() if not _SECRET_KEY_RE.search(str(k))}
    if isinstance(obj, list):
        return [_strip_secrets(x) for x in obj]
    return obj


def _ok(job, run, status="done", note="", log=""):
    return {"status": status, "outputs": job["outputs"], "log": log, "note": note}


def sha256_file(path):
    """Streaming SHA-256 hex digest of a local file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def default_drive_root():
    env = os.environ.get("SFCP_DRIVE_ROOT", "").strip()
    if env:
        return env
    if os.name == "nt":
        return r"G:\マイドライブ"
    return ""


def resolve_drive_root(cfg=None):
    cfg = cfg or {}
    return str(cfg.get("drive_root") or default_drive_root() or "").strip()


def resolve_transfer_mode(job, cfg=None, src_path=None):
    """Resolve payload transfer mode for a Colab job: 'drive' | 'pull' | 'direct'."""
    cfg = cfg or {}
    mode = str(cfg.get("transfer_mode") or "auto").strip().lower()
    if mode in ("drive", "pull", "direct"):
        return mode
    kind = job.get("kind", "") if isinstance(job, dict) else ""
    droot = resolve_drive_root(cfg)
    drive_ok = bool(droot and os.path.isdir(droot))
    if kind == "render.hollywood" or kind.startswith("ai3d."):
        return "pull"
    if kind == "render.beauty":
        if cfg.get("pull_repo_url") or os.environ.get("SFCP_PULL_REPO_URL"):
            return "pull"
        if cfg.get("drive_root") and drive_ok:
            return "drive"
        return "direct"
    if kind == "upscale":
        max_b = int(cfg.get("direct_upload_max_bytes", DIRECT_UPLOAD_MAX_BYTES))
        if src_path and os.path.isfile(src_path) and os.path.getsize(src_path) > max_b and drive_ok:
            return "drive"
        return "direct"
    return "direct"


def stage_to_drive(local_path, run_name, job_id, cfg=None):
    """Copy `local_path` atomically onto the synced Google Drive folder and write a small SHA-256 manifest.

    Returns dict `{pc_path, colab_path, out_dir_pc, out_dir_colab, manifest_pc, sha256, bytes, filename}`.
    """
    cfg = cfg or {}
    droot = resolve_drive_root(cfg)
    if not droot or not os.path.isdir(droot):
        raise FileNotFoundError(f"drive_root not available: {droot or '(unset)'} (set harness.colab.drive_root or SFCP_DRIVE_ROOT)")
    if not os.path.isfile(local_path):
        raise FileNotFoundError(f"payload file not found: {local_path}")
    subdir = str(cfg.get("drive_subdir") or "sfcp_colab").strip("/\\")
    colab_mount = str(cfg.get("colab_drive_mount") or "/content/drive/MyDrive").rstrip("/")
    rslug = slug(run_name or "run")
    jslug = slug(job_id or "job")
    fname = os.path.basename(local_path)
    in_dir_pc = os.path.join(droot, subdir, rslug, "in", jslug)
    out_dir_pc = os.path.join(droot, subdir, rslug, "out", jslug)
    os.makedirs(in_dir_pc, exist_ok=True)
    os.makedirs(out_dir_pc, exist_ok=True)
    dst_pc = os.path.join(in_dir_pc, fname)
    tmp_pc = dst_pc + f".{os.getpid()}.tmp"
    shutil.copy2(local_path, tmp_pc)
    os.replace(tmp_pc, dst_pc)
    digest = sha256_file(dst_pc)
    size = os.path.getsize(dst_pc)
    manifest = {
        "schema": "sfcp.drive_stage.v1",
        "job_id": str(job_id),
        "file": fname,
        "bytes": size,
        "sha256": digest,
        "staged_at": _dt.datetime.now().isoformat(timespec="seconds"),
    }
    mf_pc = os.path.join(in_dir_pc, f"{fname}.manifest.json")
    tmp_mf = mf_pc + f".{os.getpid()}.tmp"
    with open(tmp_mf, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    os.replace(tmp_mf, mf_pc)
    colab_in = f"{colab_mount}/{subdir}/{rslug}/in/{jslug}/{fname}"
    colab_out = f"{colab_mount}/{subdir}/{rslug}/out/{jslug}"
    return {
        "pc_path": dst_pc,
        "colab_path": colab_in,
        "out_dir_pc": out_dir_pc,
        "out_dir_colab": colab_out,
        "manifest_pc": mf_pc,
        "sha256": digest,
        "bytes": size,
        "filename": fname,
    }


def collect_from_drive(out_dir_pc, filename, local_dst, expected_sha256=None):
    """Verify SHA-256 (when provided or sidecar `<filename>.sha256` exists) and copy Drive output to `local_dst`."""
    src_pc = os.path.join(out_dir_pc, filename)
    if not os.path.isfile(src_pc):
        return {"ok": False, "path": src_pc, "detail": f"drive output missing: {src_pc}"}
    want = expected_sha256
    sidecar = src_pc + ".sha256"
    if not want and os.path.isfile(sidecar):
        try:
            with open(sidecar, encoding="utf-8") as f:
                want = f.read().strip().split()[0]
        except OSError:
            pass
    got = sha256_file(src_pc)
    if want and got.lower() != want.lower():
        return {"ok": False, "path": src_pc, "sha256": got, "detail": f"SHA256_MISMATCH ({got} != {want})"}
    os.makedirs(os.path.dirname(os.path.abspath(local_dst)), exist_ok=True)
    tmp = local_dst + f".{os.getpid()}.tmp"
    shutil.copy2(src_pc, tmp)
    os.replace(tmp, local_dst)
    return {"ok": True, "path": local_dst, "sha256": got, "bytes": os.path.getsize(local_dst), "detail": "ok"}


def build_pull_manifest(run, job, ctx, cfg=None, src_sha256=None, drive_in=None, drive_out=None, out_name=None):
    """Build a tiny (<4 KB) secret-free JSON manifest for remote pull/clone Colab execution (tools/colab_pull_job.sh)."""
    cfg = cfg or {}
    args = job.get("args", {})
    repo_url = str(cfg.get("pull_repo_url") or os.environ.get("SFCP_PULL_REPO_URL")
                   or "https://github.com/Canis2001/sf-clip-pipeline-oss")
    shotlist = str(args.get("shotlist") or cfg.get("pull_shotlist") or "")
    default_out = os.path.basename(job["outputs"][0]) if job.get("outputs") and job.get("kind") == "upscale" else "upscaled.mp4"
    manifest = {
        "schema": "sfcp.colab_pull.v1",
        "job_id": str(job.get("id", "")),
        "kind": str(job.get("kind", "")),
        "scene": str(job.get("scene") or ""),
        "repo_url": repo_url,
        "git_ref": str(cfg.get("pull_git_ref") or ""),
        "shotlist": shotlist,
        "res": [int(ctx.get("rw") or 960), int(ctx.get("rh") or 540)],
        "frames": [int(ctx.get("fa") or 1), int(ctx.get("fb") or 1)],
        "samples": int(args.get("samples") or cfg.get("samples") or 64),
        "scale": int(args.get("scale") or 2),
        "out_name": str(out_name or default_out),
        "drive_in": str(drive_in or ""),
        "drive_out": str(drive_out or ""),
        "src_sha256": str(src_sha256 or ""),
        "ai3d_spec": str(args.get("ai3d_spec") or ""),
        "mesh_provider": str(args.get("mesh_provider") or ""),
        "texture_mode": str(args.get("texture_mode") or ""),
        "render_device": str(args.get("render_device") or ""),
        "hollywood_script": str(args.get("hollywood_script") or ""),
        "hollywood_extra_args": str(args.get("hollywood_extra_args") or ""),
        "audio_preset": str(args.get("audio_preset") or "orbital_battle"),
        "extract_cuts": int(args.get("extract_cuts") or 0),
        "fps": int(args.get("fps") or 24),
        "grade_enabled": bool(args.get("grade_enabled", True)),
        "audio_enabled": bool(args.get("audio_enabled", True)),
        "created_at": _dt.datetime.now().isoformat(timespec="seconds"),
    }
    return _strip_secrets(manifest)


def write_pull_manifest(path, manifest):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + f".{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return path


def video_frames(tools, path):
    """Frames in a clip (duration x fps), 0 if it cannot be read."""
    try:
        from .video import probe
        i = probe(tools, path)
        return (i.get("duration_s") or 0) * (i.get("fps") or 0)
    except Exception:  # noqa: BLE001
        return 0


def outputs_exist(run, job):
    for o in job["outputs"]:
        p = os.path.join(run, o)
        if not os.path.exists(p) or (os.path.isdir(p) and not os.listdir(p)):
            return False
    return True


class Executor:
    name = "base"

    def __init__(self, run, tools, cfg_h, log=print):
        self.run, self.tools, self.cfg, self.log = run, tools, cfg_h, log

    def execute(self, job):
        raise NotImplementedError

    def close(self):
        pass


class DryExecutor(Executor):
    name = "dry"

    def execute(self, job):
        if no_local_compute_enabled(self.cfg) and job["kind"] in HEAVY_LOCAL_KINDS:
            return _ok(
                job, self.run, "failed",
                note=(f"local compute disabled (SFCP_NO_LOCAL_COMPUTE=1): refusing to run '{job['kind']}' locally; "
                      "route to executor='colab'."),
            )
        if job["kind"] in commands.BUILTIN:
            return _ok(job, self.run, "dry", note=f"builtin {job['kind']}")
        argv, missing = commands.build(self.run, job, self.tools, self.cfg.get("commands"))
        line = " ".join(f'"{a}"' if " " in str(a) else str(a) for a in (argv or []))
        return _ok(job, self.run, "dry", note=(missing + " | " if missing else "") + line)


class LocalExecutor(Executor):
    name = "local"

    def execute(self, job):
        if no_local_compute_enabled(self.cfg) and job["kind"] in HEAVY_LOCAL_KINDS:
            return _ok(
                job, self.run, "failed",
                note=(f"local compute disabled (SFCP_NO_LOCAL_COMPUTE=1): refusing to run '{job['kind']}' locally; "
                      "route to executor='colab'."),
            )
        if job["kind"] in commands.BUILTIN:
            from . import merge, styles
            fn = {"comp.scene": merge.comp_scene, "edit.timeline": merge.edit_timeline,
                  "rough.trajectory": styles.write_trajectory, "frames.join": styles.join_frames}[job["kind"]]
            note = fn(self.run, job, self.tools, log=self.log)
            return _ok(job, self.run, "done" if outputs_exist(self.run, job) else "failed", note=note)
        argv, missing = commands.build(self.run, job, self.tools, self.cfg.get("commands"))
        if argv is None or missing:
            return _ok(job, self.run, "failed", note=missing or "no command")
        wd = commands.work_dir(self.run, job)
        os.makedirs(wd, exist_ok=True)
        if job["kind"] == "upscale":  # upscale.py reads PNG frames: unpack the composited clip first
            ctx = commands.context(self.run, job, self.tools)
            os.makedirs(ctx["src_frames"], exist_ok=True)
            subprocess.run([self.tools["ffmpeg"], "-y", "-loglevel", "error", "-i", ctx["src"],
                            os.path.join(ctx["src_frames"], "%04d.png")], check=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        logf = os.path.join(wd, "job.log")
        with open(logf, "w", encoding="utf-8") as f:
            f.write(" ".join(map(str, argv)) + "\n\n")
            f.flush()
            env = dict(os.environ)
            # OpenCV / NumPy for Blender's own Python and the frame tools; not for another venv (the upscaler's torch
            # venv imported pylib's numpy built for Blender's Python and failed, 2026-12-20)
            own_venv = str(argv[0]) == str(self.tools.get("upscale_python")) and self.tools.get("upscale_python") != self.tools.get("python")
            if self.tools.get("pylib") and not own_venv:
                env["PYTHONPATH"] = self.tools["pylib"] + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
            pr = subprocess.Popen(argv, stdout=f, stderr=subprocess.STDOUT, cwd=REPO, env=env,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if job["kind"] in ("render.beauty", "upscale") and self.cfg.get("gpu_check", True):
                # watched for the whole run: a render whose GPU idles while frames come slower than the budget is
                # stopped with its cause (gpu_log.jsonl in the run), not waited out
                from . import gpucheck

                def _stop(cause):
                    self.log(f"[gpu] stop {job['id']}: {cause}")
                    pr.kill()
                with gpucheck.Watch(self.run, job["id"], job["kind"], stop=_stop, cfg=self.cfg.get("gpu_watch"),
                                    log_file=logf, budget_s=gpucheck.budget(job)) as w:
                    rc = pr.wait()
                s = w.summary()
                self.log(f"[gpu] {job['id']}: median {s.get('median')}% p10 {s.get('p10')}% max {s.get('max')}% over {s.get('samples')} samples"
                         + ("  LOW: the GPU is not the bottleneck" if s.get("low") else ""))
                if s.get("stopped"):
                    return _ok(job, self.run, "failed", note="gpu watch: " + s["stopped"], log=os.path.relpath(logf, self.run))
            else:
                rc = pr.wait()
        ok = rc == 0 and outputs_exist(self.run, job)
        return _ok(job, self.run, "done" if ok else "failed", note=f"exit {rc}", log=os.path.relpath(logf, self.run))


class ColabExecutor(Executor):
    """One Colab GPU at a time (Colab refuses a second GPU session), so the scheduler limit is 1."""
    name = "colab"
    KINDS = {
        "upscale", "render.beauty", "render.hollywood",
        "ai3d.blockout", "ai3d.mesh", "ai3d.clean", "ai3d.pipeline",
    }

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.started = self.ready = False  # started: we made a session (close() stops it); ready: it answered
        self.owned_session = False         # True ONLY when THIS executor created the session (never stop others')
        self.failed = ""
        self.c = self.cfg.get("colab", {})
        self.owner = str(self.c.get("owner") or os.environ.get("SFCP_OWNER") or f"harness:{os.getpid()}")
        self._lease = None

    def _path(self, p):
        if os.name != "nt":
            return p
        return subprocess.run(["wsl", "wslpath", "-a", p.replace("\\", "/")], capture_output=True, text=True,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()

    def sh(self, *args, timeout=900):
        script = os.path.join(REPO, "tools", "colab_cgi.sh")
        env_kv = [f"COLAB_SESSION={self.tools['colab_session']}"] + ([f"COLAB_CLI={self.tools['colab_cli']}"] if self.tools["colab_cli"] else [])
        if os.name == "nt":
            # bash -l: the colab CLI lives in ~/.local/bin, which only a login shell has on PATH ("colab: command not
            # found" from the plain `bash script`, 2026-12-20, while `colab sessions` through bash -lc worked)
            argv = ["wsl", "env", *env_kv, "bash", "-l", self._path(script), *args]
        else:
            argv = ["env", *env_kv, "bash", "-l", script, *args]
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return (r.stdout or "") + (r.stderr or "")

    def ensure(self):
        if self.ready:
            return
        if self.failed:  # the session did not come up for an earlier job of this run: same cause, no second try
            raise RuntimeError(self.failed)
        from . import grants, runtimes
        grants.need("colab")  # GPU time is spent only once the person allowed Colab
        session = self.tools["colab_session"]
        # one quick `colab sessions` (60 s) tells sign-in and whether our session exists.
        st = runtimes.colab_status(self.tools.get("colab_cli", ""))
        if not st["installed"] or not st["signed_in"]:
            self.failed = "colab not usable: " + (st["detail"][-300:] or "not signed in") + " (sign in once in WSL: colab login)"
            raise RuntimeError(self.failed)
        if session in st["sessions"]:
            blocked, why = runtimes.is_owned_by_other(session, owner=self.owner)
            if blocked:
                self.failed = f"colab session '{session}' is owned by another thread ({why}); refusing to hijack"
                runtimes.record_ledger("refused", session, ok=False, by=self.owner, note=self.failed)
                raise RuntimeError(self.failed)
            lease = runtimes.lease_acquire(session, owner=self.owner, job_id=os.path.basename(os.path.abspath(self.run)),
                                           service="colab", ttl_s=int(self.c.get("lease_ttl_s", 3600)), wait=False)
            if lease is None:
                self.failed = f"colab session '{session}' is currently leased by another process; refusing to hijack"
                runtimes.record_ledger("refused", session, ok=False, by=self.owner, note=self.failed)
                raise RuntimeError(self.failed)
            self._lease = lease
            self.started = self.ready = True
            return
        # No live session with our name: acquire exclusive lease before calling `new`
        lease = runtimes.lease_acquire(session, owner=self.owner, job_id=os.path.basename(os.path.abspath(self.run)),
                                       service="colab", ttl_s=int(self.c.get("lease_ttl_s", 3600)), wait=False)
        if lease is None:
            self.failed = f"colab session '{session}' is currently leased by another process; refusing to start"
            runtimes.record_ledger("refused", session, ok=False, by=self.owner, note=self.failed)
            raise RuntimeError(self.failed)
        self._lease = lease
        out = self.sh("new", self.c.get("gpu", "L4"), timeout=600)
        self.log(out)
        gpu = self.c.get("gpu", "L4")
        runtimes.record("start", session, gpu=gpu, run=self.run, by=self.owner, pid=os.getpid())
        runtimes.record_ledger("new", session, gpu=gpu, ok=("W_OK" in out), by=self.owner, note=out[-200:])
        self.started = self.owned_session = True  # recorded: close() stops it even if the check below fails
        if "W_OK" not in out:
            self.failed = "colab session did not come up: " + out[-300:]
            runtimes.lease_release(self._lease)
            self._lease = None
            raise RuntimeError(self.failed)
        self.ready = True

    FAIL = re.compile(r"Traceback|UPSCALE_ABORT|can't open file|No such file or directory|EXEC_FAILED|Killed|"
                      r"VIDEO_UP_FAIL|JOB_FAIL|PULL_FAIL|DRIVE_NOT_MOUNTED|SHA256_MISMATCH")

    def wait_for(self, marker, before, start=None, timeout_s=None):
        """Poll the remote job.log until `marker` appears once more than `before`. Fails at the first error line after
        `start` (the line the launch wrote) instead of waiting out the timeout, and the timeout is short by default."""
        t0 = time.time()
        limit = timeout_s or self.c.get("timeout_s", 1800)
        while time.time() - t0 < limit:
            out = self.sh("status", "400", timeout=300)
            if out.count(marker) > before:
                return True, out
            tail = out.split(start)[-1] if start and start in out else out.split(marker)[-1]
            m = self.FAIL.search(tail)
            if m:
                return False, f"remote job failed ({m.group(0)}): " + tail[-600:]
            time.sleep(self.c.get("poll_s", 30))
        return False, f"timeout after {int(limit)} s waiting for {marker}"

    def _run_upscale_drive(self, job, ctx, wd):
        run_name = os.path.basename(os.path.abspath(self.run))
        scale = int(job["args"].get("scale", 2))
        staged = stage_to_drive(ctx["src"], run_name, job["id"], self.c)
        before = self.sh("status", "400").count("VIDEO_UP_DONE")
        launch = self.sh("upvideo_drive", staged["colab_path"], str(scale), staged["out_dir_colab"], timeout=300)
        self.log(launch)
        if "DRIVE_NOT_MOUNTED" in launch:
            return False, "DRIVE_NOT_MOUNTED: Colab Google Drive is not mounted at /content/drive/MyDrive"
        if "UPVIDEO_LAUNCHED" not in launch:
            return False, "colab upvideo_drive did not launch: " + launch[-500:]
        n = max(1, int(round(video_frames(self.tools, ctx["src"]))))
        ok, out = self.wait_for("VIDEO_UP_DONE", before, start="VIDEO_UP_START",
                                timeout_s=self.c.get("timeout_s") or 180 + 2.0 * n)
        if not ok:
            return False, out
        dst = os.path.join(self.run, job["outputs"][0])
        col = collect_from_drive(staged["out_dir_pc"], "upscaled.mp4", dst)
        if not col["ok"]:
            return False, col["detail"]
        return True, f"drive:{staged['bytes']}B sha256={col['sha256'][:12]}"

    def _run_pull(self, job, ctx, wd):
        run_name = os.path.basename(os.path.abspath(self.run))
        droot = resolve_drive_root(self.c)
        drive_in_colab = ""
        drive_out_pc = drive_out_colab = ""
        src_sha = ""
        out_name = os.path.basename(job["outputs"][0]) if job["kind"] == "upscale" else "upscaled.mp4"
        if job["kind"] == "upscale":
            # Pull mode for upscale requires staging the input clip on Drive so Colab reads DRIVE_IN (no big upload)
            try:
                staged = stage_to_drive(ctx["src"], run_name, job["id"], self.c)
            except Exception as e:  # noqa: BLE001
                return False, f"pull upscale requires Drive staging: {e}"
            drive_in_colab = staged["colab_path"]
            drive_out_pc = staged["out_dir_pc"]
            drive_out_colab = staged["out_dir_colab"]
            src_sha = staged["sha256"]
        elif droot and os.path.isdir(droot):
            subdir = str(self.c.get("drive_subdir") or "sfcp_colab").strip("/\\")
            colab_mount = str(self.c.get("colab_drive_mount") or "/content/drive/MyDrive").rstrip("/")
            rslug, jslug = slug(run_name), slug(job["id"])
            drive_out_pc = os.path.join(droot, subdir, rslug, "out", jslug)
            os.makedirs(drive_out_pc, exist_ok=True)
            drive_out_colab = f"{colab_mount}/{subdir}/{rslug}/out/{jslug}"
        manifest = build_pull_manifest(
            self.run, job, ctx, self.c,
            src_sha256=src_sha, drive_in=drive_in_colab, drive_out=drive_out_colab, out_name=out_name,
        )
        mf_path = os.path.join(wd, "job_manifest.json")
        write_pull_manifest(mf_path, manifest)
        before = self.sh("status", "400").count("PULL_DONE")
        sent = self.sh("pull_send", self._path(mf_path), timeout=180)
        self.log(sent)
        if "UP_FAIL" in sent:
            return False, "colab pull_send failed: " + sent[-400:]
        launch = self.sh("pull_start", "/content/w/job_manifest.json", timeout=180)
        self.log(launch)
        if "PULL_LAUNCHED" not in launch:
            return False, "colab pull_start did not launch: " + launch[-400:]
        ok, out = self.wait_for("PULL_DONE", before, start="PULL_START",
                                timeout_s=self.c.get("timeout_s", 14400))
        if not ok:
            return False, out
        if job["kind"] == "render.beauty":
            fr = os.path.join(self.run, job["outputs"][0])
            os.makedirs(fr, exist_ok=True)
            if drive_out_pc and os.path.isdir(drive_out_pc):
                copied = 0
                for n in sorted(os.listdir(drive_out_pc)):
                    if n.endswith(".png"):
                        shutil.copy2(os.path.join(drive_out_pc, n), os.path.join(fr, n))
                        copied += 1
                if copied:
                    return True, f"pull+drive: {copied} frames"
            mp4 = os.path.join(wd, "colab_render.mp4")
            self.log(self.sh("get", "out/fx_1080p.mp4", self._path(mp4), timeout=1800))
            if os.path.isfile(mp4):
                subprocess.run([self.tools["ffmpeg"], "-y", "-loglevel", "error", "-i", mp4, os.path.join(fr, "%04d.png")],
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return outputs_exist(self.run, job), out[-400:]
        if job["kind"] == "render.hollywood" or job["kind"].startswith("ai3d."):
            out_dir_local = os.path.dirname(os.path.join(self.run, job["outputs"][0])) if job.get("outputs") else wd
            os.makedirs(out_dir_local, exist_ok=True)
            if drive_out_pc and os.path.isdir(drive_out_pc):
                copied = []
                for n in sorted(os.listdir(drive_out_pc)):
                    if n.endswith(".sha256"):
                        continue
                    col = collect_from_drive(drive_out_pc, n, os.path.join(out_dir_local, n))
                    if col["ok"]:
                        copied.append(n)
                if copied:
                    return outputs_exist(self.run, job), f"pull+drive: {len(copied)} artifacts"
            for o in job.get("outputs", []):
                fname = os.path.basename(o)
                dst_f = os.path.join(self.run, o)
                self.log(self.sh("get", f"out/{fname}", self._path(dst_f), timeout=1800))
            return outputs_exist(self.run, job), out[-400:]
        dst = os.path.join(self.run, job["outputs"][0])
        if drive_out_pc:
            col = collect_from_drive(drive_out_pc, out_name, dst)
            if col["ok"]:
                return True, f"pull+drive:{col['bytes']}B sha256={col['sha256'][:12]}"
            return False, col["detail"]
        self.log(self.sh("get", f"out/{out_name}", self._path(dst), timeout=1800))
        return outputs_exist(self.run, job), out[-400:]

    def execute(self, job):
        if job["kind"] not in self.KINDS:
            return _ok(job, self.run, "failed", note=f"colab executor cannot run {job['kind']} (route it to local/openclaw)")
        ctx = commands.context(self.run, job, self.tools)
        wd = commands.work_dir(self.run, job)
        os.makedirs(wd, exist_ok=True)
        try:
            self.ensure()
        except Exception as e:  # noqa: BLE001  sign-in lost / no session / owned by other: fail now with the cause
            return _ok(job, self.run, "failed", note=f"colab: {e}")
        mode = resolve_transfer_mode(job, self.c, src_path=ctx.get("src"))
        out = ""
        if job["kind"] == "upscale":
            if mode == "drive":
                try:
                    ok, out = self._run_upscale_drive(job, ctx, wd)
                except Exception as e:  # noqa: BLE001
                    return _ok(job, self.run, "failed", note=f"colab drive transfer failed: {e}")
                good = ok and outputs_exist(self.run, job)
                return _ok(job, self.run, "done" if good else "failed", note=out[-800:])
            if mode == "pull":
                ok, out = self._run_pull(job, ctx, wd)
                good = ok and outputs_exist(self.run, job)
                return _ok(job, self.run, "done" if good else "failed", note=out[-800:])
            # direct mode
            src = ctx["src"]
            if self.c.get("strict_direct_limit") and os.path.isfile(src):
                max_b = int(self.c.get("direct_upload_max_bytes", DIRECT_UPLOAD_MAX_BYTES))
                if os.path.getsize(src) > max_b:
                    return _ok(job, self.run, "failed",
                               note=f"direct upload refused ({os.path.getsize(src)} B > {max_b} B): use transfer_mode='drive' or 'pull'")
            before = self.sh("status", "400").count("VIDEO_UP_DONE")
            launch = self.sh("upvideo", self._path(src), str(job["args"].get("scale", 2)), timeout=1800)
            self.log(launch)
            if "UPVIDEO_LAUNCHED" not in launch:
                return _ok(job, self.run, "failed", note="colab upvideo did not launch: " + launch[-500:])
            n = max(1, int(round(video_frames(self.tools, src))))
            # ~1 s a frame on a T4 for x2 plus 3 min for pip and transfer; never the old 4 h
            ok, out = self.wait_for("VIDEO_UP_DONE", before, start="VIDEO_UP_START",
                                    timeout_s=self.c.get("timeout_s") or 180 + 2.0 * n)
            if ok:
                self.log(self.sh("get", "vup/upscaled.mp4", self._path(os.path.join(self.run, job["outputs"][0])), timeout=1800))
        else:  # render.beauty | render.hollywood | ai3d.*
            if mode == "pull" or job["kind"] != "render.beauty":
                ok, out = self._run_pull(job, ctx, wd)
                good = ok and outputs_exist(self.run, job)
                return _ok(job, self.run, "done" if good else "failed", note=out[-800:])
            before = self.sh("status", "400").count("JOB_DONE")
            self.log(self.sh("send", self._path(os.path.abspath(os.path.join(self.run, "scenes", job["scene"], "shotlist.json")))))
            self.log(self.sh("start", f"{ctx['rw']} {ctx['rh']}", "128", f"{ctx['fa']} {ctx['fb']}", "1"))
            ok, out = self.wait_for("JOB_DONE", before, timeout_s=self.c.get("timeout_s", 14400))  # a whole Cycles scene
            if ok:
                mp4 = os.path.join(wd, "colab_render.mp4")
                self.log(self.sh("get", "out/fx_1080p.mp4", self._path(mp4), timeout=1800))
                fr = os.path.join(self.run, job["outputs"][0])
                os.makedirs(fr, exist_ok=True)
                subprocess.run([self.tools["ffmpeg"], "-y", "-loglevel", "error", "-i", mp4, os.path.join(fr, "%04d.png")],
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        good = outputs_exist(self.run, job)
        return _ok(job, self.run, "done" if good else "failed", note="" if good else out[-800:])

    def close(self):
        from . import runtimes
        if self._lease:
            runtimes.lease_release(self._lease)
            self._lease = None
        if self.owned_session and self.c.get("stop_when_done", True):
            out = self.sh("stop", timeout=300)  # stops GPU billing ONLY for sessions we created
            self.log(out)
            runtimes.record("stop", self.tools["colab_session"], run=self.run, by=self.owner, pid=os.getpid())
            runtimes.record_ledger("stop", self.tools["colab_session"], ok=True, by=self.owner, note=out[-200:])


def kaggle_readiness(cfg=None):
    """Check whether Kaggle credentials and CLI exist WITHOUT reading or logging secret key contents."""
    cfg = cfg or {}
    user_env = str(cfg.get("username_env") or "KAGGLE_USERNAME")
    key_env = str(cfg.get("key_env") or "KAGGLE_KEY")
    has_env = bool(os.environ.get(user_env) and os.environ.get(key_env))
    cfg_dir = os.environ.get("KAGGLE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".kaggle")
    cfg_path = str(cfg.get("config_path") or os.path.join(cfg_dir, "kaggle.json"))
    has_file = os.path.isfile(cfg_path)
    cli_path = str(cfg.get("cli") or shutil.which("kaggle") or "")
    has_cli = bool(cli_path and (os.path.isfile(cli_path) or shutil.which(cli_path)))
    missing = []
    if not (has_env or has_file):
        missing.append(f"kaggle.json ({cfg_path}) or env {user_env}/{key_env}")
    if not has_cli:
        missing.append("kaggle CLI (pip install kaggle)")
    ready = (has_env or has_file) and has_cli
    source = "env" if has_env else ("file" if has_file else None)
    detail = "ready" if ready else "missing " + "; ".join(missing)
    return {
        "ready": ready,
        "has_credentials": bool(has_env or has_file),
        "has_cli": has_cli,
        "cred_source": source,
        "config_path": cfg_path,
        "missing": missing,
        "detail": detail,
    }


class KaggleExecutor(Executor):
    """Pluggable Kaggle GPU executor stub / config contract.

    NEVER stores keys in git or logs. Fails cleanly with actionable instructions when kaggle.json / env vars / CLI
    are missing. Actual remote kernel push is gated behind `harness.kaggle.enabled = true`.
    """
    name = "kaggle"
    KINDS = {"upscale", "render.beauty", "fluid.bake"}

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.c = self.cfg.get("kaggle", {})

    def execute(self, job):
        if job["kind"] not in self.KINDS:
            return _ok(job, self.run, "failed", note=f"kaggle executor cannot run {job['kind']} (route it to local/colab/openclaw)")
        info = kaggle_readiness(self.c)
        if not info["has_credentials"]:
            return _ok(
                job, self.run, "failed",
                note=(f"kaggle not configured: {info['detail']}. "
                      f"Place kaggle.json at {info['config_path']} (or set KAGGLE_USERNAME & KAGGLE_KEY env vars). "
                      "Never commit kaggle.json or keys to git."),
            )
        if not info["has_cli"]:
            return _ok(
                job, self.run, "failed",
                note=f"kaggle not configured: {info['detail']}. Install with `pip install kaggle`.",
            )
        if not self.c.get("enabled", False):
            return _ok(
                job, self.run, "failed",
                note=("kaggle executor stub: credentials & CLI detected, but harness.kaggle.enabled is false. "
                      "Configure dataset_slug/kernel_slug and set harness.kaggle.enabled=true to enable."),
            )
        return _ok(
            job, self.run, "failed",
            note=("kaggle executor stub: kernel push runner is not yet implemented "
                  f"(accelerator={self.c.get('accelerator', 'gpuT4x2')}, "
                  f"kernel_slug={self.c.get('kernel_slug') or '(unset)'})."),
        )


class OpenClawClient:
    """Minimal client for the OpenClaw gateway's OpenAI-compatible endpoint (POST /v1/chat/completions).

    The endpoint is off by default (gateway.http.endpoints.chatCompletions.enabled: true). The bearer token is an
    owner credential: it is read from an env var, and non-loopback URLs are refused unless allow_remote is set.
    """

    def __init__(self, c):
        self.c = c
        self.url = c["url"].rstrip("/")
        host = urllib.parse.urlparse(self.url).hostname or ""
        if host not in ("127.0.0.1", "localhost", "::1") and not c.get("allow_remote"):
            raise ValueError(f"OpenClaw URL {self.url} is not loopback; set harness.openclaw.allow_remote only behind a private network")
        self.token = os.environ.get(c.get("token_env", "OPENCLAW_GATEWAY_TOKEN"), "")

    def chat(self, text, agent=None, session=None, timeout=None):
        body = {"model": f"openclaw/{agent or self.c.get('agent', 'main')}", "stream": False,
                "messages": [{"role": "user", "content": text}]}
        req = urllib.request.Request(self.url + "/v1/chat/completions", data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        if session:  # one agent session per scene keeps its context; subagent:/cron:/acp: prefixes are reserved
            req.add_header("x-openclaw-session-key", session)
        with urllib.request.urlopen(req, timeout=timeout or self.c.get("timeout_s", 1800)) as r:
            data = json.load(r)
        return data["choices"][0]["message"]["content"]


JOB_MESSAGE = """[sfcp harness job {id}]
Run this job on your machine and report back. Kind: {kind}. Scene: {scene}.

Command the harness would run (run it as is, or fix the cause if it fails; do not edit files outside {run}):
{command}

It must produce these outputs (absolute paths):
{outputs}

Job details:
```json
{job}
```

When finished, reply with one ```json block: {{"status": "done" | "failed", "outputs": [paths], "notes": "what you did or why it failed"}}
"""


class OpenClawExecutor(Executor):
    name = "openclaw"

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.client = OpenClawClient(self.cfg["openclaw"])

    def execute(self, job):
        argv, missing = commands.build(self.run, job, self.tools, self.cfg.get("commands"))
        cmd = " ".join(f'"{x}"' if " " in str(x) else str(x) for x in (argv or [])) if argv else f"(builtin: python -m harness merge {self.run})"
        if missing:
            cmd += f"\n(NOTE: {missing}; write that script following docs/HARNESS.md, then run the command)"
        msg = JOB_MESSAGE.format(id=job["id"], kind=job["kind"], scene=job.get("scene"), run=os.path.abspath(self.run), command=cmd,
                                 outputs="\n".join("- " + os.path.abspath(os.path.join(self.run, o)) for o in job["outputs"]),
                                 job=json.dumps(job, ensure_ascii=False, indent=1))
        from .feedback import director_brief
        brief = director_brief()
        if brief:
            msg += "\n" + brief + "\n"
        session = f"sfcp:{os.path.basename(os.path.abspath(self.run))}:{job.get('scene') or 'assets'}"
        try:
            reply = self.client.chat(msg, session=session)
        except (urllib.error.URLError, TimeoutError) as e:
            return _ok(job, self.run, "failed", note=f"gateway: {e}")
        wd = commands.work_dir(self.run, job)
        os.makedirs(wd, exist_ok=True)
        with open(os.path.join(wd, "openclaw_reply.md"), "w", encoding="utf-8") as f:
            f.write(reply)
        try:
            rep = extract_json(reply)
        except ValueError:
            return _ok(job, self.run, "failed", note="agent reply had no JSON report")
        # trust the files, not the words: a "done" without the outputs on disk is a failure
        good = rep.get("status") == "done" and (outputs_exist(self.run, job) or not self.cfg["openclaw"].get("verify_outputs", True))
        return _ok(job, self.run, "done" if good else "failed", note=str(rep.get("notes", ""))[:500])


EXECUTORS = {
    "dry": DryExecutor,
    "local": LocalExecutor,
    "colab": ColabExecutor,
    "kaggle": KaggleExecutor,
    "openclaw": OpenClawExecutor,
}
