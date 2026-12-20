"""Shaking: how much each ship trembles on screen, from the motion itself (exact, before anything is rendered).

A smooth move, even a hard turn or a fast camera swing, has a third difference of screen position near zero; a
ship that shakes flips its acceleration from frame to frame. jitter = |third difference| / 2 in pixels of the
render, p90 over the frames where the ship is on screen, in front of the camera and not right at it.
compare.py lists a ship over JITTER_PX as a shortfall (mechanism "motion"), the reference being steady footage.
"""
import math
import os

from .core import load_json

JITTER_PX = 1.0  # at 960x540: above about a pixel of frame-to-frame trembling the eye reads it as shaking


def scene_jitter(sl, fps, W, H, n=None):
    """{ship: [(frame, jitter_px), ...]} for one scene."""
    from .sketch import Motion, project
    m = Motion(sl)
    n = n or int(round(sl["duration_s"] * fps))
    shots = sl.get("shots") or []
    track = {}
    for f in range(n):
        t = f / fps
        sh = next((s for s in shots if s["start"] <= t < s["end"]), shots[-1])
        cp, la, lens = m.camera(sh, t)
        for a, v in sl["actors"].items():
            if v.get("shape", "ship") == "planet":
                continue
            q = project(cp, la, lens, m.pos(a, t), W, H)
            ok = q and q[2] > 2 * v.get("size", 30) and -0.1 * W <= q[0] <= 1.1 * W and -0.1 * H <= q[1] <= 1.1 * H
            track.setdefault(a, []).append((sh.get("name"), (q[0], q[1]) if ok else None))
    out = {}
    for a, tr in track.items():
        js = []
        for k in range(1, len(tr) - 2):
            w = tr[k - 1:k + 3]
            if len({s for s, _ in w}) != 1 or any(p is None for _, p in w):
                continue  # across a cut or off screen
            p0, p1, p2, p3 = (p for _, p in w)
            d3 = [p3[i] - 3 * p2[i] + 3 * p1[i] - p0[i] for i in (0, 1)]
            js.append((k, math.hypot(*d3) / 2))
        out[a] = js
    return out


def p90(xs):
    xs = sorted(xs)
    return xs[int(len(xs) * 0.9)] if xs else 0.0


def run_jitter(run):
    """[(start_s, end_s, scene, ship, jitter_px)] on the final timeline (scenes back to back), scaled to 960 px wide."""
    plan = load_json(os.path.join(run, "scene_plan.json"))
    fps = plan["fps"]
    W, H = plan.get("render_res", [960, 540])
    k = 960 / W
    out, t0 = [], 0.0
    for s in plan["scenes"]:
        sl = load_json(os.path.join(run, s.get("shotlist", f"scenes/{s['id']}/shotlist.json")))
        n = s.get("frames") or int(round(sl["duration_s"] * fps))
        for a, js in scene_jitter(sl, fps, W, H, n).items():
            if js:
                out.append((round(t0, 3), round(t0 + n / fps, 3), s["id"], a, round(p90([j for _, j in js]) * k, 2)))
        t0 += n / fps
    return out
