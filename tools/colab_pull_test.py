"""T4 -> drivemount -> the pull job (clone + Blender download on Colab) -> 1 frame -> Drive + download -> stop."""
import json, os, subprocess, sys, time
sys.path.insert(0, r"D:\ai_tmp\sfcp_pr15")
from harness import runtimes
S = "pull"; LOG = r"D:\ai_tmp\sfcp_pr15\runs\demo\_log\colab_pull_test.log"
JOB = open(r"D:\ai_tmp\sfcp_pr15\tools\colab_pull_job.sh", encoding="utf-8").read()


def log(*a):
    line = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(line, flush=True); open(LOG, "a", encoding="utf-8").write(line + "\n")


def colab(cmd, timeout=600):
    r = subprocess.run(["wsl", "bash", "-lc", cmd], capture_output=True, text=True, timeout=timeout, creationflags=0x08000000)
    out = (r.stdout or "") + (r.stderr or "")
    return "\n".join(l for l in out.splitlines() if "keyring" not in l and not l.startswith("[colab] A new") and "colab update" not in l and "enable_update_check" not in l)


def ex(code, timeout=300):
    open(r"D:\ai_tmp\sfcp_pr15\runs\demo\_log\_ex.py", "w", encoding="utf-8").write(code)
    return colab(f"timeout {timeout} colab exec -s {S} --timeout {timeout - 20} -f /mnt/d/ai_tmp/sfcp_pr15/runs/demo/_log/_ex.py", timeout + 30)


T0 = time.time()
log("new", colab(f"timeout 400 colab new -s {S} --gpu T4", 450)[-300:])
runtimes.record("start", S, gpu="T4", run="pull_test")
try:
    log("drivemount", colab(f"timeout 180 colab drivemount -s {S} /content/drive", 200)[-600:])
    code = ("import subprocess, os\nos.makedirs('/content/w', exist_ok=True)\n"
            f"open('/content/w/pull_job.sh','w').write({JOB!r})\n"
            "env=dict(os.environ, DRIVE_OUT='/content/drive/MyDrive/sfcp_colab/pull_test', FRAMES='1 1', RES='960 540')\n"
            "subprocess.Popen(['bash','-c','nohup bash /content/w/pull_job.sh > /dev/null 2>&1 &'], env=env)\nprint('LAUNCHED')\n")
    log("launch", ex(code, 120)[-200:])
    last = ""
    while time.time() - T0 < 2400:
        time.sleep(30)
        out = ex("import subprocess;print(subprocess.run('tail -n 12 /content/w/pull_job.log',shell=True,capture_output=True,text=True).stdout)", 120)
        if out != last:
            log("status", out[-500:]); last = out
        if "PULL_DONE" in out or "PULL_FAIL" in out:
            break
    d = r"D:\ai_tmp\sfcp_pr15\runs\demo\_log\colab_frame"; os.makedirs(d, exist_ok=True)
    t = time.time()
    log("download", colab(f"timeout 300 colab download -s {S} /content/w/out/look/frames/0001.png /mnt/d/ai_tmp/sfcp_pr15/runs/demo/_log/colab_frame/0001.png", 330)[-200:],
        round(time.time() - t), "s", os.path.exists(os.path.join(d, "0001.png")))
finally:
    log("stop", colab(f"timeout 200 colab stop -s {S}", 230)[-200:])
    runtimes.record("stop", S, run="pull_test")
    log("total", round(time.time() - T0), "s")
