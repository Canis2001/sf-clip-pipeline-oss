"""GPU check: a render must run on the GPU at the speed the plan assumes, or it does not start.

Why (2026-12-20): one cel frame took 19.6 s, of which 18.3 s was Freestyle on the CPU; the GPU sat at 2 %.
On Colab the same render ran at ~1 min a frame with the L4 at 0 %, and 13 Colab attempts gave 0 usable frames
(sign-in lost: "You will be asked to sign in again", then "Session terminated"). Nothing flagged either.

  probe     before rendering: each render job renders 2 frames on this machine while nvidia-smi is sampled.
            STOP if seconds per frame are over budget, if the GPU stays idle while the frame renders, or if the
            scene uses a CPU-only feature (Freestyle) on a GPU job.
  frame_time after rendering: seconds per frame read from each job.log ("Saved:" timestamps). STOP over budget.
  colab_auth before a Colab batch: the Colab CLI must answer without asking to sign in again.

Budget: config "gpu_check": {"cel_s_per_frame": 4, "real_s_per_frame": 60, "min_gpu_util": 20} at 960x540,
scaled by the job's pixel count.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time

STOP, WARN = "stop", "warn"
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DEFAULT = {"cel_s_per_frame": 4.0, "real_s_per_frame": 60.0, "min_gpu_util": 20}


def _cfg():
    try:
        from .core import load_config
        return {**DEFAULT, **(load_config()[0].get("gpu_check") or {})}
    except Exception:  # noqa: BLE001
        return dict(DEFAULT)


def gpu_info():
    """-> (name, util %) of GPU 0, or (None, None) when there is no NVIDIA GPU / driver."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=10, creationflags=NOWIN).stdout.strip().splitlines()
        name, util = [x.strip() for x in out[0].split(",")]
        return name, int(util)
    except Exception:  # noqa: BLE001
        return None, None


class Sampler:
    """nvidia-smi utilisation every 0.5 s while a render runs."""
    def __init__(self):
        self.vals, self._stop = [], threading.Event()
        self.t = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        while not self._stop.is_set():
            u = gpu_info()[1]
            if u is not None:
                self.vals.append(u)
            self._stop.wait(0.5)

    def __enter__(self):
        self.t.start(); return self

    def __exit__(self, *a):
        self._stop.set(); self.t.join(2)


def _saved_times(text):
    """'00:21.735  render | Saved: ...' -> seconds of every saved frame, in order."""
    out = []
    for m in re.finditer(r"^(\d+):(\d+\.\d+)\s+render\s+\|\s+Saved:", text, re.M):
        out.append(int(m.group(1)) * 60 + float(m.group(2)))
    return out


def budget(job, cfg=None):
    cfg = cfg or _cfg()
    a = job.get("args", {})
    w, h = (a.get("res") or [960, 540])[:2]
    scale = max(0.25, (w * h) / (960 * 540))
    real = a.get("style") == "realistic"
    return (cfg["real_s_per_frame"] if real else cfg["cel_s_per_frame"]) * scale


def probe_job(run, job, tools, cfg=None):
    """Render two frames of the job exactly as the harness would (same command), on this machine."""
    from . import commands
    cfg = cfg or _cfg()
    argv, missing = commands.build(run, job, tools)
    if argv is None or missing:
        return {"ok": True, "detail": f"skipped: {missing or 'no command'}"}
    fa, fb = job["args"]["frames"]
    f1 = (fa + fb) // 2
    tmp = tempfile.mkdtemp(prefix="gpuprobe_")
    try:
        # the job writes into its out dir (first argument after "--"): send it to a scratch dir instead
        k = argv.index("--") + 1
        argv = argv[:k] + [tmp] + argv[k + 1:] + ["--still", f"{f1},{min(fb, f1 + 1)}"]
        uses_freestyle = "--ink" in argv and argv[argv.index("--ink") + 1] == "freestyle"
        with Sampler() as s:
            t0 = time.time()
            p = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               creationflags=NOWIN, timeout=900)
            wall = time.time() - t0
        ts = _saved_times(p.stdout)
        if p.returncode != 0 or not ts:
            return {"ok": False, "detail": f"probe render failed (exit {p.returncode}): {p.stdout[-300:]}"}
        spf = (ts[-1] - ts[0]) / (len(ts) - 1) if len(ts) > 1 else ts[0]
        fs_on = uses_freestyle
        busy = sorted(s.vals)[-max(1, len(s.vals) // 3):]          # the busiest third: the frames, not the load
        util = round(sum(busy) / len(busy)) if busy else None
        lim = budget(job, cfg)
        why = []
        if spf > lim:
            why.append(f"{spf:.1f} s/frame over budget {lim:.1f}")
        if util is not None and util < cfg["min_gpu_util"] and spf > 1.0:
            why.append(f"GPU only {util}% busy while rendering: the work is on the CPU")
        if fs_on:
            why.append("Freestyle ink lines are CPU-only: use --ink hull")
        return {"ok": not why, "spf": round(spf, 2), "util": util, "wall": round(wall, 1), "budget": round(lim, 1),
                "detail": "; ".join(why) or f"{spf:.1f} s/frame (budget {lim:.1f}), GPU {util}% busy, {gpu_info()[0]}"}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def pre_checks(run, tools=None, only=None):
    from .core import load_config
    tools = tools or load_config()[0]
    cfg = _cfg()
    jobs = json.load(open(os.path.join(run, "jobs.json"), encoding="utf-8"))["jobs"]
    R = []
    name, _ = gpu_info()
    R.append({"scene": "-", "check": "gpu_present", "level": STOP, "ok": bool(name), "detail": name or "no NVIDIA GPU found (nvidia-smi)"})
    for j in jobs:
        if j.get("kind") != "render.beauty" or (only and j["id"] not in only):
            continue
        r = probe_job(run, j, tools, cfg)
        R.append({"scene": j["id"].split(":")[1], "check": "render_speed", "level": STOP, "ok": r["ok"], "detail": r["detail"],
                  **{k: r[k] for k in ("spf", "util") if k in r}})
    return R


def frame_time(run, sid, job, cfg=None):
    """After rendering: seconds per frame from the job's own log."""
    p = os.path.join(run, "work", sid, "render", "job.log")
    if not os.path.isfile(p):
        return {"scene": sid, "check": "frame_time", "level": STOP, "ok": False, "detail": "no render job.log"}
    ts = _saved_times(open(p, encoding="utf-8", errors="replace").read())
    if len(ts) < 2:
        return {"scene": sid, "check": "frame_time", "level": WARN, "ok": True, "detail": f"{len(ts)} frames logged"}
    gaps = sorted(b - a for a, b in zip(ts, ts[1:]))
    med = gaps[len(gaps) // 2]
    lim = budget(job, cfg)
    try:  # the next plan uses what this render really took
        from . import render_plan as RP
        a = job.get("args", {}); w, h = (a.get("res") or [960, 540])[:2]
        RP.record_speed(RP.key_of(a.get("style"), a.get("ink", "hull"), job.get("executor") or "local"), med, w * h)
    except Exception as e:  # noqa: BLE001
        print("speed not recorded:", e)
    return {"scene": sid, "check": "frame_time", "level": STOP, "ok": med <= lim,
            "detail": f"median {med:.1f} s/frame over {len(ts)} frames (budget {lim:.1f})"}


def colab_auth(cgi):
    """The Colab CLI answers without losing its sign-in. cgi(*args) -> (rc, text)."""
    try:
        rc, out = cgi("status")
    except Exception as e:  # noqa: BLE001
        return False, f"colab CLI did not answer: {e}"
    bad = re.search(r"sign in again|keyring|Unlock or configure|not logged in|login required", out or "", re.I)
    if rc != 0 or bad:
        return False, f"colab sign-in is not usable ({(bad.group(0) if bad else 'exit %s' % rc)}): sign in once, then rerun"
    return True, "colab CLI signed in"
