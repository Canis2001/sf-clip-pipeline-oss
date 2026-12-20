"""Pose sheet: every frame's coordinates fixed and checked BEFORE anything is built or rendered.

Why (2026-12-20, "decide the coordinate system, bow, turrets and camera first and none of this happens"):
the sketch (harness/sketch.py) and Blender (stage1_motion/scene_from_shotlist.py) each worked out positions,
headings and the camera on their own. They drifted apart, and each defect only showed up in rendered frames:
a formation that swung 400 m in one frame when its leader's heading was numeric noise, pursuers that sat still
and then lurched, a camera shake that threw every ship 50-80 px a frame, ships that were specks in every cut.

Now one function computes the poses, and both the checks and Blender read the same numbers:

  frame of reference  metres, right-handed, +Z up. A ship's local +Y is its bow, +X its starboard, +Z its deck.
                      The camera looks along its local -Z with +Y up (Blender's convention).
  per frame           every actor: pos, bow (unit), up (unit), quaternion [w,x,y,z]
                      every firing ship: target, aim (unit, world), elevation over the deck, in_arc
                      camera: pos, look_at, forward, up, lens, quaternion, shot
                      screen: every ship's centre (px) and height (share of the frame)
  checks (stop)       bow_vs_travel  the bow points along the direction of travel (no sideways or backwards flight)
                      turn_rate      a ship turns no faster than its size allows (a 300 m hull does not snap round)
                      flip           bow / up / camera never jump between frames inside a shot
                      turret_arc     every shot leaves the hull from above its deck line towards the target
                      screen_shake   no ship trembles on screen (third difference of its screen position)
  checks (warn)       subject_size   the filmed ship's height on screen against the shot's want_h (from the reference)
                      camera_upright the camera is not upside down

`write(run, sid, sl)` writes scenes/<sid>/poses.json; Blender keys exactly these numbers (no recomputation), and
the motion stage refuses to build a scene whose pose sheet has a failed stop check.
"""
import json
import math
import os

from .sketch import Motion, add, sub, mul, dot, cross, norm, project

FRAME = {"units": "m", "handed": "right", "up": "+Z", "ship_bow": "+Y local", "ship_starboard": "+X local",
         "ship_deck": "+Z local", "camera_forward": "-Z local", "camera_up": "+Y local"}

HEADING_S = 0.25        # direction of travel = chord over +-0.25 s, not the instant tangent
SMOOTH_F = 3.0          # gaussian sigma (frames) on bow and bank: a hull has inertia
TURN_K = 9000.0         # turn limit deg/s = TURN_K / size_m, clamped 6..360 (333 m: 27 deg/s, 20 m fighter: 360)
BOW_MAX_DEG = 35.0      # bow vs travel
FLIP_DEG = 12.0         # per-frame change inside a shot that reads as a jump
CAM_FLIP_DEG = 6.0
ARC_MIN_ELEV = -12.0    # deg below the deck plane a top turret can still fire
SHAKE_PX = 2.0          # px at 960x540 off a 7-frame quadratic fit of the screen track
SIZE_TOL = 0.45         # +-45 % of want_h
ROLL_MAX = 60.0         # deg a hull heels to bring its guns to bear
ROLL_RATE = 35.0        # deg/s
ROLL_EASE_S = 0.6
ARC_MARGIN = 4.0
# Guns and beams, in fractions of the firing ship's length (2026-12-20, "the laser and the ship are out of scale":
# the beam was 3 % of the hull wide plus a 1.8x glow sheath, and started 0.75 lengths ahead of the centre with a
# 36 m flash ball - a bar as thick as the hull, floating in front of it). The gun is a fore turret on the deck.
GUN_FWD = 0.26           # muzzle ahead of the ship's centre
GUN_UP = 0.07            # muzzle above the centre line (the deck turret)
BEAM_R = 0.005           # beam core radius (a 320 m ship: 1.6 m; with the sheath ~6 m across)
BEAM_R_RANGE = (0.002, 0.010)
MUZZLE_R = 0.012         # muzzle flash radius at its peak


def _len(a):
    return math.sqrt(dot(a, a))


def _ang(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, dot(norm(a), norm(b))))))


def _rotate(v, axis, ang):  # Rodrigues
    axis = norm(axis)
    c, s = math.cos(ang), math.sin(ang)
    return add(add(mul(v, c), mul(cross(axis, v), s)), mul(axis, dot(axis, v) * (1 - c)))


def quat_from_basis(x, y, z):
    """Rotation whose local axes are x, y, z (unit, orthogonal) -> [w, x, y, z]."""
    m00, m01, m02 = x[0], y[0], z[0]
    m10, m11, m12 = x[1], y[1], z[1]
    m20, m21, m22 = x[2], y[2], z[2]
    tr = m00 + m11 + m22
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        q = [0.25 * s, (m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s]
    elif m00 > m11 and m00 > m22:
        s = math.sqrt(1.0 + m00 - m11 - m22) * 2
        q = [(m21 - m12) / s, 0.25 * s, (m01 + m10) / s, (m02 + m20) / s]
    elif m11 > m22:
        s = math.sqrt(1.0 + m11 - m00 - m22) * 2
        q = [(m02 - m20) / s, (m01 + m10) / s, 0.25 * s, (m12 + m21) / s]
    else:
        s = math.sqrt(1.0 + m22 - m00 - m11) * 2
        q = [(m10 - m01) / s, (m02 + m20) / s, (m12 + m21) / s, 0.25 * s]
    n = math.sqrt(sum(v * v for v in q))
    return [round(v / n, 6) for v in q]


def _gauss(seq, sigma):
    """Gaussian low-pass of a list of vectors, ends reflected."""
    n = len(seq)
    if n < 3 or sigma <= 0:
        return [list(v) for v in seq]
    r = int(3 * sigma)
    w = [math.exp(-0.5 * (k / sigma) ** 2) for k in range(-r, r + 1)]
    out = []
    for i in range(n):
        acc = [0.0] * len(seq[0]); ws = 0.0
        for d, wt in zip(range(-r, r + 1), w):
            j = i + d
            j = -j if j < 0 else (2 * (n - 1) - j if j >= n else j)
            j = min(max(j, 0), n - 1)
            acc = [a + wt * v for a, v in zip(acc, seq[j])]; ws += wt
        out.append([a / ws for a in acc])
    return out


def handheld(t, shake, dist):
    """Slow operator drift (0.3-1.1 Hz), a share of the distance to the subject: same sway angle near or far.
    Same formula as stage1_motion/scene_from_shotlist.py (used there only when no pose sheet exists)."""
    a = 0.0035 * float(shake) * max(dist, 1.0)
    return mul([math.sin(t * 2.1) + 0.5 * math.sin(t * 5.3 + 1.7),
                math.sin(t * 1.7 + 0.6) + 0.5 * math.sin(t * 6.1 + 2.3),
                0.6 * math.sin(t * 2.6 + 1.1)], a)


def _heading(m, a, t, n_try=6):
    hw = HEADING_S
    for k in range(n_try):
        d = sub(m.pos(a, t + hw), m.pos(a, t - hw))
        if _len(d) > 0.5:
            return norm(d)
        hw *= 2
    return None


def _shot_at(sl, t):
    shots = sl.get("shots") or []
    return next((s for s in shots if s["start"] <= t < s["end"]), shots[-1] if shots else None)


def _cam_basis(cp, la):
    f = norm(sub(la, cp))
    if _len(f) < 1e-9:
        f = [0, 1, 0]
    r = cross(f, [0, 0, 1])
    if _len(r) < 1e-6:  # looking straight up or down: keep the last sensible right vector
        r = [1, 0, 0]
    r = norm(r)
    u = norm(cross(r, f))
    return f, u, r


def bake(sl, fps=None, W=960, H=540):
    fps = fps or sl.get("fps", 24)
    n = int(round(sl["duration_s"] * fps))
    m = Motion(sl)
    ships = [a for a, v in sl["actors"].items() if v.get("shape", "ship") != "planet"]
    others = [a for a in sl["actors"] if a not in ships]
    ts = [f / fps for f in range(n)]
    P = {a: [m.pos(a, t) for t in ts] for a in sl["actors"]}
    # ---- bow: chord heading, held through stops, low-passed, then turn-rate limited by hull size
    bows = {}
    for a in ships:
        raw, last = [], None
        for t in ts:
            h = _heading(m, a, t)
            last = h or last
            raw.append(last)
        first = next((v for v in raw if v), [0, 1, 0])
        raw = [v or first for v in raw]
        sm = [norm(v) for v in _gauss(raw, SMOOTH_F)]
        lim = math.radians(max(6.0, min(360.0, TURN_K / max(sl["actors"][a].get("size", 100), 1)))) / fps
        out = [sm[0]]
        for v in sm[1:]:
            p = out[-1]
            ang = math.acos(max(-1.0, min(1.0, dot(p, v))))
            if ang > lim and _len(cross(p, v)) > 1e-9:
                v = norm(_rotate(p, cross(p, v), lim))
            out.append(v)
        bows[a] = out
    # ---- bank into turns (lateral acceleration), smoothed
    ups = {}
    for a in ships:
        bank = []
        for i, t in enumerate(ts):
            v0, v1 = m.vel(a, t - 1 / fps), m.vel(a, t + 1 / fps)
            acc = mul(sub(v1, v0), fps / 2)
            f = bows[a][i]
            right = norm(cross(f, [0, 0, 1])) if _len(cross(f, [0, 0, 1])) > 1e-6 else [1, 0, 0]
            lat = dot(acc, right)
            bank.append([max(-1.0, min(1.0, -lat / 40.0 * sl["actors"][a].get("bank", 1.0)))])
        bank = [b[0] for b in _gauss(bank, SMOOTH_F * 2)]
        u = []
        for i in range(n):
            f = bows[a][i]
            right = norm(cross(f, [0, 0, 1])) if _len(cross(f, [0, 0, 1])) > 1e-6 else [1, 0, 0]
            up0 = norm(cross(right, f))
            u.append(norm(_rotate(up0, f, bank[i])))
        ups[a] = u
    # ---- guns bear: a ship firing at a target below its deck line rolls towards it (as a warship heels to
    # bring its turrets round) - eased in ROLL_EASE_S before the shot, held, eased out after. The roll is
    # the smallest that puts the line of fire ARC_MARGIN above the arc limit, capped at ROLL_MAX.
    fires = sl.get("fire", [])
    want = {a: [0.0] * n for a in ships}
    for e in fires:
        a = e["from"]
        if a not in want:
            continue
        for i in range(max(0, int(e["t"] * fps)), min(n, int((e["t"] + e.get("dur", 0.35)) * fps) + 1)):
            aim = norm(sub(add(P[e["to"]][i], e.get("miss", [0, 0, 0])), P[a][i]))
            f, u = bows[a][i], ups[a][i]
            sgn = 1 if dot(aim, cross(f, u)) >= 0 else -1  # heel towards the target's side
            k = next((k for k in range(0, int(ROLL_MAX) + 1, 2)
                      if 90 - _ang(aim, _rotate(u, f, sgn * math.radians(k))) >= ARC_MIN_ELEV + ARC_MARGIN), ROLL_MAX)
            if abs(k) > abs(want[a][i]):
                want[a][i] = sgn * float(k)
    roll = {}
    step = ROLL_RATE / fps
    for a in ships:  # reach every wanted heel in time (backward pass), never faster than ROLL_RATE (forward pass)
        r = list(want[a])
        for i in range(n - 2, -1, -1):
            if abs(r[i + 1]) > abs(r[i]) + step and (r[i] == 0 or r[i] * r[i + 1] > 0):
                r[i] = r[i + 1] - math.copysign(step, r[i + 1])
        for i in range(1, n):
            d = r[i] - r[i - 1]
            if abs(d) > step:
                r[i] = r[i - 1] + math.copysign(step, d)
        roll[a] = [v[0] for v in _gauss([[v] for v in r], SMOOTH_F)]
    for a in ships:
        ups[a] = [norm(_rotate(ups[a][i], bows[a][i], math.radians(roll[a][i]))) for i in range(n)]
    # ---- camera (the one solved by harness.camera / sketch), plus the operator's drift
    cams = []
    for i, t in enumerate(ts):
        sh = _shot_at(sl, t)
        cp, la, lens = m.camera(sh, t)
        c = sh["camera"]
        c = sl.get("cameras", {}).get(c, {}) if isinstance(c, str) else c
        if c.get("shake"):
            cp = add(cp, handheld(t, c["shake"], _len(sub(la, cp))))
        f, u, r = _cam_basis(cp, la)
        cams.append({"pos": [round(v, 3) for v in cp], "look_at": [round(v, 3) for v in la], "forward": [round(v, 5) for v in f],
                     "up": [round(v, 5) for v in u], "lens": round(float(lens), 2), "shot": sh.get("name", ""),
                     "shot_i": (sl.get("shots") or []).index(sh) if sh in (sl.get("shots") or []) else 0,
                     "q": quat_from_basis(r, u, mul(f, -1))})
    # ---- turrets: who fires at whom, and can the shot leave the hull from above the deck line
    frames = []
    for i, t in enumerate(ts):
        fr = {"f": i + 1, "t": round(t, 4), "actors": {}, "turrets": {}, "camera": cams[i], "screen": {}}
        for a in ships:
            f, u = bows[a][i], ups[a][i]
            r = norm(cross(f, u))
            fr["actors"][a] = {"pos": [round(v, 3) for v in P[a][i]], "bow": [round(v, 5) for v in f],
                               "up": [round(v, 5) for v in u], "q": quat_from_basis(r, f, u)}
        for a in others:
            fr["actors"][a] = {"pos": [round(v, 3) for v in P[a][i]], "q": [1, 0, 0, 0]}
        for k, e in enumerate(fires):
            if not (e["t"] <= t < e["t"] + e.get("dur", 0.35)) or e["from"] not in bows:
                continue
            sz = sl["actors"][e["from"]].get("size", 100)
            fb, ub = bows[e["from"]][i], ups[e["from"]][i]
            src = add(P[e["from"]][i], add([v * GUN_FWD * sz for v in fb], [v * GUN_UP * sz for v in ub]))
            dst = add(P[e["to"]][i], e.get("miss", [0, 0, 0]))
            aim = norm(sub(dst, src))
            elev = 90 - _ang(aim, ups[e["from"]][i])
            fr["turrets"][f"{e['from']}#{k}"] = {"ship": e["from"], "target": e["to"], "aim": [round(v, 5) for v in aim],
                                                 "elev_deg": round(elev, 1), "bearing_deg": round(_ang(aim, bows[e["from"]][i]), 1),
                                                 "in_arc": elev >= ARC_MIN_ELEV,
                                                 "muzzle": [round(v, 3) for v in src], "beam_r": round(BEAM_R * sz, 3),
                                                 "muzzle_r": round(MUZZLE_R * sz, 3)}
        for a in ships:
            q = project(cams[i]["pos"], cams[i]["look_at"], cams[i]["lens"], P[a][i], W, H)
            if q and -0.25 * W <= q[0] <= 1.25 * W and -0.25 * H <= q[1] <= 1.25 * H:
                h = sl["actors"][a].get("size", 100)
                d = _len(sub(P[a][i], cams[i]["pos"]))
                fl = cams[i]["lens"] / 36.0 * W / H  # focal length in frame heights (sensor 36 mm wide)
                fr["screen"][a] = {"x": round(q[0], 2), "y": round(q[1], 2), "h": round(min(5.0, 0.35 * h / max(d, 1e-3) * fl), 4)}
        frames.append(fr)
    return {"frame": FRAME, "fps": fps, "n": n, "render_px": [W, H], "frames": frames,
            "turn_limit_deg_s": {a: round(max(6.0, min(360.0, TURN_K / max(sl["actors"][a].get("size", 100), 1))), 1) for a in ships}}


def check(sl, ps):
    """-> [{check, level, ok, detail}] over the pose sheet."""
    fps, fr = ps["fps"], ps["frames"]
    ships = [a for a in fr[0]["actors"] if "bow" in fr[0]["actors"][a]] if fr else []
    out = []

    def res(name, level, ok, detail):
        out.append({"check": name, "level": level, "ok": bool(ok), "detail": detail})
    # bow vs travel
    worst = (0, None, None)
    for a in ships:
        for i in range(1, len(fr) - 1):
            v = sub(fr[i + 1]["actors"][a]["pos"], fr[i - 1]["actors"][a]["pos"])
            if _len(v) * fps / 2 < 2.0:
                continue
            ang = _ang(v, fr[i]["actors"][a]["bow"])
            if ang > worst[0]:
                worst = (ang, a, fr[i]["f"])
    res("bow_vs_travel", "stop", worst[0] <= BOW_MAX_DEG,
        f"worst {worst[1]} {worst[0]:.0f} deg off its travel at f{worst[2]} (limit {BOW_MAX_DEG:.0f})" if worst[1] else "no ship moving")
    # turn rate and flips (ships)
    tw, fw = (0, None, None), (0, None, None)
    for a in ships:
        lim = ps["turn_limit_deg_s"][a]
        for i in range(1, len(fr)):
            d = _ang(fr[i]["actors"][a]["bow"], fr[i - 1]["actors"][a]["bow"]) * fps
            if d / lim > tw[0]:
                tw = (d / lim, a, fr[i]["f"])
            du = max(_ang(fr[i]["actors"][a]["up"], fr[i - 1]["actors"][a]["up"]), d / fps)
            if du > fw[0]:
                fw = (du, a, fr[i]["f"])
    res("turn_rate", "stop", tw[0] <= 1.05, f"worst {tw[1]} at {tw[0] * 100:.0f}% of its turn limit at f{tw[2]}" if tw[1] else "-")
    res("flip", "stop", fw[0] <= FLIP_DEG, f"worst {fw[1]} turns {fw[0]:.1f} deg in one frame at f{fw[2]} (limit {FLIP_DEG})" if fw[1] else "-")
    # camera continuity inside a shot, upright
    cw, upr = (0, None), 1.0
    for i in range(1, len(fr)):
        a, b = fr[i - 1]["camera"], fr[i]["camera"]
        upr = min(upr, b["up"][2])
        if a["shot_i"] != b["shot_i"]:
            continue
        d = max(_ang(a["forward"], b["forward"]), _ang(a["up"], b["up"]))
        if d > cw[0]:
            cw = (d, fr[i]["f"])
    res("camera_flip", "stop", cw[0] <= CAM_FLIP_DEG, f"camera turns {cw[0]:.1f} deg in one frame at f{cw[1]} (limit {CAM_FLIP_DEG})")
    res("camera_upright", "warn", upr > 0.0, f"lowest camera up.z {upr:.2f}")
    # beam scale: width against the gun's ship, and the muzzle on the hull
    rs = [(float(e.get("width", 0)) / max(sl["actors"].get(e["from"], {}).get("size", 1), 1), e) for e in sl.get("fire", [])]
    off = [(r, e) for r, e in rs if not BEAM_R_RANGE[0] <= r <= BEAM_R_RANGE[1]]
    res("beam_scale", "stop", not off, (f"{len(off)} beams out of scale, e.g. {off[0][1]['from']} t{off[0][1]['t']} width "
        f"{off[0][0] * 100:.1f}% of the hull (allowed {BEAM_R_RANGE[0] * 100:.1f}-{BEAM_R_RANGE[1] * 100:.1f}%)") if off
        else f"{len(rs)} beams {BEAM_R_RANGE[0] * 100:.1f}-{BEAM_R_RANGE[1] * 100:.1f}% of their ship's length wide")
    far = [(k, f["f"]) for f in fr for k, x in f["turrets"].items()
           if _len(sub(x["muzzle"], f["actors"][x["ship"]]["pos"])) > 0.5 * sl["actors"][x["ship"]].get("size", 100)]
    res("muzzle_on_hull", "stop", not far, f"{len(far)} firing frames with the muzzle off the hull, e.g. {far[0]}" if far
        else "every shot leaves from a turret on its ship")
    # turrets
    bad = [(k, x["elev_deg"], f["f"]) for f in fr for k, x in f["turrets"].items() if not x["in_arc"]]
    res("turret_arc", "stop", not bad, (f"{len(bad)} firing frames below the deck line, e.g. {bad[0][0]} {bad[0][1]} deg at f{bad[0][2]}"
                                        if bad else f"all {sum(len(f['turrets']) for f in fr)} firing frames inside the arc"))
    # screen shake: what is left of the screen track after a local quadratic fit (trembling flips from frame to frame;
    # a fast sweep that slows and turns back is smooth and stays). The third difference counted those sweeps too.
    W, H = ps["render_px"]
    sw = (0, None, None)
    for a in ships:
        runs, cur = [], []
        for f in fr:
            q = f["screen"].get(a)
            if q and (not cur or cur[-1][2] == f["camera"]["shot_i"]):
                cur.append((q["x"], q["y"], f["camera"]["shot_i"], f["f"]))
            else:
                if len(cur) >= 9:
                    runs.append(cur)
                cur = [(q["x"], q["y"], f["camera"]["shot_i"], f["f"])] if q else []
        if len(cur) >= 9:
            runs.append(cur)
        res_ = []
        sg = [-2, 3, 6, 7, 6, 3, -2]  # Savitzky-Golay, 7 frames, quadratic: follows any smooth sweep or turn exactly
        for r in runs:
            for i in range(3, len(r) - 3):
                sx = sum(c * r[i + k - 3][0] for k, c in enumerate(sg)) / 21
                sy = sum(c * r[i + k - 3][1] for k, c in enumerate(sg)) / 21
                res_.append((math.hypot(r[i][0] - sx, r[i][1] - sy) * 960 / W, r[i][3]))
        if res_:
            v = sorted(res_)[int(0.9 * (len(res_) - 1))]
            if v[0] > sw[0]:
                sw = (v[0], a, v[1])
    res("screen_shake", "stop", sw[0] <= SHAKE_PX, f"worst {sw[1]} {sw[0]:.2f} px p90 off its local fit (limit {SHAKE_PX})" if sw[1] else "no ship on screen")
    # subject size per shot
    notes, ok = [], True
    for si, sh in enumerate(sl.get("shots") or []):
        c = sh["camera"] if isinstance(sh["camera"], dict) else sl.get("cameras", {}).get(sh["camera"], {})
        subj = c.get("subject") or c.get("target") or c.get("look_at")
        subj = [subj] if isinstance(subj, str) else [s for s in (subj or []) if isinstance(s, str)]
        if not subj:  # solved / baked cameras: the subject is the ship the shot keeps nearest the frame centre
            W_, H_ = ps["render_px"]
            cand = {}
            for f in fr:
                if f["camera"]["shot_i"] == si:
                    for s, q in f["screen"].items():
                        cand.setdefault(s, []).append(math.hypot(q["x"] - W_ / 2, q["y"] - H_ / 2))
            if cand:
                subj = [min(cand, key=lambda s: sorted(cand[s])[len(cand[s]) // 2] - 50 * len(cand[s]))]
        hs = sorted(f["screen"][s]["h"] for f in fr if f["camera"]["shot_i"] == si for s in subj if s in f["screen"])
        if not hs:
            continue
        med = hs[len(hs) // 2]
        want = sh.get("want_h")
        if want:
            good = abs(med - want) <= SIZE_TOL * want
            ok &= good
            notes.append(f"{sh.get('name', si)[:24]}: {med:.2f} of the frame (want {want:.2f})" + ("" if good else " MISS"))
        else:
            notes.append(f"{sh.get('name', si)[:24]} [{subj[0]}]: {med:.2f} of the frame")
    res("subject_size", "warn", ok, "; ".join(notes) or "no subject")
    return out


def repair_fire(sl, ps, W=960, H=540, notes=None):
    """A shot the ship cannot bear on even when heeled (target far below its deck) moves to the nearest moment
    within +-0.8 s when it can; failing that it is dropped. Returns (sl, ps); notes get one line per change."""
    import copy
    notes = notes if notes is not None else []
    for _ in range(3):
        bad = sorted({int(k.split("#")[1]) for f in ps["frames"] for k, x in f["turrets"].items() if not x["in_arc"]})
        if not bad:
            break
        sl = copy.deepcopy(sl)
        drop = []
        for k in bad:
            e = sl["fire"][k]
            t0 = e["t"]
            for dt in [d * s for d in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8) for s in (1, -1)]:
                t1 = t0 + dt
                if t1 < 0 or t1 + e.get("dur", 0.35) > sl["duration_s"]:
                    continue
                e["t"] = round(t1, 3)
                tst = bake(sl, W=W, H=H)  # with every other shot in place: a ship cannot heel two ways at once
                if all(x["in_arc"] for f in tst["frames"] for kk, x in f["turrets"].items() if kk.endswith(f"#{k}")):
                    notes.append(f"fire {k} {e['from']}->{e['to']} moved {dt:+.1f} s: its guns could not bear at {t0:.2f} s")
                    break
            else:
                e["t"] = t0
                drop.append(k)
                notes.append(f"fire {k} {e['from']}->{e['to']} at {t0:.2f} s dropped: the target stays below its deck line")
        sl["fire"] = [e for k, e in enumerate(sl["fire"]) if k not in drop]
        ps = bake(sl, W=W, H=H)
    return sl, ps


def scale_beams(sl, notes=None):
    """Every beam's width from its gun's ship (BEAM_R x length): the plan never carries a free-hand width."""
    import copy
    sl = copy.deepcopy(sl)
    for e in sl.get("fire", []):
        sz = sl["actors"].get(e.get("from"), {}).get("size")
        if sz:
            w = round(BEAM_R * sz, 2)
            if abs(float(e.get("width", 0)) - w) > 0.01 and notes is not None:
                notes.append(f"beam {e['from']}->{e['to']} t{e['t']}: width {e.get('width')} -> {w} m ({BEAM_R:.3f} x {sz:.0f} m)")
            e["width"] = w
    return sl


def write(run, sid, sl, W=960, H=540, notes=None):
    """Bake, repair what can be repaired in the plan (fire timing), check, write. Returns the pose sheet; the
    possibly repaired shot list is ps["shotlist"] (the caller saves it, so Blender and the sketch agree)."""
    sl = scale_beams(sl, notes)
    ps = bake(sl, W=W, H=H)
    sl, ps = repair_fire(sl, ps, W, H, notes)
    ps["shotlist"] = sl
    ps["checks"] = check(sl, ps)
    ps["ok"] = all(c["ok"] for c in ps["checks"] if c["level"] == "stop")
    p = os.path.join(run, "scenes", sid, "poses.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump({k: v for k, v in ps.items() if k != "shotlist"}, f, separators=(",", ":"))
    return ps
