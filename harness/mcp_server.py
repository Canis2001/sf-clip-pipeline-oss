"""The harness as an MCP server (stdio, JSON-RPC 2.0, one message per line), so OpenClaw, Claude or any MCP client
can drive it: python -m harness mcp
Register it in the client as a stdio server with that command and the repo as the working folder.
"""
import json
import os
import sys

from .core import load_config, load_json

TOOLS = [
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
    ("runtimes", "Colab GPU sessions the harness started and has not stopped; release=true stops them all.",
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
]
VIEWER_URI = "ui://sfcp/viewer.html"
MIME_APP = "text/html;profile=mcp-app"
FILE_EXTS = [".sfclip", ".sfshot"]  # a clip config / a shot list saved under these names opens in the viewer
META = {  # MCP Apps (io.modelcontextprotocol/ui) and Antigravity's file entrypoint on top of it
    "storyboard": {"ui": {"resourceUri": VIEWER_URI}},
    "open_sfcp_file": {"ui": {"resourceUri": VIEWER_URI},
                       "com.google.antigravity/ui": {"entrypoints": [{"type": "file", "title": "SFクリップ ビューア", "extensions": FILE_EXTS}]}},
}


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
REQUIRED = {"tune": ["run", "remark"], "lock_rough": ["run"], "library_search": [], "feedback_record": ["text"], "explore_start": ["run", "prompt"], "explore_pick": ["run", "node"],
            "explore_add_variants": ["run", "node", "reply"], "explore_finalize": ["run", "node"], "decompose": ["run"],
            "run_jobs": ["run"], "status": ["run"], "video_study": ["run", "video"], "video_frames": ["run", "video", "times"],
            "video_track": ["run", "video", "cut", "tags"], "features_write": ["run", "features"], "restyle": ["run", "pack"],
            "finish_set": ["run", "items"], "result": ["run"], "video_generate": ["run", "prompt"], "compare": ["run"],
            "plan_show": ["run"], "task_claim": ["run", "agent"], "task_heartbeat": ["run", "task", "agent"],
            "task_report": ["run", "task", "agent", "status"], "gate_status": ["run"], "gate_lock": ["run", "gate", "by"],
            "replan": ["run"]}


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
        return {"released": runtimes.release_all(tools.get("colab_cli", ""))}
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
    from .core import save_json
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


LOOP = {"video_study": _video_study, "video_frames": _video_frames, "video_track": _video_track,
        "features_write": _features_write, "restyle": _restyle, "finish_set": _finish_set, "result": _result, "compare": _compare,
        "video_generate": _video_generate, "permissions": _permissions, "runtimes": _runtimes}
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
        _, s = run_jobs(a["run"], h, tools, dry=bool(a.get("dry_run")), only=a.get("only"), phase=a.get("phase"), log=lines.append)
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


def handle(msg, cfg_path=None):
    mid, method = msg.get("id"), msg.get("method")
    if mid is None:  # notification
        return None
    if method == "initialize":
        ver = (msg.get("params") or {}).get("protocolVersion", "2025-06-18")
        res = {"protocolVersion": ver, "capabilities": {"tools": {}, "resources": {}},
               "serverInfo": {"name": "sfcp-harness", "version": "0.1.0"}}
    elif method == "ping":
        res = {}
    elif method == "tools/list":
        res = {"tools": [{"name": n, "description": d,
                          "inputSchema": {"type": "object", "properties": props, "required": REQUIRED.get(n, [])},
                          **({"_meta": META[n]} if n in META else {})} for n, d, props in TOOLS]}
    elif method == "resources/list":
        res = {"resources": [{"uri": VIEWER_URI, "name": "SFクリップ ビューア", "mimeType": MIME_APP}]}
    elif method == "resources/read":
        uri = (msg.get("params") or {}).get("uri")
        if uri != VIEWER_URI:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32002, "message": f"unknown resource {uri}"}}
        res = {"contents": [{"uri": VIEWER_URI, "mimeType": MIME_APP, "text": viewer_html()}]}
    elif method == "tools/call":
        p = msg.get("params") or {}
        try:
            out = call(p.get("name"), p.get("arguments") or {}, cfg_path)
            res = {"content": content(out), "isError": False}
        except Exception as e:  # tool errors go back to the client as results, not protocol errors
            res = {"content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}], "isError": True}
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
