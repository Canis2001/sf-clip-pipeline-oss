"""Make each shot move as much as the reference does, before anything is rendered.

The reference's measured picture motion (harness.compare: image_motion, % of the frame width per second) is the
target. For every shot the rough already knows where the camera and the ships are, so the picture motion can be
predicted from the projection; a shot that moves less than its target gets more camera motion from one generic
operator, the swing (the camera arcs around what it looks at; sketch.swing), plus the camera's own speed where it
has one (orbit rate, dolly travel). The candidate is kept only if both ships stay in the frame. No per-shot
constants: what decides is the reference, and the calibration (measured / predicted, from the last compare of this
run) that turns the prediction into what compare will measure.
"""
import math
import os

from .core import load_json

GAINS = (1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0)
SWING_PER_GAIN = 30.0  # degrees of arc per unit of gain above 1 (the search, not this, sets the amount)
MIN_INSIDE = 0.9
SENSOR_MM = 36.0


def _hfov_deg(lens):
    return math.degrees(2 * math.atan(SENSOR_MM / 2 / max(float(lens), 1.0)))


def _ang(a, b):
    na, nb = math.sqrt(sum(v * v for v in a)) or 1, math.sqrt(sum(v * v for v in b)) or 1
    c = sum(x * y for x, y in zip(a, b)) / na / nb
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def predicted(sl, shot, subjects, fps=None, w=1920, h=1080):
    """Predicted picture motion of a shot (% of width per second): the faster of the camera turning (the
    background slides) and the subjects' centre crossing the frame; and the share of sampled frames with every
    subject's centre inside the central 90%."""
    from .sketch import Motion, project
    fps = fps or sl.get("fps", 24)
    m = Motion(sl)
    n0, n1 = int(round(shot["start"] * fps)), int(round(shot["end"] * fps))
    step = 2
    prev, speeds, inside, n = None, [], 0, 0
    for fr in range(n0, max(n1, n0 + 1), step):
        t = fr / fps
        cp, la, lens = m.camera(shot, t)
        d = [la[k] - cp[k] for k in range(3)]
        pts = [project(cp, la, lens, m.pos(a, t), w, h) for a in subjects]
        ok = [p for p in pts if p]
        n += 1
        if len(ok) == len(pts) and all(abs(p[0] - w / 2) <= 0.45 * w and abs(p[1] - h / 2) <= 0.45 * h for p in ok):
            inside += 1
        cen = [sum(p[0] for p in ok) / len(ok), sum(p[1] for p in ok) / len(ok)] if ok else None
        if prev:
            rot = _ang(prev[0], d) / _hfov_deg(lens) * 100 * fps / step
            sub = (math.hypot(cen[0] - prev[1][0], cen[1] - prev[1][1]) / w * 100 * fps / step) if cen and prev[1] else 0.0
            speeds.append(max(rot, sub))
        prev = (d, cen)
    return (sum(speeds) / len(speeds) if speeds else 0.0), inside / max(n, 1)


def _variant(cam, g):
    c = dict(cam)
    if g == 1.0:
        return c
    if c["type"] == "orbit":
        c["deg_per_s"] = c.get("deg_per_s", 20) * g
    elif c["type"] == "dolly":
        c["to"] = [a + (b - a) * g for a, b in zip(c["from"], c["to"])]
    if c["type"] not in ("keys", "baked"):
        c["swing_deg"] = round(SWING_PER_GAIN * (g - 1), 1)
    return c


def _subjects(sl, cam):
    la = cam.get("look_at") or cam.get("target")
    if isinstance(la, list) and la and isinstance(la[0], str):
        return la
    if isinstance(la, str):
        return [la]
    ships = [a for a, v in sl["actors"].items() if v.get("shape") == "ship"]
    return ships[:2]


def pace(sl, target, cal=1.0, fps=None):
    """Raise each shot's motion toward `target` (compare's image_motion units). Returns (shotlist, notes)."""
    if not target:
        return sl, []
    want = target / max(cal, 1e-3)  # in prediction units
    notes = []
    rig = sl.get("cameras")
    for sh in sl["shots"]:
        name = sh["camera"] if isinstance(sh["camera"], str) else None
        cam = rig[name] if name else sh["camera"]
        if cam.get("type") in ("keys", "baked") or cam.get("matched"):
            continue  # matched to the reference: already its motion
        subj = _subjects(sl, cam)
        base, _ = predicted(sl, sh, subj, fps)
        if base >= 0.8 * want:
            continue
        best = None
        for g in GAINS[1:]:
            c = _variant(cam, g)
            trial = dict(sh)
            if name:
                sl["cameras"][name] = c
            else:
                trial["camera"] = c
            mv, ins = predicted(sl, trial, subj, fps)
            if name:
                sl["cameras"][name] = cam
            if ins < MIN_INSIDE:
                continue
            score = abs(math.log(max(mv, 1e-3) / want))
            if best is None or score < best[0]:
                best = (score, g, c, mv)
        if best:
            if name:
                sl["cameras"][name] = best[2]
            else:
                sh["camera"] = best[2]
            notes.append(f"{sh.get('name', '')}: motion {base:.1f} -> {best[3]:.1f} (target {want:.1f}, gain {best[1]})")
        else:
            notes.append(f"{sh.get('name', '')}: motion {base:.1f} < target {want:.1f}, no variant keeps both ships in frame")
    return sl, notes


def beats(sl, target_per_10s, cal=1.0, margin_s=0.6, min_gap_s=0.45):
    """A fight scene that fires less often than the reference gets more shots: each new one goes into the widest
    gap between the existing ones (before the last, which stays the climax), repeating a nearby shooter and target.
    Scenes with no fire are left alone. Returns notes."""
    fire = sl.get("fire") or []
    if not fire or not target_per_10s:
        return []
    dur = float(sl["duration_s"])
    want = int(round(target_per_10s / max(cal, 1e-3) * dur / 10))
    fire.sort(key=lambda f: f["t"])
    last = fire[-1]["t"]
    added = 0
    while len(fire) < want:
        ts = [margin_s] + [f["t"] for f in fire if f["t"] <= last]
        gaps = [(b - a, a, b) for a, b in zip(ts, ts[1:])]
        if not gaps:
            break
        g, a, b = max(gaps)
        if g < 2 * min_gap_s:
            break
        t = round((a + b) / 2, 2)
        near = min(fire, key=lambda f: abs(f["t"] - t))
        new = {k: v for k, v in near.items() if k not in ("t", "miss")}
        s = float(sl["actors"].get(new["to"], {}).get("size", 30))
        new.update({"t": t, "miss": [round(1.4 * s * (-1) ** added, 1), 0.0, round(0.6 * s, 1)] if added % 3 == 1 else [0, 0, 0]})  # some go wide
        fire.append(new)
        fire.sort(key=lambda f: f["t"])
        added += 1
    sl["fire"] = fire
    return [f"fire {len(fire) - added} -> {len(fire)} (target {target_per_10s / max(cal, 1e-3):.1f} per 10 s)"] if added else []


def targets_for(run, scene_index):
    """The reference numbers for a scene: run/reference/targets.json keyed by cut (1-based), or "0" for a whole
    reference video; the calibration from the last compare of this run (measured / predicted motion)."""
    p = os.path.join(run, "reference", "targets.json")
    if not os.path.exists(p):
        return None, 1.0
    t = load_json(p)
    row = t.get(str(scene_index + 1)) or t.get("0")
    cp = os.path.join(run, "reference", "calibration.json")
    cal = load_json(cp) if os.path.exists(cp) else {}
    return row, cal
