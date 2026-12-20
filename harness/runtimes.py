"""Ledger, ownership protection, and shared-runtime queue/lease for cloud runtimes (Colab GPU sessions).

Each start and stop is appended to:
  - SFCP_HOME/runtimes.jsonl        (harness app / CLI runtime history)
  - SFCP_HOME/colab_ledger.jsonl    (cross-thread shared ledger; default %USERPROFILE%\\.sfcp\\colab_ledger.jsonl)

Ownership rule: NEVER hijack or stop a Colab session owned by another live thread/process unless force=True.
`open_sessions()` lists what was started and not stopped; `release_all()` stops only sessions safe to stop.
"""
from contextlib import contextmanager
import datetime as _dt
import json
import os
import re
import shutil
import subprocess
import time
import uuid

from .grants import home


def _path():
    return os.path.join(home(), "runtimes.jsonl")


def ledger_path():
    """Shared cross-thread Colab ledger path (matches %USERPROFILE%\\.sfcp\\colab_ledger.jsonl when SFCP_HOME is default)."""
    return os.path.join(home(), "colab_ledger.jsonl")


def _lease_dir():
    d = os.path.join(home(), "runtime_leases")
    os.makedirs(d, exist_ok=True)
    return d


def _safe_key(service, session):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", f"{service}__{session}")


def _pid_alive(pid):
    try:
        pid_int = int(pid)
    except (TypeError, ValueError):
        return False
    if pid_int <= 0:
        return False
    if pid_int == os.getpid():
        return True
    try:
        if os.name == "nt":
            import ctypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid_int)
            if not h:
                return False
            code = ctypes.c_ulong()
            ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(h)
            return code.value == 259  # STILL_ACTIVE
        os.kill(pid_int, 0)
        return True
    except (OSError, ValueError):
        return False


def _default_owner():
    return os.environ.get("SFCP_OWNER") or f"harness:{os.getpid()}"


def record(action, session, service="colab", **extra):
    rec = {"t": _dt.datetime.now().isoformat(timespec="seconds"), "action": action, "service": service,
           "session": session, **extra}
    with open(_path(), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def record_ledger(action, session, gpu=None, ok=True, by=None, note="", **extra):
    """Append an entry to the shared cross-thread colab_ledger.jsonl (no secrets/PII)."""
    rec = {
        "time": _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "action": str(action),
        "session": str(session),
        "gpu": gpu,
        "ok": bool(ok),
        "by": str(by or _default_owner()),
        "pid": os.getpid(),
        "note": str(note)[:500],
    }
    for k, v in extra.items():
        if k not in rec and k.lower() not in ("key", "token", "secret", "password", "api_key"):
            rec[k] = v
    p = ledger_path()
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def ledger_history(n=50):
    try:
        with open(ledger_path(), encoding="utf-8") as f:
            lines = f.readlines()
    except OSError:
        return []
    out = []
    for ln in lines[-n:]:
        try:
            out.append(json.loads(ln))
        except ValueError:
            pass
    return out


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
        act = e.get("action")
        if act not in ("new", "start", "stop"):
            continue  # audit entries (refused/stop_refused) do not open or close a session
        if act in ("new", "start") and not e.get("ok", True):
            continue  # a start that failed opened nothing
        out.append({"t": str(e.get("time", "")).replace(" ", "T"), "action": "start" if act == "new" else act,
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


def session_owner(session, service="colab"):
    """Return latest active owner record for `session` from colab_ledger.jsonl (or runtimes.jsonl), else None."""
    active_actions = {"new", "start", "lease"}
    close_actions = {"stop", "release"}
    latest = None
    if service == "colab":
        for r in ledger_history(10000):
            if r.get("session") != session:
                continue
            act = r.get("action")
            if act in active_actions and r.get("ok", True):
                latest = {"session": session, "by": r.get("by", ""), "pid": r.get("pid"),
                          "time": r.get("time", ""), "action": act, "source": "colab_ledger"}
            elif act in close_actions and r.get("ok", True):
                latest = None
    if latest is None:
        for r in history(10000):
            if r.get("service", "colab") != service or r.get("session") != session:
                continue
            act = r.get("action")
            if act in active_actions:
                latest = {"session": session, "by": r.get("by") or r.get("owner") or "",
                          "pid": r.get("pid"), "time": r.get("t", ""), "action": act, "source": "runtimes"}
            elif act in close_actions:
                latest = None
    return latest


def is_owned_by_other(session, owner=None, pid=None, service="colab"):
    """Return (True, reason) if `session` appears actively owned by another thread/process."""
    cur_pid = os.getpid() if pid is None else int(pid)
    cur_owner = str(owner) if owner is not None else _default_owner()
    # Check active lease file first
    for ls in lease_status(session=session, service=service):
        ls_owner = str(ls.get("owner", ""))
        ls_pid = ls.get("pid")
        if ls_owner != cur_owner or (ls_pid is not None and int(ls_pid) != cur_pid):
            return True, f"leased by {ls_owner} (pid={ls_pid}, job={ls.get('job_id', '')})"
    # Check shared ledger ownership
    info = session_owner(session, service=service)
    if not info:
        return False, ""
    info_by = str(info.get("by") or "")
    info_pid = info.get("pid")
    if info_by and info_by != cur_owner:
        # Another named owner started/owns this session. If it has a PID, check liveness;
        # if no PID recorded, stay conservative and assume owned by other.
        if info_pid is None or _pid_alive(info_pid):
            return True, f"owned by {info_by} (pid={info_pid}, since={info.get('time', '')})"
        # If the ledger says another named driver (e.g. 'claude(...) driver') started it and did NOT stop it,
        # never hijack/stop it automatically on a bare PID check alone unless explicitly forced.
        if info.get("source") == "colab_ledger" and info.get("action") in ("new", "start"):
            return True, f"unclosed session started by {info_by} (pid={info_pid}, since={info.get('time', '')})"
    if info_pid is not None and int(info_pid) != cur_pid and _pid_alive(info_pid):
        return True, f"owned by live pid={info_pid} (by={info_by})"
    return False, ""


# --- Shared-runtime lease & FIFO queue (file-backed, atomic, cross-process) ---

def _lease_path(service, session):
    return os.path.join(_lease_dir(), f"{_safe_key(service, session)}.lease.json")


def _queue_path(service, session):
    return os.path.join(_lease_dir(), f"{_safe_key(service, session)}.queue.json")


def _read_json_file(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write_json_atomic(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _lease_is_active(rec, now=None):
    if not isinstance(rec, dict) or not rec.get("lease_id"):
        return False
    now = time.time() if now is None else now
    if float(rec.get("expires_at", 0) or 0) <= now:
        return False
    pid = rec.get("pid")
    if pid is not None and not _pid_alive(pid):
        return False
    return True


def lease_status(session=None, service="colab"):
    """Return list of active runtime leases (removes expired/dead lease files)."""
    out = []
    now = time.time()
    d = _lease_dir()
    for n in sorted(os.listdir(d)):
        if not n.endswith(".lease.json"):
            continue
        p = os.path.join(d, n)
        rec = _read_json_file(p, None)
        if not _lease_is_active(rec, now):
            try:
                os.remove(p)
            except OSError:
                pass
            continue
        if service and rec.get("service") != service:
            continue
        if session and rec.get("session") != session:
            continue
        out.append(rec)
    return out


def lease_acquire(session, owner, job_id="", service="colab", ttl_s=3600, wait=False, poll=2.0, timeout=None):
    """Acquire an exclusive lease for a shared runtime session.

    Returns lease dict `{lease_id, service, session, owner, pid, job_id, acquired_at, expires_at}` or None.
    """
    p = _lease_path(service, session)
    deadline = (time.monotonic() + float(timeout)) if timeout is not None else None
    owner = str(owner or _default_owner())
    while True:
        cur = _read_json_file(p, None)
        if cur is not None and not _lease_is_active(cur):
            try:
                os.remove(p)
            except OSError:
                pass
        now = time.time()
        rec = {
            "lease_id": uuid.uuid4().hex,
            "service": str(service),
            "session": str(session),
            "owner": owner,
            "pid": os.getpid(),
            "job_id": str(job_id or ""),
            "acquired_at": _dt.datetime.now().isoformat(timespec="seconds"),
            "expires_at": round(now + max(1.0, float(ttl_s)), 3),
        }
        try:
            fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if not wait:
                return None
            if deadline is not None:
                rem = deadline - time.monotonic()
                if rem <= 0:
                    return None
                time.sleep(min(max(0.01, float(poll)), rem))
            else:
                time.sleep(max(0.01, float(poll)))
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False, indent=2)
        if service == "colab":
            record_ledger("lease", session, ok=True, by=owner, note=f"lease_id={rec['lease_id']} job={rec['job_id']}")
        return rec


def lease_renew(lease, ttl_s=3600):
    """Extend an active lease's TTL if `lease_id` matches the current holder."""
    if not isinstance(lease, dict) or not lease.get("lease_id"):
        return None
    p = _lease_path(lease.get("service", "colab"), lease["session"])
    cur = _read_json_file(p, None)
    if not cur or cur.get("lease_id") != lease["lease_id"]:
        return None
    cur["expires_at"] = round(time.time() + max(1.0, float(ttl_s)), 3)
    cur["renewed_at"] = _dt.datetime.now().isoformat(timespec="seconds")
    _write_json_atomic(p, cur)
    return cur


def lease_release(lease):
    """Release an active lease only if `lease_id` matches (never drops another holder's lease)."""
    if not isinstance(lease, dict) or not lease.get("lease_id"):
        return False
    service = lease.get("service", "colab")
    session = lease["session"]
    p = _lease_path(service, session)
    cur = _read_json_file(p, None)
    if not cur or cur.get("lease_id") != lease["lease_id"]:
        return False
    try:
        os.remove(p)
    except OSError:
        return False
    if service == "colab":
        record_ledger("release", session, ok=True, by=cur.get("owner"), note=f"lease_id={cur['lease_id']} job={cur.get('job_id', '')}")
    return True


@contextmanager
def runtime_lease(session, owner, job_id="", service="colab", ttl_s=3600, wait=False, poll=2.0, timeout=None):
    """Context manager acquiring a shared runtime lease and releasing it in `finally`."""
    ls = lease_acquire(session, owner, job_id=job_id, service=service, ttl_s=ttl_s,
                       wait=wait, poll=poll, timeout=timeout)
    try:
        yield ls
    finally:
        if ls:
            lease_release(ls)


def _queue_lock_path(service, session):
    return os.path.join(_lease_dir(), f"{_safe_key(service, session)}.queue.lock")


@contextmanager
def _queue_lock(service, session, timeout=5.0):
    lp = _queue_lock_path(service, session)
    deadline = time.monotonic() + timeout
    fd = None
    while time.monotonic() < deadline:
        try:
            fd = os.open(lp, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            # Reap stale queue lock older than 30s
            try:
                if time.time() - os.path.getmtime(lp) > 30:
                    os.remove(lp)
                    continue
            except OSError:
                pass
            time.sleep(0.02)
    try:
        yield fd is not None
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
            try:
                os.remove(lp)
            except OSError:
                pass


def enqueue_runtime_job(session, owner, job_id, priority=0, service="colab", meta=None):
    """Add a waiting job entry to a shared runtime's priority/FIFO queue."""
    qp = _queue_path(service, session)
    entry = {
        "queue_id": uuid.uuid4().hex[:12],
        "service": str(service),
        "session": str(session),
        "owner": str(owner or _default_owner()),
        "job_id": str(job_id),
        "priority": int(priority),
        "enqueued_at": time.time(),
        "enqueued_iso": _dt.datetime.now().isoformat(timespec="seconds"),
        "meta": meta if isinstance(meta, dict) else {},
    }
    with _queue_lock(service, session):
        items = _read_json_file(qp, [])
        if not isinstance(items, list):
            items = []
        items.append(entry)
        items.sort(key=lambda r: (int(r.get("priority", 0)), float(r.get("enqueued_at", 0))))
        _write_json_atomic(qp, items)
    return entry


def queue_status(session=None, service="colab"):
    """Return waiting queue entries sorted by (priority, enqueued_at)."""
    out = []
    d = _lease_dir()
    for n in sorted(os.listdir(d)):
        if not n.endswith(".queue.json"):
            continue
        items = _read_json_file(os.path.join(d, n), [])
        if not isinstance(items, list):
            continue
        for r in items:
            if service and r.get("service") != service:
                continue
            if session and r.get("session") != session:
                continue
            out.append(r)
    out.sort(key=lambda r: (int(r.get("priority", 0)), float(r.get("enqueued_at", 0))))
    return out


def dequeue_runtime_job(session, owner=None, service="colab"):
    """Pop the next queued job (optionally filtered to `owner`) and return it, or None."""
    qp = _queue_path(service, session)
    with _queue_lock(service, session):
        items = _read_json_file(qp, [])
        if not isinstance(items, list) or not items:
            return None
        items.sort(key=lambda r: (int(r.get("priority", 0)), float(r.get("enqueued_at", 0))))
        idx = 0
        if owner is not None:
            idx = next((i for i, r in enumerate(items) if r.get("owner") == owner), None)
            if idx is None:
                return None
        entry = items.pop(idx)
        _write_json_atomic(qp, items)
        return entry


def cancel_runtime_job(session, job_id, service="colab"):
    """Remove a queued job entry by `job_id`. Returns True if removed."""
    qp = _queue_path(service, session)
    with _queue_lock(service, session):
        items = _read_json_file(qp, [])
        if not isinstance(items, list):
            return False
        kept = [r for r in items if r.get("job_id") != job_id]
        if len(kept) == len(items):
            return False
        _write_json_atomic(qp, kept)
        return True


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
    names = parse_sessions(out) if signed else []
    return {"installed": True, "signed_in": signed, "sessions": names, "detail": out[-400:],
            "warning": "the CLI cannot keep its sign-in (no keyring in WSL): install keyrings.alt there"
            if "keyring" in low else ""}


NOISE = ("[colab]", "warning", "usage:", "try ", "error", "no sessions")


def parse_sessions(out):
    """Session names from `colab sessions`: the first word of each table row. The CLI's own notices ("[colab] A new
    version...", "Warning: Could not read the OAuth token...") and box-drawing lines are not sessions (they were
    listed as sessions "[colab]" and "Warning:" in the app, 2026-12-20)."""
    names = []
    for ln in out.splitlines():
        m = re.match(r"^\s*\[([A-Za-z0-9_.-]+)\]\s+\S+\s*\|\s*Hardware:", ln)  # real 0.8 output: "[cgi] gpu-t4-... | Hardware: T4 | ..."
        if m:
            if m.group(1) not in names:
                names.append(m.group(1))
            continue
        s = ln.strip().strip("|\u2502\u2503").strip()
        low = s.lower()
        if not s or low.startswith(NOISE) or low.startswith("no ") or any(k in low for k in ("keyring", "oauth", "sign in", "http", "pypi", "install")) \
                or s.endswith((".", ")", ":")) or not re.match(r"^[A-Za-z0-9][A-Za-z0-9_.-]*(\s|$)", s):
            continue
        w = s.split()[0]
        if w.lower() not in ("name", "session", "sessions", "id", "no", "none") and w not in names:
            names.append(w)
    return names


def session_names(out):
    """Backward-compatible alias for parse_sessions (keeps feat/fleet callers working)."""
    return parse_sessions(out)


def colab_start(session, gpu="L4", cli="", owner=None):
    from .grants import need
    need("colab")
    blocked, why = is_owned_by_other(session, owner=owner)
    if blocked:
        msg = f"refused: session '{session}' is {why} (will not hijack)"
        record_ledger("refused", session, gpu=gpu, ok=False, by=owner, note=msg)
        return 2, msg
    rc, out = colab(["new", "-s", session, "--gpu", gpu], cli, timeout=600)
    if rc == 0:
        record("start", session, gpu=gpu, by=owner or _default_owner(), pid=os.getpid())
        record_ledger("new", session, gpu=gpu, ok=True, by=owner, note=out[-200:])
    else:
        record_ledger("new", session, gpu=gpu, ok=False, by=owner, note=out[-200:])
    return rc, out


def colab_stop(session, cli="", owner=None, force=False):
    if not force:
        blocked, why = is_owned_by_other(session, owner=owner)
        if blocked:
            msg = f"refused: session '{session}' is {why} (will not stop another thread's session)"
            record_ledger("stop_refused", session, ok=False, by=owner, note=msg)
            return 2, msg
    rc, out = colab(["stop", "-s", session], cli, timeout=300)
    gone = rc == 0 or "not found" in out.lower() or "no session" in out.lower()
    if gone:
        record("stop", session, by=owner or _default_owner(), pid=os.getpid())
        record_ledger("stop", session, ok=True, by=owner, note=out[-200:])
    else:
        record_ledger("stop", session, ok=False, by=owner, note=out[-200:])
    return rc, out


def release_all(cli="", owner=None, only_owned=True):
    """Stop sessions safe to release. With `only_owned=True` (default), sessions owned by other threads are skipped."""
    names = {r["session"] for r in open_sessions() if r["service"] == "colab"}
    if not only_owned:
        names |= set(colab_status(cli).get("sessions") or [])
    out = {}
    for s in sorted(names):
        if only_owned:
            blocked, why = is_owned_by_other(s, owner=owner)
            if blocked:
                out[s] = f"skipped ({why})"
                continue
        out[s] = colab_stop(s, cli, owner=owner, force=not only_owned)[1][-200:]
    return out
