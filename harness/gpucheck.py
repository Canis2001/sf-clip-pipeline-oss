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
import glob
import json
import os
import time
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


def probe_job(run, job, tools, cfg=None, overrides=None):
    """Render two frames of the job exactly as the harness would (same command, same overrides), on this machine.
    Only a Blender render is probed: a job whose command is replaced in config (a test double, another renderer) or a
    machine without the renderer is skipped and says so, instead of crashing the run."""
    from . import commands
    cfg = cfg or _cfg()
    argv, missing = commands.build(run, job, tools, overrides)
    if argv is None or missing:
        return {"ok": True, "detail": f"skipped: {missing or 'no command'}"}
    if not os.path.basename(argv[0]).lower().startswith("blender"):
        return {"ok": True, "detail": f"skipped: not a Blender render ({os.path.basename(argv[0])})"}
    if not (os.path.exists(argv[0]) or shutil.which(argv[0])):
        return {"ok": True, "detail": f"skipped: {argv[0]} not found on this machine"}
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
        # low GPU use only matters when it costs time: a frame inside half its budget is not waiting on anything
        # worth a GPU (2026-12-20: a 1.3 s EEVEE frame read 8 % and the whole render was refused)
        if util is not None and util < cfg["min_gpu_util"] and spf > 0.5 * lim:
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


# ---- continuous watch: every local GPU job is sampled while it runs, the log says who used the GPU and how much
WATCH = {"every_s": 2.0, "warmup_s": 20.0, "kill_util": 10, "kill_after_s": 60.0, "warn_util": 40}


def gpu_state():
    """{util, mem_mb, power_w, procs:[name]} of GPU 0 or None."""
    try:
        q = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,power.draw", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10, creationflags=NOWIN).stdout.strip().splitlines()[0]
        u, m, w = [x.strip() for x in q.split(",")]
        pr = subprocess.run(["nvidia-smi", "--query-compute-apps=process_name", "--format=csv,noheader"],
                            capture_output=True, text=True, timeout=10, creationflags=NOWIN).stdout.splitlines()
        return {"util": int(u), "mem_mb": int(float(m)), "power_w": round(float(w), 1) if w not in ("[N/A]", "") else None,
                "procs": sorted({os.path.basename(x.strip().replace("\\", "/")) for x in pr if x.strip()})}
    except Exception:  # noqa: BLE001
        return None


class Watch:
    """Samples the GPU while one job runs; appends to runs/<run>/gpu_log.jsonl. If the GPU sits below kill_util for
    kill_after_s after warmup, calls stop(cause) so a CPU-bound render is ended, not waited out (2026-12-19: Freestyle
    renders held the GPU at 2% for hours)."""

    def __init__(self, run, job_id, kind, stop=None, cfg=None, log_file=None, budget_s=None):
        self.c = {**WATCH, **(cfg or {})}
        self.path = os.path.join(run, "gpu_log.jsonl")
        self.job, self.kind, self.stop_cb = job_id, kind, stop
        self.log_file, self.budget_s = log_file, budget_s
        self.vals, self.cause, self._stop = [], None, threading.Event()
        self.t = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        t0 = time.time(); low_since = None
        while not self._stop.wait(self.c["every_s"]):
            s = gpu_state()
            if s is None:
                continue
            el = time.time() - t0
            self.vals.append(s["util"])
            rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "job": self.job, "kind": self.kind, "elapsed_s": round(el, 1), **s}
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
            if el < self.c["warmup_s"]:
                continue
            if s["util"] < self.c["kill_util"]:
                low_since = low_since or time.time()
                if time.time() - low_since >= self.c["kill_after_s"] and self.stop_cb and not self.cause and self._slow():
                    self.cause = (f"GPU at {s['util']}% for {int(time.time() - low_since)} s while {self.job} runs: "
                                  "the work is on the CPU (Freestyle, simulation bake, CPU device, single-threaded Python)")
                    self.stop_cb(self.cause)
            else:
                low_since = None

    def _slow(self):
        """Frames come slower than the budget (from the job log). Idle GPU + fast frames = the GPU is just not the
        bottleneck; idle GPU + slow frames = the work went to the CPU, and that is what gets stopped."""
        if not (self.log_file and self.budget_s):
            return True
        try:
            ts = _saved_times(open(self.log_file, encoding="utf-8", errors="replace").read())
        except OSError:
            return True
        if len(ts) < 2:
            return True  # nothing saved for kill_after_s: stuck
        gaps = sorted(b - a for a, b in zip(ts, ts[1:]))
        return gaps[len(gaps) // 2] > self.budget_s

    def __enter__(self):
        self.t.start(); return self

    def __exit__(self, *a):
        self._stop.set(); self.t.join(5)

    def summary(self):
        v = sorted(self.vals)
        if not v:
            return {"samples": 0}
        return {"samples": len(v), "median": v[len(v) // 2], "p10": v[len(v) // 10], "max": v[-1],
                "low": v[len(v) // 2] < self.c["warn_util"], "stopped": self.cause}


def report(run, cfg=None):
    """Who used the GPU, how much, and where it sat idle: from gpu_log.jsonl and the job states.
    -> {"jobs": {job: {...}}, "idle_gaps": [...], "underused": [...], "wasted": [...]}."""
    c = {**WATCH, **(cfg or {})}
    path = os.path.join(run, "gpu_log.jsonl")
    recs = []
    if os.path.isfile(path):
        for ln in open(path, encoding="utf-8"):
            try:
                recs.append(json.loads(ln))
            except ValueError:
                pass
    jobs = {}
    for r in recs:
        j = jobs.setdefault(r["job"], {"kind": r["kind"], "utils": [], "first": r["t"], "last": r["t"]})
        j["utils"].append(r["util"]); j["last"] = r["t"]
    out = {}
    for k, j in jobs.items():
        u = sorted(j["utils"])
        out[k] = {"kind": j["kind"], "from": j["first"], "to": j["last"], "samples": len(u), "median_util": u[len(u) // 2]}
    import datetime as _d
    ts = sorted((_d.datetime.fromisoformat(r["t"]), r["job"]) for r in recs)
    gaps = [{"from": a[0].isoformat(), "to": b[0].isoformat(), "minutes": round((b[0] - a[0]).total_seconds() / 60, 1)}
            for a, b in zip(ts, ts[1:]) if (b[0] - a[0]).total_seconds() > 300]
    under = [k for k, v in out.items() if v["kind"] == "render.beauty" and v["median_util"] < c["warn_util"]]
    # meaningless work: frames rendered that no comp uses, renders of the same inputs more than once
    wasted = []
    st = os.path.join(run, "state.json")
    if os.path.isfile(st):
        try:
            sj = json.load(open(st, encoding="utf-8"))
            for k, v in (sj.get("jobs") or {}).items():
                if k.startswith("render:") and int(v.get("runs", 1) or 1) > 1 and v.get("same_fp_reruns"):
                    wasted.append(f"{k} rendered {v['same_fp_reruns']} more time(s) with unchanged inputs")
        except (OSError, ValueError):
            pass
    for sid_dir in sorted(glob.glob(os.path.join(run, "work", "S*"))):
        fr = glob.glob(os.path.join(sid_dir, "render", "frames", "*.png"))
        sl = os.path.join(sid_dir, "motion", "motion_log.json")
        if fr and os.path.isfile(sl):
            try:
                n = len(json.load(open(sl, encoding="utf-8")))
            except (OSError, ValueError):
                continue
            if len(fr) > n:
                wasted.append(f"{os.path.basename(sid_dir)}: {len(fr) - n} rendered frames outside the scene")
    return {"jobs": out, "idle_gaps": gaps, "underused": under, "wasted": wasted}
