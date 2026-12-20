"""Shared helpers: repo paths, config resolution, JSON I/O."""
import json
import os
import re
import shutil
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Executors and how many jobs each may run at once. Colab allows one GPU session at a time.
DEFAULT_HARNESS = {
    "planner": "manual",                       # manual (paste into Gemini Web) | openclaw
    "routing": {                               # job kind -> executor (local | colab | openclaw | dry)
        "asset.build": "local", "asset.impostor": "local", "motion.block": "local",
        "scene.merge": "local", "scene.fx": "local", "render.beauty": "local", "render.layer": "local",
        "upscale": "colab", "comp.scene": "local", "edit.timeline": "local", "rough.trajectory": "local", "frames.join": "local",
    },
    "rough_gate": True,
    "render_split": "cuts",                    # cuts = one render job per cut, run in parallel (limits.local); none = one job
    "render_presets": {},                      # style pack -> preset override, e.g. {"cel": "cel_preview"}                        # style jobs wait until the rough is locked (harness lock <run>)
    "route_cycles_to": "colab",                # scenes with engine=cycles render on this executor
    "limits": {"local": 2, "colab": 1, "openclaw": 2, "dry": 8},  # local 2: two Blenders share the PC GPU (measured fastest for EEVEE)
    "openclaw": {
        "url": "http://127.0.0.1:18789",       # gateway; keep it on loopback (the token is an owner credential)
        "token_env": "OPENCLAW_GATEWAY_TOKEN", # the token is read from this env var, never from a file in the repo
        "agent": "main",                       # model = "openclaw/<agent>"
        "director_agent": "main",
        "timeout_s": 1800,
        "allow_remote": False,
    },
    "colab": {"gpu": "L4", "stop_when_done": True, "poll_s": 30, "timeout_s": 14400},
    "ffmpeg": "",                              # [SFCP_FFMPEG] empty = ffmpeg on PATH
    "commands": {},                            # override command templates per job kind (see commands.py)
}


def load_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def save_json(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def deep_merge(base, over):
    out = dict(base)
    for k, v in (over or {}).items():
        if k.startswith("_"):
            continue
        out[k] = deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def find_blender():
    """blender on PATH, else the newest standard install (what sfcp.config.example.json promises)."""
    import glob
    hit = shutil.which("blender")
    if hit:
        return hit
    pats = [r"C:\Program Files\Blender Foundation\Blender *\blender.exe",
            "/Applications/Blender.app/Contents/MacOS/Blender", "/opt/blender*/blender", "/snap/bin/blender"]
    found = [p for pat in pats for p in glob.glob(pat)]
    def ver(p):
        m = re.search(r"Blender (\d+)\.(\d+)", p)
        return (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    return max(found, key=ver) if found else "blender"


def blender_python(blender):
    """The Python bundled with that Blender (every OS user can run it, e.g. an agent account)."""
    import glob
    root = os.path.dirname(os.path.abspath(blender))
    hits = glob.glob(os.path.join(root, "*", "python", "bin", "python*.exe" if os.name == "nt" else "python3*"))
    return sorted(hits)[-1] if hits else None


def load_config(path=None):
    """env > sfcp.config.json ("harness" section) > defaults. Returns (tools, harness)."""
    path = path or os.environ.get("SFCP_CONFIG") or os.path.join(REPO, "sfcp.config.json")
    raw = load_json(path) if os.path.exists(path) else {}
    h = deep_merge(DEFAULT_HARNESS, raw.get("harness", {}))
    try:  # choices made in the app (SFCP_HOME/settings.json): which mount plans, draws images, makes video
        from .providers import settings
        h.update({k: v for k, v in settings().items() if k in ("planner", "image", "video") and v})
    except Exception:
        pass
    if os.environ.get("OPENCLAW_URL"):
        h["openclaw"]["url"] = os.environ["OPENCLAW_URL"]
    tools = {
        "blender": os.environ.get("SFCP_BLENDER") or raw.get("blender") or find_blender(),
        "ffmpeg": os.environ.get("SFCP_FFMPEG") or h.get("ffmpeg") or shutil.which("ffmpeg") or "ffmpeg",
        "colab_cli": os.environ.get("COLAB_CLI") or raw.get("colab_cli") or "",
        "colab_session": os.environ.get("COLAB_SESSION") or raw.get("colab_session") or "cgi",
        "aistudio_drive_dir": os.environ.get("AISTUDIO_DRIVE_DIR") or raw.get("aistudio_drive_dir") or "",
    }
    tools["python"] = (os.environ.get("SFCP_PYTHON") or raw.get("python")
                       or (blender_python(tools["blender"]) if os.path.exists(tools["blender"]) else None) or sys.executable)
    pylib = os.environ.get("SFCP_PYLIB") or raw.get("pylib") or ""
    if pylib and not os.path.isabs(pylib):
        pylib = os.path.join(REPO, pylib)
    tools["pylib"] = pylib if pylib and os.path.isdir(pylib) else ""
    # the AI upscaler (torch + spandrel on the PC GPU) lives in its own venv; empty = the tools Python (Colab route)
    tools["upscale_python"] = os.environ.get("SFCP_UPSCALE_PYTHON") or raw.get("upscale_python") or tools["python"]
    return tools, h


def extract_json(text):
    """Last ```json fenced block in an LLM reply, else the outermost {...}."""
    blocks = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)
    cand = blocks[-1] if blocks else text[text.find("{"): text.rfind("}") + 1]
    return json.loads(cand)


def rel(run, path):
    return os.path.relpath(path, run).replace("\\", "/")


def slug(s):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", s).strip("_") or "x"
