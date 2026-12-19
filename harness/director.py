"""OpenClaw designs each scene's shot; the harness applies only the parts it can check.

Every round, before decompose: a brief per scene (what the reference cut shows in numbers, what our last render
measured, the gaps compare found, the current camera rig and actors) goes to the OpenClaw director agent, which
answers JSON with a design per scene:

    {"S1": {"camera": {"target": "blue", "with": [], "fit": 0.55, "angle": "front_quarter", "swing_deg": 25,
                       "shake": 0.4},
            "planet_size": 1.8, "why": "..."}}

look/director.json keeps the brief, the raw answer and the parsed design. decompose applies it to the scene's camera
rig (allowed keys only, values clamped) and the planet size, before pacing and baking, so the usual checks (ships in
frame, occlusion, compare) still run on the result.

    python -m harness.director <run> [--dry]     (--dry: write the brief only)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

from .core import load_json

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CAM_KEYS = {"target": str, "with": list, "fit": (0.05, 0.95), "angle": str, "swing_deg": (-120, 120),
            "shake": (0, 1.5), "lens": (12, 200), "offset": "vec3"}
from .camera import ANGLES as _A
ANGLES = tuple(_A)  # the angles the camera solver knows

WHAT = {"subject": "share of the frame the main ships cover", "fill": "share of the frame with anything bright",
        "image_motion": "how fast the picture moves", "flashes_per_10s": "weapon hits / explosions per 10 s",
        "flash_area": "size of each flash", "activity": "how much changes frame to frame", "shot_s": "shot length s"}


def brief(run):
    clip = load_json(os.path.join(run, "clip.json"))
    tg = load_json(os.path.join(run, "reference", "targets.json"))
    cmp_ = load_json(os.path.join(run, "compare.json")) if os.path.isfile(os.path.join(run, "compare.json")) else {}
    gaps = [s for s in cmp_.get("shortfalls", [])]
    scenes = []
    for i, sc in enumerate(clip["scenes"]):
        sid = sc["id"]
        sl = sc["shotlist"]
        acts = {a: {"shape": v.get("shape", "ship"), "size_m": v.get("size")} for a, v in sl["actors"].items()}
        scenes.append({"scene": sid, "what_happens": sc.get("summary") or sl.get("title"), "duration_s": sl.get("duration_s"),
                       "reference_cut": tg.get(str(i + 1)), "camera_rig": sl.get("cameras"), "actors": acts,
                       "gaps_in_this_cut": [g for g in gaps if g.get("cut") == i + 1]})
    head = (
        "You are the director of a short original space battle clip (fleet gun battle near a planet). "
        "Our render is measured against a reference clip cut by cut. The person's verdict on the last round: "
        "\"no impact / 迫力がない\": ships small and far, planet small, nothing fills the frame. "
        "Design each scene's shot so it hits like the reference: big close ships (a hero ship can fill a third of the "
        "frame or more, others may leave the frame), the planet large behind them, camera moving with intent. "
        "Keep the story (who fires at whom) as it is.\n\n"
        "Numbers per reference cut: " + json.dumps(WHAT) + "\n\n"
        "Camera rig fields you may set (the harness solves the per-frame camera): target (actor the camera follows), "
        "with (other actors kept in frame; [] = only the target), fit (0.05-0.95, how much of the frame the kept "
        f"actors fill), angle (one of {', '.join(ANGLES)}), swing_deg (arc around the target over the shot), shake "
        "(0-1.5), offset ([side, ahead(+)/behind(-), up] in multiples of the target's size, each -8..8; overrides angle; "
        "e.g. [1.2,-1.5,0.4] = close over-the-shoulder chase). planet_size multiplies the planet's radius (0.5-4).\n\n"
        "Answer with ONE JSON object only, no prose: {\"<scene id>\": {\"camera\": {...}, \"planet_size\": x, "
        "\"why\": \"one sentence\"}, ...} for every scene.\n\nScenes:\n")
    return head + json.dumps(scenes, ensure_ascii=False, indent=1)


def ask_openclaw(text, timeout=600):
    exe = shutil.which("openclaw")
    if not exe:
        raise RuntimeError("openclaw CLI not on PATH")
    # the OpenClaw app runs sandboxed as another Windows user: it reads files under C:/Users/Public only
    d = os.path.join(os.environ.get("PUBLIC", tempfile.gettempdir()), "sfcp_director")
    os.makedirs(d, exist_ok=True)
    mf = os.path.join(d, "brief.txt")
    open(mf, "w", encoding="utf-8").write(text)
    if os.name == "nt":
        subprocess.run(["icacls", d, "/grant", "*S-1-5-32-545:(OI)(CI)R", "/T", "/Q"], capture_output=True,
                       creationflags=NOWIN)  # Users: read
    r = subprocess.run([exe, "agent", "--agent", "main", "--session-key", "agent:main:sfcp-director",
                        "--thinking", "medium", "--timeout", str(timeout), "--message-file", mf],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout + 60,
                       creationflags=NOWIN)
    return (r.stdout or "") + ("\n" + r.stderr if r.returncode else "")


def parse(answer):
    m = re.search(r"\{.*\}", answer, re.S)
    if not m:
        return {}
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return {}


def clean(design, actors):
    out = {}
    for sid, d in design.items():
        if not isinstance(d, dict):
            continue
        cam = {}
        for k, v in (d.get("camera") or {}).items():
            rule = CAM_KEYS.get(k)
            if rule is None:
                continue
            if rule is str:
                if k == "target" and v not in actors.get(sid, ()):
                    continue
                if k == "angle" and v not in ANGLES:
                    continue
                cam[k] = v
            elif rule is list:
                cam[k] = [a for a in v if a in actors.get(sid, ())] if isinstance(v, list) else []
            elif rule == "vec3":
                if isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) for x in v):
                    cam[k] = [max(-8.0, min(8.0, float(x))) for x in v]
            elif isinstance(v, (int, float)):
                cam[k] = max(rule[0], min(rule[1], float(v)))
        ps = d.get("planet_size")
        out[sid] = {"camera": cam, "planet_size": max(0.5, min(4.0, float(ps))) if isinstance(ps, (int, float)) else 1.0,
                    "why": str(d.get("why", ""))[:300]}
    return out


def apply(sl, design):
    """Apply one scene's design to its shotlist (before pacing / baking). Returns notes."""
    if not design:
        return []
    notes = []
    cams = sl.get("cameras") or {}
    for name, c in cams.items():
        if c.get("type") in ("follow", "over_shoulder"):
            c.update(design["camera"])
            c["directed"] = True  # harness.pace may bring these ships closer, never push them back
            notes.append(f"camera {name}: {design['camera']}")
    k = design.get("planet_size", 1.0)
    if k != 1.0:
        for a, v in sl["actors"].items():
            if v.get("shape") == "planet":
                # the action happens around the origin: the planet may grow until its surface is 15% of the way
                # from its centre to the origin, never over the ships and cameras
                import math
                d = math.dist(v.get("pos") or [0, 0, 0], [0, 0, 0])
                kk = min(k, 0.85 * d / max(float(v.get("size", 1000)) / 2, 1.0)) if d else k
                v["size"] = round(float(v.get("size", 1000)) * kk, 1)
                notes.append(f"{a} size x{kk:.2f}" + (f" (asked x{k}, capped: it would swallow the scene)" if kk < k else ""))
    if design.get("why"):
        notes.append("why: " + design["why"])
    return notes


def load(run):
    p = os.path.join(run, "look", "director.json")
    return load_json(p).get("design", {}) if os.path.isfile(p) else {}


def run_director(run, dry=False):
    text = brief(run)
    os.makedirs(os.path.join(run, "look"), exist_ok=True)
    rec = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "brief": text}
    if not dry:
        ans = ask_openclaw(text)
        rec["answer"] = ans
        clip = load_json(os.path.join(run, "clip.json"))
        actors = {sc["id"]: set(sc["shotlist"]["actors"]) for sc in clip["scenes"]}
        rec["design"] = clean(parse(ans), actors)
    json.dump(rec, open(os.path.join(run, "look", "director.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return rec


if __name__ == "__main__":
    r = run_director(sys.argv[1], dry="--dry" in sys.argv)
    print(json.dumps(r.get("design", {}), ensure_ascii=False, indent=1) if "design" in r else r["brief"][:3000])
    if "design" in r and not r["design"]:
        print("NO DESIGN parsed; answer was:\n", r.get("answer", "")[-2000:])
