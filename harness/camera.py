"""Camera work that keeps the subjects in frame: shot types solved per frame, auto lens, tension-based cutting.

Generalised from the problems found on a real cut (v10): a pursuit shot where the pursued ship was off screen,
a smoothed camera that lagged a fast ship until it slid out of frame, and cuts of the same length over and over.

Shot camera types added on top of chase / orbit / fixed / dolly (shot list `camera.type`):

  over_shoulder  {"attacker": "yellow", "target": "blue", "offset": [side, back, up] in attacker sizes, "fit": 0.8}
                 rides behind the attacker's shoulder; attacker low in the foreground, target beyond it.
  follow         {"target": "blue", "offset": [side, back, up] in target sizes, "smooth_s": 0.5, "with": ["yellow"]}
                 follows the target in the target's own frame: only the heading is smoothed, never the position,
                 so a fast ship cannot lag out of frame.
  detail         {"target": "blue", "point": [x, y, z], "offset": [side, along, up], "lens": 35}
                 an extreme close-up locked to a point on the ship (default the fore main turret, = poses.GUN_FWD /
                 GUN_UP), in target sizes in the ship's own frame; fixed lens, rides with the hull.
  auto lens      any shot with "lens": "auto" (default for the two types above): the focal length is computed every
                 frame so every subject (`subjects`, default target + attacker/with) fits inside the central `fit`
                 (0.8) of the frame; it zooms out at once and in slowly.

Camera rig (shot list `cameras`): camera1 ... cameraN, each with its own path x(t) (any camera above, or "keys" =
position / look-at / lens keyed in time), living over its own `start`..`end` (default the whole scene). `shots` is then
the switch table: {"start", "end", "camera": "camera2"} shows camera2's picture for that span; the cameras keep moving
whether they are on screen or not. Shots may still carry an inline camera dict (older shot lists).

`solve(sl)` bakes every frame (pos, look_at, lens) once; harness.sketch and Blender (camera type "baked") read the
same numbers, so the rough and the render frame alike. `report(sl)` measures, per shot and subject, the share of
frames inside the central box. `auto_cut(sl)` writes shots whose length follows the tension (fire, closing distance).
"""
import math

from .sketch import Motion, add, cross, dot, mul, norm, sub

SMART = ("over_shoulder", "follow", "detail")
# where a follow camera rides, in multiples of the target's size: [side, ahead(+)/behind(-), up]. The three angles of the
# PC-side cinematic pass (step4_fx/cine_camera.py), solved here so the sketch, the trajectory and Blender share them.
ANGLES = {"behind": [0.8, -3.0, 0.9],          # chase from behind and above
          "side_low": [3.0, 0.6, -0.6],        # low side, tracking past the hero
          "front_quarter": [-2.2, 1.6, 0.35]}  # three-quarter front on the pursued ship (slow push-in comes from lens auto)
SENSOR = 36.0


def _basis(fwd):
    f = norm(fwd)
    side = norm(cross(f, [0, 0, 1]))
    up = cross(side, f)
    return f, side, up


def _cam_axes(cp, la):
    f = norm(sub(la, cp))
    r = norm(cross(f, [0, 0, 1]))
    return f, r, cross(r, f)


def lens_to_fit(cp, la, subjects, fit=0.8, aspect=16 / 9, lo=18.0, hi=300.0):
    """Longest focal length (mm, 36 mm sensor width) at which every (point, radius[, own fit]) lies inside the
    central `fit` of the frame."""
    f, r, u = _cam_axes(cp, la)
    best = hi
    for s_ in subjects:
        p, rad = s_[0], s_[1]
        ft = s_[2] if len(s_) > 2 else fit
        d = sub(p, cp)
        z = dot(d, f)
        if z <= rad:  # behind or at the camera: as wide as allowed
            return lo
        x, y = abs(dot(d, r)) + rad, abs(dot(d, u)) + rad
        best = min(best, ft * SENSOR / 2 * z / max(x, 1e-6), ft * SENSOR / 2 / aspect * z / max(y, 1e-6))
    return max(lo, min(hi, best))


class Solver:
    def __init__(self, sl, fps=None):
        self.sl, self.m = sl, Motion(sl)
        self.fps = fps or sl.get("fps", 24)

    def size(self, a):
        return float(self.sl["actors"][a].get("size", 20))

    def heading(self, a, t, win):
        """Direction of travel averaged over +-win seconds (smooths the basis, not the position)."""
        return norm(sub(self.m.pos(a, t + win), self.m.pos(a, t - win)))

    def all_in_front(self, c, t):
        cp, la, subj = self.raw(c, t)
        f = norm(sub(la, cp))
        return all(dot(sub(self.m.pos(a, t), cp), f) > 1.5 * self.size(a) for a in subj)

    def settle(self, shot):
        """Pick, once per shot, the side of the target the camera rides on, so that nobody is behind it
        (following the pursued ship from behind would leave the pursuer behind the camera)."""
        c = dict(shot["camera"])
        if c["type"] != "follow" or "_flip" in c:
            return c
        ts = [shot["start"] + (shot["end"] - shot["start"]) * k / 4 for k in range(5)]
        for flip in (1, -1):
            c["_flip"] = flip
            if all(self.all_in_front(c, t) for t in ts):
                return c
        c["_flip"] = 1
        return c

    def raw(self, c, t):
        typ = c["type"]
        self.edge_ok = set()
        if typ == "over_shoulder":
            at, tg = c["attacker"], c["target"]
            s = self.size(at)
            f, side, up = _basis(self.heading(at, t, c.get("smooth_s", 0.4)))
            o = c.get("offset", [0.6, -2.2, 0.7])
            pa = self.m.pos(at, t)
            cp = add(pa, add(add(mul(side, o[0] * s), mul(f, o[1] * s)), mul(up, o[2] * s)))
            pt = self.m.pos(tg, t)
            w = c.get("bias", 0.7)  # look past the attacker toward the target: attacker low/near, target far
            la = add(mul(pa, 1 - w), mul(pt, w))
            subj = c.get("subjects") or [at, tg]
            self.edge_ok = {at}  # the shoulder in the foreground may touch the frame edge
        elif typ == "follow":
            tg = c["target"]
            s = self.size(tg)
            f, side, up = _basis(self.heading(tg, t, c.get("smooth_s", 0.5)))
            o = list(c.get("offset") or ANGLES[c.get("angle", "behind")])
            o[1] *= c.get("_flip", 1)  # in front of the target instead of behind (chosen once per shot)
            pt = self.m.pos(tg, t)
            cp = add(pt, add(add(mul(side, o[0] * s), mul(f, o[1] * s)), mul(up, o[2] * s)))
            others = [n for n in c.get("with", [])]
            pts = [pt] + [self.m.pos(n, t) for n in others]
            la = mul([sum(p[k] for p in pts) for k in range(3)], 1 / len(pts))
            subj = c.get("subjects") or [tg] + others
        elif typ == "detail":
            tg = c["target"]
            s = self.size(tg)
            f, side, up = _basis(self.heading(tg, t, c.get("smooth_s", 0.5)))
            pt = self.m.pos(tg, t)
            p = c.get("point", [0.0, 0.26, 0.07])
            la = add(pt, add(add(mul(side, p[0] * s), mul(f, p[1] * s)), mul(up, p[2] * s)))
            o = c.get("offset", [0.07, 0.03, 0.035])
            cp = add(la, add(add(mul(side, o[0] * s), mul(f, o[1] * s)), mul(up, o[2] * s)))
            subj = []
        else:
            return None
        return cp, la, subj

    def shot_frames(self, shot):
        c = self.settle(shot)
        n0, n1 = int(round(shot["start"] * self.fps)), int(round(shot["end"] * self.fps))
        fit = c.get("fit", 0.8)
        zoom_in = c.get("zoom_in_per_s", 0.6)    # lens may grow at most this fraction per second (slow push-in)
        zoom_out = c.get("zoom_out_per_s", 1.8)  # and shrink at most this much per second, started early enough
        lo, hi = c.get("lens_min", 18), c.get("lens_max", 300)
        frames = list(range(n0, max(n1, n0 + 1)))
        raw = []
        for fr in frames:
            t = fr / self.fps
            cp, la, subj = self.raw(c, t)
            # the foreground shoulder only needs its centre on screen; everyone else fits whole in the central box
            subjects = [(self.m.pos(a, t), 0.0, c.get("shoulder_fit", 0.95)) if a in self.edge_ok else
                        (self.m.pos(a, t), self.size(a) / 2) for a in subj]
            back = 1.0  # if even the widest lens cannot hold everyone, pull back along the line of sight
            while c.get("lens", "auto") == "auto" and lens_to_fit(add(la, mul(sub(cp, la), back)), la, subjects, fit, lo=lo, hi=hi) <= lo + 1e-6 and back < 6:
                back *= 1.15
            raw.append((cp, la, subjects, back))
        # pull-back: ramp up ahead of need (backward pass), ease out slowly afterwards (forward pass)
        backs = [r[3] for r in raw]
        for i in range(len(backs) - 2, -1, -1):
            backs[i] = max(backs[i], backs[i + 1] / (1 + 1.5 / self.fps))
        for i in range(1, len(backs)):
            backs[i] = max(backs[i], backs[i - 1] * (1 - 0.5 / self.fps))
        backs = envelope_smooth(backs, c.get("smooth_zoom_s", ZOOM_SMOOTH_S) * self.fps, lower=False)
        cps = [add(la, mul(sub(cp, la), bk)) for (cp, la, _, _), bk in zip(raw, backs)]
        if c.get("lens", "auto") == "auto":
            need = [lens_to_fit(cp, r[1], r[2], fit, lo=lo, hi=hi) for cp, r in zip(cps, raw)]
            lens = list(need)
            for i in range(len(lens) - 2, -1, -1):  # widen early so a coming need is met without a snap
                lens[i] = min(lens[i], lens[i + 1] * (1 + zoom_out / self.fps))
            for i in range(1, len(lens)):  # push in slowly
                lens[i] = min(lens[i], lens[i - 1] * (1 + zoom_in / self.fps))
            # the rate limits leave sharp corners where a push-in turns into a pull-back: the frame edge pumps and
            # every ship near it shakes. Round them off below the need (never tighter than what keeps all in frame).
            lens = envelope_smooth(lens, c.get("smooth_zoom_s", ZOOM_SMOOTH_S) * self.fps, lower=True)
        else:
            lens = [float(c["lens"])] * len(raw)
        return [{"f": fr, "pos": [round(v, 3) for v in cp], "look_at": [round(v, 3) for v in r[1]], "lens": round(L, 2)}
                for fr, cp, r, L in zip(frames, cps, raw, lens)]


ZOOM_SMOOTH_S = 0.35


def envelope_smooth(xs, sigma, lower=True):
    """Gaussian-smoothed min (lower=True) or max envelope over +-2 sigma: as smooth as a blur, never on the wrong
    side of the input (a lens never tighter, a pull-back never shorter than needed)."""
    n = len(xs)
    if n < 3 or sigma <= 0.5:
        return list(xs)
    r = max(1, int(round(2 * sigma)))
    pick = min if lower else max
    env = [pick(xs[max(0, i - r):i + r + 1]) for i in range(n)]
    w = [math.exp(-0.5 * (k / sigma) ** 2) for k in range(-r, r + 1)]
    out = []
    for i in range(n):
        s = ws = 0.0
        for k in range(-r, r + 1):
            j = min(n - 1, max(0, i + k))
            s += env[j] * w[k + r]
            ws += w[k + r]
        out.append(s / ws)
    return out  # each output averages minima of windows that all contain i: never past xs[i]


def solve(sl, fps=None):
    """{shot index: [per-frame camera]} for every smart shot."""
    s = Solver(sl, fps)
    return {i: s.shot_frames(sh) for i, sh in enumerate(sl["shots"])
            if isinstance(sh["camera"], dict) and sh["camera"]["type"] in SMART}


def rig_frames(sl, name, n0, n1, fps=None):
    """Per-frame numbers of the named camera over frames n0..n1-1 (its own clock)."""
    fps = fps or sl.get("fps", 24)
    m = Motion(sl)
    shot = {"start": n0 / fps, "end": n1 / fps, "camera": name}
    out = []
    for fr in range(n0, max(n1, n0 + 1)):
        cp, la, lens = m.camera(shot, fr / fps)
        out.append({"f": fr, "pos": [round(v, 3) for v in cp], "look_at": [round(v, 3) for v in la], "lens": round(float(lens), 2)})
    return out


def _smoothed(frames):
    smooth_jumps(frames)
    steady(frames)
    return frames


STEADY_SIGMA_F = 3.0


def steady(frames, sigma=STEADY_SIGMA_F):
    """A camera operator's move, not a solver's: Gaussian low-pass of position, aim and lens inside one shot.
    The per-frame solve re-aims at whatever set of ships it frames; when that set or its centre changes the aim
    jumps by a fraction of a degree, and every ship on screen trembles together (S1: 36 px p90 at 960x540,
    camera rotation jerk ~1 deg, 2026-12-20). Intentional moves are seconds long, so a 3-frame sigma keeps them.
    The ends are held (reflected), so a shot still starts and stops where it was framed."""
    n = len(frames)
    if n < 5 or sigma <= 0:
        return frames
    r = int(3 * sigma)
    w = [math.exp(-0.5 * (k / sigma) ** 2) for k in range(-r, r + 1)]
    src = {k: [list(f[k]) if k != "lens" else [f[k]] for f in frames] for k in ("pos", "look_at", "lens")}
    for i in range(n):
        for k in ("pos", "look_at", "lens"):
            acc = [0.0] * len(src[k][i]); ws = 0.0
            for d, wt in zip(range(-r, r + 1), w):
                j = i + d
                j = -j if j < 0 else (2 * (n - 1) - j if j >= n else j)
                j = min(max(j, 0), n - 1)
                acc = [a + wt * v for a, v in zip(acc, src[k][j])]; ws += wt
            v = [round(a / ws, 3) for a in acc]
            frames[i][k] = v if k != "lens" else round(v[0], 2)
    return frames


def bake(sl, fps=None):
    """Shot list with smart shots and rig cameras replaced by camera type "baked" (per-frame numbers inline)."""
    import copy
    out = copy.deepcopy(sl)
    fps = fps or sl.get("fps", 24)
    for sh in out["shots"]:  # the switch table: each span gets the picked camera's numbers for those frames
        if isinstance(sh["camera"], str):
            name = sh["camera"]
            c = sl["cameras"][name]
            sh["camera"] = {"type": "baked", "from": name, "rig": name,
                            "frames": _smoothed(rig_frames(sl, name, int(round(sh["start"] * fps)), int(round(sh["end"] * fps)), fps)),
                            **({"shake": c["shake"]} if "shake" in c else {})}
    from .sketch import swing
    for i, frames in solve(sl, fps).items():
        smooth_jumps(frames)
        steady(frames)
        c = out["shots"][i]["camera"]
        if c.get("swing_deg"):  # solved shots (follow / over the shoulder) get the same arc as in the sketch
            sh = out["shots"][i]
            for f in frames:
                u = (f["f"] / fps - sh["start"]) / max(sh["end"] - sh["start"], 1e-6)
                f["pos"] = [round(v, 3) for v in swing(f["pos"], f["look_at"], c["swing_deg"], u)]
        out["shots"][i]["camera"] = {"type": "baked", "frames": frames, "from": c["type"],
                                     **({"shake": c["shake"]} if "shake" in c else {})}
    return out


def smooth_jumps(frames, factor=6.0, half=6):
    """Inside one shot the camera never teleports: a step far above the shot's usual step (a solver flip, a pull-back
    snapping in) is spread over the frames around it, so it reads as a fast move instead of a cut. Returns the count."""
    import statistics
    if len(frames) < 4:
        return 0
    steps = [math.dist(a["pos"], b["pos"]) for a, b in zip(frames, frames[1:])]
    usual = statistics.median(steps)
    floor = 1e-3 + 0.05 * statistics.median([math.dist(f["pos"], f["look_at"]) for f in frames])
    fixed = 0
    for i, s in enumerate(steps):
        if s <= max(factor * usual, floor):
            continue
        a, b = max(0, i - half), min(len(frames) - 1, i + 1 + half)
        A, B = frames[a], frames[b]
        for j in range(a + 1, b):
            u = (j - a) / (b - a)
            u = u * u * (3 - 2 * u)
            for k in ("pos", "look_at"):
                frames[j][k] = [round(x + (y - x) * u, 3) for x, y in zip(A[k], B[k])]
            frames[j]["lens"] = round(A["lens"] + (B["lens"] - A["lens"]) * u, 2)
        fixed += 1
    return fixed


def baked_at(c, t, fps):
    fr = c["frames"]
    i = min(len(fr) - 1, max(0, int(round(t * fps)) - fr[0]["f"]))
    return fr[i]["pos"], fr[i]["look_at"], fr[i]["lens"]


def report(sl, fit=0.8, fps=None, w=1920, h=1080):
    """Per shot: share of frames each actor's centre is inside the central `fit` box, and mean screen size."""
    from .sketch import project
    m = Motion(sl)
    fps = fps or sl.get("fps", 24)
    out = []
    for sh in sl["shots"]:
        n0, n1 = int(round(sh["start"] * fps)), int(round(sh["end"] * fps))
        stats = {a: [0, 0.0] for a in sl["actors"] if sl["actors"][a].get("shape") != "planet"}
        frames = range(n0, max(n1, n0 + 1))
        for fr in frames:
            t = fr / fps
            cp, la, lens = m.camera(sh, t)
            for a in stats:
                q = project(cp, la, lens, m.pos(a, t), w, h)
                if q and abs(q[0] - w / 2) <= fit * w / 2 and abs(q[1] - h / 2) <= fit * h / 2:
                    stats[a][0] += 1
                if q:
                    stats[a][1] += float(sl["actors"][a].get("size", 20)) * q[3] / q[2] / w
        n = len(frames)
        out.append({"shot": sh.get("name", ""), "camera": (f'{sh["camera"]} ({sl["cameras"][sh["camera"]]["type"]})' if isinstance(sh["camera"], str)
                                                     else sh["camera"].get("rig") or sh["camera"]["type"]), "frames": n,
                    "inside": {a: round(v[0] / n, 3) for a, v in stats.items()},
                    "size": {a: round(v[1] / n, 3) for a, v in stats.items()}})
    return out


def tension(sl, t):
    """0..1: near a shot fired (+-0.6 s) and how fast the two closest ships close in."""
    fire = max([math.exp(-((t - f["t"]) / 0.6) ** 2) for f in sl.get("fire", [])] or [0.0])
    m = Motion(sl)
    ships = [a for a, v in sl["actors"].items() if v.get("shape") == "ship"]
    close = 0.0
    if len(ships) >= 2:
        a, b = ships[0], ships[1]
        d0 = math.dist(m.pos(a, t), m.pos(b, t))
        d1 = math.dist(m.pos(a, t + 0.5), m.pos(b, t + 0.5))
        close = max(0.0, min(1.0, (d0 - d1) / max(d0, 1e-6) * 4))
    return max(0.0, min(1.0, 0.7 * fire + 0.5 * close))


def auto_cut(sl, attacker=None, target=None, long_s=3.0, short_s=1.2, fps=None):
    """Shots whose length follows the tension: calm = long, near fire / closing = short; alternates over the
    attacker's shoulder, following the target with the attacker in frame, and a wide follow."""
    fps = fps or sl.get("fps", 24)
    ships = [a for a, v in sl["actors"].items() if v.get("shape") == "ship"]
    fire = sl.get("fire", [])
    attacker = attacker or (fire[0]["from"] if fire else ships[0])
    target = target or (fire[0]["to"] if fire else (ships[1] if len(ships) > 1 else ships[0]))
    pattern = [{"type": "over_shoulder", "attacker": attacker, "target": target},
               {"type": "follow", "target": target, "with": [attacker], "offset": [1.2, -2.5, 0.8]},
               {"type": "follow", "target": attacker, "with": [target], "offset": [-2.0, 1.5, 1.2]}]
    shots, t, i, dur = [], 0.0, 0, sl["duration_s"]
    while t < dur - 1e-6:
        L = long_s - (long_s - short_s) * tension(sl, t + 0.5)
        end = min(dur, round((t + L) * fps) / fps)
        if dur - end < short_s * 0.6:  # no sliver at the end
            end = dur
        shots.append({"name": f"C{len(shots) + 1}", "start": round(t, 4), "end": round(end, 4), "camera": dict(pattern[i % 3])})
        t, i = end, i + 1
    return shots


# ---- "classic": the camera of the first cut (v4), kept as the default ---------------------------------------------
# What made v4 read well and later versions worse (measured side by side on 14 s): 5 shots of 2.5-4.5 s (v10: 8 shots,
# 1.7 s average); every shot frames BOTH ships (v10: often one ship close up); one focal length per shot (v10: re-fitted
# every frame, so the picture breathes); the camera keeps a distance of several ship lengths (v10: tight on the
# attacker's shoulder, the target a dot). The classic preset writes plain chase / orbit / dolly / fixed shots in that
# spirit, sized from the ships, with the lens chosen once per shot so both ships fit inside `fit` of the frame.
# Every classic shot MOVES the camera (dolly, orbit, chase, pacing alongside): a parked camera was the other half of
# what made later cuts feel dead.
CLASSIC = [  # (type, parameters in multiples of the ship sizes) in v4's order; offsets are [side, along travel, up]
    ("dolly", {"from": [5.0, -16.0, 2.0], "to": [5.5, -4.0, 1.6]}),          # approach from behind and to the side
    ("orbit", {"radius": 2.1, "height": 0.5, "deg_per_s": 15}),              # slow turn around the attacker
    ("chase", {"offset": [-1.2, 3.5, 0.6], "shake": 0.5}),                   # ahead of the target, looking back at both
    ("chase", {"offset": [10.0, -3.0, 2.5], "shake": 0.25}),                  # pace alongside: the camera travels with them
    ("chase", {"offset": [-2.5, -17.0, 1.8], "shake": 0.35}),                # long lens from far behind
]


def _fixed_lens(sl, shot, subjects, fit, lo=28.0, hi=120.0, fps=None):
    m = Motion(sl)
    fps = fps or sl.get("fps", 24)
    n = max(6, int((shot["end"] - shot["start"]) * fps / 2))  # every other frame: a ship can cross the edge between samples
    need = hi
    for k in range(n + 1):
        t = shot["start"] + (shot["end"] - shot["start"]) * k / n
        cp, la, _ = m.camera(shot, min(t, shot["end"] - 1e-3))
        need = min(need, lens_to_fit(cp, la, [(m.pos(a, t), float(sl["actors"][a].get("size", 20)) / 2) for a in subjects],
                                     fit, lo=lo, hi=hi))
    return round(need, 1)


def _inside_share(sl, shot, subjects, fps, fit=0.9, w=1920, h=1080):
    """Lowest share of frames (every other frame) in which a subject's centre is inside the central `fit`."""
    from .sketch import project
    m = Motion(sl)
    n0, n1 = int(round(shot["start"] * fps)), int(round(shot["end"] * fps))
    frames = list(range(n0, max(n1, n0 + 1), 2))
    hits = {a: 0 for a in subjects}
    for fr in frames:
        tt = fr / fps
        cp, la, lens = m.camera(shot, tt)
        for a in subjects:
            q = project(cp, la, lens, m.pos(a, tt), w, h)
            if q and abs(q[0] - w / 2) <= fit * w / 2 and abs(q[1] - h / 2) <= fit * h / 2:
                hits[a] += 1
    return min(hits.values()) / max(1, len(frames))


def classic_cut(sl, attacker=None, target=None, min_s=2.5, max_s=4.5, fit=0.85, lens_min=18.0, fps=None):
    """v4-style shots: long cuts (shorter only near fire, never under `min_s`), both ships in every frame, a fixed
    lens per shot. Returns plain shots (chase / orbit / dolly / fixed) that every renderer already understands."""
    fps = fps or sl.get("fps", 24)
    m = Motion(sl)
    ships = [a for a, v in sl["actors"].items() if v.get("shape") == "ship"]
    fire = sl.get("fire", [])
    attacker = attacker or (fire[0]["from"] if fire else ships[0])
    target = target or (fire[0]["to"] if fire else (ships[1] if len(ships) > 1 else ships[0]))
    both = [attacker, target] if attacker != target else [target]
    sa, st = float(sl["actors"][attacker].get("size", 20)), float(sl["actors"][target].get("size", 20))
    shots, t, i, dur = [], 0.0, 0, sl["duration_s"]
    while t < dur - 1e-6:
        L = max_s - (max_s - min_s) * tension(sl, t + 0.5)
        end = min(dur, round((t + L) * fps) / fps)
        if 0 < dur - end < min_s:  # no short sliver at the end: share what is left between the last two shots
            end = dur if dur - t <= max_s else round((t + (dur - t) / 2) * fps) / fps
        typ, p = CLASSIC[i % len(CLASSIC)]
        mid = (t + end) / 2

        # how far apart the two ships get in this shot: the camera keeps a distance in proportion to it
        gap = max(math.dist(m.pos(attacker, t + (end - t) * q / 8), m.pos(target, t + (end - t) * q / 8)) for q in range(9)) \
            if attacker != target else 0.0

        def make(k):  # the shot with its camera pulled back k times (k = 1: the classic distances)
            if typ == "dolly":
                f, side, up = _basis(m.vel(target, t))
                p0 = mul(add(m.pos(attacker, t), m.pos(target, t)), 0.5)
                p1 = mul(add(m.pos(attacker, end), m.pos(target, end)), 0.5)
                s = max(sa, st, 0.12 * gap) * k
                cam = {"type": "dolly", "from": add(p0, add(add(mul(side, p["from"][0] * s), mul(f, p["from"][1] * s)), mul(up, p["from"][2] * s))),
                       "to": add(p1, add(add(mul(side, p["to"][0] * s), mul(f, p["to"][1] * s)), mul(up, p["to"][2] * s)))}
            elif typ == "orbit":
                r = max(p["radius"] * sa, 1.25 * gap)  # outside the pair, never between them
                cam = {"type": "orbit", "target": attacker, "radius": round(r * k, 2), "height": round(p["height"] / p["radius"] * r * k, 2),
                       "start_deg": 210 + 70 * i, "deg_per_s": p["deg_per_s"]}
            elif typ == "chase":
                cam = {"type": "chase", "target": target, "offset": [round(v * st * k, 2) for v in p["offset"]], "shake": p["shake"]}
            else:  # fixed, placed ahead of the target's path at mid-shot so the ships cross the frame
                f, side, up = _basis(m.vel(target, mid))
                pm = m.pos(target, mid)
                s = max(sa, st, 0.12 * gap) * k
                cam = {"type": "fixed", "pos": add(pm, add(add(mul(f, p["ahead"] * s), mul(side, p["side"] * s)), mul(up, p["up"] * s)))}
            cam["look_at"] = list(both)
            if "from" in cam:
                cam["from"], cam["to"] = [round(v, 2) for v in cam["from"]], [round(v, 2) for v in cam["to"]]
            if "pos" in cam:
                cam["pos"] = [round(v, 2) for v in cam["pos"]]
            shot = {"name": f"C{len(shots) + 1} {typ}", "start": round(t, 4), "end": round(end, 4), "camera": cam}
            cam["lens"] = _fixed_lens(sl, shot, both, fit, lo=lens_min, fps=fps)
            return shot

        # pull back until both ships stay in the frame (a head-on pass or a tight turn outruns the classic distance)
        best = None
        for k in (1.0, 1.35, 1.8, 2.5, 3.5, 5.0):
            shot = make(k)
            share = _inside_share(sl, shot, both, fps)
            if best is None or share > best[0] + 1e-6:
                best = (share, shot)
            if share >= 0.97:
                break
        shot = best[1]
        shots.append(shot)
        t, i = end, i + 1
    return shots


def classic_rig(sl, **kw):
    """The classic cut as a camera rig: camera1..N each keep their own moving path (dolly, orbit, chase from ahead,
    pacing alongside, long lens from behind), the shots switch between them."""
    cams, shots = {}, []
    for k, sh in enumerate(classic_cut(sl, **kw)):
        name = f"camera{k + 1}"
        c = dict(sh["camera"])
        if c["type"] in ("dolly", "fixed"):  # a dolly's move is defined over its own shot
            c["start"], c["end"] = sh["start"], sh["end"]
        elif c["type"] == "orbit":  # keep the angle it had at the cut, whatever its clock
            c["start_deg"] = c.get("start_deg", 0) - c.get("deg_per_s", 20) * sh["start"]
        cams[name] = c
        shots.append({"name": sh["name"], "start": sh["start"], "end": sh["end"], "camera": name})
    return {"cameras": cams, "shots": shots}


PRESETS = {"classic": classic_rig, "tension": auto_cut}  # "classic" is the default (harness.plan / cine pass)
