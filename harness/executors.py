"""Stage C executors (execution layer). Each takes one job and returns {"status", "outputs", "log", "note"}.

  dry       print the command, touch nothing
  local     run the command on this machine (Blender on the PC GPU, ffmpeg)
  colab     one Colab GPU through tools/colab_cgi.sh (Google Colab CLI; WSL on Windows); stops the session at the end
  openclaw  send the job to an OpenClaw agent through the gateway's OpenAI-compatible HTTP API; the agent runs it
            (with the same command line), fixes what breaks, and answers with a JSON report that we then verify
"""
import json
import os
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

from . import commands
from .core import REPO, extract_json


def _ok(job, run, status="done", note="", log=""):
    return {"status": status, "outputs": job["outputs"], "log": log, "note": note}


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
        if job["kind"] in commands.BUILTIN:
            return _ok(job, self.run, "dry", note=f"builtin {job['kind']}")
        argv, missing = commands.build(self.run, job, self.tools, self.cfg.get("commands"))
        line = " ".join(f'"{a}"' if " " in str(a) else str(a) for a in (argv or []))
        return _ok(job, self.run, "dry", note=(missing + " | " if missing else "") + line)


class LocalExecutor(Executor):
    name = "local"

    def execute(self, job):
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
                            os.path.join(ctx["src_frames"], "%04d.png")], check=True)
        logf = os.path.join(wd, "job.log")
        with open(logf, "w", encoding="utf-8") as f:
            f.write(" ".join(map(str, argv)) + "\n\n")
            f.flush()
            env = dict(os.environ)
            if self.tools.get("pylib"):  # OpenCV / NumPy for Blender's own Python and the frame tools
                env["PYTHONPATH"] = self.tools["pylib"] + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
            pr = subprocess.Popen(argv, stdout=f, stderr=subprocess.STDOUT, cwd=REPO, env=env,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            gpu_job = job["kind"] in ("render.beauty", "upscale") and self.cfg.get("gpu_check", True)
            if gpu_job:  # watched for the whole run: a CPU-bound render is stopped with its cause, not waited out
                from . import gpucheck

                def _stop(cause):
                    self.log(f"[gpu] stop {job['id']}: {cause}")
                    pr.kill()
                with gpucheck.Watch(self.run, job["id"], job["kind"], stop=_stop, cfg=self.cfg.get("gpu_watch"),
                                    log_file=logf, budget_s=gpucheck.budget(job)) as w:
                    rc = pr.wait()
                s = w.summary()
                self.log(f"[gpu] {job['id']}: median {s.get('median')}% p10 {s.get('p10')}% over {s.get('samples')} samples"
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
    KINDS = {"upscale", "render.beauty"}

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.started = False
        self.c = self.cfg.get("colab", {})

    def _path(self, p):
        if os.name != "nt":
            return p
        return subprocess.run(["wsl", "wslpath", "-a", p.replace("\\", "/")], capture_output=True, text=True).stdout.strip()

    def sh(self, *args, timeout=900):
        script = os.path.join(REPO, "tools", "colab_cgi.sh")
        env_kv = [f"COLAB_SESSION={self.tools['colab_session']}"] + ([f"COLAB_CLI={self.tools['colab_cli']}"] if self.tools["colab_cli"] else [])
        if os.name == "nt":
            argv = ["wsl", "env", *env_kv, "bash", self._path(script), *args]
        else:
            argv = ["env", *env_kv, "bash", script, *args]
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        return (r.stdout or "") + (r.stderr or "")

    def ensure(self):
        if self.started:
            return
        from . import grants, runtimes
        grants.need("colab")  # GPU time is spent only once the person allowed Colab
        if "EXEC_FAILED" in self.sh("status", "3", timeout=900) or "no session" in self.sh("status", "1"):
            self.log(self.sh("new", self.c.get("gpu", "L4"), timeout=600))
            runtimes.record("start", self.tools["colab_session"], gpu=self.c.get("gpu", "L4"), run=self.run)
        self.started = True

    def wait_for(self, marker, before):
        t0 = time.time()
        while time.time() - t0 < self.c.get("timeout_s", 14400):
            out = self.sh("status", "400")
            if out.count(marker) > before:
                return True, out
            if "Traceback" in out.split(marker)[-1]:  # the remote job crashed after the last finished job
                return False, out
            time.sleep(self.c.get("poll_s", 30))
        return False, "timeout"

    def execute(self, job):
        if job["kind"] not in self.KINDS:
            return _ok(job, self.run, "failed", note=f"colab executor cannot run {job['kind']} (route it to local/openclaw)")
        ctx = commands.context(self.run, job, self.tools)
        wd = commands.work_dir(self.run, job)
        os.makedirs(wd, exist_ok=True)
        self.ensure()
        out = ""
        if job["kind"] == "upscale":
            before = self.sh("status", "400").count("VIDEO_UP_DONE")
            self.log(self.sh("upvideo", self._path(ctx["src"]), str(job["args"].get("scale", 2)), timeout=1800))
            ok, out = self.wait_for("VIDEO_UP_DONE", before)
            if ok:
                self.log(self.sh("get", "vup/upscaled.mp4", self._path(os.path.join(self.run, job["outputs"][0])), timeout=1800))
        else:  # whole scene rebuilt from the shot list on Colab (tools/colab_remote_job.sh), then unpacked into frames/
            before = self.sh("status", "400").count("JOB_DONE")
            self.log(self.sh("send", self._path(os.path.abspath(os.path.join(self.run, "scenes", job["scene"], "shotlist.json")))))
            self.log(self.sh("start", f"{ctx['rw']} {ctx['rh']}", "128", f"{ctx['fa']} {ctx['fb']}", "1"))
            ok, out = self.wait_for("JOB_DONE", before)
            if ok:
                mp4 = os.path.join(wd, "colab_render.mp4")
                self.log(self.sh("get", "out/fx_1080p.mp4", self._path(mp4), timeout=1800))
                fr = os.path.join(self.run, job["outputs"][0])
                os.makedirs(fr, exist_ok=True)
                subprocess.run([self.tools["ffmpeg"], "-y", "-loglevel", "error", "-i", mp4, os.path.join(fr, "%04d.png")])
        good = outputs_exist(self.run, job)
        return _ok(job, self.run, "done" if good else "failed", note="" if good else out[-800:])

    def close(self):
        if self.started and self.c.get("stop_when_done", True):
            from . import runtimes
            self.log(self.sh("stop", timeout=300))  # stops GPU billing
            runtimes.record("stop", self.tools["colab_session"], run=self.run)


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


EXECUTORS = {"dry": DryExecutor, "local": LocalExecutor, "colab": ColabExecutor, "openclaw": OpenClawExecutor}
