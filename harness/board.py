"""The one door to run_state.json (docs/PRODUCTION_PLAN.ja.md section 6): `harness run`, the dashboard and the MCP tools
all read and write the progress ledger through here.

- Writes hold run_state.lock (created with O_EXCL; a lock older than STALE_S is treated as left behind by a dead
  process and broken), go to a temporary file and are moved into place with os.replace, so parallel writers never
  tear the file.
- claim / heartbeat / report: sub-agents take a task, keep its lease alive and hand back a result. A lease that runs
  out puts the task back to ready (attempts + 1); after MAX_ATTEMPTS it waits for a person (needs_person).
- gate: only a person (or Claude quoting the person's words) may lock or reopen a gate. The record (time, who, digest
  of the gate's deliverables) goes to gates/<gate>.json.

The plan (production_plan.json) says what to do and where; the progress lives only in run_state.json, keyed by task id.
Without a plan, the tasks are the jobs of jobs.json and their resource is "any".
"""
import glob
import hashlib
import json
import os
import random
import threading
import time
from contextlib import contextmanager

from .core import REPO, load_json

STATE = "run_state.json"
LOCK = "run_state.lock"
PLAN = "production_plan.json"
STALE_S = 30.0
LOCK_TIMEOUT_S = 60.0
MAX_ATTEMPTS = 3
GATES = ["idea", "motion", "look", "plan", "delivery"]
GATE_LABEL = {"idea": "G0", "motion": "G1", "look": "G2", "plan": "G3", "delivery": "G4"}
DEFAULT_GATES = ["idea", "motion", "look", "plan"]  # harness.gates: the ones that hold work back
# a task of stage X may start once these gates are locked (only the enabled ones count)
NEEDS_GATES = {"idea": [], "motion": ["idea"], "look": ["idea", "motion"], "plan": ["idea", "motion", "look"],
               "render": ["idea", "motion", "look", "plan"], "finish": ["idea", "motion", "look", "plan"],
               "delivery": ["idea", "motion", "look", "plan"]}
# what a gate approves: its digest is taken over these files when it is locked
DELIVERABLES = {"idea": ["clip.json"], "motion": ["work/*/rough/trajectory.json", "work/*/rough/storyboard.svg"],
                "look": ["look/look.json", "look/*/key_*.png"], "plan": [PLAN], "delivery": ["edit/final.mp4"]}
ACTIVE = ("claimed", "running")
FINAL = ("done",)
REPORT_STATUSES = ("running", "done", "failed", "blocked", "needs_person")
GATE_BY = ("person", "claude-on-behalf")
TASK_FIELDS = {"owner": None, "lease_until": None, "attempts": 0, "actual_seconds": None, "evidence": []}

_tlock = threading.Lock()  # threads of one process also queue here before the file lock (fewer spins)


def _now():
    return time.time()


def _stamp(t=None):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t if t is not None else _now()))


def _parse_stamp(s):
    try:
        return time.mktime(time.strptime(s[:19], "%Y-%m-%dT%H:%M:%S"))
    except (TypeError, ValueError):
        return None


# ---- lock + atomic write ------------------------------------------------------------------------------------------

@contextmanager
def locked(run, timeout=LOCK_TIMEOUT_S):
    """Exclusive section over run_state.json across threads and processes."""
    p = os.path.join(run, LOCK)
    os.makedirs(run, exist_ok=True)
    with _tlock:
        t0 = _now()
        while True:
            try:
                fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, f"{os.getpid()} {_stamp()}".encode())
                os.close(fd)
                break
            except (FileExistsError, PermissionError):  # Windows says PermissionError while the old lock is being removed
                try:
                    if _now() - os.path.getmtime(p) > STALE_S:
                        os.remove(p)  # left behind by a process that died inside the section
                        continue
                except OSError:
                    pass
                if _now() - t0 > timeout:
                    raise TimeoutError(f"{p} is held by another writer for more than {timeout:.0f} s")
                time.sleep(0.005 + random.random() * 0.02)
        try:
            yield
        finally:
            try:
                os.remove(p)
            except OSError:
                pass


def _write(path, data):
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    for i in range(50):  # Windows: a reader holding the file open makes replace fail for a moment
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.01 * (i + 1))
    os.replace(tmp, path)


def _read(path, default):
    for i in range(20):
        try:
            return load_json(path)
        except FileNotFoundError:
            return default
        except (PermissionError, ValueError):  # mid-replace on Windows; retry
            time.sleep(0.01 * (i + 1))
    return load_json(path)


def _norm(state):
    state = state if isinstance(state, dict) else {}
    state.setdefault("jobs", {})
    for e in state["jobs"].values():
        for k, v in TASK_FIELDS.items():
            e.setdefault(k, list(v) if isinstance(v, list) else v)
    return state


def load_state(run):
    """run_state.json as it is on disk (with the board fields filled in); no lock needed to read."""
    return _norm(_read(os.path.join(run, STATE), {"jobs": {}}))


def update(run, fn):
    """Locked read-modify-write. fn(state) changes state in place and may return a value, which update returns.
    Leases that ran out are returned first, so every writer sees a current ledger."""
    with locked(run):
        state = load_state(run)
        _expire(run, state)
        out = fn(state)
        _write(os.path.join(run, STATE), state)
        return out


# ---- plan / tasks -------------------------------------------------------------------------------------------------

def _cfg(cfg):
    if cfg is not None:
        return cfg
    try:
        from .core import load_config
        return load_config()[1]
    except Exception:
        return {}


def load_plan(run):
    p = os.path.join(run, PLAN)
    return _read(p, None) if os.path.exists(p) else None


def _jobs(run):
    p = os.path.join(run, "jobs.json")
    return {j["id"]: j for j in _read(p, {"jobs": []}).get("jobs", [])} if os.path.exists(p) else {}


def tasks(run, plan=None, jobs=None):
    """[task] from production_plan.json, or from jobs.json when there is no plan yet (resource 'any')."""
    plan = load_plan(run) if plan is None else plan
    jobs = _jobs(run) if jobs is None else jobs
    if plan and plan.get("tasks") is not None:
        out = []
        for t in plan["tasks"]:
            a = t.get("assign", {})
            out.append({**t, "resource": a.get("resource", "any"), "role": a.get("agent_role"), "depends": t.get("depends", []),
                        "job": t.get("job"), "gate": t.get("gate", "render")})
        return out
    from .styles import phase_of
    return [{"id": i, "job": i, "kind": j["kind"], "scene": j.get("scene") or j.get("args", {}).get("scene"),
             "gate": "motion" if j.get("phase", phase_of(j["kind"])) == "rough" else "render", "resource": "any", "role": None,
             "depends": list(j.get("needs", [])), "title": i, "fallback": True} for i, j in jobs.items()]


def _resources(plan, cfg):
    prof = _read(os.path.join(REPO, "config", "resource_profiles.json"), {})
    res = {k: dict(v) for k, v in prof.get("resources", {}).items()}
    for k, v in ((plan or {}).get("resources") or {}).items():
        res.setdefault(k, {}).update(v)
    for k, v in (cfg.get("resources") or {}).items():
        res.setdefault(k, {}).update(v)
    return res, prof.get("lease_s", {})


def _lease_s(task, res_lease, cfg):
    if task.get("lease_s"):
        return int(task["lease_s"])
    board = cfg.get("board") or {}
    return int(res_lease.get(task["resource"]) or board.get("lease_s") or res_lease.get("default") or 600)


# ---- gates --------------------------------------------------------------------------------------------------------

def _gate_path(run, g):
    return os.path.join(run, "gates", f"{g}.json")


def gate_record(run, g):
    """{status: open|locked|reopened, ...}. G1 also counts as locked when the older rough_lock.json is there."""
    rec = _read(_gate_path(run, g), None) if os.path.exists(_gate_path(run, g)) else None
    if rec:
        return rec
    if g == "motion" and os.path.exists(os.path.join(run, "rough_lock.json")):
        return {"gate": g, "status": "locked", "by": "person", "source": "rough_lock.json"}
    return {"gate": g, "status": "open"}


def gates(run, cfg=None):
    cfg = _cfg(cfg)
    enabled = cfg.get("gates", DEFAULT_GATES)
    return {g: {**gate_record(run, g), "label": GATE_LABEL[g], "enabled": g in enabled or g == "delivery"} for g in GATES}


def _gate_ok(task, gstat, enabled, fallback):
    if fallback:  # no plan: only the rough lock holds the look back (same as harness run's rough_gate)
        need = ["motion"] if task["gate"] != "motion" and "motion" in enabled else []
    else:
        need = [g for g in NEEDS_GATES.get(task["gate"], DEFAULT_GATES) if g in enabled]
    missing = [g for g in need if gstat[g]["status"] != "locked"]
    return not missing, missing


def digest(run, g):
    files = sorted({os.path.relpath(p, run).replace("\\", "/") for pat in DELIVERABLES[g]
                    for p in glob.glob(os.path.join(run, pat)) if os.path.isfile(p)})
    h = hashlib.sha256()
    for f in files:
        h.update(f.encode() + b"\0")
        with open(os.path.join(run, f), "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
    return h.hexdigest()[:16], files


def gate(run, g, action="lock", by="", quote="", reason=""):
    """Lock or reopen a gate. Only by='person', or by='claude-on-behalf' with the person's words in quote."""
    if g not in GATES:
        return {"ok": False, "error": f"unknown gate {g!r} (one of {', '.join(GATES)})"}
    if action not in ("lock", "reopen"):
        return {"ok": False, "error": "action must be lock or reopen"}
    if by not in GATE_BY:
        return {"ok": False, "error": f"only a person passes a gate (by=person, or claude-on-behalf with the person's quote); got by={by!r}"}
    if by == "claude-on-behalf" and not (quote or "").strip():
        return {"ok": False, "error": "claude-on-behalf needs the person's words in quote"}
    with locked(run):
        old = gate_record(run, g)
        d, files = digest(run, g)
        rec = {"gate": g, "label": GATE_LABEL[g], "status": "locked" if action == "lock" else "reopened",
               "at": _stamp(), "by": by, "quote": quote or "", "digest": d, "deliverables": files}
        if action == "reopen":
            rec["reason"] = reason or ""
        rec["history"] = (old.get("history") or []) + [{k: rec[k] for k in ("status", "at", "by", "quote", "digest")}]
        os.makedirs(os.path.join(run, "gates"), exist_ok=True)
        _write(_gate_path(run, g), rec)
    if g == "motion" and action == "lock" and os.path.exists(os.path.join(run, "scene_plan.json")):
        try:  # keep the older rough gate of `harness run` in step with G1
            from .styles import lock
            lock(run, f"G1 by {by}" + (f": {quote}" if quote else ""))
        except Exception as e:  # the gate record is what counts; the legacy file is a convenience
            rec["rough_lock_error"] = f"{type(e).__name__}: {e}"
    return {"ok": True, **rec}


# ---- leases -------------------------------------------------------------------------------------------------------

def _expire(run, state, now=None):
    now = _now() if now is None else now
    gone = []
    for tid, e in state["jobs"].items():
        if e.get("status") in ACTIVE and e.get("lease_until") is not None and e["lease_until"] < now:
            e["attempts"] = int(e.get("attempts") or 0) + 1
            gone.append(tid)
            prev = e.get("owner")
            e.update(owner=None, lease_until=None)
            if e["attempts"] >= MAX_ATTEMPTS:
                e.update(status="needs_person", note=f"lease ran out {e['attempts']} times (last owner {prev})")
            else:
                e.update(status="ready", note=f"lease of {prev} ran out; back to ready")
    return gone


def expire_leases(run):
    """Return lapsed leases to ready now (writes only when something lapsed)."""
    st = load_state(run)
    if not any(e.get("status") in ACTIVE and e.get("lease_until") is not None and e["lease_until"] < _now()
               for e in st["jobs"].values()):
        return []
    with locked(run):
        st = load_state(run)
        gone = _expire(run, st)
        if gone:
            _write(os.path.join(run, STATE), st)
        return gone


# ---- status, claim, heartbeat, report ---------------------------------------------------------------------------

def _dep_done(d, state, gstat):
    if d.startswith("gate."):
        g = d[5:]
        return g in gstat and gstat[g]["status"] == "locked"
    return state["jobs"].get(d, {}).get("status") == "done"


def task_status(t, state, gstat, enabled):
    """The status a task shows: what is stored, or (when nothing is running) waiting / ready from gates and deps."""
    if t["kind"].startswith("gate."):
        g = t["kind"][5:]
        return "done" if gstat.get(g, {}).get("status") == "locked" else "needs_person"
    st = state["jobs"].get(t["id"], {}).get("status")
    if st in ("done", "failed", "blocked", "needs_person") + ACTIVE:
        return st
    ok, _ = _gate_ok(t, gstat, enabled, t.get("fallback"))
    if not ok:
        return "waiting"
    if any(state["jobs"].get(d, {}).get("status") in ("failed", "blocked") for d in t["depends"]):
        return "blocked"
    return "ready" if all(_dep_done(d, state, gstat) for d in t["depends"]) else "waiting"


def _order(plan, ts):
    start = {}
    for lane in ((plan or {}).get("schedule") or {}).get("lanes", {}).values():
        for b in lane:
            start[b["task"]] = b.get("start_s", 0)
    crit = set(((plan or {}).get("schedule") or {}).get("critical_path", []))
    return sorted(range(len(ts)), key=lambda i: (start.get(ts[i]["id"], float("inf")), ts[i]["id"] not in crit, i))


def _matches(t, role, resources, kinds):
    if t["kind"].startswith("gate."):
        return False
    if resources and t["resource"] != "any" and t["resource"] not in resources:
        return False
    if kinds and not any(t["kind"] == k or t["kind"].startswith(k) for k in kinds):
        return False
    if role and t.get("role") and t["role"] != role and not resources:
        return False
    return True


def claim(run, agent, role=None, resources=None, kinds=None, cfg=None):
    """Give agent one task that can start now (its deps are done, its gates locked, its resource has a free slot),
    with a lease. -> {"task": {...}, "lease": {...}} or {"task": None, "why": ...}."""
    if not agent:
        return {"task": None, "why": "agent is required"}
    cfg = _cfg(cfg)
    plan = load_plan(run)
    ts = tasks(run, plan)
    res, res_lease = _resources(plan, cfg)
    enabled = cfg.get("gates", DEFAULT_GATES)

    def pick(state):
        gstat = gates(run, cfg)
        busy = {}
        for t in ts:
            if state["jobs"].get(t["id"], {}).get("status") in ACTIVE:
                busy[t["resource"]] = busy.get(t["resource"], 0) + 1
        why = "no task is ready"
        for i in _order(plan, ts):
            t = ts[i]
            if not _matches(t, role, resources, kinds):
                continue
            if task_status(t, state, gstat, enabled) != "ready":
                continue
            slots = int(res.get(t["resource"], {}).get("slots", 1 << 30)) if t["resource"] != "any" else 1 << 30
            if res.get(t["resource"], {}).get("available") is False or busy.get(t["resource"], 0) >= slots:
                why = f"resource {t['resource']} has no free slot"
                continue
            secs = _lease_s(t, res_lease, cfg)
            e = state["jobs"].setdefault(t["id"], {})
            for k, v in TASK_FIELDS.items():
                e.setdefault(k, list(v) if isinstance(v, list) else v)
            until = _now() + secs
            e.update(status="claimed", owner=agent, role=role, lease_until=until, claimed=_stamp(), note="")
            return {"task": {k: v for k, v in t.items() if k != "fallback"}, "lease": {"owner": agent, "until": until,
                    "until_text": _stamp(until), "seconds": secs}, "fallback_plan": bool(t.get("fallback"))}
        return {"task": None, "why": why}
    return update(run, pick)


def heartbeat(run, task, agent, cfg=None):
    cfg = _cfg(cfg)
    plan = load_plan(run)
    t = next((x for x in tasks(run, plan) if x["id"] == task), None)
    if t is None:
        return {"ok": False, "error": f"unknown task {task}"}
    _, res_lease = _resources(plan, cfg)
    secs = _lease_s(t, res_lease, cfg)

    def beat(state):
        e = state["jobs"].get(task)
        if not e or e.get("status") not in ACTIVE or e.get("owner") != agent:
            return {"ok": False, "error": "lease lost: the task is not held by this agent (it may have run out)",
                    "status": (e or {}).get("status")}
        e["lease_until"] = _now() + secs
        e["heartbeat"] = _stamp()
        return {"ok": True, "lease_until": e["lease_until"], "until_text": _stamp(e["lease_until"]), "seconds": secs}
    return update(run, beat)


def _outputs_ok(run, t, jobs):
    from .executors import outputs_exist
    if t.get("job") and t["job"] in jobs:
        return outputs_exist(run, jobs[t["job"]])
    outs = [o["path"] for o in (t.get("io") or {}).get("outputs", []) if not o["path"].startswith("@repo/")]
    return outputs_exist(run, {"outputs": outs})


def report(run, task, agent, status, evidence=None, actual_seconds=None, note="", cfg=None):
    """A worker's (or a person's) result. done is accepted only when every output of the job is on disk; otherwise the
    task is recorded as failed with note 'missing outputs'."""
    if status not in REPORT_STATUSES:
        return {"ok": False, "error": f"status must be one of {', '.join(REPORT_STATUSES)}"}
    plan = load_plan(run)
    jobs = _jobs(run)
    t = next((x for x in tasks(run, plan, jobs) if x["id"] == task), None)
    if t is None:
        return {"ok": False, "error": f"unknown task {task}"}
    if status == "done" and not _outputs_ok(run, t, jobs):
        status, note = "failed", "missing outputs" + (f" ({note})" if note else "")
    fp = None
    if status == "done" and t.get("job") in jobs:
        from .run import fingerprints
        fp = fingerprints(run, jobs).get(t["job"])

    def put(state):
        e = state["jobs"].setdefault(task, {})
        for k, v in TASK_FIELDS.items():
            e.setdefault(k, list(v) if isinstance(v, list) else v)
        if e.get("owner") and e.get("status") in ACTIVE and e["owner"] != agent and agent != "person":
            return {"ok": False, "error": f"task is held by {e['owner']}"}
        now = _now()
        if status == "running":
            e.update(status="running", owner=agent, started=e.get("started") or _stamp(now))
            if e.get("lease_until") is None:
                e["lease_until"] = now + 600
        else:
            secs = actual_seconds
            if secs is None and _parse_stamp(e.get("started")) is not None:
                secs = round(now - _parse_stamp(e["started"]), 1)
            e.update(status=status, ended=_stamp(now), lease_until=None, actual_seconds=secs, owner=e.get("owner") or agent)
            if not e.get("started") and secs is not None:
                e["started"] = _stamp(now - float(secs))
            if fp:
                e["fp"] = fp
        if evidence:
            e["evidence"] = list(evidence) if isinstance(evidence, (list, tuple)) else [evidence]
        e["note"] = note or ""
        e["reported_by"] = agent
        return {"ok": not (status == "failed" and e["note"].startswith("missing outputs")), "status": status, "note": e["note"]}
    return update(run, put)


# ---- views for the dashboard / MCP ------------------------------------------------------------------------------

def view_state(run, cfg=None):
    """run_state + gates + leases + the status each task shows (what GET /api/state returns)."""
    cfg = _cfg(cfg)
    expire_leases(run)
    plan = load_plan(run)
    state = load_state(run)
    ts = tasks(run, plan)
    gstat = gates(run, cfg)
    enabled = cfg.get("gates", DEFAULT_GATES)
    now = _now()
    rows = []
    for t in ts:
        e = state["jobs"].get(t["id"], {})
        s = task_status(t, state, gstat, enabled)
        _, missing = _gate_ok(t, gstat, enabled, t.get("fallback"))
        rows.append({"id": t["id"], "kind": t["kind"], "scene": t.get("scene"), "gate": t["gate"], "resource": t["resource"],
                     "role": t.get("role"), "status": s, "owner": e.get("owner"), "lease_until": e.get("lease_until"),
                     "lease_left_s": round(e["lease_until"] - now) if e.get("lease_until") else None,
                     "attempts": e.get("attempts", 0), "actual_seconds": e.get("actual_seconds"),
                     "evidence": e.get("evidence", []), "started": e.get("started"), "claimed": e.get("claimed"), "ended": e.get("ended"),
                     "executor": e.get("executor"), "note": e.get("note", ""), "log": (e.get("log") or "")[-2000:],
                     "waiting_for_gates": missing if s == "waiting" else [], "depends": t["depends"]})
    return {"run": os.path.abspath(run), "now": now, "has_plan": bool(plan), "fingerprint": (plan or {}).get("fingerprint"),
            "gates": gstat, "tasks": rows, "jobs": state["jobs"]}


def view_plan(run):
    plan = load_plan(run)
    if plan:
        return plan
    return {"version": 1, "run": os.path.basename(os.path.abspath(run)), "synthesized": True,
            "note": "no production_plan.json yet (harness schedule); tasks come from jobs.json, resource any",
            "tasks": [{k: v for k, v in t.items() if k != "fallback"} for t in tasks(run, plan)]}


def replan(run, cfg=None):
    try:
        from . import plan_data
    except ImportError:
        return None
    if not hasattr(plan_data, "schedule"):
        return None
    import inspect
    try:  # schedule(run) or schedule(run, cfg_h): pass the harness config when it takes a second argument
        n = len(inspect.signature(plan_data.schedule).parameters)
    except (TypeError, ValueError):
        n = 1
    out = plan_data.schedule(run, _cfg(cfg)) if n >= 2 else plan_data.schedule(run)
    if isinstance(out, dict) and "tasks" in out:  # a whole plan: answer with its summary, not every task
        out = {"fingerprint": out.get("fingerprint"), "tasks": len(out["tasks"]), "totals": out.get("totals"),
               "makespan_s": (out.get("schedule") or {}).get("makespan_s")}
    return {"ok": True, "result": out if isinstance(out, (dict, list, str, int, float, type(None))) else str(out)}
