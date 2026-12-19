"""Occlusion: what the edit-layer sprites (and the frame edge) will hide, so the 3D render can leave it out.

docs/PRODUCTION_PLAN.ja.md section 5. Per frame and per ship:
  1. the ship's bounding sphere (centre on its path, radius size/2) projected with the shot camera
     (sketch.project, the one transform the whole harness uses) -> a circle on screen;
  2. the opaque core of every "over" sprite alive at that frame (comp_recipe overlay_fx: track of hit point,
     sprite size; core radius and the part of its life when it is opaque from resource_profiles.occluders);
  3. hidden when the circle, grown by 2 px plus its on-screen motion that frame (motion blur), lies inside one
     core, or when it is outside the frame or behind the camera.
Runs are shrunk by one frame at each end (no popping at the edges) and dropped under 3 frames. Always on the safe
side: when in doubt the ship is drawn.

Output work/<S>/occlusion.json: hidden, all_ships_hidden, partial (cover >= 0.5), state_switch_windows, savings.
Render jobs get args.hide / args.skip_frames (and --hide / --skip-frames on the command line).
"""
import json
import math
import os

ANCHOR_Y = {"explosion": 0.62, "smoke": 0.62, "impact": 0.5}  # as harness/merge.py: hit point's height in the sprite
DEFAULT_OCCLUDERS = {"explosion": {"core": 0.55, "life": [0.12, 0.70]}, "smoke": {"core": 0.45, "life": [0.10, 0.85]}}
HERE = os.path.dirname(os.path.abspath(__file__))


def occluders():
    p = os.path.join(HERE, "..", "config", "resource_profiles.json")
    try:
        t = json.load(open(p, encoding="utf-8")).get("occluders", {})
        return {k: v for k, v in t.items() if not k.startswith("_")} or DEFAULT_OCCLUDERS
    except Exception:
        return DEFAULT_OCCLUDERS


def _track_at(tr, t):
    if not tr:
        return None
    if t <= tr[0][0]:
        return tr[0][1:3]
    for a, b in zip(tr, tr[1:]):
        if a[0] <= t <= b[0]:
            k = (t - a[0]) / max(b[0] - a[0], 1e-6)
            return [a[i] + (b[i] - a[i]) * k for i in (1, 2)]
    return tr[-1][1:3]


def cores_at(events, t, W, H, table):
    """Opaque discs (cx, cy, r) in pixels of the sprites alive and opaque at time t."""
    out = []
    for e in events:
        c = table.get(e.get("type"))
        if not c or e.get("blend") != "over":
            continue
        u = (t - e["t"]) / max(e["dur"], 1e-6)
        if not (c["life"][0] <= u <= c["life"][1]):
            continue
        p = _track_at(e.get("track"), t) or [e["x"], e["y"]]
        px = e["size"] * W  # sprite edge in px (merge.py scales the square sprite to size x W)
        cx, cy = p[0] * W, p[1] * H + px * (0.5 - ANCHOR_Y.get(e["type"], 0.5))
        out.append((cx, cy, c["core"] * px / 2))
    return out


def ships_of(sl):
    return [a for a, v in sl["actors"].items() if v.get("shape", "ship") != "planet"]


def compute(sl, events, n, fps, W, H, margin_px=2.0, min_run=3, table=None, sec_per_frame=0.9):
    from .sketch import Motion, project
    table = table or occluders()
    m = Motion(sl)
    ships = ships_of(sl)
    shots = sl.get("shots") or []
    hidden = {a: [] for a in ships}
    partial = {a: [] for a in ships}
    prev = {}
    for f in range(1, n + 1):
        t = (f - 1) / fps
        sh = next((s for s in shots if s["start"] <= t < s["end"]), shots[-1] if shots else None)
        if sh is None:
            break
        cp, la, lens = m.camera(sh, t)
        cores = cores_at(events, t, W, H, table)
        for a in ships:
            q = project(cp, la, lens, m.pos(a, t), W, H)
            if q is None:  # behind the camera
                hidden[a].append(f)
                continue
            x, y, z, fp = q
            r = float(sl["actors"][a].get("size", 30)) / 2 * fp / max(z, 1e-3)
            mv = math.hypot(x - prev[a][0], y - prev[a][1]) if a in prev else 0.0
            prev[a] = (x, y)
            R = r + margin_px + mv
            if x + R < 0 or x - R > W or y + R < 0 or y - R > H:  # outside the frame
                hidden[a].append(f)
                continue
            best = 0.0
            for cx, cy, cr in cores:
                d = math.hypot(x - cx, y - cy)
                if d + R <= cr:
                    best = 1.0
                    break
                if cr > 0 and d < cr + R:  # share of the circle's diameter inside the core (cheap, conservative)
                    best = max(best, max(0.0, min(1.0, (cr - (d - R)) / (2 * R))))
            if best >= 1.0:
                hidden[a].append(f)
            elif best >= 0.5:
                partial[a].append((f, best))
    hid = {a: _runs(fs, min_run) for a, fs in hidden.items()}
    all_h = _runs(sorted(set.intersection(*[set(_expand(r)) for r in hid.values()])) if hid else [], min_run, shrink=False)
    part = {}
    for a, fc in partial.items():
        rs = _runs([f for f, _ in fc], min_run)
        if rs:
            cov = dict(fc)
            part[a] = [[x, y, round(min(cov[k] for k in range(x, y + 1) if k in cov), 2)] for x, y in rs]
    hf = sum(len(_expand(r)) for r in hid.values())
    saved = sec_per_frame * hf / max(1, len(ships))  # a hidden ship is about its share of the frame's render
    return {"version": 1, "res": [W, H], "hidden": {a: r for a, r in hid.items() if r},
            "all_ships_hidden": all_h, "partial": part,
            "state_switch_windows": {a: r for a, r in hid.items() if r},
            "savings": {"frames_skipped": 0, "actor_frames_hidden": hf, "seconds_saved": round(saved, 1)}}


def _expand(runs):
    return [f for a, b in runs for f in range(a, b + 1)]


def _runs(fs, min_run, shrink=True):
    out = []
    for f in sorted(set(fs)):
        if out and f == out[-1][1] + 1:
            out[-1][1] = f
        else:
            out.append([f, f])
    if shrink:
        out = [[a + 1, b - 1] for a, b in out]
    return [[a, b] for a, b in out if b - a + 1 >= min_run]


def arg_string(runs_by_actor):
    """{"blue": [[47, 68]]} -> "blue:47-68" (the render command line form)."""
    return ";".join(f"{a}:" + ",".join(f"{x}-{y}" for x, y in rs) for a, rs in runs_by_actor.items() if rs) or "-"


def note(sid, occ, n):
    s = occ["savings"]
    if not s["actor_frames_hidden"]:
        return None
    return (f"occlusion {sid}: {s['actor_frames_hidden']} ship-frames hidden (explosion cores, off-frame) not rendered, "
            f"~{s['seconds_saved']} s of render saved; all ships hidden in {len(_expand(occ['all_ships_hidden']))}/{n} frames")


def write(run, sid):
    """The scene.occlusion job: recompute from the scene's shot list and comp_recipe, write work/<S>/occlusion.json."""
    from .core import load_json, save_json
    plan = load_json(os.path.join(run, "scene_plan.json"))
    rec = load_json(os.path.join(run, "comp_recipe.json"))
    fps = plan["fps"]
    W, H = plan["render_res"]
    sl = load_json(os.path.join(run, "scenes", sid, "shotlist.json"))
    sc = next(s for s in rec["scenes"] if s["id"] == sid)
    occ = compute(sl, sc.get("overlay_fx", []), sc["frames"], fps, W, H)
    occ["scene"] = sid
    save_json(os.path.join(run, "work", sid, "occlusion.json"), occ)
    return occ


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.join(HERE, ".."))
    from harness.occlusion import write as _w
    o = _w(sys.argv[1], sys.argv[2])
    print("OCCLUSION", sys.argv[2], json.dumps(o["savings"]))
