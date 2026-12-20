"""Render a run's waiting render jobs on one Colab GPU (L4 by default) through the Colab CLI, exactly as they would run
locally: the same fx.blend, the same anime_look.py arguments (frames, preset, occlusion --hide / --skip-frames).

    python tools/colab_batch.py <run> [--gpu L4] [--only render:S3,render:S5] [--keep]

Steps: pack code + work/<S>/fx of every render job -> new Colab session -> upload -> run tools/colab_batch_job.sh in
the background -> poll job.log -> download frames.tgz (sha256-checked by colab_cgi.sh get) -> unpack into each job's
output folder -> report each job done through the board (outputs checked) -> stop the session (stops GPU billing).
On Windows the Colab CLI runs in WSL (tools/colab_cgi.sh).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, REPO)
from harness import board, commands  # noqa: E402
from harness.core import load_config, load_json  # noqa: E402

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def wsl_path(p):
    if os.name != "nt":
        return p
    return subprocess.run(["wsl", "wslpath", "-a", p.replace("\\", "/")], capture_output=True, text=True,
                          creationflags=NOWIN).stdout.strip()


import re
AUTH_LOST = re.compile(r"sign in again|Unlock or configure your keyring", re.I)


class AuthLost(RuntimeError):
    """The Colab CLI lost its sign-in: retrying cannot help until a person signs in once."""


def cgi(*args, timeout=900):
    script = wsl_path(os.path.join(REPO, "tools", "colab_cgi.sh"))
    argv = (["wsl", "env", "COLAB_SESSION=batch", "bash", script] if os.name == "nt"
            else ["env", "COLAB_SESSION=batch", "bash", script]) + list(args)
    r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, creationflags=NOWIN)
    out = (r.stdout or "") + (r.stderr or "")
    if AUTH_LOST.search(out):  # 2026-12-20: 9 of 13 batches died this way and were retried blind for 4 hours
        raise AuthLost(out.strip()[-300:])
    if args and args[0] in ("new", "stop"):
        from colab_ledger import record
        record(args[0], "batch", args[1] if args[0] == "new" and len(args) > 1 else None,
               ok=("W_OK" in out) if args[0] == "new" else True, note=out.strip()[-160:])
    return out


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def plan_jobs(run, only=None):
    tools, h = load_config()
    jobs = load_json(os.path.join(run, "jobs.json"))["jobs"]
    st = board.load_state(run)["jobs"]
    from harness.run import fingerprints, outputs_exist
    fp = fingerprints(run, {j["id"]: j for j in jobs})
    out = []
    for j in jobs:
        if not j["kind"].startswith("render"):
            continue
        # ink lines (Freestyle) run on the CPU only: on Colab the L4 sat at 0 % and one scene took over an hour
        # (2026-12-20). Line-drawn renders stay on this PC's GPU; Colab gets the Cycles / line-free ones.
        if float(j.get("args", {}).get("line") or 0) > 0 and j.get("args", {}).get("style") != "realistic" and not os.environ.get("SFCP_COLAB_LINES"):
            continue
        if only and j["id"] not in only:
            continue
        s = st.get(j["id"], {})
        if not only and s.get("status") == "done" and s.get("fp") == fp[j["id"]] and outputs_exist(run, j):
            continue  # already rendered from these exact inputs
        argv, _ = commands.build(run, j, tools)
        p = argv.index("-P")
        script = os.path.relpath(argv[p + 1], REPO).replace("\\", "/")
        rel = lambda x: "run/" + os.path.relpath(x, os.path.abspath(run)).replace("\\", "/")
        blend = rel(argv[2])
        rest = argv[argv.index("--") + 1:]
        root = os.path.abspath(run)
        rest = [rel(x) if isinstance(x, str) and os.path.isabs(x) and x.startswith(root) else x for x in rest]  # work dir, palette
        out.append({"id": j["id"], "scene": j["scene"], "blend": blend, "script": script, "args": rest,
                    "frames_out": j["outputs"][0]})
    return out


def pack(run, jobs, dst):
    with tarfile.open(dst, "w:gz") as t:
        for d in ("lib", "step4_fx", "step6_finish"):
            t.add(os.path.join(REPO, d), arcname=d, filter=lambda ti: None if "__pycache__" in ti.name else ti)
        for d in ("assets", "config"):  # small shared tables the scripts read (fx_presets.json, render_presets.json, ...)
            for f in os.listdir(os.path.join(REPO, d)):
                fp = os.path.join(REPO, d, f)
                if os.path.isfile(fp) and os.path.getsize(fp) < 1_000_000 and not f.endswith((".local.json", ".env")):
                    t.add(fp, arcname=f"{d}/{f}")
        for s in sorted({j["scene"] for j in jobs}):
            t.add(os.path.join(run, "work", s, "fx"), arcname=f"run/work/{s}/fx",
                  filter=lambda ti: None if ti.name.endswith(".blend1") else ti)  # Blender's backup copies
        for f in ["palette.json", "planet_views.json"]:   # look inputs the render scripts read
            if os.path.isfile(os.path.join(run, "look", f)):
                t.add(os.path.join(run, "look", f), arcname=f"run/look/{f}")
        import glob as _g
        for f in _g.glob(os.path.join(run, "look", "planet", "*", "still.png")):
            # upload runs at tens of KB/s: send the still as JPEG q2 (Blender reads it by content, the name stays)
            small = os.path.join(os.path.dirname(dst), os.path.basename(os.path.dirname(f)) + ".jpg")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f, "-q:v", "2", small], creationflags=NOWIN)
            t.add(small if os.path.isfile(small) else f, arcname="run/" + os.path.relpath(f, run).replace("\\", "/"))
        js = os.path.join(os.path.dirname(dst), "batch_jobs.json")
        json.dump(jobs, open(js, "w", encoding="utf-8"))
        t.add(js, arcname="batch_jobs.json")


def preflight(tgz, jobs, tools):
    """Render the first frame of the first job from the packed archive on this PC, exactly as Colab will (same layout,
    same relative paths). A file missing from the pack fails here in a minute instead of on the GPU after the upload.
    Returns (ok, tail of the log)."""
    import shutil as _sh
    d = tempfile.mkdtemp(prefix="colab_preflight_")
    try:
        with tarfile.open(tgz) as t:
            t.extractall(d)
        j = dict(jobs[0])
        a = list(j["args"])
        if "--frames" in a:
            i = a.index("--frames")
            a[i + 2] = a[i + 1]
        r = subprocess.run([tools["blender"], "-b", j["blend"], "-P", j["script"], "--"] + a, cwd=d, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=900, creationflags=NOWIN)
        out = (r.stdout or "") + (r.stderr or "")
        fr = os.path.join(d, a[0], "frames")
        ok = os.path.isdir(fr) and any(f.endswith(".png") for f in os.listdir(fr))
        return ok, "\n".join(l for l in out.splitlines() if "Error" in l or "Traceback" in l or "File " in l)[-1500:]
    finally:
        _sh.rmtree(d, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--gpu", default="L4")
    ap.add_argument("--only", default="")
    ap.add_argument("--keep", action="store_true", help="do not stop the session at the end")
    ap.add_argument("--timeout-s", type=int, default=4 * 3600)
    ap.add_argument("--retries", type=int, default=6)
    ap.add_argument("--retry-wait-s", type=int, default=300)
    a = ap.parse_args()
    run = os.path.abspath(a.run)
    jobs = plan_jobs(run, set(filter(None, a.only.split(","))))
    if not jobs:
        log("nothing to render")
        return 0
    log(f"{len(jobs)} render jobs: {', '.join(j['id'] for j in jobs)}")
    tmp = tempfile.mkdtemp(prefix="colab_batch_")
    tgz = os.path.join(tmp, "batch.tgz")
    pack(run, jobs, tgz)
    from harness import qa as _qa
    if _qa.report(run, "pre", _qa.pre(run)):
        log("QA_STOP: scene checks failed (runs/<run>/qa/pre.json); nothing sent")
        return 5
    log(f"packed {os.path.getsize(tgz) / 1e6:.1f} MB")
    from harness.core import load_config as _lc
    ok, why = preflight(tgz, jobs, _lc()[0])
    log("preflight on this PC: " + ("ok" if ok else "FAILED\n" + why))
    if not ok:
        return 4
    started = False
    from colab_ledger import open_sessions
    for s_ in open_sessions():  # a runtime this harness started and never released: release it before asking again
        log(f"releasing a runtime left open since {s_['time']}: {s_['session']}")
        cgi("stop", timeout=300)
    try:
        for k in range(a.retries):  # Colab answers 503 when it has no GPU of that kind free: wait and ask again
            out = cgi("new", a.gpu, timeout=600)
            log(out.strip()[-300:])
            if "W_OK" in out:
                break
            cgi("stop", timeout=300)
            if k + 1 < a.retries:
                log(f"no {a.gpu} yet, retry in {a.retry_wait_s} s")
                time.sleep(a.retry_wait_s)
        else:
            log(f"BATCH_NO_GPU: Colab gave no {a.gpu} after {a.retries} tries")
            return 2
        started = True
        # re-plan now: while we waited for a GPU, other workers (the PC) may have rendered some of these
        jobs = plan_jobs(run, set(filter(None, a.only.split(","))))
        if not jobs:
            log("nothing left to render")
            return 0
        pack(run, jobs, tgz)
        log(f"re-planned: {len(jobs)} jobs ({', '.join(j['id'] for j in jobs)}), {os.path.getsize(tgz) / 1e6:.1f} MB")
        for f, to in ((tgz, 1800), (os.path.join(REPO, "tools", "colab_batch_job.sh"), 600)):
            o = cgi("put", wsl_path(f), timeout=to)
            log(o.strip()[-200:])
            if "UP_FAIL" in o:  # the runtime is gone (deleted from the Colab page, or reclaimed)
                log("BATCH_LOST: upload failed, the runtime is gone; run again to ask for a new one")
                return 3
        log(cgi("run", "colab_batch_job.sh").strip()[-200:])
        t0, last, empty = time.time(), "", 0
        from harness import gpucheck
        lim = gpucheck.budget(jobs[0]) * 1.5   # remote may be a bit slower than the plan, not 15x slower
        while time.time() - t0 < a.timeout_s:
            time.sleep(60)
            s = cgi("status", "60")
            ts = gpucheck._saved_times(s)
            if len(ts) >= 6:
                gaps = sorted(b - x for x, b in zip(ts, ts[1:]))
                med = gaps[len(gaps) // 2]
                if med > lim:  # the GPU is not doing the work (2026-12-20: Freestyle on the CPU, ~60 s a frame)
                    log(f"BATCH_SLOW: {med:.0f} s per frame on Colab, budget {lim:.0f}: stopping, render these locally")
                    return 8
            empty = empty + 1 if not s.strip() else 0
            if empty >= 5:  # five silent minutes: the runtime no longer answers
                log("BATCH_LOST: the runtime stopped answering; run again to ask for a new one")
                return 3
            tail = s.strip().splitlines()[-3:]
            if tail != last:
                log(" | ".join(tail))
                last = tail
            if "BATCH_DONE" in s:
                break
            if "BATCH_FAILED" in s:
                log("remote batch failed: fetching frames and logs anyway (logs/ in the tgz)")
                break
        else:
            log("timeout")
            return 1
        got = os.path.join(tmp, "frames.tgz")
        log(cgi("get", "out/frames.tgz", wsl_path(got), timeout=3600).strip()[-200:])
        with tarfile.open(got) as t:
            t.extractall(tmp)
        logs = os.path.join(run, "colab_logs")
        if os.path.isdir(os.path.join(tmp, "logs")):
            shutil.rmtree(logs, ignore_errors=True)
            shutil.copytree(os.path.join(tmp, "logs"), logs)
            log(f"remote logs -> {logs}")
        tools, h = load_config()
        for j in jobs:
            src = os.path.join(tmp, "frames", j["id"].replace(":", "_").replace("#", "_"))
            dst = os.path.join(run, j["frames_out"])
            os.makedirs(dst, exist_ok=True)
            for f in os.listdir(dst):
                if f.endswith(".png"):
                    os.remove(os.path.join(dst, f))
            if not (os.path.isdir(src) and any(f.endswith(".png") for f in os.listdir(src))):
                log(f"{j['id']}: no frames came back (see colab_logs/)")
                continue  # keep what is there; do not report a failure over a job someone else may hold
            n = 0
            for f in sorted(os.listdir(src)) if os.path.isdir(src) else []:
                os.replace(os.path.join(src, f), os.path.join(dst, f))
                n += 1
            r = board.report(run, j["id"], "colab_batch", "done", evidence=[j["frames_out"]], note=f"Colab {a.gpu}: {n} frames", cfg=h)
            log(f"{j['id']}: {n} frames -> {r.get('status', r)}")
        return 0
    finally:
        if started and not a.keep:
            log(cgi("stop", timeout=300).strip()[-200:])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AuthLost as e:  # stop at once: the session (if any) is released by main()'s finally
        log("BATCH_AUTH: Colab sign-in lost, nothing more is tried until a person signs in once: " + str(e)[-200:])
        sys.exit(7)
