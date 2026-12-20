"""Ledger of the Colab runtimes this harness starts and stops, so none is left running unnoticed.

Every `colab_cgi.sh new` / `stop` made through tools/colab_batch.py is appended to
%USERPROFILE%/.sfcp/colab_ledger.jsonl (outside the repo and outside any run, so every worktree sees it).
A session is open when its last ok "new" has no later "stop". colab_batch.py releases open ones before it asks again.

    python tools/colab_ledger.py            # list open runtimes and the last 10 events
    python tools/colab_ledger.py release    # stop every open runtime this harness started
"""
import json
import os
import sys
import time

PATH = os.path.join(os.path.expanduser("~"), ".sfcp", "colab_ledger.jsonl")


def record(action, session, gpu=None, ok=True, note="", by="claude"):
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    e = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "action": action, "session": session, "gpu": gpu,
         "ok": ok, "by": by, "pid": os.getpid(), "note": note}
    with open(PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(e, ensure_ascii=False) + "\n")


def events():
    if not os.path.isfile(PATH):
        return []
    return [json.loads(l) for l in open(PATH, encoding="utf-8") if l.strip()]


def open_sessions():
    last = {}
    for e in events():
        if e["action"] == "new" and e["ok"]:
            last[e["session"]] = e
        elif e["action"] == "stop":
            last.pop(e["session"], None)
    return list(last.values())


if __name__ == "__main__":
    if sys.argv[1:] == ["release"]:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from colab_batch import cgi
        for s in open_sessions():
            print("stop", s["session"], cgi("stop", timeout=300).strip()[-120:])
    print("open:", open_sessions() or "none")
    for e in events()[-10:]:
        print(e["time"], e["action"], e["session"], e.get("gpu") or "", "ok" if e["ok"] else "failed")
