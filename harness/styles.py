"""Two phases per prompt: first the trajectory + rough (what moves where, seen through which camera), then the look.

  rough phase  asset.base / asset.build / motion.block / scene.merge / rough.trajectory   (same for every look)
  style phase  scene.fx / render.* / comp.scene / upscale / edit.timeline                 (one style pack)

The rough is reviewed and locked once (`harness lock <run>`); the style phase runs only after that. A change made
later (a trajectory, a planet's position) falls back to just that part: run.fingerprints notices which jobs' inputs
changed, recomputes that scene's rough and re-applies the same style pack to it; other scenes and the look settings
stay as they are. A style pack is a swappable bundle of look settings (shading, line, effect
colours, engine, upscale, an optional AI finishing pass). `harness restyle <run> <pack>` makes a sibling run that
reuses the locked rough as is and only renders the new look, so one motion can be tried in several looks.

Packs: built-in ones below, plus the person's own in the library (kind "style_pack", `harness style add <file>`).
Names describe the look, never an existing work.
"""
import hashlib
import json
import os
import shutil

from .core import load_json, save_json, slug

ROUGH_KINDS = ("asset.", "motion.", "scene.merge", "rough.")

BUILTIN = {
    "cel": {"name": "CGアニメ セル調", "engine": "eevee", "render_preset": "cel_final",
            "look": {"style": "anime", "line": 1.4}, "upscale": 2},
    "cel_bold": {"name": "太い線・2段影の劇場アニメ調", "engine": "eevee", "render_preset": "cel_final",
                 "look": {"style": "anime", "line": 2.2, "shade_steps": 2, "grain": 0.15,
                          "fx_colors": {"beam": {"core": "#ffffff", "glow": "#ff5a3c", "gain": 1.4}}}, "upscale": 2},
    "real": {"name": "写実（Cycles）", "engine": "cycles", "render_preset": "real_final", "look": {"style": "realistic"}, "upscale": 2},
    "mixed": {"name": "艦はセル調・惑星は写実", "engine": "eevee", "render_preset": "cel_final", "look": {"style": "mixed", "line": 1.4, "layered": True},
              "upscale": 2},
    "painted": {"name": "AI清書（主役だけNano Bananaで描き直し）", "engine": "eevee", "render_preset": "cel_final", "look": {"style": "anime", "line": 1.2},
                "ai_enhance": True,
                "ai_prompt": "Repaint as a finished key frame of an original space-opera anime. Keep every silhouette, "
                             "position and camera angle exactly; change only surface rendering."},
}


def packs():
    out = {k: {**v, "id": k, "source": "builtin"} for k, v in BUILTIN.items()}
    from . import workspace
    for it in workspace.search("", kind="style_pack", limit=200):
        try:
            d = load_json(workspace.path_of(it))
        except (OSError, IndexError, ValueError):
            continue
        k = d.get("id") or slug(it["name"])
        out[k] = {**d, "id": k, "source": "library"}
    return out


def get(pack_id):
    p = packs().get(pack_id)
    if not p:
        raise KeyError(f"no style pack '{pack_id}' (python -m harness style list)")
    return p


def add_pack(path):
    from . import workspace
    d = load_json(path)
    if not d.get("id") or not isinstance(d.get("look"), dict):
        raise ValueError("a style pack needs 'id' and a 'look' object")
    return workspace.add("style_pack", d["id"], data=d, tags=["style", d["id"]], note=d.get("name", ""))


def apply(clip, pack_id=None):
    """clip with the pack's look folded in (clip.look wins over the pack where both set a key)."""
    pid = pack_id or clip.get("look", {}).get("style_pack") or clip.get("style_pack") or "cel"
    p = get(pid)
    c = json.loads(json.dumps(clip))
    look = {**p.get("look", {}), **{k: v for k, v in c.get("look", {}).items() if k != "style_pack"}}
    look["style_pack"] = pid
    c["look"] = look
    if "upscale" in p:
        c["output"].setdefault("upscale", p["upscale"])
    for sc in c["scenes"]:
        if p.get("engine") and "engine" not in sc:
            sc["engine"] = p["engine"]
        if p.get("ai_enhance") and "ai_enhance" not in sc:
            sc["ai_enhance"] = True
    return c, p


def join_frames(run, job, tools=None, log=print):
    """Built-in job: the per-cut parts of a parallel render -> one frames/ folder (Blender numbers frames absolutely)."""
    out = os.path.join(run, job["outputs"][0])
    os.makedirs(out, exist_ok=True)
    n = 0
    for part in job["args"]["parts"]:
        src = os.path.join(run, part)
        for f in sorted(os.listdir(src)) if os.path.isdir(src) else []:
            if f.lower().endswith(".png"):
                dst = os.path.join(out, f)
                if os.path.exists(dst):
                    os.remove(dst)
                try:
                    os.link(os.path.join(src, f), dst)
                except OSError:
                    shutil.copy2(os.path.join(src, f), dst)
                n += 1
    return f"{n} frames from {len(job['args']['parts'])} parts"


def phase_of(kind):
    return "rough" if kind.startswith(ROUGH_KINDS) else "style"


# ---- rough: trajectory + lock -----------------------------------------------------------------------------------

def write_trajectory(run, job, tools=None, log=print):
    """Built-in job: sample every actor and camera per frame from the shot list -> trajectory.json + storyboard.svg."""
    from .sketch import Motion, storyboard_svg
    sl = load_json(os.path.join(run, job["args"]["shotlist"]))
    m = Motion(sl)
    fps, dur = sl.get("fps", 24), sl["duration_s"]
    n = int(round(dur * fps))
    objs = {a: {"shape": v.get("shape", "ship"), "size": v.get("size", 20), "pos": []} for a, v in sl["actors"].items()}
    cams = []
    shots = sl["shots"]
    for f in range(n + 1):
        t = f / fps
        for a in objs:
            objs[a]["pos"].append([round(v, 4) for v in m.pos(a, t)])
        sh = next((s for s in shots if s["start"] <= t < s["end"]), shots[-1])
        cp, la, lens = m.camera(sh, t)
        cams.append({"shot": sh.get("name", ""), "pos": [round(v, 4) for v in cp], "look_at": [round(v, 4) for v in la], "lens": lens})
    out = os.path.join(run, job["outputs"][0])
    save_json(out, {"format": "sfcp.tracks/1", "fps": fps, "frames": n + 1,
                    "units": "m, scene axes (X right, Y forward, Z up)", "objects": objs, "camera": cams})
    from .camera import report
    save_json(os.path.join(os.path.dirname(out), "framing.json"), report(sl))
    with open(os.path.join(os.path.dirname(out), "storyboard.svg"), "w", encoding="utf-8") as f:
        f.write(storyboard_svg(sl))
    return f"{n + 1} frames x {len(objs)} objects + camera (framing.json)"


def _scene_digests(run):
    out = {}
    plan = load_json(os.path.join(run, "scene_plan.json"))
    for sc in plan["scenes"]:
        with open(os.path.join(run, sc["shotlist"]), "rb") as f:
            out[sc["id"]] = hashlib.sha256(f.read()).hexdigest()[:16]
    return out


def lock(run, note=""):
    d = _scene_digests(run)
    save_json(os.path.join(run, "rough_lock.json"), {"scenes": d, "note": note})
    return ",".join(f"{k}:{v[:6]}" for k, v in d.items())


def changed_scenes(run):
    """Scenes whose shot list (trajectory, planet position, camera...) changed since the lock."""
    p = os.path.join(run, "rough_lock.json")
    if not os.path.exists(p):
        return []
    old = load_json(p).get("scenes", {})
    return [k for k, v in _scene_digests(run).items() if old.get(k) != v]


def check_lock(run):
    """None when the style phase may run, else the reason it may not. Only the first lock is a gate: a change made
    after it (a trajectory, a planet's position) just recomputes that scene, rough and look, with the same style pack
    (see run.fingerprints); nothing else is redone."""
    if not os.path.exists(os.path.join(run, "rough_lock.json")):
        return "the rough is not locked yet: check work/*/rough/storyboard.svg, then `python -m harness lock <run>`"
    return None


def restyle(run, pack_id, out=None, cfg_h=None):
    """Sibling run with another look: copies the clip and the locked rough's outputs, then only the look is rendered."""
    from .decompose import decompose
    from .core import load_config
    if check_lock(run):
        raise RuntimeError(check_lock(run))
    get(pack_id)
    out = out or os.path.abspath(run).rstrip("/\\") + f"@{slug(pack_id)}"
    clip = load_json(os.path.join(run, "clip.json"))
    clip.setdefault("look", {})["style_pack"] = pack_id
    os.makedirs(out, exist_ok=True)
    save_json(os.path.join(out, "clip.json"), clip)
    _, bundle, _ = decompose(out, clip, cfg_h or load_config()[1])
    state = {"jobs": {}}
    old = load_json(os.path.join(run, "run_state.json")) if os.path.exists(os.path.join(run, "run_state.json")) else {"jobs": {}}
    for j in bundle["jobs"]:
        if phase_of(j["kind"]) != "rough":
            continue
        for o in j["outputs"]:
            src, dst = os.path.join(run, o), os.path.join(out, o)
            if os.path.isdir(src):
                shutil.copytree(src, dst, dirs_exist_ok=True)
            elif os.path.exists(src):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
        if old["jobs"].get(j["id"], {}).get("status") == "done":
            state["jobs"][j["id"]] = {**old["jobs"][j["id"]], "note": f"reused from {os.path.basename(run)}"}
    rd = os.path.join(run, "work")
    for sid in os.listdir(rd) if os.path.isdir(rd) else []:
        src = os.path.join(rd, sid, "rough")
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(out, "work", sid, "rough"), dirs_exist_ok=True)
    save_json(os.path.join(out, "run_state.json"), state)
    shutil.copy2(os.path.join(run, "rough_lock.json"), os.path.join(out, "rough_lock.json"))
    return out
