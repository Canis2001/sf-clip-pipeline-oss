"""NullClaw / OpenClaw as the agent runtime (https://github.com/nullclaw/nullclaw, MIT; a single static binary of about
678 KB that its authors describe as the smallest fully autonomous AI assistant infrastructure).

The split: NullClaw runs the agent loop, talks to any LLM (50+ providers, any OpenAI-compatible endpoint, so a
proxy or a token plan works) and keeps its own channels and memory; this harness is mounted into it as an MCP
server (python -m harness mcp) that brings the clip pipeline, the v2 orchestrator/gate/check tools, async job
dispatch, the asset library and the critique wiki as tools.
We do not copy NullClaw code; it is used as an external program. See NOTICE.
"""
import json
import os
import shutil
import sys

from .core import REPO

RECOMMENDED_V2_TOOLS = (
    "openclaw_next_task",
    "openclaw_heartbeat",
    "openclaw_deliver",
    "openclaw_report_blocker",
    "orchestrator_state",
    "scene_table_validate",
    "camera_trajectory",
    "prerender_check",
    "style_bible_read",
    "style_bible_append",
    "critic_review_record",
    "slots_status",
    "job_submit_async",
    "job_poll",
)


def config_path():
    return os.path.join(os.path.expanduser("~"), ".nullclaw", "config.json")


def mcp_entry(safe_mode=None, allowed_roots=None):
    """Build the NullClaw MCP server entry for sfcp.

    Keeps `args: ["-m", "harness", "mcp"]` and `timeout_ms: 600000` for backward compatibility.
    Never writes API keys or secrets into the config entry.
    """
    entry = {
        "transport": "stdio",
        "command": sys.executable,
        "args": ["-m", "harness", "mcp"],
        "cwd": REPO,
        "timeout_ms": 600000,
    }
    env = {}
    if safe_mode is True:
        env["SFCP_SAFE_MODE"] = "1"
    if allowed_roots:
        if isinstance(allowed_roots, (list, tuple)):
            env["SFCP_ALLOWED_ROOTS"] = os.pathsep.join(str(r) for r in allowed_roots)
        else:
            env["SFCP_ALLOWED_ROOTS"] = str(allowed_roots)
    if env:
        entry["env"] = env
    return entry


def autonomy_guidance():
    """Return concise v2 OpenClaw autonomy loop guidance aligned with docs/OPENCLAW_AUTONOMY.ja.md."""
    return (
        "SFCP Harness v2 OpenClaw Loop (do not use ad-hoc *_task.txt / *_reply.txt files):\n"
        "1. openclaw_next_task(run, worker_id) -> claim task and load context paths.\n"
        "2. style_bible_read(run) + scene_table_validate(run) before editing.\n"
        "3. Save a versioned .blend backup before edits.\n"
        "4. Check slots_status(); run heavy Blender/Colab via job_submit_async + job_poll with openclaw_heartbeat.\n"
        "5. Max 1 auto-repair on Python error; on 2nd identical error call openclaw_report_blocker and move on.\n"
        "6. Run prerender_check + off-angle check before delivery; fix P1 issues from critic_review_record first.\n"
        "7. Never call orchestrator_gate_lock; human-only gates require caller_type='human'.\n"
        "8. Call openclaw_deliver to emit REPORT.md, then repeat from step 1."
    )


def merge_config(path=None, safe_mode=None, allowed_roots=None):
    """Add (or update) mcp_servers.sfcp in NullClaw's config; everything else, keys included, is left untouched."""
    path = path or config_path()
    data = {}
    if os.path.exists(path):
        shutil.copy2(path, path + ".bak")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    data.setdefault("mcp_servers", {})["sfcp"] = mcp_entry(safe_mode=safe_mode, allowed_roots=allowed_roots)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return f"mcp_servers.sfcp written to {path}" + (" (previous copy: config.json.bak)" if os.path.exists(path + ".bak") else "")
