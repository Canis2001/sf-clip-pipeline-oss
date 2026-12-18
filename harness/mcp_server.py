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
    ("run_jobs", "Run the jobs (dry_run prints commands only).",
     {"run": {"type": "string"}, "dry_run": {"type": "boolean"}, "only": {"type": "string"}}),
    ("status", "Job states of a run.", {"run": {"type": "string"}}),
    ("mounts", "Mounted providers (Gemini, Nano Banana, OpenClaw, Colab, ...) and whether each is ready.", {}),
    ("storyboard", "Draw the stick-figure rough (top-down map + one frame per cut) of a clip.json or shot list. Give its JSON as "
     "text, or a run folder. Shows an interactive viewer in hosts that support MCP Apps.",
     {"text": {"type": "string"}, "run": {"type": "string"}}),
    ("tune", "Turn the person's remark into a small clip.json patch and preview what will be redone. Give your patch as reply "
     "(```json {\"say\":..., \"patch\":[{\"op\":\"set\",\"path\":\"finish/0/text\",\"value\":...}]}), or omit it to use the planner mount.",
     {"run": {"type": "string"}, "remark": {"type": "string"}, "reply": {"type": "string"}}),
    ("lock_rough", "Approve the trajectory + rough of a run so the look (style pack) may be rendered.", {"run": {"type": "string"}}),
    ("open_sfcp_file", "Viewer for .sfclip / .sfshot files (opened by the host, not by the model).",
     {"file": {"type": "object"}}),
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
            "run_jobs": ["run"], "status": ["run"]}


def call(name, a, cfg_path=None):
    tools, h = load_config(cfg_path)
    from . import explore, feedback, workspace
    if name == "taste_brief":
        return {"brief": feedback.director_brief(), "profile": workspace.summary()}
    if name == "library_search":
        return workspace.search(a.get("query", ""), a.get("kind"))
    if name == "feedback_record":
        rec = feedback.record(a["text"], a.get("target", "mcp"))
        return {"record": rec, "wiki": feedback.update_wiki(None)}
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
        _, s = run_jobs(a["run"], h, tools, dry=bool(a.get("dry_run")), only=a.get("only"), log=lines.append)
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
            res = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}], "isError": False}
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
