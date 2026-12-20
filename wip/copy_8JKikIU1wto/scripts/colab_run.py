"""Colab の操作(新規・送信・開始・状態・取得・停止)。new/stop は台帳 ~/.sfcp/colab_ledger.jsonl に記録する。
usage: colab_run.py new L4 | send | start | status | get <remote> <local_win> | stop"""
import json, os, subprocess, sys, time
S = "copy8j"
CGI = "/mnt/d/ai_tmp/sf-clip-pipeline/tools/colab_cgi.sh"
LEDGER = os.path.join(os.path.expanduser("~"), ".sfcp", "colab_ledger.jsonl")
NW = subprocess.CREATE_NO_WINDOW
def rec(action, gpu, ok, note):
    with open(LEDGER, "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "action": action, "session": S, "gpu": gpu, "ok": ok, "by": "claude(copy_8JKikIU1wto)", "pid": os.getpid(), "note": note[-160:]}, ensure_ascii=False) + "\n")
def cgi(*a, timeout=900):
    r = subprocess.run(["wsl", "env", f"COLAB_SESSION={S}", "bash", CGI] + list(a), capture_output=True, text=True, timeout=timeout, creationflags=NW)
    return (r.stdout or "") + (r.stderr or "")
def colab(*a, timeout=900):
    r = subprocess.run(["wsl", "bash", "-lc", "$HOME/.local/bin/colab " + " ".join(a)], capture_output=True, text=True, timeout=timeout, creationflags=NW)
    return (r.stdout or "") + (r.stderr or "")
cmd = sys.argv[1]
if cmd == "new":
    o = cgi("new", sys.argv[2]); rec("new", sys.argv[2], "W_OK" in o, o.strip()); print(o[-800:])
elif cmd == "send":
    for f in ("pkg.tgz", "job.sh"):
        o = colab("upload", "-s", S, f"/mnt/d/ai_tmp/copy_8JKikIU1wto/colab_pkg/{f}", f"/content/w/{f}", timeout=1800); print(f, o[-300:])
elif cmd == "start":
    env = sys.argv[2] if len(sys.argv) > 2 else ""
    py = ("import subprocess\nsubprocess.Popen(['bash','-c','cd /content/w && nohup env %s bash job.sh > /dev/null 2>&1 &'])\nprint('JOB_LAUNCHED')" % env)
    open(r"D:\ai_tmp\copy_8JKikIU1wto\colab_pkg\start.py", "w").write(py)
    print(colab("exec", "-s", S, "--timeout", "120", "-f", "/mnt/d/ai_tmp/copy_8JKikIU1wto/colab_pkg/start.py")[-600:])
elif cmd == "status":
    open(r"D:\ai_tmp\copy_8JKikIU1wto\colab_pkg\st.py", "w").write("import subprocess\nprint(subprocess.run('tail -n 12 /content/w/job.log; ls /content/w/frames 2>/dev/null | wc -l; nvidia-smi --query-gpu=name,utilization.gpu --format=csv,noheader', shell=True, capture_output=True, text=True).stdout)")
    print(colab("exec", "-s", S, "--timeout", "120", "-f", "/mnt/d/ai_tmp/copy_8JKikIU1wto/colab_pkg/st.py")[-2500:])
elif cmd == "get":
    print(colab("download", "-s", S, "/content/w/" + sys.argv[2], sys.argv[3], timeout=3600)[-500:])
elif cmd == "stop":
    o = colab("sessions")
    if S in o: o2 = colab("stop", "-s", S); rec("stop", None, True, o2.strip()); print(o2[-400:])
    else: print("no session", S, "(not stopping anything)")
