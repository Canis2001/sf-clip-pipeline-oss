"""The harness as an MCP server (stdio, JSON-RPC 2.0, one message per line), so OpenClaw, Claude or any MCP client
can drive it: python -m harness mcp
Register it in the client as a stdio server with that command and the repo as the working folder.

v2 preserves all 25 v1 tools and `open_sfcp_file` / `storyboard` UI metadata while adding:
- Orchestrator control & human-only gate enforcement
- Unified SceneTable / Camera trajectory / Pre-render numeric checks
- Pairwise Critic (P1-P3) & StyleBible memory
- Compute / Slots / Async job dispatch (`job_submit_async` + `job_poll`) to prevent MCP timeouts
- OpenClaw Director autonomous loop (`openclaw_next_task`, `openclaw_heartbeat`, `openclaw_deliver`, `openclaw_report_blocker`)
- `SAFE_MODE` workspace isolation (`SFCP_SAFE_MODE=1` / `BLENDER_MCP_SAFE_MODE=1`) and secret redaction
"""
import datetime as _dt
import json
import os
import re
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from .core import REPO, load_config, load_json, save_json

SERVER_VERSION = "0.3.0"

TOOLS = [
    # --- v1 tools (25; names, descriptions, schemas, and UI metadata preserved) ---
    ("taste_brief", "What this person likes and has rejected (from their critique wiki and shorthand). Read before proposing.", {}),
    ("library_search", "Search the person's asset library (ship specs, scenes, effect clips, references).",
     {"query": {"type": "string"}, "kind": {"type": "string"}}),
    ("feedback_record", "Record a remark of the person (a complaint or a like) with what it was about; updates the taste wiki.",
     {"text": {"type": "string"}, "target": {"type": "string"}}),
    ("explore_start", "Start a mock exploration: prompt + answers -> first candidates.",
     {"run": {"type": "string"}, "prompt": {"type": "string"}, "answers": {"type": "object"}}),
    ("explore_pick", "Pick a candidate and grow 3 refinements of it.", {"run": {"type": "string"}, "node": {"type": "string"}}),
    ("explore_add_variants", "Add your own variants (a reply with a ```json {\"variants\": [...]} block) under a node.",
     {"run": {"type": "string"}, "node": {"type": "string"}, "reply": {"type": "string"}}),
    ("explore_finalize", "Decide a candidate: writes clip.json and the Nano Banana request; harvests reusable assets.",
     {"run": {"type": "string"}, "node": {"type": "string"}}),
    ("decompose", "clip.json -> scene_plan, jobs, comp_recipe.", {"run": {"type": "string"}}),
    ("run_jobs", "Run the jobs (dry_run prints commands only). phase \"rough\" = trajectories + rough; \"style\" = look, comp, "
     "edit (needs lock_rough first). Only jobs whose inputs changed are redone.",
     {"run": {"type": "string"}, "dry_run": {"type": "boolean"}, "only": {"type": "string"}, "phase": {"type": "string"}}),
    ("status", "Job states of a run.", {"run": {"type": "string"}}),
    ("mounts", "Mounted providers (Gemini, Nano Banana, OpenClaw, Colab, ...) and whether each is ready.", {}),
    ("storyboard", "Draw the stick-figure rough (top-down map + one frame per cut) of a clip.json or shot list. Give its JSON as "
     "text, or a run folder. Shows an interactive viewer in hosts that support MCP Apps.",
     {"text": {"type": "string"}, "run": {"type": "string"}}),
    ("tune", "Turn the person's remark into a small clip.json patch and preview what will be redone. Give your patch as reply "
     "(```json {\"say\":..., \"patch\":[{\"op\":\"set\",\"path\":\"finish/0/text\",\"value\":...}]}), or omit it to use the planner mount.",
     {"run": {"type": "string"}, "remark": {"type": "string"}, "reply": {"type": "string"}}),
    ("lock_rough", "Approve the trajectory + rough of a run so the look (style pack) may be rendered.", {"run": {"type": "string"}}),
    # --- reference video -> features -> finished video (the loop an agent drives end to end) ---
    ("video_study", "Look at a reference video: cuts (scene changes), a contact sheet and the first/middle frame of each cut, "
     "returned as images. Start here, then describe what you see with features_write. Use footage you have rights to.",
     {"run": {"type": "string"}, "video": {"type": "string"}, "threshold": {"type": "number"}}),
    ("video_frames", "Frames of the reference (or of any video) at given times, as images, for a closer look.",
     {"run": {"type": "string"}, "video": {"type": "string"}, "times": {"type": "array", "items": {"type": "number"}}}),
    ("video_track", "3D tracks of tagged objects in one cut (OpenCV): tags are boxes in the cut's first frame "
     "[{\"name\",\"shape\":\"ship|planet\",\"size\",\"box\":[x,y,w,h]}]. Put the returned path into that cut's \"tracks\".",
     {"run": {"type": "string"}, "video": {"type": "string"}, "cut": {"type": "integer"}, "tags": {"type": "array"}}),
    ("features_write", "Write the features of the reference (actors, and per cut: start/end, summary, motion or tracks, camera "
     "match|over_shoulder|follow|orbit|fixed, attacker/target/with, events, fx, telop, state) -> clip.json, then decompose. "
     "Returns the framing report per cut and the storyboard. See harness/features.py for the format.",
     {"run": {"type": "string"}, "features": {"type": "object"}}),
    ("restyle", "Same locked rough, another look (style pack): makes the sibling run <run>@<pack>.",
     {"run": {"type": "string"}, "pack": {"type": "string"}}),
    ("finish_set", "Replace the finishing layer (telops, cut-ins, flash/shake/zoom_punch/impact/letterbox) of a run; only the edit is redone.",
     {"run": {"type": "string"}, "items": {"type": "array"}}),
    ("result", "The finished video of a run: its path, a contact sheet of it as an image (to judge it yourself), the framing "
     "report per scene, the person's rules it breaks (taste_violations) and which jobs are not done.", {"run": {"type": "string"}}),
    # --- outside services, under the person's permissions (harness/grants.py) ---
    ("video_generate", "Make one shot as video with the video mount (Gemini Omni / Veo through the Gemini API key: the models "
     "Flow is built on), or mount \"flow-web\" for a Flow request file the person makes by hand. Needs the person's 'video' "
     "permission. Optional first frame image (png path).",
     {"run": {"type": "string"}, "prompt": {"type": "string"}, "name": {"type": "string"}, "image": {"type": "string"},
      "mount": {"type": "string"}}),
    ("permissions", "Which outside services the person allowed (plan, image, video, colab, openclaw). Read before a paid call.", {}),
    ("runtimes", "Colab GPU sessions the harness started and has not stopped; release=true stops owned sessions.",
     {"release": {"type": "boolean"}}),
    ("compare", "After result: measure the finished video against the reference, cut by cut (picture motion, activity, "
     "fill, ship size, light beats, contrast, colour, shot length). Returns every shortfall with the part of the harness "
     "that owns it, and a side-by-side sheet. It also stores the reference's numbers (reference/targets.json) and how far "
     "the prediction was off (calibration.json): the next decompose of this run moves cameras and spaces fire to match. "
     "Loop: compare -> decompose -> run_jobs -> result -> compare, until there are no shortfalls.",
     {"run": {"type": "string"}, "reference": {"type": "string"}}),
    ("open_sfcp_file", "Viewer for .sfclip / .sfshot files (opened by the host, not by the model).",
     {"file": {"type": "object"}}),
    # --- production board (docs/PRODUCTION_PLAN.ja.md section 6): the same functions as the dashboard's API ---
    ("plan_show", "The production plan of a run (tasks with app/GPU/model/API/resource, coordinate paths, estimates, "
     "schedule, totals), or the tasks of jobs.json when there is no plan yet.", {"run": {"type": "string"}}),
    ("task_claim", "Take one task that can start now (deps done, gates locked, a free slot on its resource) with a lease. "
     "Keep it alive with task_heartbeat; finish with task_report.",
     {"run": {"type": "string"}, "agent": {"type": "string"}, "role": {"type": "string"},
      "resources": {"type": "array", "items": {"type": "string"}}, "kinds": {"type": "array", "items": {"type": "string"}}}),
    ("task_heartbeat", "Extend the lease of a task you hold.", {"run": {"type": "string"}, "task": {"type": "string"},
                                                                "agent": {"type": "string"}}),
    ("task_report", "Report a task: status running|done|failed|blocked|needs_person, evidence (paths), actual_seconds, note. "
     "done is accepted only when every output file is on disk (else it is recorded as failed: missing outputs).",
     {"run": {"type": "string"}, "task": {"type": "string"}, "agent": {"type": "string"}, "status": {"type": "string"},
      "evidence": {"type": "array", "items": {"type": "string"}}, "actual_seconds": {"type": "number"}, "note": {"type": "string"}}),
    ("gate_status", "The gates G0 idea, G1 motion, G2 look, G3 plan, G4 delivery: open / locked / reopened, by whom, digest.",
     {"run": {"type": "string"}}),
    ("gate_lock", "Lock (or reopen) a gate ONLY after the person agreed in their own words: by=claude-on-behalf and quote = "
     "the person's words. Sub-agents cannot pass gates.",
     {"run": {"type": "string"}, "gate": {"type": "string"}, "by": {"type": "string"}, "quote": {"type": "string"},
      "action": {"type": "string"}, "reason": {"type": "string"}}),
    ("replan", "Redo the schedule (assignment, estimates) of the production plan.", {"run": {"type": "string"}}),
    # --- v2: Orchestrator control & human-only gates ---
    ("orchestrator_state", "Read (or initialize) orchestrator_state.json for a run: stage, gates, tasks, critic rounds, circuit breakers.",
     {"run": {"type": "string"}, "init_if_missing": {"type": "boolean"}, "tasks": {"type": "array", "items": {"type": "object"}}}),
    ("orchestrator_gate_lock", "Lock or reopen a human-only gate (G0_idea, G1_motion, G2_look, G3_plan, G4_delivery). "
     "Rejects non-human caller_type (only 'human' or 'human-via-assistant' with quote allowed).",
     {"run": {"type": "string"}, "gate": {"type": "string"}, "caller_type": {"type": "string"},
      "locked_by": {"type": "string"}, "quote": {"type": "string"}, "digest": {"type": "string"},
      "deliverables_ready": {"type": "boolean"}, "action": {"type": "string"}, "reason": {"type": "string"}}),
    ("orchestrator_transition", "Advance or check stage transition in the orchestrator. Rejects attempts to bypass unlocked human-only gates.",
     {"run": {"type": "string"}, "target_stage": {"type": "string"}, "caller_type": {"type": "string"},
      "actor": {"type": "string"}, "quote": {"type": "string"}, "reason": {"type": "string"}}),
    # --- v2: SceneTable / Camera / Pre-render Numeric Checks ---
    ("scene_table_validate", "Validate (and optionally unify) a unified shots_v2 / scene_table JSON document.",
     {"run": {"type": "string"}, "scene_table": {"type": "object"}, "path": {"type": "string"},
      "unify": {"type": "boolean"}, "source_hint": {"type": "string"}}),
    ("camera_trajectory", "Generate ease-in-out per-frame camera trajectory and velocity-spike check from CinemaTraj move specs.",
     {"moves": {"type": "array", "items": {"type": "object"}}, "fps": {"type": "integer"},
      "max_speed_mps": {"type": "number"}, "default_pos": {"type": "array", "items": {"type": "number"}},
      "default_target": {"type": "array", "items": {"type": "number"}}, "default_lens_mm": {"type": "number"}}),
    ("prerender_check", "Run deterministic pre-render numeric checks (thirds, framing bounds/clipping, bow continuity, velocity, planet bounds, speckle).",
     {"run": {"type": "string"}, "shot": {"type": "object"}, "shot_id": {"type": "string"},
      "scene_table": {"type": "object"}, "fps": {"type": "integer"}, "aspect": {"type": "number"},
      "max_cam_speed_mps": {"type": "number"}, "max_bow_angle_deg": {"type": "number"},
      "speckle_metrics": {"description": "Stats dict ({total_pixels, hot_pixels}) or raw luminance samples array."}}),
    # --- v2: Pairwise Critic & StyleBible memory ---
    ("style_bible_read", "Read <run>/style_bible.md (color key, light ratios, lens choices, AgX/CDL, bans, prior human decisions).",
     {"run": {"type": "string"}}),
    ("style_bible_append", "Append a human GO/NO-GO decision or learned fix pattern to <run>/style_bible.md without overwriting history.",
     {"run": {"type": "string"}, "decision": {"type": "string"}, "reason": {"type": "string"},
      "author": {"type": "string"}, "shot_id": {"type": "string"}, "tags": {"type": "array", "items": {"type": "string"}}}),
    ("critic_review_record", "Build and save a P1-P3 critic review report (separate-context invariant enforced) and optionally schedule next action.",
     {"run": {"type": "string"}, "shot_id": {"type": "string"}, "round": {"type": "integer"},
      "check_results": {"type": "array", "items": {"type": "object"}}, "pairwise": {"type": "object"},
      "critic_context_id": {"type": "string"}, "generator_context_id": {"type": "string"},
      "candidate_id": {"type": "string"}, "max_p1_retries": {"type": "integer"}, "schedule": {"type": "boolean"}}),
    # --- v2: Compute / Colab / Slots async job dispatch ---
    ("slots_status", "Inspect PC-wide heavy job slots (holders, limit, free) and Colab runtime leases/queues/open sessions.",
     {"limit": {"type": "integer"}}),
    ("job_submit_async", "Submit a heavy run_jobs execution asynchronously and return job_id immediately to prevent MCP timeouts.",
     {"run": {"type": "string"}, "phase": {"type": "string"}, "only": {"type": "string"},
      "dry_run": {"type": "boolean"}, "executor": {"type": "string"}}),
    ("job_poll", "Poll status, elapsed time, summary, and tail log of an async job started by job_submit_async.",
     {"job_id": {"type": "string"}, "run": {"type": "string"}}),
    # --- v2: OpenClaw Director claim / heartbeat / deliver / blocker loop ---
    ("openclaw_next_task", "Claim the next runnable task from orchestrator_state.json and bundle style_bible/shots_v2 context paths.",
     {"run": {"type": "string"}, "worker_id": {"type": "string"}, "role": {"type": "string"},
      "resource": {"type": "string"}, "lease_s": {"type": "integer"}, "auto_init": {"type": "boolean"}}),
    ("openclaw_heartbeat", "Extend an active task lease and optionally record a short progress note.",
     {"run": {"type": "string"}, "task_id": {"type": "string"}, "worker_id": {"type": "string"},
      "lease_s": {"type": "integer"}, "note": {"type": "string"}}),
    ("openclaw_deliver", "Deliver a completed task, verify artifacts if provided, and write structured REPORT.md.",
     {"run": {"type": "string"}, "task_id": {"type": "string"}, "worker_id": {"type": "string"},
      "summary": {"type": "string"}, "artifacts": {"type": "array", "items": {"type": "string"}},
      "backup_blend": {"type": "string"}, "checks_result": {"type": "object"},
      "actual_seconds": {"type": "number"}, "note": {"type": "string"}}),
    ("openclaw_report_blocker", "Record a task failure or blocker, trip the 2x-same-error circuit breaker when applicable, and append BLOCKERS.md.",
     {"run": {"type": "string"}, "task_id": {"type": "string"}, "worker_id": {"type": "string"},
      "reason": {"type": "string"}, "error": {"type": "string"}, "max_same_error": {"type": "integer"},
      "evidence": {"type": "array", "items": {"type": "string"}}, "escalate": {"type": "boolean"}}),
    ("director_brief_start", "Start a new clip run from a user production brief (Japanese or English): writes brief.yaml, style_bible.md, orchestrator_state.json at G0_idea, and initial explore candidates.",
     {"run": {"type": "string"}, "prompt": {"type": "string"}, "title": {"type": "string"},
      "style": {"type": "string"}, "fps": {"type": "integer"}, "res": {"type": "string"},
      "duration_s": {"type": "number"}, "answers": {"type": "object"}}),
    # --- v3: Colab-Unified Zero-Local-Compute & AI3D mesh tools ---
    ("colab_guard_status", "Inspect SFCP_NO_LOCAL_COMPUTE enforcement, Colab executor kinds, Colab CLI/Drive readiness, and mounted mesh providers (zero local compute).", {}),
    ("ai3d_colab_submit", "Write a secret-free AI3D spec + <4 KB Colab pull manifest for `step1_ai3d` (Hunyuan3D-2 on Colab / Tripo / VARCO / mock) and optionally dispatch via ColabExecutor (use dry_run=true to validate without GPU).",
     {"run": {"type": "string"}, "job_id": {"type": "string"}, "prompt_detail": {"type": "string"},
      "preset_name": {"type": "string"}, "provider": {"type": "string"}, "texture_mode": {"type": "string"},
      "render_device": {"type": "string"}, "dry_run": {"type": "boolean"}}),
    ("colab_hollywood_submit", "Build a secret-free <4 KB Colab pull manifest for `render.hollywood` (Cycles OPTIX/CUDA + PIL grade + low-end audio + dual MP4 mux) and optionally dispatch via ColabExecutor (use dry_run=true to validate without GPU).",
     {"run": {"type": "string"}, "shotlist": {"type": "string"}, "hollywood_script": {"type": "string"},
      "res": {"type": "array", "items": {"type": "integer"}}, "frames": {"type": "array", "items": {"type": "integer"}},
      "samples": {"type": "integer"}, "fps": {"type": "integer"},
      "grade_enabled": {"type": "boolean"}, "audio_enabled": {"type": "boolean"}, "dry_run": {"type": "boolean"}}),
]

VIEWER_URI = "ui://sfcp/viewer.html"
MIME_APP = "text/html;profile=mcp-app"
FILE_EXTS = [".sfclip", ".sfshot"]  # a clip config / a shot list saved under these names opens in the viewer
META = {  # MCP Apps (io.modelcontextprotocol/ui) and Antigravity's file entrypoint on top of it
    "storyboard": {"ui": {"resourceUri": VIEWER_URI}},
    "open_sfcp_file": {"ui": {"resourceUri": VIEWER_URI},
                       "com.google.antigravity/ui": {"entrypoints": [{"type": "file", "title": "SFクリップ ビューア", "extensions": FILE_EXTS}]}},
}
SCHEMA_RESOURCES = {
    "sfcp://schema/shots_v2": ("shots_v2 統一スキーマ", "shots_v2.schema.json"),
    "sfcp://schema/review_p1_p3": ("P1-P3 批評レポートスキーマ", "review_p1_p3.schema.json"),
    "sfcp://schema/orchestrator_state": ("Orchestrator 状態スキーマ", "orchestrator_state.schema.json"),
}

REQUIRED = {
    # v1
    "tune": ["run", "remark"], "lock_rough": ["run"], "library_search": [], "feedback_record": ["text"],
    "explore_start": ["run", "prompt"], "explore_pick": ["run", "node"],
    "explore_add_variants": ["run", "node", "reply"], "explore_finalize": ["run", "node"], "decompose": ["run"],
    "run_jobs": ["run"], "status": ["run"], "video_study": ["run", "video"], "video_frames": ["run", "video", "times"],
    "video_track": ["run", "video", "cut", "tags"], "features_write": ["run", "features"], "restyle": ["run", "pack"],
    "finish_set": ["run", "items"], "result": ["run"], "video_generate": ["run", "prompt"],
    # v2
    "orchestrator_state": ["run"],
    "orchestrator_gate_lock": ["run", "gate", "caller_type", "locked_by"],
    "orchestrator_transition": ["run", "target_stage"],
    "scene_table_validate": [],
    "camera_trajectory": ["moves"],
    "prerender_check": [],
    "style_bible_read": ["run"],
    "style_bible_append": ["run", "decision", "reason"],
    "critic_review_record": ["run", "shot_id"],
    "slots_status": [],
    "job_submit_async": ["run"],
    "job_poll": ["job_id"],
    "openclaw_next_task": ["run", "worker_id"],
    "openclaw_heartbeat": ["run", "task_id", "worker_id"],
    "openclaw_deliver": ["run", "task_id", "worker_id", "summary"],
    "openclaw_report_blocker": ["run", "task_id", "worker_id", "reason"],
    "director_brief_start": ["run", "prompt"],
    "colab_guard_status": [],
    "ai3d_colab_submit": ["run", "job_id", "prompt_detail"],
    "colab_hollywood_submit": ["run"],
    # production board & compare (feat/fleet)
    "compare": ["run"],
    "plan_show": ["run"], "task_claim": ["run", "agent"], "task_heartbeat": ["run", "task", "agent"],
    "task_report": ["run", "task", "agent", "status"], "gate_status": ["run"], "gate_lock": ["run", "gate", "by"],
    "replan": ["run"],
}

_ASYNC_POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="sfcp-async")
_ASYNC_LOCK = threading.Lock()
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
_SECRET_PATTERNS = [
    (re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]{8,}", re.I), r"\1[REDACTED]"),
    (re.compile(r"((?:api[_-]?key|token|secret|password)\s*[=:]\s*['\"]?)([^'\"\s,;]{6,})", re.I), r"\1[REDACTED]"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{12,}\b"), "[REDACTED]"),
]
_PATH_ARG_KEYS = ("run", "video", "path", "backup_blend", "image")


def _now_iso():
    return _dt.datetime.now().isoformat(timespec="seconds")


def _sanitize_text(text):
    s = str(text)
    for pat, repl in _SECRET_PATTERNS:
        s = pat.sub(repl, s)
    return s


def _safe_mode_enabled():
    for var in ("SFCP_SAFE_MODE", "BLENDER_MCP_SAFE_MODE"):
        if os.environ.get(var, "").strip().lower() in ("1", "true", "yes", "on"):
            return True
    return False


def _resolve_run_dir(run):
    """Resolve relative run names against SFCP_RUNS_DIR when configured."""
    if not isinstance(run, str) or not run.strip():
        return run
    if os.path.isabs(run):
        return run
    base = os.environ.get("SFCP_RUNS_DIR", "").strip()
    if base:
        return os.path.join(base, run)
    return run


def _allowed_roots():
    env_roots = os.environ.get("SFCP_ALLOWED_ROOTS", "").strip()
    if env_roots:
        return [os.path.realpath(r) for r in env_roots.split(os.pathsep) if r.strip()]
    roots = [REPO, os.getcwd()]
    runs_base = os.environ.get("SFCP_RUNS_DIR", "").strip()
    if runs_base:
        roots.append(runs_base)
    try:
        from . import grants
        roots.append(grants.home())
    except Exception:
        pass
    return [os.path.realpath(r) for r in roots]


def _check_safe_path(p, label="path"):
    if not isinstance(p, str) or not p.strip():
        return
    if "\x00" in p:
        raise PermissionError(f"SAFE_MODE: invalid NUL byte in {label}")
    if not _safe_mode_enabled():
        return
    real = os.path.realpath(p)
    for root in _allowed_roots():
        try:
            if os.path.commonpath([real, root]) == root:
                return
        except ValueError:
            continue
    raise PermissionError(f"SAFE_MODE: {label} outside allowed workspace roots: {p}")


def _validate_args(name, args):
    if not isinstance(args, dict):
        raise ValueError("arguments must be an object")
    req = REQUIRED.get(name, [])
    missing = [k for k in req if args.get(k) is None or (isinstance(args.get(k), str) and not args[k].strip() and k in ("run", "prompt", "job_id", "task_id", "worker_id", "gate", "caller_type", "locked_by"))]
    if missing:
        raise ValueError(f"missing required arguments for {name}: {', '.join(missing)}")
    if isinstance(args.get("run"), str) and args["run"].strip():
        args["run"] = _resolve_run_dir(args["run"])
    for k in _PATH_ARG_KEYS:
        if k in args and args[k]:
            _check_safe_path(args[k], label=k)
    if args.get("artifacts") and isinstance(args["artifacts"], list):
        for p in args["artifacts"]:
            if isinstance(p, str):
                _check_safe_path(p, label="artifact")


def _safe_id(value, label="id"):
    s = str(value or "")
    if not _SAFE_ID_RE.match(s):
        raise ValueError(f"invalid {label}: {value!r} (letters, digits, '.', '_', '-' only)")
    return s


def viewer_html():
    with open(os.path.join(os.path.dirname(__file__), "viewer_app.html"), encoding="utf-8") as f:
        return f.read()


def storyboard(text=None, run=None):
    from .sketch import storyboard_svg
    if run:
        text = open(os.path.join(run, "clip.json"), encoding="utf-8").read()
    data = json.loads(text)
    scenes = [(sc.get("id", f"S{i + 1}"), sc.get("summary", ""), sc["shotlist"]) for i, sc in enumerate(data.get("scenes", []))] \
        if "scenes" in data else [(data.get("title", "S1"), "", data)]
    return {"source": text, "scenes": [{"id": i, "summary": s, "duration_s": sl["duration_s"], "shots": len(sl["shots"]),
                                        "svg": storyboard_svg(sl)} for i, s, sl in scenes]}


def _video_generate(a, tools, h):
    from .providers import pick
    m = pick(h, "video", a.get("mount") or h.get("video"))
    name = a.get("name") or "shot"
    if not all(c.isalnum() or c in "-_." for c in name):
        raise ValueError("name: letters, digits, - _ . only")
    out = os.path.join(a["run"], "ai_video", name + ".mp4")
    p = m.generate_video(a["prompt"], out, a.get("image"))
    if p is None:
        return {"mount": m.name, "manual": os.path.splitext(out)[0] + ".flow_request.md", "expect": out}
    return {"mount": m.name, "file": p}


def _permissions(a, tools, h):
    from . import grants
    return {"services": grants.table()}


def _runtimes(a, tools, h):
    from . import runtimes
    if a.get("release"):
        try:
            released = runtimes.release_all(tools.get("colab_cli", ""), only_owned=True)
        except TypeError:
            released = runtimes.release_all(tools.get("colab_cli", ""))
        return {"released": released}
    return {"open": runtimes.open_sessions(), "recent": runtimes.history(20)}


def _board(name, a, h):
    from . import board
    run = a["run"]
    if name == "plan_show":
        return board.view_plan(run)
    if name == "task_claim":
        return board.claim(run, a["agent"], a.get("role"), a.get("resources") or [], a.get("kinds") or [], h)
    if name == "task_heartbeat":
        return board.heartbeat(run, a["task"], a["agent"], h)
    if name == "task_report":
        return board.report(run, a["task"], a["agent"], a["status"], a.get("evidence") or [], a.get("actual_seconds"),
                            a.get("note") or "", h)
    if name == "gate_status":
        return board.gates(run, h)
    if name == "gate_lock":
        return board.gate(run, a["gate"], a.get("action") or "lock", a["by"], a.get("quote", ""), a.get("reason", ""))
    if name == "replan":
        return board.replan(run, h) or {"ok": False, "error": "harness.plan_data.schedule is not there yet"}
    raise KeyError(name)


BOARD = ("plan_show", "task_claim", "task_heartbeat", "task_report", "gate_status", "gate_lock", "replan")


def _video_study(a, tools, h):
    from . import video
    os.makedirs(a["run"], exist_ok=True)
    st = video.study(tools, a["video"], a["run"], a.get("threshold", 0.32))
    imgs = [st["contact_sheet"]] + [c["mid_frame"] for c in st["cuts"][:12]]
    return {**st, "_images": [os.path.join(a["run"], p) for p in imgs]}


def _video_frames(a, tools, h):
    from . import video
    d = os.path.join(a["run"], "reference", "look")
    paths = [video.frame(tools, a["video"], float(t), os.path.join(d, f"t{float(t):07.3f}.png")) for t in a["times"][:12]]
    return {"frames": [os.path.relpath(p, a["run"]) for p in paths], "_images": paths}


def _video_track(a, tools, h):
    from . import video
    return video.track_cut(tools, a["video"], a["run"], a["cut"], a["tags"])


def _features_write(a, tools, h):
    from . import camera, features
    from .decompose import decompose
    clip = features.write(a["run"], a["features"])
    plan, bundle, _ = decompose(a["run"], clip, h)
    rep = {sc["id"]: camera.report(load_json(os.path.join(a["run"], "scenes", sc["id"], "shotlist.json")))
           for sc in plan["scenes"]}
    return {"scenes": len(clip["scenes"]), "duration_s": round(sum(s["shotlist"]["duration_s"] for s in clip["scenes"]), 2),
            "jobs": len(bundle["jobs"]), "framing": rep, "taste_violations": _taste(a["run"]),
            "next": "storyboard(run) to check the rough, run_jobs(phase=rough), lock_rough, run_jobs(phase=style), result"}


def _taste(run):
    """The person's standing complaints that this run breaks again (empty = none). Fix these before showing it."""
    from .taste import check
    return check(run)


def _restyle(a, tools, h):
    from .styles import restyle
    return {"run": restyle(a["run"], a["pack"], cfg_h=h)}


def _finish_set(a, tools, h):
    from .decompose import decompose
    p = os.path.join(a["run"], "clip.json")
    clip = load_json(p)
    clip["finish"] = a["items"]
    save_json(p, clip)
    decompose(a["run"], clip, h)
    from .tune import preview
    return {"finish": len(a["items"]), "redo": preview(a["run"], h)}


def _compare(a, tools, h):
    from . import compare as C
    out = C.compare(tools, a["run"], a.get("reference"))
    out["text"] = C.report_text(out)
    try:
        out["sheet"] = C.side_by_side(tools, a["run"], out)
        out["_images"] = [out["sheet"]]
    except Exception as e:  # the numbers are the point; the picture is a convenience
        out["sheet_error"] = str(e)[-300:]
    return out


def _result(a, tools, h):
    from . import camera, video
    run = a["run"]
    rec = load_json(os.path.join(run, "comp_recipe.json"))
    final = os.path.join(run, rec["edit"]["final"])
    st = load_json(os.path.join(run, "run_state.json")) if os.path.exists(os.path.join(run, "run_state.json")) else {"jobs": {}}
    jobs = load_json(os.path.join(run, "jobs.json"))["jobs"]
    pending = [j["id"] for j in jobs if st["jobs"].get(j["id"], {}).get("status") != "done"]
    rep = {}
    for sc in rec["scenes"]:
        slp = os.path.join(run, "scenes", sc["id"], "shotlist.json")
        if os.path.exists(slp):
            rep[sc["id"]] = camera.report(load_json(slp))
    out = {"final": final if os.path.exists(final) else None, "pending_jobs": pending, "framing": rep,
           "taste_violations": _taste(run)}
    if out["final"]:
        out["info"] = video.probe(tools, final)
        sheet = video.contact_sheet(tools, final, os.path.join(run, "edit", "contact.png"),
                                    every_s=max(0.5, out["info"]["duration_s"] / 18))
        out["_images"] = [sheet]
    return out


# --- v2 helpers (graceful lazy imports to harness.orchestrator / checks / camera_moves / slots / runtimes) ---

def _orch_module():
    from . import orchestrator
    return orchestrator


def _checks_module():
    from . import checks
    return checks


def _camera_moves_module():
    from . import camera_moves
    return camera_moves


def _orch_state_path(run):
    return os.path.join(run, "orchestrator_state.json")


def _load_orch_state(run, init_if_missing=False, tasks=None):
    orch = _orch_module()
    sp = _orch_state_path(run)
    if os.path.exists(sp):
        return orch, sp, orch.load_state(sp)
    if init_if_missing:
        os.makedirs(run, exist_ok=True)
        run_id = os.path.basename(os.path.abspath(run)) or "run"
        state = orch.init_state(run_id, tasks=tasks, state_path=sp)
        return orch, sp, state
    raise FileNotFoundError(f"orchestrator_state.json not found in {run} (call orchestrator_state with init_if_missing=true)")


def _orchestrator_state(a, tools, h):
    orch, sp, state = _load_orch_state(a["run"], init_if_missing=bool(a.get("init_if_missing")), tasks=a.get("tasks"))
    return {"state_path": sp, "state": state}


def _orchestrator_gate_lock(a, tools, h):
    orch = _orch_module()
    action = (a.get("action") or "lock").lower()
    sp = _orch_state_path(a["run"])
    if action == "reopen":
        orch, sp, state = _load_orch_state(a["run"], init_if_missing=False)
        rec = orch.gate_reopen(state, a["gate"], a.get("reason") or "reopened via MCP", actor=a["locked_by"])
        orch.save_state(sp, state)
        return {"gate": a["gate"], "record": rec, "stage": state["stage"]}

    # Enforce human-only gate check BEFORE creating or mutating state on disk
    if os.path.exists(sp):
        state = orch.load_state(sp)
    else:
        state = orch.init_state(os.path.basename(os.path.abspath(a["run"])) or "run")
    rec = orch.gate_lock(
        state,
        a["gate"],
        a["caller_type"],
        a["locked_by"],
        quote=a.get("quote"),
        digest=a.get("digest"),
        deliverables_ready=bool(a.get("deliverables_ready", True)),
    )
    orch.save_state(sp, state)
    return {"gate": a["gate"], "record": rec, "stage": state["stage"]}


def _orchestrator_transition(a, tools, h):
    orch, sp, state = _load_orch_state(a["run"], init_if_missing=False)
    target = a["target_stage"]
    caller_type = a.get("caller_type") or "agent"
    if target in ("RENDER", "G4_delivery", "DONE"):
        ok, why = orch.can_start_render(state)
        if not ok:
            if caller_type not in orch.HUMAN_CALLER_TYPES:
                raise orch.GateLockError(
                    f"Cannot transition to {target!r}: {why} (caller_type={caller_type!r} cannot bypass human-only gates)"
                )
            raise orch.OrchestratorError(f"Cannot transition to {target!r}: {why}")
    if target == "DONE" and state["gates"]["G4_delivery"]["status"] != "locked":
        raise orch.GateLockError("Cannot transition to 'DONE': G4_delivery gate must be locked by a human")
    stage = orch.advance_stage(state)
    orch.save_state(sp, state)
    return {"requested": target, "stage": stage, "reached": stage == target}


def _find_scene_table_file(run):
    for name in ("shots_v2.json", "scene_table.json"):
        cand = os.path.join(run, name)
        if os.path.exists(cand):
            return cand
    return None


def _scene_table_validate(a, tools, h):
    orch = _orch_module()
    if a.get("scene_table") is not None:
        doc = a["scene_table"]
        src = a.get("source_hint")
    elif a.get("path"):
        doc = load_json(a["path"])
        src = a.get("source_hint") or a["path"]
    elif a.get("run"):
        fp = _find_scene_table_file(a["run"])
        if not fp:
            raise FileNotFoundError(f"No shots_v2.json or scene_table.json found in {a['run']}")
        doc = load_json(fp)
        src = a.get("source_hint") or fp
    else:
        raise ValueError("Provide one of: scene_table, path, or run")
    if a.get("unify") or doc.get("version") != 2:
        doc = orch.unify_scene_table(doc, source_hint=src)
    res = orch.validate_shots_v2(doc)
    return {**res, "version": doc.get("version"), "shot_count": len(doc.get("shots") or []), "source": src}


def _camera_trajectory(a, tools, h):
    cm = _camera_moves_module()
    fps = int(a.get("fps", 24))
    kw = {}
    if a.get("default_pos") is not None:
        kw["default_pos"] = a["default_pos"]
    if a.get("default_target") is not None:
        kw["default_target"] = a["default_target"]
    if a.get("default_lens_mm") is not None:
        kw["default_lens_mm"] = float(a["default_lens_mm"])
    traj = cm.generate_trajectory(a["moves"], fps=fps, **kw)
    vel = cm.check_velocity_spikes(traj, max_speed_mps=float(a.get("max_speed_mps", 500.0)))
    return {"frames": len(traj), "fps": fps, "trajectory": traj, "velocity_check": vel}


def _prerender_check(a, tools, h):
    checks = _checks_module()
    fps = int(a.get("fps", 24))
    explicit_aspect = a.get("aspect")
    aspect = float(explicit_aspect) if explicit_aspect is not None else (16.0 / 9.0)
    max_speed = float(a.get("max_cam_speed_mps", 500.0))
    max_bow = float(a.get("max_bow_angle_deg", 45.0))
    shots = []
    if a.get("shot") is not None:
        shots = [a["shot"]]
    else:
        if a.get("scene_table") is not None:
            doc = a["scene_table"]
        elif a.get("run"):
            fp = _find_scene_table_file(a["run"])
            if not fp:
                raise FileNotFoundError(f"No shots_v2.json or scene_table.json found in {a['run']}")
            doc = load_json(fp)
        else:
            raise ValueError("Provide one of: shot, scene_table, or run")
        if doc.get("version") != 2:
            doc = _orch_module().unify_scene_table(doc)
        if explicit_aspect is None:
            res = doc.get("res")
            if isinstance(res, (list, tuple)) and len(res) >= 2 and float(res[1]) > 0:
                aspect = float(res[0]) / float(res[1])
        shots = doc.get("shots") or []
        if a.get("shot_id"):
            shots = [s for s in shots if s.get("id") == a["shot_id"]]
            if not shots:
                raise ValueError(f"shot_id {a['shot_id']!r} not found")
    results = [checks.run_pre_render_checks(s, fps=fps, aspect=aspect, max_cam_speed_mps=max_speed, max_bow_angle_deg=max_bow)
               for s in shots]
    out = {"passed": all(r["passed"] for r in results), "aspect": round(aspect, 6), "shots": results}
    if a.get("speckle_metrics") is not None:
        sm = a["speckle_metrics"]
        if isinstance(sm, dict) and "samples_or_stats" in sm:
            out["speckle"] = checks.check_speckle(**sm)
        else:
            out["speckle"] = checks.check_speckle(sm)
        if not out["speckle"]["passed"]:
            out["passed"] = False
    return out


def _style_bible_path(run):
    return os.path.join(run, "style_bible.md")


def _style_bible_read(a, tools, h):
    p = _style_bible_path(a["run"])
    if not os.path.exists(p):
        return {"exists": False, "path": p, "content": ""}
    with open(p, encoding="utf-8") as f:
        return {"exists": True, "path": p, "content": f.read()}


def _style_bible_append(a, tools, h):
    p = _style_bible_path(a["run"])
    os.makedirs(a["run"], exist_ok=True)
    header = "" if os.path.exists(p) else "# Style Bible\n\n## Decisions Log\n"
    tags = ", ".join(a.get("tags") or [])
    meta = f"author={a.get('author') or 'human'}"
    if a.get("shot_id"):
        meta += f", shot={a['shot_id']}"
    if tags:
        meta += f", tags=[{tags}]"
    entry = f"\n- **[{_now_iso()}] {a['decision']}** ({meta}): {_sanitize_text(a['reason'])}\n"
    with open(p, "a", encoding="utf-8") as f:
        f.write(header + entry)
    return {"path": p, "appended": entry.strip()}


def _critic_review_record(a, tools, h):
    checks = _checks_module()
    shot_id = _safe_id(a["shot_id"], "shot_id")
    round_num = int(a.get("round", 1))
    report = checks.build_p1_p3_report(
        shot_id=shot_id,
        round_num=round_num,
        check_results=a.get("check_results") or [],
        pairwise=a.get("pairwise"),
        critic_context_id=a.get("critic_context_id"),
        generator_context_id=a.get("generator_context_id"),
        candidate_id=a.get("candidate_id"),
        max_p1_retries=int(a.get("max_p1_retries", 3)),
    )
    review_dir = os.path.join(a["run"], "review")
    os.makedirs(review_dir, exist_ok=True)
    review_path = os.path.join(review_dir, f"{shot_id}_r{round_num}.json")
    save_json(review_path, report)
    out = {"review_path": review_path, "report": report}
    sp = _orch_state_path(a["run"])
    if a.get("schedule", os.path.exists(sp)) and os.path.exists(sp):
        orch = _orch_module()
        state = orch.load_state(sp)
        out["scheduled"] = orch.schedule_critic_outcome(
            state, shot_id, report, max_p1_retries=int(a.get("max_p1_retries", 3)), review_path=review_path
        )
        orch.save_state(sp, state)
    return out


def _slots_status(a, tools, h):
    from . import slots
    lim = int(a.get("limit") or h.get("pc_heavy_limit", 1))
    if hasattr(slots, "status"):
        slot_info = slots.status(limit=lim)
    else:
        hs = slots.holders()
        slot_info = {"limit": lim, "in_use": len(hs), "free": max(0, lim - len(hs)), "holders": hs}
    rt_info = {}
    try:
        from . import runtimes
        rt_info["open_sessions"] = runtimes.open_sessions()
        if hasattr(runtimes, "lease_status"):
            rt_info["leases"] = runtimes.lease_status()
        if hasattr(runtimes, "queue_status"):
            rt_info["queue"] = runtimes.queue_status()
        if hasattr(runtimes, "ledger_history"):
            rt_info["recent_ledger"] = runtimes.ledger_history(10)
    except Exception as e:
        rt_info["error"] = f"{type(e).__name__}: {_sanitize_text(e)}"
    return {"slots": slot_info, "runtimes": rt_info}


def _async_home_dir():
    from .grants import home
    d = os.path.join(home(), "async_jobs")
    os.makedirs(d, exist_ok=True)
    return d


def _async_save(rec, run=None):
    with _ASYNC_LOCK:
        save_json(os.path.join(_async_home_dir(), rec["job_id"] + ".json"), rec)
        if run:
            rd = os.path.join(run, "async_jobs")
            os.makedirs(rd, exist_ok=True)
            save_json(os.path.join(rd, rec["job_id"] + ".json"), rec)


def _job_submit_async(a, tools, h):
    run = a["run"]
    os.makedirs(run, exist_ok=True)
    job_id = "job_" + time.strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
    rec = {
        "job_id": job_id,
        "run": run,
        "phase": a.get("phase"),
        "only": a.get("only"),
        "dry_run": bool(a.get("dry_run")),
        "executor": a.get("executor"),
        "status": "queued",
        "created_at": _now_iso(),
        "started_at": None,
        "ended_at": None,
        "started_epoch": time.time(),
        "summary": None,
        "log": [],
        "error": None,
    }
    _async_save(rec, run)

    def _worker():
        from .run import run_jobs
        lines = []
        rec["status"] = "running"
        rec["started_at"] = _now_iso()
        _async_save(rec, run)
        try:
            _, s = run_jobs(run, h, tools, dry=rec["dry_run"], only=rec["only"], executor=rec["executor"],
                            phase=rec["phase"], log=lambda m: lines.append(_sanitize_text(m)))
            rec["summary"] = s
            rec["status"] = "done" if not s.get("failed") else "failed"
        except Exception as e:
            rec["status"] = "failed"
            rec["error"] = f"{type(e).__name__}: {_sanitize_text(e)}"
        finally:
            rec["log"] = lines[-200:]
            rec["ended_at"] = _now_iso()
            _async_save(rec, run)

    _ASYNC_POOL.submit(_worker)
    return {"job_id": job_id, "status": "queued", "state_file": os.path.join(run, "async_jobs", job_id + ".json")}


def _job_poll(a, tools, h):
    job_id = _safe_id(a["job_id"], "job_id")
    cands = []
    if a.get("run"):
        cands.append(os.path.join(a["run"], "async_jobs", job_id + ".json"))
    cands.append(os.path.join(_async_home_dir(), job_id + ".json"))
    for p in cands:
        if os.path.exists(p):
            rec = load_json(p)
            elapsed = round(max(0.0, time.time() - float(rec.get("started_epoch", time.time()))), 2)
            return {**rec, "elapsed_s": elapsed}
    raise FileNotFoundError(f"async job {job_id!r} not found")


def _slot_callbacks(h, owner):
    try:
        from . import slots
    except Exception:
        return None, None
    lim = int(h.get("pc_heavy_limit", 1))
    def _acq(tid):
        return slots.acquire(tid, limit=lim, wait=False, owner=owner)
    return _acq, slots.release


def _openclaw_next_task(a, tools, h):
    orch, sp, state = _load_orch_state(a["run"], init_if_missing=bool(a.get("auto_init")))
    acq_fn, _ = _slot_callbacks(h, a["worker_id"])
    task = orch.claim_task(
        state,
        agent=a["worker_id"],
        role=a.get("role"),
        resource=a.get("resource"),
        lease_s=int(a.get("lease_s", 600)),
        slot_acquire_fn=acq_fn,
    )
    orch.save_state(sp, state)
    sbp = _style_bible_path(a["run"])
    stp = _find_scene_table_file(a["run"])
    return {
        "task": task,
        "stage": state["stage"],
        "gates": {k: v["status"] for k, v in state["gates"].items()},
        "context": {
            "style_bible": sbp if os.path.exists(sbp) else None,
            "scene_table": stp,
            "blockers_md": os.path.join(a["run"], "BLOCKERS.md"),
        },
        "rules": [
            "Make a versioned .blend backup before editing.",
            "Use job_submit_async + job_poll for heavy Blender/Colab runs.",
            "Max 1 auto-repair on Python error; call openclaw_report_blocker on 2nd identical error.",
            "Run prerender_check and an off-angle preview before openclaw_deliver.",
            "Never call orchestrator_gate_lock; human-only gates require human approval.",
        ],
    }


def _openclaw_heartbeat(a, tools, h):
    orch, sp, state = _load_orch_state(a["run"], init_if_missing=False)
    task = orch.heartbeat_task(state, a["task_id"], a["worker_id"], lease_s=int(a.get("lease_s", 600)))
    if a.get("note") is not None:
        task["note"] = _sanitize_text(a["note"])
    orch.save_state(sp, state)
    return {"task_id": task["id"], "status": task["status"], "lease_until": task["lease_until"], "note": task.get("note")}


def _openclaw_deliver(a, tools, h):
    orch, sp, state = _load_orch_state(a["run"], init_if_missing=False)
    artifacts = list(a.get("artifacts") or [])
    declared = []
    t_rec = state.get("tasks", {}).get(a["task_id"])
    if isinstance(t_rec, dict):
        for rel_out in (t_rec.get("outputs") or []):
            resolved = rel_out if os.path.isabs(rel_out) else os.path.join(a["run"], rel_out)
            declared.append(resolved)
    check_paths = artifacts if artifacts else declared
    missing = [p for p in check_paths if not os.path.exists(p)]
    # Even when artifacts are supplied, still verify declared outputs exist
    if artifacts and declared:
        missing.extend([p for p in declared if p not in artifacts and not os.path.exists(p)])
    evidence = artifacts or declared
    _, rel_fn = _slot_callbacks(h, a["worker_id"])
    complete_kw = {
        "outputs_exist_ok": (len(missing) == 0),
        "evidence": evidence,
        "actual_seconds": a.get("actual_seconds"),
        "note": _sanitize_text(a["note"]) if a.get("note") is not None else _sanitize_text(a["summary"]),
    }
    try:
        task = orch.complete_task(state, a["task_id"], a["worker_id"], slot_release_fn=rel_fn, **complete_kw)
    except TypeError:
        task = orch.complete_task(state, a["task_id"], a["worker_id"], **complete_kw)
    if a.get("backup_blend"):
        task["backup_blend"] = a["backup_blend"]
    orch.save_state(sp, state)

    deliv_dir = os.path.join(a["run"], "deliveries", _safe_id(a["task_id"], "task_id"))
    os.makedirs(deliv_dir, exist_ok=True)
    report_path = os.path.join(deliv_dir, "REPORT.md")
    lines = [
        f"# Task Report: {a['task_id']}",
        f"- Worker: {a['worker_id']}",
        f"- Status: {task['status']}",
        f"- Completed: {task.get('ended_at') or _now_iso()}",
        f"- Elapsed: {a.get('actual_seconds', task.get('actual_seconds'))}s",
        f"- Backup .blend: {a.get('backup_blend') or task.get('backup_blend') or 'none'}",
        "",
        "## Summary",
        _sanitize_text(a["summary"]),
        "",
        "## Artifacts",
    ]
    lines.extend([f"- {p}" for p in artifacts] if artifacts else ["- (none listed)"])
    if a.get("checks_result") is not None:
        lines.extend(["", "## Checks Result", "```json",
                      _sanitize_text(json.dumps(a["checks_result"], ensure_ascii=False, indent=2)), "```"])
    if a.get("note"):
        lines.extend(["", "## Uncertainties / Notes", _sanitize_text(a["note"])])
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return {"task_id": task["id"], "status": task["status"], "stage": state["stage"], "report_path": report_path}


def _openclaw_report_blocker(a, tools, h):
    orch, sp, state = _load_orch_state(a["run"], init_if_missing=False)
    err_text = _sanitize_text(a["error"]) if a.get("error") is not None else None
    breaker_tripped = False
    error_sig = None
    repeat_count = 0
    _, rel_fn = _slot_callbacks(h, a["worker_id"])
    if err_text is not None and not a.get("escalate"):
        try:
            res = orch.fail_task(state, a["task_id"], a["worker_id"], err_text,
                                 max_same_error=int(a.get("max_same_error", 2)), slot_release_fn=rel_fn)
        except TypeError:
            res = orch.fail_task(state, a["task_id"], a["worker_id"], err_text,
                                 max_same_error=int(a.get("max_same_error", 2)))
        task = res["task"]
        breaker_tripped = res["breaker_tripped"]
        error_sig = res["error_sig"]
        repeat_count = res["repeat_count"]
    else:
        try:
            task = orch.report_blocker(state, a["task_id"], a["worker_id"], _sanitize_text(a["reason"]),
                                       evidence=a.get("evidence"), slot_release_fn=rel_fn)
        except TypeError:
            task = orch.report_blocker(state, a["task_id"], a["worker_id"], _sanitize_text(a["reason"]),
                                       evidence=a.get("evidence"))
        breaker_tripped = True
        error_sig = orch.normalize_error_sig(err_text or a["reason"])
    orch.save_state(sp, state)

    blockers_path = os.path.join(a["run"], "BLOCKERS.md")
    os.makedirs(a["run"], exist_ok=True)
    block = [
        f"\n## [{_now_iso()}] {a['task_id']} (worker: {a['worker_id']}, status: {task['status']})",
        f"- Error Sig: `{error_sig}`",
        f"- Repeat Count: {repeat_count}",
        f"- Circuit Breaker Tripped: {breaker_tripped}",
        f"- Reason: {_sanitize_text(a['reason'])}",
    ]
    if err_text:
        block.append(f"- Detail: {err_text[:500]}")
    with open(blockers_path, "a", encoding="utf-8") as f:
        f.write("\n".join(block) + "\n")
    return {
        "task_id": task["id"],
        "status": task["status"],
        "stage": state["stage"],
        "error_sig": error_sig,
        "repeat_count": repeat_count,
        "breaker_tripped": breaker_tripped,
        "blockers_path": blockers_path,
    }


def _yaml_quote(value):
    s = str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\r", " ").replace("\n", "\\n")
    return f'"{s}"'


def _director_brief_start(a, tools, h):
    run_dir = _resolve_run_dir(a["run"])
    _check_safe_path(run_dir, label="run")
    os.makedirs(run_dir, exist_ok=True)
    prompt = _sanitize_text(a["prompt"]).strip()
    title = _sanitize_text(a.get("title") or os.path.basename(os.path.abspath(run_dir)) or "untitled_clip").strip()
    style = _sanitize_text(a.get("style") or "anime").strip()
    fps = int(a.get("fps") or 24)
    res = _sanitize_text(a.get("res") or "1280x544").strip()
    duration_s = float(a.get("duration_s") if a.get("duration_s") is not None else 15.0)
    created_at = _now_iso()

    brief_path = os.path.join(run_dir, "brief.yaml")
    brief_lines = [
        f"title: {_yaml_quote(title)}",
        f"prompt: {_yaml_quote(prompt)}",
        f"style: {_yaml_quote(style)}",
        f"fps: {fps}",
        f"res: {_yaml_quote(res)}",
        f"duration_s: {duration_s:g}",
        f"created_at: {_yaml_quote(created_at)}",
    ]
    tmp_brief = brief_path + ".tmp"
    with open(tmp_brief, "w", encoding="utf-8") as f:
        f.write("\n".join(brief_lines) + "\n")
    os.replace(tmp_brief, brief_path)

    from . import explore, feedback
    taste_summary = ""
    try:
        taste_summary = feedback.director_brief() or ""
    except Exception:
        taste_summary = ""

    style_bible_path = _style_bible_path(run_dir)
    if not os.path.exists(style_bible_path):
        sb_lines = [
            f"# Style Bible: {title}",
            "",
            "## Production Brief",
            f"- Created: {created_at}",
            f"- Style: {style}",
            f"- Format: {res} @ {fps} fps ({duration_s:g}s)",
            f"- Prompt: {prompt}",
            "",
            "## Mandatory Rules",
            "- Coordinate convention: right-handed meters, `+Z` up, `+Y` bow.",
            "- Original designs only: no existing franchise names, logos, or copied ship silhouettes.",
            "- Human-only approval gates: `G0_idea`, `G1_motion`, `G2_look`, `G3_plan`, `G4_delivery`.",
            "- Never store API keys, tokens, or personal information in run artifacts.",
        ]
        if taste_summary.strip():
            sb_lines.extend(["", "## Taste Brief", _sanitize_text(taste_summary.strip())])
        sb_lines.extend(["", "## Decisions Log", ""])
        tmp_sb = style_bible_path + ".tmp"
        with open(tmp_sb, "w", encoding="utf-8") as f:
            f.write("\n".join(sb_lines))
        os.replace(tmp_sb, style_bible_path)

    orch, sp, state = _load_orch_state(run_dir, init_if_missing=True)
    if state.get("stage") is None:
        state["stage"] = "G0_idea"
        orch.save_state(sp, state)

    explore_out = None
    explore_warning = None
    try:
        explore_out = explore.start(run_dir, prompt, a.get("answers") or {})
    except Exception as e:
        explore_warning = f"{type(e).__name__}: {_sanitize_text(e)}"

    return {
        "run": run_dir,
        "brief_path": brief_path,
        "style_bible_path": style_bible_path,
        "orchestrator_state_path": sp,
        "stage": state.get("stage", "G0_idea"),
        "gates": {k: v["status"] for k, v in (state.get("gates") or {}).items()},
        "taste": _sanitize_text(taste_summary),
        "explore": explore_out,
        "explore_warning": explore_warning,
        "next_steps": [
            "Show initial explore candidates or storyboard (`storyboard`) to the human user.",
            "Wait for human GO on G0_idea before locking via orchestrator_gate_lock(caller_type='human-via-assistant', quote=<user words>).",
            "Append human preferences via style_bible_append, then build/validate shots_v2 (`scene_table_validate`, `camera_trajectory`, `prerender_check`).",
            "Check `slots_status`, submit heavy renders via `job_submit_async` + `job_poll`, and finish tasks with `openclaw_deliver` / `openclaw_report_blocker`.",
        ],
    }


def _colab_guard_status(a, tools, h):
    from . import executors, providers, runtimes
    droot = executors.resolve_drive_root(h.get("colab", {}))
    mesh_mounts = [m for m in providers.table(h) if "mesh" in m.get("can", [])]
    return {
        "no_local_compute": executors.no_local_compute_enabled(h),
        "heavy_local_kinds": sorted(executors.HEAVY_LOCAL_KINDS),
        "colab_kinds": sorted(executors.ColabExecutor.KINDS),
        "colab_cli_found": runtimes.colab_argv() is not None,
        "drive_root": droot,
        "drive_root_available": bool(droot and os.path.isdir(droot)),
        "mesh_providers": mesh_mounts,
    }


def _ai3d_colab_submit(a, tools, h):
    from . import executors
    run_dir = _resolve_run_dir(a["run"])
    job_id = str(a["job_id"])
    if not _SAFE_ID_RE.match(job_id):
        raise ValueError(f"Invalid job_id '{job_id}'")
    provider = str(a.get("provider") or "hunyuan3d_colab").strip().lower()
    texture_mode = str(a.get("texture_mode") or "preserve_pbr").strip().lower()
    preset_name = str(a.get("preset_name") or "starship_turret").strip()
    render_device = str(a.get("render_device") or "AUTO").strip().upper()
    dry = bool(a.get("dry_run", True))

    ai3d_dir = os.path.join(run_dir, "ai3d", job_id)
    os.makedirs(ai3d_dir, exist_ok=True)
    spec = {
        "jobId": job_id,
        "promptDetail": str(a["prompt_detail"]),
        "blockoutPreset": {"presetName": preset_name, "inputBlendPath": None},
        "provider3d": provider,
        "remeshVoxelSize": 0.035,
        "renderDevice": render_device,
        "cameraAngles": ["three_quarter", "front_ortho"],
        "resolution": [1024, 1024],
        "renderSamples": 24,
        "mesh": {"enableTexture": True},
        "remesh": {"mode": "VOXEL", "textureMode": texture_mode, "decimateRatio": 1.0, "bakeResolution": 1024, "targetSize": 2.0},
    }
    spec_path = os.path.join(ai3d_dir, "spec.json")
    save_json(spec_path, spec)

    job = {
        "id": f"ai3d:{job_id}",
        "kind": "ai3d.pipeline",
        "scene": "",
        "args": {
            "ai3d_spec": spec_path,
            "mesh_provider": provider,
            "texture_mode": texture_mode,
            "render_device": render_device,
        },
        "outputs": [f"ai3d/{job_id}/04_clean_model.glb", f"ai3d/{job_id}/ai3d_manifest.json"],
    }
    manifest = executors.build_pull_manifest(run_dir, job, {"rw": 1024, "rh": 1024, "fa": 1, "fb": 1}, h.get("colab", {}))
    mf_path = os.path.join(ai3d_dir, "job_manifest.json")
    executors.write_pull_manifest(mf_path, manifest)
    if dry:
        return {"mode": "dry_run", "executor": "colab", "spec_path": spec_path, "manifest_path": mf_path,
                "manifest_bytes": os.path.getsize(mf_path), "manifest": manifest}
    ex = executors.ColabExecutor(run_dir, tools, h, log=lambda *_: None)
    try:
        res = ex.execute(job)
    finally:
        ex.close()
    return {"mode": "colab", "result": res, "manifest_path": mf_path}


def _colab_hollywood_submit(a, tools, h):
    from . import executors
    run_dir = _resolve_run_dir(a["run"])
    dry = bool(a.get("dry_run", True))
    res_pair = a.get("res") or [1280, 536]
    fr_pair = a.get("frames") or [1, 108]
    fps = int(a.get("fps") or 24)
    samples = int(a.get("samples") or 32)
    job_id = f"hollywood_{uuid.uuid4().hex[:8]}"
    work_dir = os.path.join(run_dir, "work", job_id)
    os.makedirs(work_dir, exist_ok=True)
    job = {
        "id": job_id,
        "kind": "render.hollywood",
        "scene": "",
        "args": {
            "shotlist": str(a.get("shotlist") or ""),
            "hollywood_script": str(a.get("hollywood_script") or ""),
            "samples": samples,
            "fps": fps,
            "grade_enabled": bool(a.get("grade_enabled", True)),
            "audio_enabled": bool(a.get("audio_enabled", True)),
        },
        "outputs": [f"work/{job_id}/hollywood.mp4", f"work/{job_id}/hollywood_muted.mp4", f"work/{job_id}/final_timeline_16.jpg"],
    }
    ctx = {"rw": int(res_pair[0]), "rh": int(res_pair[1]), "fa": int(fr_pair[0]), "fb": int(fr_pair[1])}
    manifest = executors.build_pull_manifest(run_dir, job, ctx, h.get("colab", {}))
    mf_path = os.path.join(work_dir, "job_manifest.json")
    executors.write_pull_manifest(mf_path, manifest)
    if dry:
        return {"mode": "dry_run", "executor": "colab", "job_id": job_id, "manifest_path": mf_path,
                "manifest_bytes": os.path.getsize(mf_path), "manifest": manifest}
    ex = executors.ColabExecutor(run_dir, tools, h, log=lambda *_: None)
    try:
        res = ex.execute(job)
    finally:
        ex.close()
    return {"mode": "colab", "job_id": job_id, "result": res, "manifest_path": mf_path}


LOOP = {
    # v1
    "video_study": _video_study, "video_frames": _video_frames, "video_track": _video_track,
    "features_write": _features_write, "restyle": _restyle, "finish_set": _finish_set, "result": _result,
    "compare": _compare,
    "video_generate": _video_generate, "permissions": _permissions, "runtimes": _runtimes,
    # v2
    "orchestrator_state": _orchestrator_state,
    "orchestrator_gate_lock": _orchestrator_gate_lock,
    "orchestrator_transition": _orchestrator_transition,
    "scene_table_validate": _scene_table_validate,
    "camera_trajectory": _camera_trajectory,
    "prerender_check": _prerender_check,
    "style_bible_read": _style_bible_read,
    "style_bible_append": _style_bible_append,
    "critic_review_record": _critic_review_record,
    "slots_status": _slots_status,
    "job_submit_async": _job_submit_async,
    "job_poll": _job_poll,
    "openclaw_next_task": _openclaw_next_task,
    "openclaw_heartbeat": _openclaw_heartbeat,
    "openclaw_deliver": _openclaw_deliver,
    "openclaw_report_blocker": _openclaw_report_blocker,
    "director_brief_start": _director_brief_start,
    # v3
    "colab_guard_status": _colab_guard_status,
    "ai3d_colab_submit": _ai3d_colab_submit,
    "colab_hollywood_submit": _colab_hollywood_submit,
}
IMAGE_LIMIT = 4 * 1024 * 1024


def content(out):
    """Tool result -> MCP content: the JSON as text, then any `_images` as image items (the agent sees them)."""
    import base64
    imgs = out.pop("_images", []) if isinstance(out, dict) else []
    items = [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}]
    for p in imgs:
        if os.path.exists(p) and os.path.getsize(p) <= IMAGE_LIMIT:
            with open(p, "rb") as f:
                items.append({"type": "image", "mimeType": "image/png", "data": base64.b64encode(f.read()).decode()})
    return items


def call(name, a, cfg_path=None):
    a = dict(a or {})
    _validate_args(name, a)
    tools, h = load_config(cfg_path)
    from . import explore, feedback, workspace
    if name == "taste_brief":
        return {"brief": feedback.director_brief(), "profile": workspace.summary()}
    if name == "library_search":
        return workspace.search(a.get("query", ""), a.get("kind"))
    if name == "feedback_record":
        rec = feedback.record(a["text"], a.get("target", "mcp"))
        from .taste import prefs
        return {"record": rec, "wiki": feedback.update_wiki(None), "rules": [v["rule"] for v in prefs().values()]}
    if name == "explore_start":
        return explore.start(a["run"], a["prompt"], a.get("answers") or {})
    if name == "explore_pick":
        return explore.pick(a["run"], a["node"])
    if name == "explore_add_variants":
        added, bad = explore.ai_ingest(a["run"], a["node"], a["reply"])
        return {"added": added, "rejected": bad}
    if name == "explore_finalize":
        clip, req = explore.finalize(a["run"], a["node"])
        return {"clip": clip, "render_request": req, "harvested": [i["id"] for i in workspace.harvest(a["run"])]}
    if name == "decompose":
        from .decompose import decompose
        p, b, _ = decompose(a["run"], load_json(os.path.join(a["run"], "clip.json")), h)
        return {"scenes": len(p["scenes"]), "jobs": [j["id"] for j in b["jobs"]], "reused_assets": p.get("reused_assets", {})}
    if name == "run_jobs":
        from .run import run_jobs
        lines = []
        _, s = run_jobs(a["run"], h, tools, dry=bool(a.get("dry_run")), only=a.get("only"), phase=a.get("phase"),
                        log=lambda m: lines.append(_sanitize_text(m)))
        return {"summary": s, "log": lines[-200:]}
    if name == "status":
        return load_json(os.path.join(a["run"], "run_state.json"))
    if name == "mounts":
        from .providers import table
        return table(h)
    if name == "storyboard":
        return storyboard(a.get("text"), a.get("run"))
    if name == "tune":
        from .tune import tune
        return tune(a["run"], a["remark"], h, a.get("reply"))
    if name == "lock_rough":
        from .styles import lock
        return {"locked": lock(a["run"])}
    if name in LOOP:
        return LOOP[name](a, tools, h)
    if name in BOARD:
        return _board(name, a, h)
    if name == "open_sfcp_file":  # the view reads the file itself through the host (resources/read on file.resourceUri)
        return {"file": (a.get("file") or {}).get("name", "")}
    raise KeyError(name)


def _list_resources():
    res = [{"uri": VIEWER_URI, "name": "SFクリップ ビューア", "mimeType": MIME_APP}]
    schemas_dir = os.path.join(REPO, "schemas")
    for uri, (label, fname) in SCHEMA_RESOURCES.items():
        if os.path.exists(os.path.join(schemas_dir, fname)):
            res.append({"uri": uri, "name": label, "mimeType": "application/json"})
    return res


def handle(msg, cfg_path=None):
    mid, method = msg.get("id"), msg.get("method")
    if mid is None:  # notification
        return None
    if method == "initialize":
        ver = (msg.get("params") or {}).get("protocolVersion", "2025-06-18")
        res = {"protocolVersion": ver, "capabilities": {"tools": {}, "resources": {}},
               "serverInfo": {"name": "sfcp-harness", "version": SERVER_VERSION}}
    elif method == "ping":
        res = {}
    elif method == "tools/list":
        res = {"tools": [{"name": n, "description": d,
                          "inputSchema": {"type": "object", "properties": props, "required": REQUIRED.get(n, [])},
                          **({"_meta": META[n]} if n in META else {})} for n, d, props in TOOLS]}
    elif method == "resources/list":
        res = {"resources": _list_resources()}
    elif method == "resources/read":
        uri = (msg.get("params") or {}).get("uri")
        if uri == VIEWER_URI:
            res = {"contents": [{"uri": VIEWER_URI, "mimeType": MIME_APP, "text": viewer_html()}]}
        elif uri in SCHEMA_RESOURCES:
            fname = SCHEMA_RESOURCES[uri][1]
            sp = os.path.join(REPO, "schemas", fname)
            if not os.path.exists(sp):
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32002, "message": f"unknown resource {uri}"}}
            with open(sp, encoding="utf-8") as f:
                res = {"contents": [{"uri": uri, "mimeType": "application/json", "text": f.read()}]}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32002, "message": f"unknown resource {uri}"}}
    elif method == "tools/call":
        p = msg.get("params") or {}
        try:
            out = call(p.get("name"), p.get("arguments") or {}, cfg_path)
            res = {"content": content(out), "isError": False}
        except Exception as e:  # tool errors go back to the client as results, not protocol errors
            res = {"content": [{"type": "text", "text": _sanitize_text(f"{type(e).__name__}: {e}")}], "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": res}


def serve(cfg_path=None, inp=None, out=None):
    inp, out = inp or sys.stdin, out or sys.stdout
    for line in inp:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            out.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}) + "\n")
            out.flush()
            continue
        r = handle(msg, cfg_path)
        if r is not None:
            out.write(json.dumps(r, ensure_ascii=False) + "\n")
            out.flush()
