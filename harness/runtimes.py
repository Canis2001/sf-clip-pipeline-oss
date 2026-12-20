"""Ledger of the cloud runtimes the harness starts (Colab GPU sessions), so every one it starts is stopped again.

Each start and stop is appended to SFCP_HOME/runtimes.jsonl. `open_sessions()` is what was started and not stopped;
`release_all()` stops those. The app's ランタイム page and `python -m harness runtimes [release]` show and use it.
"""
import datetime as _dt
import json
import os
import re
import shutil
import subprocess

from .grants import home


def _path():
    return os.path.join(home(), "runtimes.jsonl")


def record(action, session, service="colab", **extra):
    rec = {"t": _dt.datetime.now().isoformat(timespec="seconds"), "action": action, "service": service,
           "session": session, **extra}
    with open(_path(), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            out.append(json.loads(ln))
        except ValueError:
            pass
    return out


def _legacy():
    """Entries of the older ledger (tools/colab_ledger.py wrote ~/.sfcp/colab_ledger.jsonl until 2026-12-20), in this
    ledger's shape, so a runtime started before the merge is still seen as open and released."""
    out = []
    for e in _read(os.path.join(home(), "colab_ledger.jsonl")):
        if e.get("action") == "new" and not e.get("ok", True):
            continue  # a start that failed opened nothing
        out.append({"t": str(e.get("time", "")).replace(" ", "T"), "action": "start" if e.get("action") == "new" else e.get("action"),
                    "service": "colab", "session": e.get("session"), "gpu": e.get("gpu"), "by": e.get("by"), "legacy": True})
    return out


def history(n=50):
    """Newest last. One ledger for every caller (the app, the executors, tools/colab_batch.py)."""
    rows = [r for r in _read(_path()) if r.get("ok", True) or r.get("action") != "start"] + _legacy()
    rows.sort(key=lambda r: r.get("t", ""))
    return rows[-n:]


def open_sessions():
    """Sessions whose last ledger entry is a start."""
    last = {}
    for r in history(100000):
        last[(r["service"], r["session"])] = r
    return [r for r in last.values() if r["action"] == "start"]


# --- Colab CLI (https://github.com/googlecolab/google-colab-cli; Linux/macOS, WSL on Windows) ---

def colab_argv(cli=""):
    """Command prefix for the colab CLI here: native on Linux/macOS, through WSL on Windows. None if not found."""
    if os.name == "nt":
        if not shutil.which("wsl"):
            return None
        return ["wsl", "bash", "-lc"]  # the command is joined into one string for bash -lc
    c = cli or shutil.which("colab") or os.path.expanduser("~/.local/bin/colab")
    return [c] if c and os.path.exists(c) or shutil.which(c or "") else None


def colab(args, cli="", timeout=120):
    pre = colab_argv(cli)
    if pre is None:
        return 127, "colab CLI not found (pip install google-colab-cli; on Windows inside WSL)"
    if os.name == "nt":
        argv = pre + [" ".join([cli or "colab"] + [str(a) for a in args])]
    else:
        argv = pre + [str(a) for a in args]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        return 124, f"colab {' '.join(map(str, args))}: timed out after {timeout}s"
    except OSError as e:
        return 127, str(e)
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def colab_status(cli=""):
    """installed / signed in / live sessions. `colab sessions` needs a sign-in, so it tells both."""
    if colab_argv(cli) is None:
        return {"installed": False, "signed_in": False, "sessions": [], "detail": "colab CLI not found"}
    rc, out = colab(["sessions"], cli, timeout=60)
    low = out.lower()
    signed = rc == 0 and "login" not in low and "authenticat" not in low
    names = session_names(out) if signed else []
    return {"installed": True, "signed_in": signed, "sessions": names, "detail": out[-400:]}


_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
_NOT_NAMES = {"name", "session", "sessions", "no", "none", "id"}


def session_names(out):
    """Session names from `colab sessions` output. The CLI also prints notes such as "[colab] ..." and "Warning: ...";
    only the first word of a table row that looks like a name counts (a stop sent to a note would hit nothing real)."""
    names = []
    for ln in out.splitlines():
        t = ln.strip()
        if not t or t.startswith(("[", "Warning", "WARNING", "Note", "Error", "No ", "-", "=", "|")) or ":" in t.split()[0]:
            continue
        w = t.split()[0]
        if _NAME.match(w) and w.lower() not in _NOT_NAMES:
            names.append(w)
    return names


def colab_start(session, gpu="L4", cli=""):
    from .grants import need
    need("colab")
    rc, out = colab(["new", "-s", session, "--gpu", gpu], cli, timeout=600)
    if rc == 0:
        record("start", session, gpu=gpu)
    return rc, out


def colab_stop(session, cli=""):
    rc, out = colab(["stop", "-s", session], cli, timeout=300)
    gone = rc == 0 or "not found" in out.lower() or "no session" in out.lower()
    if gone:
        record("stop", session)
    return rc, out


def release_all(cli=""):
    """Stop every session the ledger says is open, and any live one the CLI lists."""
    names = {r["session"] for r in open_sessions() if r["service"] == "colab"}
    names |= set(colab_status(cli).get("sessions") or [])
    return {s: colab_stop(s, cli)[1][-200:] for s in sorted(names)}
