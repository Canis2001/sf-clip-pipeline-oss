"""Resident watchdog: checks every second that the render pipeline is alive and making progress; restarts it if not.

Per second: is the supervisor (supervise.ps1) alive, how many render/comp output frames exist (progress), GPU use
(nvidia-smi, sampled every 5 s to stay cheap). Rules:
  - supervisor dead and the run is not finished  -> start it again (logged)
  - supervisor alive but no new output file for STALL_S seconds while a render is expected -> kill its process tree
    (only processes this watchdog found under that supervisor) and start it again
Writes runs/<run>/watchdog.json (latest state, for the dashboard) and appends runs/<run>/watchdog.jsonl.
No window is shown (CREATE_NO_WINDOW). usage: pythonw -m harness.watchdog runs/fb1 [--stall 240]
"""
import json
import os
import subprocess
import sys
import time

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
STALL_S = 240


def _ps(cmd):
    r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, creationflags=NOWIN)
    return r.stdout.strip()


def supervisor_pids(run):
    out = _ps("Get-CimInstance Win32_Process -Filter \"Name='powershell.exe'\" | Where-Object { $_.CommandLine -match '-File.*supervise\\.ps1' } | "
              "Select-Object -ExpandProperty ProcessId")
    return [int(x) for x in out.split() if x.isdigit()]


def gpu():
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, creationflags=NOWIN, timeout=5)
        a = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")]
        return int(a[0]), int(a[1])
    except Exception:  # noqa: BLE001
        return None, None


def newest_output(run):
    """(count of render/comp output files, newest mtime) under work/*/render|comp, plus the edit folder."""
    n, latest = 0, 0.0
    work = os.path.join(run, "work")
    for root, _d, files in os.walk(work):
        if os.sep + "render" in root or os.sep + "comp" in root or os.sep + "fx" in root:
            for f in files:
                n += 1
                try:
                    latest = max(latest, os.path.getmtime(os.path.join(root, f)))
                except OSError:
                    pass
    return n, latest


def finished(run):
    return all(os.path.exists(os.path.join(run, "work", f"S{i}", "comp", "comp.mp4")) for i in range(1, 9)) and \
        os.path.exists(os.path.join(run, "edit", "final_audio.mp4"))


def start_supervisor(run, log):
    script = os.path.join(run, "supervise.ps1")
    subprocess.Popen(["powershell", "-NoProfile", "-File", script], creationflags=NOWIN, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    log("restart", "supervisor started")


def main():
    run = os.path.abspath(sys.argv[1])
    stall = int(sys.argv[sys.argv.index("--stall") + 1]) if "--stall" in sys.argv else STALL_S
    jl = os.path.join(run, "watchdog.jsonl")

    def log(ev, msg, **kw):
        rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "event": ev, "msg": msg, **kw}
        with open(jl, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    log("start", "watchdog started", stall_s=stall)
    last_n, last_change, g, tick = -1, time.time(), (None, None), 0
    while True:
        tick += 1
        pids = supervisor_pids(run) if tick % 3 == 1 else (pids if "pids" in dir() else [])
        n, latest = newest_output(run)
        if n != last_n or latest > last_change:
            last_n, last_change = n, max(time.time(), latest)
        if tick % 5 == 1:
            g = gpu()
        idle = int(time.time() - last_change)
        done = finished(run)
        state = {"t": time.strftime("%H:%M:%S"), "supervisor": pids, "outputs": n, "idle_s": idle, "gpu_util": g[0], "gpu_mem_mb": g[1],
                 "finished": done}
        with open(os.path.join(run, "watchdog.json"), "w", encoding="utf-8") as f:
            json.dump(state, f)
        if not done:
            if not pids:
                start_supervisor(run, log); last_change = time.time(); time.sleep(5)
            elif idle > stall:
                for p in pids:
                    subprocess.run(["taskkill", "/PID", str(p), "/T", "/F"], capture_output=True, creationflags=NOWIN)
                log("stall", f"no new output for {idle}s (gpu {g[0]}%): killed supervisor tree {pids}", gpu=g[0])
                start_supervisor(run, log); last_change = time.time(); time.sleep(5)
        time.sleep(1)


if __name__ == "__main__":
    main()
