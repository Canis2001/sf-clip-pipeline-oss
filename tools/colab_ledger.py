"""Ledger of the Colab runtimes this harness starts and stops, so none is left running unnoticed.

Kept for tools/colab_batch.py and older scripts; the ledger itself is harness/runtimes.py (SFCP_HOME/runtimes.jsonl),
the same one the app's GPU page and the Colab executor use. Entries the older file (~/.sfcp/colab_ledger.jsonl) holds
are still read, so a runtime started before the two were joined is still released.

    python tools/colab_ledger.py            # list open runtimes and the last 10 events
    python tools/colab_ledger.py release    # stop every open runtime this harness started
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from harness import runtimes  # noqa: E402


def record(action, session, gpu=None, ok=True, note="", by="claude"):
    """action "new" (a start) or "stop"; a start that failed is recorded but opens nothing."""
    runtimes.record("start" if action == "new" else action, session, gpu=gpu, ok=ok, note=note, by=by, pid=os.getpid())


def events():
    return runtimes.history(100000)


def open_sessions():
    """Each with "time" too, the key the older ledger used (colab_batch.py logs it)."""
    return [dict(r, time=r.get("t", "")) for r in runtimes.open_sessions() if r.get("service") == "colab"]


if __name__ == "__main__":
    if sys.argv[1:] == ["release"]:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from colab_batch import cgi
        for s in open_sessions():
            out = cgi("stop", timeout=300).strip()
            record("stop", s["session"], note=out[-120:])
            print("stop", s["session"], out[-120:])
    print("open:", open_sessions() or "none")
    for e in events()[-10:]:
        print(e.get("t", ""), e["action"], e["session"], e.get("gpu") or "", "ok" if e.get("ok", True) else "failed")
