"""Stick-figure storyboard from a shot list: dots, lines and circles, no Blender.

It uses the same motion rules as stage1_motion/scene_from_shotlist.py (Catmull-Rom keys, pursuit with lag and
orbit, chase / orbit / fixed / dolly cameras), so the rough mock shows the framing the real render will have.
Output is a small SVG: a top-down map of every path plus one frame per shot, seen through that shot's camera.
"""
import math

# ---- tiny vector helpers ---------------------------------------------------------------------------
def add(a, b): return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
def sub(a, b): return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
def mul(a, s): return [a[0] * s, a[1] * s, a[2] * s]
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
def norm(a):
    n = math.sqrt(dot(a, a))
    return mul(a, 1 / n) if n > 1e-9 else [0.0, 1.0, 0.0]


HEADING_S = 0.5  # stage1_motion/scene_from_shotlist.py uses the same


class Motion:
    def __init__(self, sl):
        self.sl = sl
        self.cache = {}

    def catmull(self, keys, t):
        ts = [k[0] for k in keys]
        ps = [k[1] for k in keys]
        if len(ps) > 1 and t < ts[0]:  # past the ends: keep the end velocity (as stage1_motion/scene_from_shotlist.py)
            u = (t - ts[0]) / max(ts[1] - ts[0], 1e-6)
            return [ps[0][k] + (ps[1][k] - ps[0][k]) * u for k in range(3)]
        if len(ps) > 1 and t > ts[-1]:
            u = (t - ts[-1]) / max(ts[-1] - ts[-2], 1e-6)
            return [ps[-1][k] + (ps[-1][k] - ps[-2][k]) * u for k in range(3)]
        if t <= ts[0]:
            return list(ps[0])
        if t >= ts[-1]:
            return list(ps[-1])
        i = max(j for j in range(len(ts) - 1) if ts[j] <= t)
        p1, p2 = ps[i], ps[i + 1]  # end segments: mirrored phantom point, as stage1_motion/scene_from_shotlist.py
        p0 = ps[i - 1] if i > 0 else [2 * a - b for a, b in zip(p1, p2)]
        p3 = ps[i + 2] if i + 2 < len(ps) else [2 * b - a for a, b in zip(p1, p2)]
        u = (t - ts[i]) / (ts[i + 1] - ts[i])
        return [0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * u + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * u * u
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * u ** 3) for k in range(3)]

    def pos(self, name, t, depth=0):
        key = (name, round(t, 3))
        if key in self.cache:
            return self.cache[key]
        a = self.sl["actors"][name]
        path = self.sl.get("paths", {}).get(name)
        if path is None or depth > 8:
            p = list(a.get("pos", [0, 0, 0]))
        elif path["type"] == "keys":
            p = self.catmull(path["keys"], t)
        else:
            tgt, lag = path["target"], path.get("lag_s", 1.0)
            p = add(self.pos(tgt, t - lag, depth + 1), path.get("offset", [0, 0, 0]))
            # the leader's heading over +-heading_s (a chord, not the instant tangent): a formation offset of a few
            # hundred metres turns every wobble of the instant direction into visible shaking of the wing ships
            hw = path.get("heading_s", HEADING_S)
            ch = sub(self.pos(tgt, t - lag + hw, depth + 1), self.pos(tgt, t - lag - hw, depth + 1))
            o_ = path.get("offset", [0, 0, 0])
            arm = math.hypot(o_[0], o_[2]) if path.get("formation") else 0.0
            sp = math.sqrt(dot(ch, ch)) / (2 * hw)
            if arm > 0 and sp > 1.0:
                # a formation turns as one body: a wing ship `arm` metres out sweeps sideways at turn_rate * arm.
                # Above ~0.6 of the leader's speed it flies sideways or backwards (S1 blue4: 120 deg off its travel,
                # 2026-12-20). Average the leader's heading over long enough that the sweep stays flyable.
                hw2 = min(8.0, max(hw, 1.6 * arm / sp))
                if hw2 > hw:
                    hw = hw2
                    ch = sub(self.pos(tgt, t - lag + hw, depth + 1), self.pos(tgt, t - lag - hw, depth + 1))
            # a leader at rest (before its path starts, or held by a lag) has no heading: borrow the nearest heading in
            # time instead of a zero vector, or the formation flips its offset when the leader starts (800 m jump)
            k = 1
            while math.sqrt(dot(ch, ch)) < 0.5 and k <= 40:  # metres: below half a metre of travel there is no heading
                for s_ in (1, -1):
                    tt = t - lag + s_ * k * hw
                    ch = sub(self.pos(tgt, tt + hw, depth + 1), self.pos(tgt, tt - hw, depth + 1))
                    if math.sqrt(dot(ch, ch)) >= 0.5:
                        break
                k += 1
            fwd = norm(ch)
            side = norm(cross(fwd, [0, 0, 1]))
            up = norm(cross(side, fwd))
            if path.get("formation"):  # offset in the leader's own frame: the formation turns with it
                o = path.get("offset", [0, 0, 0])
                p = add(self.pos(tgt, t - lag, depth + 1), add(add(mul(side, o[0]), mul(fwd, o[1])), mul(up, o[2])))
            orb = path.get("orbit")
            if orb:
                # an orbit faster than the ship can fly is a ship skidding sideways: the circling speed stays under
                # 0.6 of the leader's speed (period stretched, the radius the director chose is kept)
                sp_ = math.sqrt(dot(ch, ch)) / (2 * hw)
                per = max(orb["period_s"], 2 * math.pi * orb["radius"] / max(0.6 * sp_, 1e-3)) if sp_ > 1.0 else orb["period_s"]
                ang = 2 * math.pi * t / per + math.radians(orb.get("phase_deg", 0))
                p = add(p, mul(add(mul(side, math.cos(ang)), mul(up, math.sin(ang))), orb["radius"]))
        self.cache[key] = p
        return p

    def vel(self, name, t, h=1 / 48):
        return mul(sub(self.pos(name, t + h), self.pos(name, t - h)), 1 / (2 * h))

    def resolve(self, p, t):
        return self.pos(p, t) if isinstance(p, str) else list(p)

    def camera(self, shot, t):
        cp, la, lens = self._camera(shot, t)
        c = shot["camera"]
        c = self.sl["cameras"][c] if isinstance(c, str) else c
        if c.get("swing_deg"):  # any camera may arc around what it looks at during the shot (harness.pace sets it)
            cp = swing(cp, la, c["swing_deg"], (t - shot["start"]) / max(shot["end"] - shot["start"], 1e-6))
        return cp, la, lens

    def _camera(self, shot, t):
        c = shot["camera"]
        if isinstance(c, str):  # a named camera of the rig: it runs on its own clock, the shot only picks it
            cam = self.sl["cameras"][c]
            shot = {"start": cam.get("start", 0.0), "end": cam.get("end", self.sl["duration_s"]), "camera": cam, "_rig": c}
            c = cam
        typ, ts = c["type"], t - shot["start"]
        if typ == "keys":  # x(t): position, look-at and lens keyed in time, eased between keys
            return keyed_camera(c["keys"], t, self)
        if typ in ("over_shoulder", "follow", "detail", "baked"):  # solved per frame by harness.camera
            from . import camera as K
            if typ != "baked":
                key = ("cam", shot.get("_rig") or id(shot))
                if key not in self.cache:
                    self.cache[key] = {"type": "baked", "frames": K.Solver(self.sl).shot_frames(shot)}
                c = self.cache[key]
            return K.baked_at(c, t, self.sl.get("fps", 24))
        if typ == "fixed":
            cp = list(c["pos"])
        elif typ == "chase":
            tg = c["target"]
            v = norm(self.vel(tg, t))
            side = norm(cross(v, [0, 0, 1]))
            up = cross(side, v)
            o = c.get("offset", [0, -60, 15])
            cp = add(self.pos(tg, t), add(add(mul(side, o[0]), mul(v, o[1])), mul(up, o[2])))
        elif typ == "orbit":
            ang = math.radians(c.get("start_deg", 0) + c.get("deg_per_s", 20) * ts)
            cp = add(self.resolve(c["target"], t), [math.cos(ang) * c["radius"], math.sin(ang) * c["radius"], c.get("height", 0)])
        elif typ == "track":  # world-space offset that follows the target
            cp = add(self.pos(c["target"], t), list(c.get("offset", [0, -60, 15])))
        else:  # dolly
            u = ts / max(shot["end"] - shot["start"], 1e-6)
            u = u * u * (3 - 2 * u)
            cp = add(mul(c["from"], 1 - u), mul(c["to"], u))
        look = c.get("look_at", c.get("target"))
        if isinstance(look, list) and look and isinstance(look[0], str):
            ps = [self.pos(n, t) for n in look]
            la = mul([sum(p[k] for p in ps) for k in range(3)], 1 / len(ps))
        else:
            la = self.resolve(look, t)
        return cp, la, c.get("lens", 35)


def swing(cp, la, deg, u):
    """The camera position turned about the vertical through its look-at point by deg * (u - 0.5), u = 0..1 over the
    shot: the camera arcs around its subject, so the picture keeps moving even when the camera rides with it."""
    a = math.radians(deg * (min(max(u, 0.0), 1.0) - 0.5))
    dx, dy = cp[0] - la[0], cp[1] - la[1]
    return [la[0] + dx * math.cos(a) - dy * math.sin(a), la[1] + dx * math.sin(a) + dy * math.cos(a), cp[2]]


def keyed_camera(keys, t, m=None):
    """keys: [{"t", "pos": [x,y,z], "look_at": [x,y,z] | actor | [actors], "lens"}], sorted by t; smoothstep between."""
    def la_of(k):
        la = k.get("look_at", [0, 0, 0])
        if isinstance(la, str):
            return m.pos(la, t)
        if isinstance(la, list) and la and isinstance(la[0], str):
            ps = [m.pos(n, t) for n in la]
            return mul([sum(p[i] for p in ps) for i in range(3)], 1 / len(ps))
        return list(la)
    if t <= keys[0]["t"]:
        a = b = keys[0]; u = 0.0
    elif t >= keys[-1]["t"]:
        a = b = keys[-1]; u = 0.0
    else:
        j = next(i for i in range(1, len(keys)) if keys[i]["t"] >= t)
        a, b = keys[j - 1], keys[j]
        u = (t - a["t"]) / max(b["t"] - a["t"], 1e-6)
        u = u * u * (3 - 2 * u)
    cp = add(mul(a["pos"], 1 - u), mul(b["pos"], u))
    la = add(mul(la_of(a), 1 - u), mul(la_of(b), u))
    return cp, la, a.get("lens", 35) * (1 - u) + b.get("lens", a.get("lens", 35)) * u


def project(cp, la, lens, p, w, h):
    f = norm(sub(la, cp))
    r = norm(cross(f, [0, 0, 1]))
    u = cross(r, f)
    d = sub(p, cp)
    z = dot(d, f)
    if z <= 1e-3:
        return None
    fp = lens / 36.0 * w
    return w / 2 + dot(d, r) / z * fp, h / 2 - dot(d, u) / z * fp, z, fp


def _rgb(c, fallback="#888"):
    if not c:
        return fallback
    return "#%02x%02x%02x" % tuple(int(max(0, min(1, x)) * 255) for x in c[:3])


def frame_svg(sl, shot, t, x0, y0, w, h, m=None, fs=9, bg="#0b0f17", border="#3a4558", ink="#9fb0c8", beam="#7fe0ff", tone=1.0):
    """One camera frame at time t, as SVG elements inside a w x h box at (x0, y0)."""
    m = m or Motion(sl)
    k = fs / 9
    cp, la, lens = m.camera(shot, t)
    cid = f"c{int(x0)}_{int(y0)}"
    out = [f'<clipPath id="{cid}"><rect x="{x0}" y="{y0}" width="{w}" height="{h}"/></clipPath>',
           f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="{bg}"/>', f'<g clip-path="url(#{cid})">']
    items = []
    for name, a in sl["actors"].items():
        q = project(cp, la, lens, m.pos(name, t), w, h)
        if q:
            items.append((q[2], name, a, q))
    for _, name, a, (x, y, z, fp) in sorted(items, key=lambda i: -i[0]):  # far first
        col = _rgb([c * tone for c in a.get("color", [0.5, 0.5, 0.5])])
        rad = max(1.5, min(w, a["size"] / 2 * fp / z))
        if not (-rad < x < w + rad and -rad < y < h + rad):
            continue
        X, Y = x0 + x, y0 + y
        if a.get("shape") == "planet":
            out.append(f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="{rad:.1f}" fill="none" stroke="{col}" stroke-width="1.5"/>')
            continue
        # ship: a dot, a nose line along its motion, and a short fading trail
        nose = project(cp, la, lens, add(m.pos(name, t), mul(norm(m.vel(name, t)), a["size"] * 0.8)), w, h)
        trail = [project(cp, la, lens, m.pos(name, t - k * 0.15), w, h) for k in range(1, 6)]
        pts = [f"{x0 + q[0]:.1f},{y0 + q[1]:.1f}" for q in trail if q]
        if pts:
            out.append(f'<polyline points="{X:.1f},{Y:.1f} {" ".join(pts)}" fill="none" stroke="{col}" stroke-opacity=".35" stroke-width="{k:.1f}"/>')
        if nose:
            out.append(f'<line x1="{X:.1f}" y1="{Y:.1f}" x2="{x0 + nose[0]:.1f}" y2="{y0 + nose[1]:.1f}" stroke="{col}" stroke-width="{max(1, min(3, rad / 6)) * k:.1f}" stroke-linecap="round"/>')
        out.append(f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="{max(2, min(rad / 4, 5)) * k:.1f}" fill="{col}"/>')
        out.append(f'<text x="{X + 6 * k:.1f}" y="{Y - 6 * k:.1f}" fill="{ink}" font-size="{fs}">{name}</text>')
    for f in sl.get("fire", []):  # beams that are on screen around this moment
        if 0 <= t - f["t"] <= 0.5 and f.get("from") in sl["actors"] and f.get("to") in sl["actors"]:
            a = project(cp, la, lens, m.pos(f["from"], t), w, h)
            b = project(cp, la, lens, add(m.pos(f["to"], t), f.get("miss", [0, 0, 0])), w, h)
            if a and b:
                out.append(f'<line x1="{x0 + a[0]:.1f}" y1="{y0 + a[1]:.1f}" x2="{x0 + b[0]:.1f}" y2="{y0 + b[1]:.1f}" stroke="{beam}" stroke-width="{1.5 * k:.1f}"/>')
    out.append(f'</g><rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="none" stroke="{border}"/>')
    return out


def map_svg(sl, x0, y0, w, h, m=None):
    """Top-down map (X right, Y up) of every path over the clip."""
    m = m or Motion(sl)
    dur = sl["duration_s"]
    ts = [dur * i / 40 for i in range(41)]
    tracks = {n: [m.pos(n, t) for t in ts] for n, a in sl["actors"].items() if a.get("shape") != "planet"}
    pts = [p for tr in tracks.values() for p in tr] or [[0, 0, 0]]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    span = max(max(xs) - min(xs), max(ys) - min(ys), 50) * 1.15
    s = min(w, h) / span

    def P(p):
        return x0 + w / 2 + (p[0] - cx) * s, y0 + h / 2 - (p[1] - cy) * s

    out = [f'<clipPath id="m{int(x0)}"><rect x="{x0}" y="{y0}" width="{w}" height="{h}"/></clipPath>',
           f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="#10141c" stroke="#3a4558"/>', f'<g clip-path="url(#m{int(x0)})">']
    for n, tr in tracks.items():
        col = _rgb(sl["actors"][n].get("color"))
        out.append('<polyline points="' + " ".join("%.1f,%.1f" % P(p) for p in tr) + f'" fill="none" stroke="{col}" stroke-width="1.5"/>')
        x, y = P(tr[-1])
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{col}"/>')
    for f in sl.get("fire", []):
        if f.get("from") in tracks and f.get("to") in sl["actors"]:
            (x1, y1), (x2, y2) = P(m.pos(f["from"], f["t"])), P(m.pos(f["to"], f["t"]))
            out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#7fe0ff" stroke-opacity=".6" stroke-dasharray="3 2"/>')
    for sh in sl["shots"]:  # where each shot's camera sits at its middle
        t = (sh["start"] + sh["end"]) / 2
        cp, la, _ = m.camera(sh, t)
        (x1, y1), (x2, y2) = P(cp), P(la)
        out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#f0c040" stroke-opacity=".5"/>'
                   f'<rect x="{x1 - 3:.1f}" y="{y1 - 3:.1f}" width="6" height="6" fill="#f0c040"/>')
    out.append(f'</g><text x="{x0 + 2}" y="{y0 + h + 12}" fill="#6c7a90" font-size="10">上面図・黄＝カメラ</text>')
    return out


def storyboard_svg(sl, fw=192, fh=108, light=True):
    """Map + one frame per shot (middle of the shot), laid out in a row. Light by default (white paper, darker ink)."""
    m = Motion(sl)
    shots = sl["shots"]
    W = fh + 8 + len(shots) * (fw + 8)
    H = fh + 16
    el = map_svg(sl, 0, 0, fh, fh, m)
    if light:
        el = [e.replace('fill="#10141c" stroke="#3a4558"', 'fill="#f6f8fc" stroke="#d5dcea"') for e in el]
    fkw = dict(bg="#ffffff", border="#d5dcea", ink="#5b6b82", beam="#00a3d9", tone=0.72) if light else {}
    for i, sh in enumerate(shots):
        x = fh + 8 + i * (fw + 8)
        el += frame_svg(sl, sh, (sh["start"] + sh["end"]) / 2, x, 0, fw, fh, m, **fkw)
        label = (sh.get("name") or f"C{i + 1}")[:28].replace("&", "&amp;").replace("<", "&lt;")
        el.append(f'<text x="{x + 2}" y="{fh + 12}" fill="{"#5b6b82" if light else "#9fb0c8"}" font-size="10">{label} · {sh["start"]:g}-{sh["end"]:g}s</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
            f'font-family="system-ui, sans-serif">' + "".join(el) + "</svg>")


def frame_doc(sl, i, w=640, h=360):
    """Shot i alone, at its middle, as a standalone 16:9 SVG (for the explorer's viewfinder)."""
    sh = sl["shots"][i]
    el = frame_svg(sl, sh, (sh["start"] + sh["end"]) / 2, 0, 0, w, h, fs=13, bg="#ffffff", border="none",
                   ink="#5b6b82", beam="#00a3d9", tone=0.72)  # light viewfinder: darker ship colors read on white
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="Bahnschrift, system-ui, sans-serif">' + "".join(el) + "</svg>"


def map_doc(sl, w=220):
    el = map_svg(sl, 0, 0, w, w)
    el = [e for e in el if not e.startswith("</g><text")] + ["</g>"]
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {w}">' + "".join(el).replace('fill="#10141c" stroke="#3a4558"', 'fill="none" stroke="none"') + "</svg>"
