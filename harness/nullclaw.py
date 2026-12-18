"""NullClaw as the agent runtime (https://github.com/nullclaw/nullclaw, MIT; a single static binary of about
678 KB that its authors describe as the smallest fully autonomous AI assistant infrastructure).

The split: NullClaw runs the agent loop, talks to any LLM (50+ providers, any OpenAI-compatible endpoint, so a
proxy or a token plan works) and keeps its own channels and memory; this harness is mounted into it as an MCP
server (python -m harness mcp) that brings the clip pipeline, the asset library and the critique wiki as tools.
We do not copy NullClaw code; it is used as an external program. See NOTICE.
"""
import json
import os
import shutil
import sys

from .core import REPO


def config_path():
    return os.path.join(os.path.expanduser("~"), ".nullclaw", "config.json")


def mcp_entry():
    return {"transport": "stdio", "command": sys.executable, "args": ["-m", "harness", "mcp"], "cwd": REPO, "timeout_ms": 600000}


def merge_config(path=None):
    """Add (or update) mcp_servers.sfcp in NullClaw's config; everything else, keys included, is left untouched."""
    path = path or config_path()
    data = {}
    if os.path.exists(path):
        shutil.copy2(path, path + ".bak")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    data.setdefault("mcp_servers", {})["sfcp"] = mcp_entry()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return f"mcp_servers.sfcp written to {path}" + (" (previous copy: config.json.bak)" if os.path.exists(path + ".bak") else "")
