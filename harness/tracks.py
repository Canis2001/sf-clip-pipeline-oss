"""Many objects moving at once, in one track format shared by reference-clip analysis and the harness.

Format "sfcp.tracks/1" (a superset of experimental/track/lift3d.py's scene3d.json, which loads as is):

  {"format": "sfcp.tracks/1", "fps": 24, "frames": 241,
   "objects": {"blue": {"shape": "ship", "size": 30, "pos": [[x, y, z], ...], "lost": [false, ...]}, ...},
   "camera": [{"pos": [...], "look_at": [...], "lens": 35}, ...]            # optional
   "cams": [[[3x3 or 4x4 camera matrix]], ...], "lens": 35, "W": 1280, "H": 720}   # scene3d.json extras, optional

Units are metres in scene axes (X right, Y forward, Z up). What you can do with it:

  load(path)                       read sfcp.tracks, a run's rough/trajectory.json or a scene3d.json
  to_paths(tr, every_s=0.25)       keys for a shot list ("paths": {name: {"type": "keys", ...}}), lost frames dropped
  formation(tr, leader, n, ...)    n followers on the leader's path: offset in the leader's frame, lag, jitter
  retime(tr, speed, start_s)       play faster/slower, or start later, without touching the shape of the paths
  merge(*trs)                      several clips' objects side by side (names made unique)
  min_distance(tr)                 closest approach of every pair (collision check before rendering)

CLI: python -m harness tracks import <scene3d.json|tracks.json> <clip.json> [--scene S1] [--every 0.25]
"""
import math

from .core import load_json, save_json
from .sketch import add, cross, mul, norm, sub


def z_up(p):
    """Camera-frame axes (x right, y up, -z ahead) -> the harness world (x right, y ahead, z up)."""
    return [p[0], -p[2], p[1]]


def load(path):
    d = load_json(path)
    if "objects" not in d and "actors" in d:  # older rough/trajectory.json: actors {name: [[x,y,z]...]}
        d["objects"] = {n: {"shape": "ship", "pos": p} for n, p in d["actors"].items()}
    objs = d["objects"]
    if "cams" in d and d.get("axes") != "z_up":  # lift3d's scene3d.json: camera-at-frame-0 axes (y up, looking down -z)
        for o in objs.values():
            o["pos"] = [z_up(p) for p in o["pos"]]
    n = max(len(o["pos"]) for o in objs.values())
    return {"format": "sfcp.tracks/1", "fps": d.get("fps", 24), "frames": d.get("frames", n), "objects": objs,
            **({"axes": "z_up"} if "cams" in d else {}),
            **({"camera": d["camera"]} if "camera" in d else {}),
            **{k: d[k] for k in ("cams", "lens", "W", "H", "sensor") if k in d}}


def to_paths(tr, every_s=0.25, names=None):
    fps, out = tr["fps"], {}
    step = max(1, int(round(every_s * fps)))
    for name, o in tr["objects"].items():
        if names and name not in names:
            continue
        lost = o.get("lost") or [False] * len(o["pos"])
        idx = [i for i in range(0, len(o["pos"]), step) if not lost[i]]
        if idx and idx[-1] != len(o["pos"]) - 1 and not lost[-1]:
            idx.append(len(o["pos"]) - 1)
        out[name] = {"type": "keys", "keys": [[round(i / fps, 4), [round(v, 3) for v in o["pos"][i]]] for i in idx]}
    return out


def actors(tr, defaults=None):
    """Shot list actors for every object (shape and size kept)."""
    d = defaults or {}
    return {n: {"shape": o.get("shape", "ship"), "size": o.get("size", d.get("size", 20)),
                **({"pos": o["pos"][0]} if o.get("shape") == "planet" else {})} for n, o in tr["objects"].items()}


def _heading(pos, i, k=3):
    a, b = pos[max(0, i - k)], pos[min(len(pos) - 1, i + k)]
    return norm(sub(b, a))


def formation(tr, leader, n, offset=(-40.0, -60.0, 0.0), spread=(80.0, -30.0, 10.0), lag_s=0.3, jitter=0.0,
              prefix=None, seed=1):
    """Add n followers behind the leader: follower k sits at offset + k*spread (side, back, up, metres, in the
    leader's own frame, sides alternating), lag_s*k seconds behind it on the path. Parallel paths, one source."""
    import random
    rnd = random.Random(seed)
    lp = tr["objects"][leader]["pos"]
    fps, N = tr["fps"], len(lp)
    out = dict(tr["objects"])
    for k in range(1, n + 1):
        sgn = 1 if k % 2 else -1
        o = [offset[0] * sgn + spread[0] * ((k + 1) // 2) * sgn, offset[1] + spread[1] * k, offset[2] + spread[2] * k]
        lag = int(round(lag_s * k * fps))
        ph = rnd.random() * 6.28
        pos = []
        for i in range(N):
            j = max(0, i - lag)
            f = _heading(lp, j)
            side = norm(cross(f, [0, 0, 1]))
            up = cross(side, f)
            p = add(lp[j], add(add(mul(side, o[0]), mul(f, o[1])), mul(up, o[2])))
            if jitter:
                p = add(p, mul([math.sin(i / fps * 1.3 + ph), math.cos(i / fps * 1.1 + ph), math.sin(i / fps * 0.7 + ph)], jitter))
            pos.append([round(v, 3) for v in p])
        src = tr["objects"][leader]
        out[f"{prefix or leader + '_w'}{k}"] = {"shape": src.get("shape", "ship"), "size": src.get("size", 20) * 0.8, "pos": pos}
    return {**tr, "objects": out}


def retime(tr, speed=1.0, start_s=0.0):
    fps = tr["fps"]
    out = {}
    for n, o in tr["objects"].items():
        P = o["pos"]
        N = int(math.ceil((len(P) - 1) / speed)) + 1 + int(round(start_s * fps))
        new = []
        for i in range(N):
            u = max(0.0, (i - start_s * fps) * speed)
            a = min(len(P) - 1, int(u))
            b = min(len(P) - 1, a + 1)
            w = u - a
            new.append([round(P[a][k] * (1 - w) + P[b][k] * w, 3) for k in range(3)])
        out[n] = {**{k: v for k, v in o.items() if k != "lost"}, "pos": new}
    return {**tr, "objects": out, "frames": max(len(o["pos"]) for o in out.values())}


def merge(*trs):
    objs = {}
    for i, tr in enumerate(trs):
        for n, o in tr["objects"].items():
            objs[n if n not in objs else f"{n}_{i}"] = o
    return {"format": "sfcp.tracks/1", "fps": trs[0]["fps"], "frames": max(len(o["pos"]) for o in objs.values()), "objects": objs}


def min_distance(tr):
    names = list(tr["objects"])
    out = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            A, B = tr["objects"][a]["pos"], tr["objects"][b]["pos"]
            d, f = min((math.dist(A[k], B[k]), k) for k in range(min(len(A), len(B))))
            out.append({"a": a, "b": b, "min_m": round(d, 2), "frame": f})
    return sorted(out, key=lambda r: r["min_m"])


def import_into_clip(clip, tr, scene=None, every_s=0.25):
    """Put the tracks' objects and paths into a clip's scene (the first, or the one with that id)."""
    sc = next((s for s in clip["scenes"] if s.get("id") == scene), clip["scenes"][0]) if scene else clip["scenes"][0]
    sl = sc["shotlist"]
    sl.setdefault("actors", {}).update(actors(tr))
    sl.setdefault("paths", {}).update({n: p for n, p in to_paths(tr, every_s).items() if tr["objects"][n].get("shape") != "planet"})
    dur = sl["duration_s"] = round((tr["frames"] - 1) / tr["fps"], 3)
    sl["fire"] = [f for f in sl.get("fire", []) if f["t"] <= dur and f.get("from") in sl["actors"] and f.get("to") in sl["actors"]]
    if isinstance(sl.get("shots"), list):
        sl["shots"] = [dict(sh, end=min(sh["end"], dur)) for sh in sl["shots"] if sh["start"] < dur]
        if sl["shots"]:
            sl["shots"][-1]["end"] = dur
    return clip


def save(path, tr):
    save_json(path, tr)
