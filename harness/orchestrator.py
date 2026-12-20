"""Deterministic Harness v2 Orchestrator (pure Python, Blender optional).

Responsibilities:
  - State machine: G0_idea -> G1_motion -> G2_look -> G3_plan -> RENDER -> G4_delivery -> DONE (or HALTED)
  - Human-only gate lock invariant (rejects non-human callers!)
  - Unified SceneTable conversion & validation (fleet_bench + fleet_fable -> shots_v2)
  - DAG fingerprint diff-recompute
  - Task ledger: claim / heartbeat / complete / fail / blocker / stale-lease recovery
  - Separate-context P1/P2/P3 critic scheduling (P1-only retry)
  - 2-repeat-error circuit breaker (halts task -> needs_person)
  - Optional slot arbitration callback for @colab-infra's slots.py
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import time
from typing import Callable, Optional

from . import camera_moves, checks

GATES = ("G0_idea", "G1_motion", "G2_look", "G3_plan", "G4_delivery")
RENDER_PREREQ_GATES = ("G0_idea", "G1_motion", "G2_look", "G3_plan")
STAGES = ("G0_idea", "G1_motion", "G2_look", "G3_plan", "RENDER", "G4_delivery", "DONE", "HALTED")
HUMAN_CALLER_TYPES = ("human", "human-via-assistant")

DEFAULT_PROFILES: dict[str, dict] = {
    "preview": {
        "engine": "BLENDER_EEVEE_NEXT",
        "samples": 64,
        "noise_threshold": 0.05,
        "denoise": True,
        "denoiser": "OIDN",
        "denoiser_passes": "RGB_ALBEDO",
        "prefilter": "FAST",
        "light_tree": True,
        "persistent_data": True,
        "motion_blur": False,
        "view_transform": "AgX",
        "look": "AgX - Punchy",
        "output_format": "PNG",
        "color_depth": "8",
        "compositor": {
            "glare": {"enabled": True, "type": "BLOOM", "threshold": 1.2, "mix": -0.3, "size": 7},
            "lens_distortion": {"enabled": False, "dispersion": 0.0},
            "cdl": {"slope": [1.0, 1.0, 1.0], "offset": [0.0, 0.0, 0.0], "power": [1.0, 1.0, 1.0], "saturation": 1.05},
            "lut_path": None,
        },
    },
    "production": {
        "engine": "CYCLES",
        "samples": 1024,
        "noise_threshold": 0.005,
        "time_limit_s": 60.0,
        "denoise": True,
        "denoiser": "OIDN",
        "denoiser_passes": "RGB_ALBEDO_NORMAL",
        "prefilter": "ACCURATE",
        "light_tree": True,
        "persistent_data": True,
        "motion_blur": True,
        "shutter": 0.5,
        "view_transform": "AgX",
        "look": "AgX - Punchy",
        "output_format": "OPEN_EXR_MULTILAYER",
        "color_depth": "16",
        "compositor": {
            "glare": {"enabled": True, "type": "BLOOM", "threshold": 1.0, "mix": -0.25, "size": 7},
            "lens_distortion": {"enabled": True, "dispersion": 0.008},
            "cdl": {"slope": [1.02, 1.0, 0.98], "offset": [0.0, 0.0, 0.0], "power": [1.0, 1.0, 1.0], "saturation": 1.08},
            "lut_path": None,
        },
    },
    "production_aces2": {
        "engine": "CYCLES",
        "samples": 1024,
        "noise_threshold": 0.005,
        "time_limit_s": 60.0,
        "denoise": True,
        "denoiser": "OIDN",
        "denoiser_passes": "RGB_ALBEDO_NORMAL",
        "prefilter": "ACCURATE",
        "light_tree": True,
        "persistent_data": True,
        "motion_blur": True,
        "shutter": 0.5,
        "view_transform": "ACES 2.0",
        "look": "None",
        "output_format": "OPEN_EXR_MULTILAYER",
        "color_depth": "16",
        "compositor": {
            "glare": {"enabled": True, "type": "BLOOM", "threshold": 1.0, "mix": -0.25, "size": 7},
            "lens_distortion": {"enabled": True, "dispersion": 0.008},
            "cdl": {"slope": [1.0, 1.0, 1.0], "offset": [0.0, 0.0, 0.0], "power": [1.0, 1.0, 1.0], "saturation": 1.0},
            "lut_path": None,
        },
    },
}

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_SCHEMAS_DIR = os.path.join(_REPO_ROOT, "schemas")


class GateLockError(PermissionError):
    """Raised when a non-human caller attempts to lock a human-only gate."""


class OrchestratorError(RuntimeError):
    """Raised on invalid state transitions or ledger invariants."""


def _now_iso() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


def _audit(state: dict, event: str, actor: str, **detail) -> None:
    state.setdefault("audit_log", []).append({
        "t": _now_iso(),
        "event": event,
        "actor": actor,
        "detail": detail,
    })
    state["updated_at"] = _now_iso()


def normalize_error_sig(error_text: str) -> str:
    """Compute a deterministic signature for an error, stripping paths, line numbers, timestamps, and hex."""
    s = (error_text or "").strip().lower()
    s = re.sub(r"\b\d{4}-\d{2}-\d{2}[t ]\d{2}:\d{2}:\d{2}(\.\d+)?z?\b", "<ts>", s)
    s = re.sub(r"0x[0-9a-f]+", "<hex>", s)
    s = re.sub(r"[a-z]:\\[^\s'\"]+|/[^\s'\"]+", "<path>", s)
    s = re.sub(r"line \d+", "line <n>", s)
    s = re.sub(r"\b\d+\b", "<num>", s)
    s = re.sub(r"\s+", " ", s)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]


def _default_gates() -> dict[str, dict]:
    return {
        "G0_idea": {"status": "open", "deliverables": ["brief.yaml", "style_bible.md"]},
        "G1_motion": {"status": "open", "deliverables": ["shots_v2.json", "rough_lock.json"]},
        "G2_look": {"status": "open", "deliverables": ["look/look.json", "preview/"]},
        "G3_plan": {"status": "open", "deliverables": ["production_plan.json"]},
        "G4_delivery": {"status": "open", "deliverables": ["edit/final.mp4"]},
    }


def _make_task_record(spec: dict) -> dict:
    return {
        "id": spec["id"],
        "kind": spec.get("kind", "generic"),
        "gate": spec.get("gate", "RENDER"),
        "status": spec.get("status", "waiting"),
        "needs": list(spec.get("needs", [])),
        "inputs": list(spec.get("inputs", [])),
        "outputs": list(spec.get("outputs", [])),
        "resource": spec.get("resource"),
        "slot_handle": None,
        "owner": None,
        "role": spec.get("role"),
        "lease_until": None,
        "heartbeat_at": None,
        "fingerprint": spec.get("fingerprint"),
        "attempts": 0,
        "p1_retries": 0,
        "max_p1_retries": int(spec.get("max_p1_retries", 3)),
        "last_error": None,
        "last_error_sig": None,
        "error_repeat_count": 0,
        "evidence": [],
        "note": None,
        "backup_blend": spec.get("backup_blend"),
        "started_at": None,
        "ended_at": None,
        "actual_seconds": None,
    }


def init_state(run_id: str, tasks: Optional[list[dict]] = None, state_path: Optional[str] = None) -> dict:
    """Create a fresh orchestrator state dict (and optionally persist it to state_path)."""
    task_map = {spec["id"]: _make_task_record(spec) for spec in (tasks or [])}
    state = {
        "version": 1,
        "run_id": run_id,
        "stage": "G0_idea",
        "gates": _default_gates(),
        "tasks": task_map,
        "critic_rounds": {},
        "circuit_breakers": [],
        "audit_log": [],
        "updated_at": _now_iso(),
    }
    _refresh_readiness(state)
    _audit(state, "init", "orchestrator", run_id=run_id, task_count=len(task_map))
    if state_path:
        save_state(state_path, state)
    return state


def _acquire_file_lock(lock_path: str, timeout_s: float = 5.0) -> int:
    deadline = time.monotonic() + timeout_s
    while True:
        try:
            return os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Could not acquire lock {lock_path} within {timeout_s}s")
            time.sleep(0.02)


def load_state(state_path: str) -> dict:
    with open(state_path, encoding="utf-8") as f:
        return json.load(f)


def save_state(state_path: str, state: dict) -> None:
    """Atomically write orchestrator state using an O_EXCL sidecar lock + temp-rename."""
    os.makedirs(os.path.dirname(os.path.abspath(state_path)), exist_ok=True)
    lock_path = state_path + ".lock"
    fd = _acquire_file_lock(lock_path)
    try:
        tmp = state_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, state_path)
    finally:
        os.close(fd)
        try:
            os.remove(lock_path)
        except OSError:
            pass


def _gate_unlocked_for_task(state: dict, task: dict) -> bool:
    gate = task.get("gate", "RENDER")
    if gate in ("RENDER", "G4_delivery"):
        return all(state["gates"][g]["status"] == "locked" for g in RENDER_PREREQ_GATES)
    idx = GATES.index(gate) if gate in GATES else 0
    return all(state["gates"][GATES[i]]["status"] == "locked" for i in range(idx))


def _refresh_readiness(state: dict) -> None:
    tasks = state["tasks"]
    for t in tasks.values():
        if t["status"] in ("done", "claimed", "running", "needs_person", "blocked"):
            continue
        deps_ok = all(d in tasks and tasks[d]["status"] == "done" for d in t["needs"])
        gate_ok = _gate_unlocked_for_task(state, t)
        t["status"] = "ready" if (deps_ok and gate_ok) else "waiting"


def can_start_render(state: dict) -> tuple[bool, str]:
    """Return (True, 'ok') iff G0..G3 are all locked by a human."""
    missing = [g for g in RENDER_PREREQ_GATES if state["gates"][g]["status"] != "locked"]
    if missing:
        return False, f"gates not locked: {', '.join(missing)}"
    return True, "ok"


def gate_lock(
    state: dict,
    gate: str,
    caller_type: str,
    locked_by: str,
    quote: Optional[str] = None,
    digest: Optional[str] = None,
    deliverables_ready: bool = True,
) -> dict:
    """Lock a human-only gate. Rejects all non-human callers strictly."""
    if gate not in GATES:
        raise OrchestratorError(f"Unknown gate {gate!r}; expected one of {GATES}")
    if caller_type not in HUMAN_CALLER_TYPES:
        _audit(state, "gate_lock_denied", str(locked_by), gate=gate, caller_type=caller_type)
        raise GateLockError(
            f"Gate {gate} is human-only; caller_type={caller_type!r} rejected (allowed: {HUMAN_CALLER_TYPES})"
        )
    if caller_type == "human-via-assistant" and not (quote and quote.strip()):
        raise GateLockError(f"Gate {gate} lock via assistant requires a non-empty human quote")
    if not deliverables_ready:
        raise OrchestratorError(f"Gate {gate} deliverables are not ready")

    rec = state["gates"][gate]
    rec["status"] = "locked"
    rec["locked_at"] = _now_iso()
    rec["locked_by"] = locked_by
    rec["caller_type"] = caller_type
    rec["quote"] = quote
    rec["digest"] = digest or hashlib.sha256(json.dumps(rec.get("deliverables", [])).encode()).hexdigest()[:16]
    rec["reopen_reason"] = None
    _refresh_readiness(state)
    advance_stage(state)
    _audit(state, "gate_locked", locked_by, gate=gate, caller_type=caller_type, digest=rec["digest"])
    return rec


def gate_reopen(state: dict, gate: str, reason: str, actor: str = "orchestrator") -> dict:
    """Reopen a previously locked gate (e.g. deliverable changed or budget exceeded)."""
    if gate not in GATES:
        raise OrchestratorError(f"Unknown gate {gate!r}")
    rec = state["gates"][gate]
    rec["status"] = "reopened"
    rec["reopen_reason"] = reason
    if state.get("stage") in ("RENDER", "G4_delivery", "DONE") and gate in RENDER_PREREQ_GATES:
        state["stage"] = gate
    _refresh_readiness(state)
    _audit(state, "gate_reopened", actor, gate=gate, reason=reason)
    return rec


def advance_stage(state: dict) -> str:
    """Advance orchestrator stage deterministically from locked gates and task completion."""
    if state.get("stage") == "HALTED":
        return "HALTED"
    for g in ("G0_idea", "G1_motion", "G2_look", "G3_plan"):
        if state["gates"][g]["status"] != "locked":
            state["stage"] = g
            return g
    render_tasks = [t for t in state["tasks"].values() if t.get("gate") == "RENDER"]
    if render_tasks and any(t["status"] != "done" for t in render_tasks):
        state["stage"] = "RENDER"
        return "RENDER"
    if state["gates"]["G4_delivery"]["status"] != "locked":
        state["stage"] = "G4_delivery"
        return "G4_delivery"
    state["stage"] = "DONE"
    return "DONE"


def compute_task_fingerprints(
    tasks: dict[str, dict],
    file_digests: Optional[dict[str, str]] = None,
) -> dict[str, str]:
    """Compute transitive DAG fingerprints for diff-recompute."""
    fd = file_digests or {}
    memo: dict[str, str] = {}

    def one(tid: str, seen: tuple[str, ...] = ()) -> str:
        if tid in memo:
            return memo[tid]
        t = tasks[tid]
        h = hashlib.sha256()
        h.update(json.dumps([t.get("kind"), t.get("gate"), t.get("outputs", []), t.get("resource")], sort_keys=True).encode())
        for k in sorted(t.get("inputs", [])):
            if k in fd:
                h.update(f"{k}:{fd[k]}".encode())
        if tid in fd:
            h.update(fd[tid].encode())
        for dep in sorted(t.get("needs", [])):
            if dep in tasks and dep not in seen:
                h.update(one(dep, seen + (tid,)).encode())
        memo[tid] = h.hexdigest()[:16]
        return memo[tid]

    for tid in tasks:
        one(tid)
    return memo


def diff_recompute(
    state: dict,
    new_tasks: list[dict],
    file_digests: Optional[dict[str, str]] = None,
) -> dict:
    """Apply updated task specs to state, invalidating ONLY changed tasks and their downstream dependents."""
    spec_map = {s["id"]: s for s in new_tasks}
    fps = compute_task_fingerprints(spec_map, file_digests=file_digests)

    recomputed: list[str] = []
    kept: list[str] = []
    added: list[str] = []

    for tid, spec in spec_map.items():
        if tid not in state["tasks"]:
            rec = _make_task_record(spec)
            rec["fingerprint"] = fps[tid]
            state["tasks"][tid] = rec
            added.append(tid)
            continue
        cur = state["tasks"][tid]
        old_fp = cur.get("fingerprint")
        cur["kind"] = spec.get("kind", cur["kind"])
        cur["gate"] = spec.get("gate", cur["gate"])
        cur["resource"] = spec.get("resource", cur.get("resource"))
        cur["role"] = spec.get("role", cur.get("role"))
        if "max_p1_retries" in spec:
            cur["max_p1_retries"] = int(spec["max_p1_retries"])
        if "inputs" in spec:
            cur["inputs"] = list(spec["inputs"])
        cur["needs"] = list(spec.get("needs", cur["needs"]))
        cur["outputs"] = list(spec.get("outputs", cur["outputs"]))
        cur["fingerprint"] = fps[tid]
        if cur["status"] == "done" and old_fp == fps[tid]:
            kept.append(tid)
        elif cur["status"] == "done":
            cur["status"] = "waiting"
            cur["owner"] = None
            cur["lease_until"] = None
            cur["slot_handle"] = None
            cur["note"] = "invalidated by fingerprint change"
            recomputed.append(tid)
        else:
            recomputed.append(tid)

    _refresh_readiness(state)
    _audit(state, "diff_recompute", "orchestrator", recomputed=recomputed, kept=kept, added=added)
    return {"recomputed": recomputed, "kept": kept, "added": added}


def _release_slot(task: dict, slot_release_fn: Optional[Callable[[str], None]] = None) -> None:
    handle = task.get("slot_handle")
    task["slot_handle"] = None
    if handle is not None and slot_release_fn is not None:
        slot_release_fn(handle)


def recover_stale_leases(
    state: dict,
    now: Optional[float] = None,
    max_attempts: int = 3,
    slot_release_fn: Optional[Callable[[str], None]] = None,
) -> list[str]:
    """Reclaim tasks whose lease expired; escalate to needs_person after max_attempts."""
    ts = time.time() if now is None else float(now)
    recovered: list[str] = []
    for t in state["tasks"].values():
        if t["status"] in ("claimed", "running") and t.get("lease_until") is not None and t["lease_until"] < ts:
            t["owner"] = None
            t["lease_until"] = None
            _release_slot(t, slot_release_fn)
            if t["attempts"] >= max_attempts:
                t["status"] = "needs_person"
                t["note"] = f"lease expired after {t['attempts']} attempts"
            else:
                t["status"] = "ready"
                t["note"] = "lease expired; reclaimed"
            recovered.append(t["id"])
    if recovered:
        _audit(state, "lease_recovered", "orchestrator", tasks=recovered)
    return recovered


def claim_task(
    state: dict,
    agent: str,
    role: Optional[str] = None,
    resource: Optional[str] = None,
    lease_s: int = 600,
    now: Optional[float] = None,
    slot_acquire_fn: Optional[Callable[[str], Optional[str]]] = None,
) -> Optional[dict]:
    """Claim the next runnable task respecting gates, dependencies, leases, and optional slot arbitration."""
    ts = time.time() if now is None else float(now)
    recover_stale_leases(state, now=ts)
    _refresh_readiness(state)

    for tid, t in state["tasks"].items():
        if t["status"] != "ready":
            continue
        if role and t.get("role") and t["role"] != role:
            continue
        if resource and t.get("resource") and t["resource"] != resource:
            continue
        if slot_acquire_fn is not None and t.get("resource") in ("pc_gpu", "local_gpu"):
            slot = slot_acquire_fn(tid)
            if slot is None:
                continue
            t["slot_handle"] = slot
        t["status"] = "claimed"
        t["owner"] = agent
        t["attempts"] += 1
        t["heartbeat_at"] = ts
        t["lease_until"] = ts + int(lease_s)
        t["started_at"] = t["started_at"] or _now_iso()
        _audit(state, "task_claimed", agent, task_id=tid, attempt=t["attempts"], lease_until=t["lease_until"])
        return t
    return None


def heartbeat_task(
    state: dict,
    task_id: str,
    agent: str,
    lease_s: int = 600,
    now: Optional[float] = None,
) -> dict:
    """Extend an active task lease for its owner."""
    if task_id not in state["tasks"]:
        raise OrchestratorError(f"Unknown task {task_id!r}")
    t = state["tasks"][task_id]
    if t.get("owner") != agent:
        raise OrchestratorError(f"Task {task_id!r} owned by {t.get('owner')!r}, not {agent!r}")
    ts = time.time() if now is None else float(now)
    t["status"] = "running"
    t["heartbeat_at"] = ts
    t["lease_until"] = ts + int(lease_s)
    state["updated_at"] = _now_iso()
    return t


def complete_task(
    state: dict,
    task_id: str,
    agent: str,
    outputs_exist_ok: bool = True,
    evidence: Optional[list[str]] = None,
    actual_seconds: Optional[float] = None,
    note: Optional[str] = None,
    slot_release_fn: Optional[Callable[[str], None]] = None,
) -> dict:
    """Mark a task done ONLY if outputs exist and caller owns the task."""
    if task_id not in state["tasks"]:
        raise OrchestratorError(f"Unknown task {task_id!r}")
    t = state["tasks"][task_id]
    if t.get("owner") not in (None, agent):
        raise OrchestratorError(f"Task {task_id!r} owned by {t.get('owner')!r}, not {agent!r}")
    if not outputs_exist_ok:
        raise OrchestratorError(f"Task {task_id!r} cannot complete: missing outputs")

    t["status"] = "done"
    t["lease_until"] = None
    _release_slot(t, slot_release_fn)
    t["ended_at"] = _now_iso()
    t["evidence"] = list(evidence or t.get("evidence") or [])
    if actual_seconds is not None:
        t["actual_seconds"] = float(actual_seconds)
    if note is not None:
        t["note"] = note
    _refresh_readiness(state)
    advance_stage(state)
    _audit(state, "task_completed", agent, task_id=task_id, evidence_count=len(t["evidence"]))
    return t


def fail_task(
    state: dict,
    task_id: str,
    agent: str,
    error: str,
    max_same_error: int = 2,
    slot_release_fn: Optional[Callable[[str], None]] = None,
) -> dict:
    """Record a task failure; trip circuit breaker after `max_same_error` identical signatures."""
    if task_id not in state["tasks"]:
        raise OrchestratorError(f"Unknown task {task_id!r}")
    t = state["tasks"][task_id]
    if t.get("owner") not in (None, agent):
        raise OrchestratorError(f"Task {task_id!r} owned by {t.get('owner')!r}, not {agent!r}")
    sig = normalize_error_sig(error)
    if t.get("last_error_sig") == sig:
        t["error_repeat_count"] = int(t.get("error_repeat_count", 0)) + 1
    else:
        t["last_error_sig"] = sig
        t["error_repeat_count"] = 1

    t["last_error"] = str(error)[:1000]
    t["owner"] = None
    t["lease_until"] = None
    _release_slot(t, slot_release_fn)
    t["ended_at"] = _now_iso()

    breaker_tripped = t["error_repeat_count"] >= max_same_error
    if breaker_tripped:
        t["status"] = "needs_person"
        t["note"] = f"circuit breaker tripped: same error {t['error_repeat_count']}x (sig={sig})"
        state.setdefault("circuit_breakers", []).append({
            "task_id": task_id,
            "error_sig": sig,
            "error_sample": str(error)[:300],
            "repeat_count": t["error_repeat_count"],
            "tripped_at": _now_iso(),
            "resolved": False,
        })
        state["stage"] = "HALTED"
        _audit(state, "circuit_breaker_tripped", agent, task_id=task_id, error_sig=sig, repeat_count=t["error_repeat_count"])
    else:
        t["status"] = "ready"
        t["note"] = f"retry allowed after first error (sig={sig})"
        _audit(state, "task_failed_retryable", agent, task_id=task_id, error_sig=sig, repeat_count=t["error_repeat_count"])

    return {"task": t, "error_sig": sig, "repeat_count": t["error_repeat_count"], "breaker_tripped": breaker_tripped}


def report_blocker(
    state: dict,
    task_id: str,
    agent: str,
    reason: str,
    evidence: Optional[list[str]] = None,
    slot_release_fn: Optional[Callable[[str], None]] = None,
) -> dict:
    """Escalate a task directly to needs_person with a structured blocker record."""
    if task_id not in state["tasks"]:
        raise OrchestratorError(f"Unknown task {task_id!r}")
    t = state["tasks"][task_id]
    t["status"] = "needs_person"
    t["owner"] = None
    t["lease_until"] = None
    _release_slot(t, slot_release_fn)
    t["note"] = reason
    t["evidence"] = list(evidence or [])
    _audit(state, "blocker_reported", agent, task_id=task_id, reason=reason)
    return t


def schedule_critic_outcome(
    state: dict,
    shot_id: str,
    review_report: dict,
    max_p1_retries: int = 3,
    review_path: Optional[str] = None,
) -> dict:
    """Consume a P1-P3 review report and decide PASS / RETRY_P1 / ESCALATE_HUMAN.

    Invariant: critic context must differ from generator context when both are provided.
    Only P1 issues trigger a retry; P2/P3 alone pass without re-render.
    """
    c_ctx = review_report.get("critic_context_id")
    g_ctx = review_report.get("generator_context_id")
    if c_ctx and g_ctx and c_ctx == g_ctx:
        raise OrchestratorError("Separate-context critic invariant violated: critic_context_id == generator_context_id")

    rounds = state.setdefault("critic_rounds", {})
    rec = rounds.setdefault(shot_id, {
        "round": 0,
        "best_candidate": None,
        "p1_retries": 0,
        "last_verdict": None,
        "last_review_path": None,
    })

    issues = review_report.get("issues", [])
    p1_count = sum(1 for i in issues if i.get("priority") == "P1")
    rec["round"] = max(int(rec["round"]), int(review_report.get("round", 0))) + 1
    pw = review_report.get("pairwise") or {}
    if pw.get("winner_id"):
        rec["best_candidate"] = pw["winner_id"]
    elif review_report.get("candidate_id") and p1_count == 0:
        rec["best_candidate"] = review_report["candidate_id"]
    rec["last_review_path"] = review_path

    if p1_count == 0:
        rec["last_verdict"] = "PASS"
        action = "PASS"
    elif rec["p1_retries"] >= max_p1_retries:
        rec["last_verdict"] = "ESCALATE_HUMAN"
        action = "ESCALATE_HUMAN"
    else:
        rec["p1_retries"] += 1
        rec["last_verdict"] = "RETRY_P1"
        action = "RETRY_P1"

    _audit(state, "critic_scheduled", str(c_ctx or "critic"), shot_id=shot_id, action=action, p1_count=p1_count, p1_retries=rec["p1_retries"])
    return {"shot_id": shot_id, "action": action, "p1_count": p1_count, "p1_retries": rec["p1_retries"], "best_candidate": rec["best_candidate"]}


def _convert_fleet_fable_ship(ship: dict) -> dict:
    out = {
        "name": ship["name"],
        "asset": ship["asset"],
        "scale": float(ship.get("scale", 1.0)),
        "role": "hero" if ship["name"] in ("flag", "tgt") else "support",
        "world_bow_default": [0.0, 1.0, 0.0],
        "keys": [],
    }
    if "show" in ship:
        out["show"] = list(ship["show"])
    for k in ship.get("keys", []):
        roll = float(k[7]) if len(k) >= 8 else 0.0
        out["keys"].append({
            "t": float(k[0]),
            "u": float(k[1]),
            "v": float(k[2]),
            "size_w": float(k[3]),
            "bow": [float(k[4]), float(k[5]), float(k[6])],
            "roll_deg": roll,
        })
    return out


def _planet_edge_norm(u: float, v: float, diameter_w: float, aspect: float) -> dict:
    """Compute aspect-corrected screen-norm bounding edges for a circular planet given width-normalized diameter."""
    half_w = diameter_w * 0.5
    half_h = diameter_w * 0.5 * aspect
    return {
        "left": round(u - half_w, 4),
        "right": round(u + half_w, 4),
        "top": round(v - half_h, 4),
        "bottom": round(v + half_h, 4),
    }


def unify_scene_table(raw: dict, source_hint: Optional[str] = None) -> dict:
    """Convert fleet_bench/scene_table.json, fleet_fable/scene_table.json, or shots_v2 into unified shots_v2."""
    if raw.get("version") == 2 and "shots" in raw:
        return dict(raw)

    cuts = raw.get("cuts", [])
    is_fable = source_hint == "fleet_fable" or any("t0" in c or "ships" in c for c in cuts)
    is_bench = source_hint == "fleet_bench" or (not is_fable and any("len_w" in c or "cut" in c for c in cuts))

    fps = int(raw.get("fps", 24))
    res = list(raw.get("res", [1280, 544] if is_fable else [1920, 1080]))
    aspect = float(res[0]) / max(float(res[1]), 1.0)
    fov_deg = float(raw.get("fov", 40.0))
    shots: list[dict] = []

    if is_fable:
        for c in cuts:
            t0 = float(c.get("t0", 0.0))
            t1 = float(c.get("t1", t0 + 1.0))
            shot: dict = {
                "id": str(c["id"]),
                "t0": t0,
                "t1": t1,
                "label": c.get("label", ""),
                "fov_deg": fov_deg,
                "render_profile": "preview",
            }
            if "sun" in c or "rim" in c:
                shot["light"] = {
                    "key_dir": list(c.get("sun", [0.7, 0.05, 0.7])),
                    "key_power": float(c.get("sun_power", 5.5)),
                    "rim_dir": list(c.get("rim", [-0.8, 0.1, -0.5])),
                    "rim_power": float(c.get("rim_power", 1.6)),
                }
            if "sky" in c:
                shot["sky"] = dict(c["sky"])
            if "planet" in c:
                pl = dict(c["planet"])
                pl.setdefault("id", "planet1")
                if pl.get("keys"):
                    k0 = pl["keys"][0]
                    pl["edge_norm"] = _planet_edge_norm(float(k0[1]), float(k0[2]), float(k0[3]), aspect)
                shot["planet"] = pl
            if "ships" in c:
                shot["ships"] = [_convert_fleet_fable_ship(s) for s in c["ships"]]
                shot["subject"] = shot["ships"][0]["name"] if shot["ships"] else None
            if "beams" in c:
                shot["beams"] = list(c["beams"])
            if "plate" in c:
                shot["plate"] = dict(c["plate"])
            if "cam" in c and isinstance(c["cam"], dict) and "drift" in c["cam"]:
                drift = c["cam"]["drift"]
                mv: dict = {
                    "move": "dolly" if len(drift) >= 2 else "static_hold",
                    "t": [0.0, max(t1 - t0, 0.1)],
                    "ease": "in_out",
                    "drift": drift,
                }
                if len(drift) >= 2:
                    mv["start_pos"] = [float(drift[0][1]), float(drift[0][2]), float(drift[0][3])]
                    mv["end_pos"] = [float(drift[-1][1]), float(drift[-1][2]), float(drift[-1][3])]
                elif len(drift) == 1:
                    mv["pos"] = [float(drift[0][1]), float(drift[0][2]), float(drift[0][3])]
                shot["camera_moves"] = [mv]
            shots.append(shot)
        src_fmt = "fleet_fable"
    elif is_bench:
        cursor = 0.0
        for c in cuts:
            cut_num = int(c["cut"])
            t0, t1 = cursor, cursor + 3.0
            cursor = t1
            shot = {
                "id": f"S{cut_num}",
                "cut_number": cut_num,
                "t0": t0,
                "t1": t1,
                "subject": c.get("key"),
                "render_profile": "preview",
                "fit_reference": {
                    k: c[k] for k in ("key", "x", "y", "len_w", "also") if k in c
                },
            }
            if "planet" in c:
                pl = dict(c["planet"])
                pl.setdefault("id", "planet1")
                if "centre" in pl and "diameter_w" in pl:
                    pl["edge_norm"] = _planet_edge_norm(
                        float(pl["centre"][0]), float(pl["centre"][1]), float(pl["diameter_w"]), aspect
                    )
                shot["planet"] = pl
            shots.append(shot)
        src_fmt = "fleet_bench"
    else:
        raise ValueError("Unrecognized scene_table format: expected shots_v2, fleet_fable, or fleet_bench")

    return {
        "version": 2,
        "schema_id": "sfcp.shots/2",
        "source_format": src_fmt,
        "coord_convention": {
            "world": "right_handed_meters_z_up_y_bow",
            "camera": "x_right_y_up_z_toward_camera",
            "screen_norm": "0_to_1_top_left_origin",
        },
        "fps": fps,
        "res": res,
        "fov_deg": fov_deg,
        "emit_gain": float(raw.get("emit_gain", 1.0)),
        "profiles": dict(DEFAULT_PROFILES),
        "shots": shots,
    }


def validate_shots_v2(doc: dict, schema_path: Optional[str] = None) -> dict:
    """Validate a unified shots_v2 dict against JSON Schema (if jsonschema installed) + semantic checks."""
    errors: list[str] = []
    warnings: list[str] = []
    sp = schema_path or os.path.join(DEFAULT_SCHEMAS_DIR, "shots_v2.schema.json")

    if os.path.exists(sp):
        try:
            import jsonschema
            with open(sp, encoding="utf-8") as f:
                schema = json.load(f)
            validator = jsonschema.Draft202012Validator(schema)
            for err in sorted(validator.iter_errors(doc), key=lambda e: list(e.path)):
                loc = ".".join(str(p) for p in err.path) or "$"
                errors.append(f"schema[{loc}]: {err.message}")
        except ImportError:
            warnings.append("jsonschema not installed; ran semantic checks only")

    if doc.get("version") != 2:
        errors.append(f"version must be 2, got {doc.get('version')!r}")
    shots = doc.get("shots")
    if not isinstance(shots, list) or not shots:
        errors.append("shots must be a non-empty list")
        return {"ok": False, "errors": errors, "warnings": warnings}

    seen_ids = set()
    for s in shots:
        sid = s.get("id", "<missing>")
        if sid in seen_ids:
            errors.append(f"duplicate shot id {sid!r}")
        seen_ids.add(sid)
        t0, t1 = float(s.get("t0", 0.0)), float(s.get("t1", 0.0))
        if t1 <= t0:
            errors.append(f"shot {sid}: t1 ({t1}) <= t0 ({t0})")
        if s.get("camera_moves"):
            mv = camera_moves.validate_camera_moves(s["camera_moves"], duration_s=t1 - t0)
            for e in mv["errors"]:
                errors.append(f"shot {sid}: {e}")
            for w in mv["warnings"]:
                warnings.append(f"shot {sid}: {w}")
        for ship in s.get("ships") or []:
            bow_res = checks.check_bow_vector_continuity(ship.get("keys") or [], ship_name=f"{sid}.{ship.get('name', '?')}")
            if not bow_res["passed"]:
                warnings.append(bow_res["message"])

    return {"ok": len(errors) == 0, "errors": errors, "warnings": warnings}
