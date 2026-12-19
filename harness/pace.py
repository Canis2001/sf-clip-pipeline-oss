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

GAINS = (1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0)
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
    # the last shot stays the climax when there are several; a lone shot is no climax: fill after it too
    last = fire[-1]["t"] if len(fire) > 1 else dur - margin_s
    added = 0
    while len(fire) < want:
        ts = sorted({margin_s, last, *[f["t"] for f in fire if f["t"] <= last]})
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


def predicted_size(sl, shot, subjects, fps=None, w=1920, h=1080):
    """Predicted share of the frame covered by the subjects (each a disc of its size), averaged over the shot."""
    from .sketch import Motion
    fps = fps or sl.get("fps", 24)
    m = Motion(sl)
    n0, n1 = int(round(shot["start"] * fps)), int(round(shot["end"] * fps))
    out = []
    for fr in range(n0, max(n1, n0 + 1), 3):
        t = fr / fps
        cp, la, lens = m.camera(shot, t)
        fpx = float(lens) / SENSOR_MM * w
        s = 0.0
        for a in subjects:
            p = m.pos(a, t)
            d = math.dist(cp, p) or 1e-3
            r = float(sl["actors"][a].get("size", 20)) / 2 / d * fpx
            s += min(math.pi * r * r / (w * h), 1.0)
        out.append(s)
    return sum(out) / len(out) if out else 0.0


def _closer(sl, shot, cam, k):
    """The same camera k times as far from what it frames (k < 1: closer)."""
    from .sketch import Motion
    c = dict(cam)
    typ = c.get("type")
    if typ in ("follow", "over_shoulder") and c.get("lens", "auto") == "auto":  # the lens refits: change what it fits to
        c["fit"] = round(min(0.95, max(0.25, c.get("fit", 0.8) / k)), 3)
    elif typ == "chase" or typ in ("follow", "over_shoulder", "track"):
        if "offset" in c:
            c["offset"] = [round(v * k, 2) for v in c["offset"]]
    elif typ == "orbit":
        c["radius"] = round(c["radius"] * k, 2)
        c["height"] = round(c.get("height", 0) * k, 2)
    elif typ in ("dolly", "fixed"):
        m = Motion(sl)
        subj = _subjects(sl, cam)

        def centre(t):
            ps = [m.pos(a, t) for a in subj]
            return [sum(p[i] for p in ps) / len(ps) for i in range(3)]
        if typ == "dolly":
            a, b = centre(c.get("start", shot["start"])), centre(c.get("end", shot["end"]))
            c["from"] = [round(a[i] + (c["from"][i] - a[i]) * k, 2) for i in range(3)]
            c["to"] = [round(b[i] + (c["to"][i] - b[i]) * k, 2) for i in range(3)]
        else:
            a = centre((shot["start"] + shot["end"]) / 2)
            c["pos"] = [round(a[i] + (c["pos"][i] - a[i]) * k, 2) for i in range(3)]
    else:
        return None
    if c.get("lens") not in (None, "auto") and k != 1:
        pass  # the lens stays: the camera moves, so the perspective changes as a real camera's would
    return c


def frame_size(sl, target, cal=1.0, fps=None):
    """Bring the ships to the size they have in the reference (compare's `subject`) by moving each camera closer or
    further along its own path, keeping both ships in the frame. Returns notes."""
    if not target:
        return []
    want = target / max(cal, 1e-3)
    notes = []
    rig = sl.get("cameras")
    for sh in sl["shots"]:
        name = sh["camera"] if isinstance(sh["camera"], str) else None
        cam = rig[name] if name else sh["camera"]
        if cam.get("type") in ("keys", "baked") or cam.get("matched"):
            continue
        subj = _subjects(sl, cam)
        base = predicted_size(sl, sh, subj, fps)
        if base <= 0 or 0.6 * want <= base <= 1.7 * want:
            continue
        if base > want and cam.get("directed"):
            continue  # the director framed them this close on purpose (impact); only too-small gets corrected
        ks = (0.85, 0.7, 0.55, 0.45, 0.35, 0.28) if base < want else (1.2, 1.45, 1.75, 2.1, 2.6)
        best = None
        for k in ks:
            c = _closer(sl, sh, cam, k)
            if c is None:
                break
            trial = dict(sh)
            if name:
                sl["cameras"][name] = c
            else:
                trial["camera"] = c
            size = predicted_size(sl, trial, subj, fps)
            _, ins = predicted(sl, trial, subj, fps)
            if name:
                sl["cameras"][name] = cam
            if ins < MIN_INSIDE:
                break  # closer only loses them further
            score = abs(math.log(max(size, 1e-6) / want))
            if best is None or score < best[0]:
                best = (score, k, c, size)
        if best:
            if name:
                sl["cameras"][name] = best[2]
            else:
                sh["camera"] = best[2]
            notes.append(f"{sh.get('name', '')}: ship size {base:.3f} -> {best[3]:.3f} (target {want:.3f}, distance x{best[1]})")
    return notes


def planet_share(sl, pos, R, fps=None, w=1920, h=1080, step=6):
    """Predicted share of the frame a planet (centre pos, radius R) covers, averaged over every shot of the scene
    (time-weighted). The disc is clipped to the frame on a coarse grid."""
    from .sketch import Motion, project
    fps = fps or sl.get("fps", 24)
    m = Motion(sl)
    tot = wsum = 0.0
    for sh in sl.get("shots", []):
        n0, n1 = int(round(sh["start"] * fps)), int(round(sh["end"] * fps))
        cov = []
        for fr in range(n0, max(n1, n0 + 1), step):
            cp, la, lens = m.camera(sh, fr / fps)
            q = project(cp, la, lens, pos, w, h)
            if q is None:
                cov.append(0.0)
                continue
            x, y, z, fpx = q
            r = R * fpx / max(z, 1e-3)
            inside = sum(1 for gy in range(12) for gx in range(16)
                         if ((gx + 0.5) * w / 16 - x) ** 2 + ((gy + 0.5) * h / 12 - y) ** 2 < r * r)
            cov.append(inside / 192)
        d = sh["end"] - sh["start"]
        tot += d * (sum(cov) / len(cov) if cov else 0.0)
        wsum += d
    return tot / wsum if wsum else 0.0


def backdrop(sl, fill, subject, fps=None, w=1920, h=1080, cal=1.0):
    """When the reference fills its frame with a planet behind the ships (fill well above the ships' own share),
    put this scene's planet behind the ships so that, over all its shots, it fills about the same share: one
    candidate place per shot (behind the ships as that shot sees them), keep the one whose whole-scene share is
    closest to the reference's."""
    seen = (fill or 0) - (subject or 0)
    want = seen / max(cal, 0.2)  # measured planet share per planned share, from the last compare
    planets = [a for a, v in sl["actors"].items() if v.get("shape") == "planet" and a not in sl.get("paths", {})]
    if seen < 0.15 or not planets or not sl.get("shots"):
        return []
    fps = fps or sl.get("fps", 24)
    pl = planets[0]
    R = float(sl["actors"][pl].get("size", 1800)) / 2
    best = None
    for sh in sl["shots"]:
        pos = _behind(sl, sh, R, min(want, 0.9), w, h)
        share = planet_share(sl, pos, R, fps, w, h)
        score = abs(share - min(want, 0.9))
        if best is None or score < best[0]:
            best = (score, pos, share, sh)
    _, pos, share, sh = best
    sl["actors"][pl] = {**sl["actors"][pl], "pos": pos}
    sl["backdrop_fill"] = round(max(share, 0.02), 3)
    return [f"{pl} behind the ships as {sh.get('name', '')} sees them: scene share {share:.2f} "
            f"(reference {seen:.2f}, wanted {min(want, 0.9):.2f})"]


def _behind(sl, sh, R, want, w, h):
    """The place behind the ships, as shot `sh` sees them at its middle, where a planet of radius R fills `want`."""
    from .sketch import Motion
    m = Motion(sl)
    t = (sh["start"] + sh["end"]) / 2
    cp, la, lens = m.camera(sh, t)
    d = [la[i] - cp[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in d)) or 1.0
    d = [v / n for v in d]
    fpx = float(lens) / SENSOR_MM * w
    # a disc of radius r px covers pi r^2 / (w h); half of it off-frame (the planet sits low, as a horizon) -> x2
    r = math.sqrt(min(want, 0.9) * 2 * w * h / math.pi)
    D = max(R * fpx / max(r, 1.0), n + 1.2 * R)
    side = [d[1], -d[0], 0.0]
    pos = [cp[i] + d[i] * D for i in range(3)]
    pos[2] -= 0.75 * r / fpx * D  # lower: the ships fly above its limb
    return [round(pos[i] + side[i] * 0.2 * R, 1) for i in range(3)]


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
