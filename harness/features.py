"""Features of a reference video, written by an agent after looking at it -> clip.json the harness can finish.

features.json (the agent fills it; the harness never needs to see the reference again):
  {"title": "...", "summary": "...", "style_pack": "cel",
   "actors": {"blue": {"shape": "ship", "size": 30, "color": [0.2, 0.45, 1.0], "role": "hero"}, ...},
   "cuts": [{"cut": 1, "start": 0.0, "end": 2.4, "summary": "...",
             "motion": "pursuit | pass | cross | orbit | formation | still",   # when there are no tracks
             "attacker": "yellow", "target": "blue", "with": [...],
             "camera": "match | over_shoulder | follow | side | front | orbit | fixed",
             "tracks": "reference/cut01/tracks.json",                         # optional, from video_track
             "events": [{"t": 1.2, "type": "fire", "from": "yellow", "to": "blue"}],
             "fx": ["beam", "explosion"], "telop": "...", "state": {"blue": "damaged"}}],
   "finish": [...]}                                                          # telops / cut-ins / effects

Each reference cut becomes one scene (its own small world), so the cuts keep the reference's rhythm. "camera":
"match" reuses the reference camera's rotation and lens from the tracks; everything else uses harness/camera.py.
Designs stay original: features carry motion, timing and staging, never a copied look.
"""
import math
import os

from .core import load_json, save_json

MOTIONS = ("pursuit", "pass", "cross", "orbit", "formation", "still")


def _keys(fn, dur, step=0.25):
    n = max(1, int(math.ceil(dur / step)))
    return {"type": "keys", "keys": [[round(min(dur, i * step), 3), [round(v, 3) for v in fn(min(dur, i * step))]] for i in range(n + 1)]}


def motion_paths(kind, dur, att, tgt, others=(), speed=120.0):
    """Default staging for a cut without tracks."""
    P = {}
    if kind == "pass":
        P[tgt] = _keys(lambda t: [12, -speed * dur / 2 + speed * t, 0], dur)
        if att:
            P[att] = _keys(lambda t: [-12, speed * dur / 2 - speed * t, 18], dur)
    elif kind == "cross":
        P[tgt] = _keys(lambda t: [-speed * dur / 2 + speed * t, 0, 0], dur)
        if att:
            P[att] = _keys(lambda t: [0, -speed * dur / 2 + speed * t, 25], dur)
    elif kind == "orbit":
        P[tgt] = _keys(lambda t: [200 * math.cos(t * 0.6), 200 * math.sin(t * 0.6), 0], dur)
        if att:
            P[att] = _keys(lambda t: [260 * math.cos(t * 0.6 - 0.5), 260 * math.sin(t * 0.6 - 0.5), 30], dur)
    elif kind == "still":
        P[tgt] = _keys(lambda t: [0, 8 * t, 0], dur)
        if att:  # the enemy stays out in front (a detail shot fires at it), never on top of the target
            P[att] = _keys(lambda t: [2600, 2600 + 8 * t, 500], dur)  # ~45 deg off the bow: the turret has to slew
    else:  # pursuit / formation: the target weaves ahead, the attacker follows its path
        weave = lambda t: [80 * math.sin(t * 0.9), speed * t, 25 * math.sin(t * 1.6)]
        P[tgt] = _keys(weave, dur)
        if att:
            P[att] = {"type": "pursuit", "target": tgt, "lag_s": 0.9, "offset": [0, -30, 12]}
    for k, o in enumerate(others):
        P[o] = {"type": "pursuit", "target": tgt, "lag_s": 0.4 + 0.2 * k, "offset": [(-1) ** k * 60 * (k // 2 + 1), -20 * k, 8 * k]}
    return P


FORMATIONS = {  # member k (1..n-1) -> offset from the leader in leader sizes: [side, along travel, up]
    "line": lambda k: [(-1) ** k * 2.2 * ((k + 1) // 2), -0.4 * ((k + 1) // 2), 0.15 * k],      # line abreast
    "column": lambda k: [0.25 * (-1) ** k, -2.6 * k, 0.2 * k],                                # line ahead
    "wedge": lambda k: [(-1) ** k * 1.8 * ((k + 1) // 2), -1.6 * ((k + 1) // 2), 0.1 * k],    # V behind the leader
    "echelon": lambda k: [1.6 * k, -1.4 * k, 0.1 * k],
}


def fleets(acts):
    """{"yellow": {"fleet": 5, "formation": "line"}} -> members yellow, yellow2..yellow5. Returns {leader: [members]}
    and adds the members to `acts` (same shape and size as the leader; merge gives them the leader's hull)."""
    out = {}
    for a, v in list(acts.items()):
        n = int(v.get("fleet", 1) or 1)
        out[a] = [a] + [f"{a}{k + 1}" for k in range(1, n)]
        for m in out[a][1:]:
            acts.setdefault(m, {k: v[k] for k in ("shape", "size", "color", "bank") if k in v})
    return out


def member_paths(fl, acts, leaders):
    """Members fly in formation with their leader (rigid offset, no lag), whatever the leader does."""
    P = {}
    for lead in leaders:
        ms = fl.get(lead, [lead])
        kind = acts.get(lead, {}).get("formation", "line")
        s = float(acts.get(lead, {}).get("size", 30)) * float(acts.get(lead, {}).get("spacing", 1.0))
        for k, m in enumerate(ms[1:], start=1):
            o = FORMATIONS.get(kind, FORMATIONS["line"])(k)
            P[m] = {"type": "pursuit", "target": lead, "lag_s": 0.0, "offset": [round(o[0] * s, 1), round(o[1] * s, 1), round(o[2] * s, 1)],
                    "formation": True}
    return P


def volley(e, fl, t0, stagger=0.07):
    """One volley event -> a shot from every ship of the firing fleet, at the ships of the target fleet in turn."""
    src, dst = fl.get(e["from"], [e["from"]]), fl.get(e["to"], [e["to"]])
    out = []
    for k, a in enumerate(src):
        out.append({"t": round(t0 + stagger * k, 3), "from": a, "to": dst[k % len(dst)]})
    return out


def _match_camera(tr, fps_out):
    """Reference camera (rotation per frame at the origin + lens) -> baked frames."""
    from .tracks import z_up
    cams, lens = tr.get("cams") or [], tr.get("lens", 35)
    frames = []
    for f, M in enumerate(cams):
        fwd = z_up([-M[0][2], -M[1][2], -M[2][2]])  # the camera looks down its own -Z (third column of its rotation)
        frames.append({"f": f, "pos": [0.0, 0.0, 0.0], "look_at": [round(v * 100, 4) for v in fwd], "lens": round(lens, 2)})
    return {"type": "baked", "frames": frames, "from": "match"} if frames else None


def place_planet(sl, want, w=1920, h=1080):
    """Composition from the storyboard: put each planet where the reference shows it, on screen. The planet is scenery
    that does not move, so it can sit anywhere: along the camera ray through the wanted screen point (the middle of
    the cut), at the distance where its disc is `diameter_w` of the frame width."""
    from .sketch import Motion
    m = Motion(sl)
    t = sl["duration_s"] / 2
    cp, la, lens = m.camera(sl["shots"][0], t)
    f = [la[i] - cp[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in f)) or 1.0
    f = [v / n for v in f]
    r = [f[1], -f[0], 0.0]
    rn = math.sqrt(r[0] ** 2 + r[1] ** 2) or 1.0
    r = [v / rn for v in r]
    u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
    half = 18.0 / lens  # tan of half the horizontal view (36 mm sensor)
    x = (want["centre"][0] - 0.5) * 2 * half
    y = -(want["centre"][1] - 0.5) * 2 * half * h / w
    d = [f[i] + x * r[i] + y * u[i] for i in range(3)]
    for a, v in sl["actors"].items():
        if v.get("shape") != "planet":
            continue
        dw = want.get("diameter_w", 0.5)
        dw = sum(dw) / len(dw) if isinstance(dw, list) else dw
        dist = float(v.get("size", 2400)) / (dw * 2 * half)  # disc width / view width at that depth
        v["pos"] = [round(cp[i] + d[i] * dist, 1) for i in range(3)]
        sl["paths"].pop(a, None)


def to_clip(features, run, fps=24, res=(1920, 1080)):
    acts = dict(features.get("actors", {}))
    fl = fleets(acts)
    scenes = []
    for c in features["cuts"]:
        dur = round(max(0.25, c["end"] - c["start"]), 3)  # a reference flash cut of half a second stays half a second
        tgt = c.get("target") or next((a for a, v in acts.items() if v.get("shape", "ship") == "ship"), None)
        att = c.get("attacker")
        others = [a for a in c.get("with", []) if a not in (tgt, att)]
        used = [a for a in [tgt, att, *others] if a]
        used += [m for a in list(used) for m in fl.get(a, [a])[1:] if m not in used]  # a fleet comes with its leader
        actors = {a: {k: v for k, v in acts.get(a, {"shape": "ship", "size": 30}).items() if k in ("shape", "size", "color", "bank")}
                  for a in used}
        for a, v in acts.items():  # planets and other scenery appear in every cut
            if v.get("shape") == "planet" and not c.get("no_planet"):
                actors[a] = {k: v[k] for k in ("shape", "size", "color", "pos") if k in v}
                actors[a].setdefault("pos", [900, 2600, -500])
        cam_kind = c.get("camera", "follow")
        sl = {"duration_s": dur, "actors": actors, "paths": {}, "fire": []}
        if c.get("tracks"):
            from .tracks import actors as tr_actors, load, to_paths
            tr = load(os.path.join(run, c["tracks"]))
            sl["actors"].update({n: v for n, v in tr_actors(tr).items() if n not in sl["actors"]})
            sl["paths"].update(to_paths(tr))
            sl["duration_s"] = dur = round((tr["frames"] - 1) / tr["fps"], 3)
        else:
            sl["paths"].update(motion_paths(c.get("motion", "pursuit"), dur, att, tgt, others))
            sl["paths"].update(member_paths(fl, acts, [a for a in (tgt, att, *others) if a]))
        for e in c.get("events", []):
            if e.get("type") == "volley" and e.get("from") in sl["actors"] and e.get("to") in sl["actors"]:
                t0 = max(0.0, min(dur, e["t"] - c["start"] if e["t"] >= c["start"] else e["t"]))
                sl["fire"] += [f for f in volley(e, fl, t0) if f["t"] < dur]
            elif e.get("type", "fire") == "fire" and e.get("from") in sl["actors"] and e.get("to") in sl["actors"]:
                sl["fire"].append({"t": round(max(0.0, min(dur, e["t"] - c["start"] if e["t"] >= c["start"] else e["t"])), 3),
                                   "from": e["from"], "to": e["to"]})
        # wide shots frame every ship of both fleets; close shots (over_shoulder, side, front) keep the leaders
        wide = [a for a in (att, *others) if a] + [m for a in (tgt, att) if a for m in fl.get(a, [a])[1:]]
        cam = None
        if cam_kind == "match" and c.get("tracks"):
            cam = _match_camera(tr, fps)
        if cam is None:
            if cam_kind == "detail":  # extreme close-up on the target's fore main turret
                cam = {"type": "detail", "target": tgt, "lens": c.get("lens", 35)}
                if c.get("point"):
                    cam["point"] = c["point"]
                if c.get("offset"):
                    cam["offset"] = c["offset"]
            elif cam_kind == "over_shoulder" and att:
                cam = {"type": "over_shoulder", "attacker": att, "target": tgt}
            elif cam_kind == "orbit":
                cam = {"type": "orbit", "target": tgt, "radius": 6 * float(actors[tgt].get("size", 30)), "height": 40,
                       "start_deg": 200, "deg_per_s": 15, "lens": 30}
            elif cam_kind == "fixed":
                keep = [a for a in c["with"] if a in actors] if "with" in c else wide  # a named list means exactly these, not the whole fleet
                cam = {"type": "follow", "target": tgt, "with": keep, "offset": c.get("offset", [3, -8, 1.5]),
                       "smooth_s": c.get("smooth_s", 3.0)}  # a nearly locked-off camera that still keeps the ships in frame
                if c.get("fit"):
                    cam["fit"] = c["fit"]
                if c.get("lens"):
                    cam["lens"] = c["lens"]  # a number pins the lens (no pull-back to fit the whole fleet): size on screen is then set by it
            else:  # follow / side / front: the follow camera at one of camera.ANGLES
                angle = {"side": "side_low", "front": "front_quarter"}.get(cam_kind, c.get("angle", "behind"))
                cam = {"type": "follow", "target": tgt, "angle": angle,
                       "with": wide if cam_kind == "follow" else [a for a in (att, *others) if a]}
                if "with" in c:  # the storyboard names who must be in frame (a medium shot holds only these)
                    cam["with"] = [a for a in c["with"] if a in actors]
                if c.get("offset"):
                    cam["offset"] = c["offset"]
        sl["cameras"] = {"camera1": cam}  # one moving camera per reference cut; the switch table picks it
        sl["shots"] = [{"name": c.get("summary", f"cut {c['cut']}")[:40], "start": 0, "end": dur, "camera": "camera1"}]
        if c.get("planet_screen"):
            sl["planet_screen"] = c["planet_screen"]  # applied in harness/world.py once the layout is in metres
        roles = {a: acts.get(a, {}).get("role", "hero" if a == tgt else "support") for a in used}
        scenes.append({"id": f"S{c['cut']}", "summary": c.get("summary", ""), "shotlist": sl, "roles": roles,
                       "states": {a: s for a, s in c.get("state", {}).items() if a in sl["actors"]},
                       "fx": [f for f in c.get("fx", []) if f], "engine": "eevee", "transition": c.get("transition", "cut")})
    finish = list(features.get("finish", []))
    t = 0.0
    for c, sc in zip(features["cuts"], scenes):  # per-cut telops land on the final timeline
        if c.get("telop"):
            finish.append({"type": "telop", "t": round(t + 0.2, 2), "dur": min(2.5, sc["shotlist"]["duration_s"] - 0.3), "text": c["telop"]})
        t += sc["shotlist"]["duration_s"]
    clip = {"version": 1, "title": features.get("title", "from reference"), "prompt": features.get("summary", ""),
            "look": {"style_pack": features.get("style_pack", "cel")},
            "output": {"fps": fps, "resolution": list(res), "render_scale": 0.5, "upscale": features.get("upscale", 2)},
            "assets": features.get("assets", {}), "scenes": scenes, "finish": finish}
    return clip


def write(run, features):
    save_json(os.path.join(run, "features.json"), features)
    from .plan import validate_clip
    clip = to_clip(features, run)
    problems = validate_clip(clip)
    if problems:
        raise ValueError("; ".join(problems))
    save_json(os.path.join(run, "clip.json"), clip)
    return clip


def load(run):
    return load_json(os.path.join(run, "features.json"))
