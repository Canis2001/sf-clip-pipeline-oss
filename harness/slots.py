"""PC-wide slots for heavy work (Blender renders, AI upscale, fluid bake), shared by every harness process on this machine.

The person's PC got slow when renders and the AI upscaler ran on it at the same time as other threads' work
(2026-12-20). A slot is a lock file in SFCP_HOME/slots/ that holds the owner's pid; a slot whose pid is gone is free
again. `harness.pc_heavy_limit` (default 1) is how many may run at once on this PC. The scheduler asks for a slot
without waiting first: when none is free, work that Colab can do goes to Colab instead (see run.py).
"""
from contextlib import contextmanager
import json
import os
import threading
import time

from .grants import home

HEAVY_KINDS = ("render.beauty", "render.layer", "upscale", "fluid.bake", "scene.bake")


def _dir():
    d = os.path.join(home(), "slots")
    os.makedirs(d, exist_ok=True)
    return d


def _alive(pid):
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
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid_int)  # PROCESS_QUERY_LIMITED_INFORMATION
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


def is_heavy_job(job):
    """Return True if `job` (job dict or kind string) requires a PC-wide heavy GPU/CPU slot."""
    if isinstance(job, dict):
        kind = str(job.get("kind", ""))
        if job.get("args", {}).get("heavy"):
            return True
    else:
        kind = str(job or "")
    return kind in HEAVY_KINDS or kind.startswith("render.") or "bake" in kind


def _read_lock(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def holders():
    """[{slot, pid, job, t, ...}] of the slots in use (stale ones whose owner pid is dead are removed)."""
    out = []
    d = _dir()
    for n in sorted(os.listdir(d)):
        if not n.endswith(".lock"):
            continue
        p = os.path.join(d, n)
        rec = _read_lock(p)
        if not _alive(rec.get("pid", -1)):
            try:
                os.remove(p)
            except OSError:
                pass
            continue
        out.append({"slot": n, **rec})
    return out


def status(limit=1):
    """Snapshot of PC-wide heavy slots for scheduler / MCP / dashboard."""
    lim = max(1, int(limit))
    hs = holders()
    return {
        "limit": lim,
        "in_use": len(hs),
        "free": max(0, lim - len(hs)),
        "holders": hs,
    }


def acquire(job, limit=1, wait=False, poll=2.0, timeout=None, owner=None, meta=None):
    """Acquire one of `limit` PC-wide heavy slots.

    Returns the lock file path on success, or None if all slots are busy and `wait=False` (or `timeout` expires).
    """
    lim = max(1, int(limit))
    deadline = (time.monotonic() + float(timeout)) if timeout is not None else None
    while True:
        holders()  # frees slots of processes that are gone
        for k in range(lim):
            p = os.path.join(_dir(), f"heavy{k}.lock")
            try:
                fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                continue
            payload = {
                "pid": os.getpid(),
                "thread_id": threading.get_ident(),
                "job": str(job),
                "owner": str(owner) if owner is not None else f"pid:{os.getpid()}",
                "t": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }
            if meta and isinstance(meta, dict):
                payload["meta"] = meta
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(payload, f, ensure_ascii=False)
            except Exception:
                try:
                    os.remove(p)
                except OSError:
                    pass
                raise
            return p
        if not wait:
            return None
        if deadline is not None:
            rem = deadline - time.monotonic()
            if rem <= 0:
                return None
            time.sleep(min(max(0.01, float(poll)), rem))
        else:
            time.sleep(max(0.01, float(poll)))


def release(slot):
    """Release a slot lock file. Refuses to remove a lock currently owned by a different alive process."""
    if not slot:
        return False
    if not os.path.exists(slot):
        return False
    rec = _read_lock(slot)
    owner_pid = rec.get("pid")
    if owner_pid is not None and _alive(owner_pid) and int(owner_pid) != os.getpid():
        return False
    try:
        os.remove(slot)
        return True
    except OSError:
        return False


@contextmanager
def slot_lease(job, limit=1, wait=False, poll=2.0, timeout=None, owner=None, meta=None):
    """Context manager acquiring a heavy slot and guaranteeing release in `finally`."""
    slot = acquire(job, limit=limit, wait=wait, poll=poll, timeout=timeout, owner=owner, meta=meta)
    try:
        yield slot
    finally:
        release(slot)
