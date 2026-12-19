"""Occlusion budget: what the edit-layer sprites will cover, so the 3D render can leave it out.

An explosion (or other opaque "over" sprite, harness/decompose.OVER) is laid over the finished picture in the edit
layer. Whatever sits inside its opaque core on those frames is never seen, so:
  - a ship whose whole silhouette is inside a core is switched off for those frames (no shading, no lines);
  - a frame whose picture is covered everywhere is not rendered at all (the composite repeats the frame before).
Both come out of the same numbers decompose already has: each sprite's track (hit point and the ship's size on
screen per moment) and its size. The plan goes to the render jobs as cull.json; the renders read it with --cull.
"""
import math

# share of the sprite's radius that is fully opaque, over the part of its life when it is (fx_sprites.py looks)
CORE = {"explosion": (0.34, 0.12, 0.78)}  # type: (core radius / sprite size, from, to as share of its duration)
ANCHOR_Y = {"explosion": 0.62, "smoke": 0.62, "impact": 0.5}  # as harness/merge.py: hit point's height in the sprite
MARGIN = 1.15  # the ship's disc is grown by this before testing (its silhouette is not a disc)


def _track_at(tr, t):
    """Hit point (x, y as shares of the frame) and the ship's size as a share of the width, at time t."""
    if not tr:
        return None
    if t <= tr[0][0]:
        return tr[0][1:4]
    for a, b in zip(tr, tr[1:]):
        if a[0] <= t <= b[0]:
            k = (t - a[0]) / max(b[0] - a[0], 1e-6)
            return [a[i] + (b[i] - a[i]) * k for i in (1, 2, 3)]
    return tr[-1][1:4]


def plan(events, n, fps, w=16, h=9, cover=0.97):
    """events: the scene's overlay_fx. Returns {"hide": {ship: [[f0, f1], ...]}, "skip": [[f0, f1], ...],
    "ship_frames": hidden ship-frames, "frames": skipped frames}. Frames are 1-based like Blender's."""
    hide, skip = {}, []
    aspect = 9 / 16
    for f in range(1, n + 1):
        t = (f - 1) / fps
        cores = []
        for e in events:
            c = CORE.get(e.get("type"))
            if not c or e.get("blend") != "over":
                continue
            u = (t - e["t"]) / max(e["dur"], 1e-6)
            if not (c[1] <= u <= c[2]):
                continue
            p = _track_at(e.get("track"), t)
            if not p:
                continue
            x, y, ship = p
            size = e["size"]  # sprite width as a share of the frame width
            cx, cy = x, y + size / aspect * (0.5 - ANCHOR_Y.get(e["type"], 0.5))  # sprite centre (shares)
            r = c[0] * size  # core radius, as a share of the width
            cores.append((cx, cy, r))
            to = e.get("to")
            if to:
                d = math.hypot(x - cx, (y - cy) * aspect)
                if d + MARGIN * ship / 2 <= r:
                    hide.setdefault(to, set()).add(f)
        if cores:
            inside = sum(1 for gy in range(h) for gx in range(w)
                         if any(math.hypot((gx + 0.5) / w - cx, ((gy + 0.5) / h - cy) * aspect) <= r for cx, cy, r in cores))
            if inside >= cover * w * h:
                skip.append(f)
    return {"hide": {a: _ranges(fs) for a, fs in hide.items()}, "skip": _ranges(skip),
            "ship_frames": sum(len(fs) for fs in hide.values()), "frames": len(skip)}


def _ranges(fs):
    out = []
    for f in sorted(fs):
        if out and f == out[-1][1] + 1:
            out[-1][1] = f
        else:
            out.append([f, f])
    return out


def note(sid, p, n, ships):
    """One line for the decompose log: what the plan saves."""
    if not p["ship_frames"] and not p["frames"]:
        return None
    share = (p["ship_frames"] / max(1, n * max(1, ships)))
    return (f"occlusion {sid}: {p['ship_frames']} ship-frames under explosions not rendered "
            f"({100 * share:.0f}% of the ships' render), {p['frames']} whole frames skipped of {n}")
