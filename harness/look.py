"""G2 (image style) work, docs/PRODUCTION_PLAN.ja.md section 3:
  look.keyframe  pick key moments from the locked G1 motion and draw the bars-and-circles composition guide (PNG + SVG);
  look.still     the AI Studio (Nano Banana 3, Web) request per scene, handed to a person or a browser operator;
  look/look.json scene -> chosen key image, style pack, palette, outsource (flow) ; written when the person picks.

    python -m harness look <run> [--scene S1]
"""
import math
import os
import struct
import zlib

from .core import load_json, save_json
from .sketch import Motion, add, frame_doc, mul, norm, project

GUIDE_W, GUIDE_H = 960, 540


def keyframes(sl, n_max=3):
    """The middle of every shot plus the moment with most shots fired, at most n_max, in time order."""
    shots = sl.get("shots") or []
    ts = [round((s["start"] + s["end"]) / 2, 2) for s in shots]
    fire = sorted(f["t"] for f in sl.get("fire", []))
    if fire:
        best, cnt = fire[0], 0
        for f in fire:
            c = sum(1 for g in fire if f <= g <= f + 1.0)
            if c > cnt:
                best, cnt = f, c
        ts.append(round(best + 0.3, 2))
    ts = sorted(set(ts))
    if len(ts) > n_max:  # keep evenly spread ones, always the busiest moment
        step = (len(ts) - 1) / (n_max - 1)
        ts = sorted({ts[round(i * step)] for i in range(n_max)})
    return ts


def _shot_at(sl, t):
    sh = sl.get("shots") or []
    return next((s for s in sh if s["start"] <= t < s["end"]), sh[-1] if sh else None)


class _Canvas:
    def __init__(self, w, h, bg=(11, 15, 23)):
        self.w, self.h = w, h
        self.px = bytearray(bytes(bg) * (w * h))

    def dot(self, x, y, c, a=1.0):
        x, y = int(x), int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            for k in range(3):
                self.px[i + k] = int(self.px[i + k] * (1 - a) + c[k] * a)

    def disc(self, cx, cy, r, c, ring=None):
        r = max(1.0, r)
        for y in range(int(cy - r), int(cy + r) + 1):
            if not 0 <= y < self.h:
                continue
            for x in range(int(cx - r), int(cx + r) + 1):
                d = math.hypot(x - cx, y - cy)
                if (ring is None and d <= r) or (ring is not None and r - ring <= d <= r):
                    self.dot(x, y, c)

    def line(self, x0, y0, x1, y1, c, wdt=1, a=1.0):
        n = int(max(abs(x1 - x0), abs(y1 - y0), 1))
        for i in range(n + 1):
            x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
            for dx in range(-(wdt // 2), wdt // 2 + 1):
                for dy in range(-(wdt // 2), wdt // 2 + 1):
                    self.dot(x + dx, y + dy, c, a)

    def png(self, path):
        raw = b"".join(b"\x00" + bytes(self.px[y * self.w * 3:(y + 1) * self.w * 3]) for y in range(self.h))

        def chunk(t, d):
            return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def guide_png(sl, t, path, w=GUIDE_W, h=GUIDE_H, m=None):
    """The composition guide: planets as rings, ships as discs with a nose line and trail, beams as lines."""
    m = m or Motion(sl)
    sh = _shot_at(sl, t)
    cp, la, lens = m.camera(sh, t)
    cv = _Canvas(w, h)
    items = []
    for name, a in sl["actors"].items():
        q = project(cp, la, lens, m.pos(name, t), w, h)
        if q:
            items.append((q[2], name, a, q))
    for _, name, a, (x, y, z, fp) in sorted(items, key=lambda i: -i[0]):
        col = tuple(int(255 * min(1, max(0, c))) for c in a.get("color", [0.5, 0.5, 0.5]))
        rad = a["size"] / 2 * fp / z
        if a.get("shape") == "planet":
            cv.disc(x, y, min(rad, 4 * w), col, ring=3)
            continue
        if not (-rad < x < w + rad and -rad < y < h + rad):
            continue
        for k in range(1, 6):
            q = project(cp, la, lens, m.pos(name, t - k * 0.15), w, h)
            if q:
                cv.line(x, y, q[0], q[1], col, 1, 0.35)
        nose = project(cp, la, lens, add(m.pos(name, t), mul(norm(m.vel(name, t)), a["size"] * 0.8)), w, h)
        if nose:
            cv.line(x, y, nose[0], nose[1], col, max(1, min(5, int(rad / 6))))
        cv.disc(x, y, max(3, min(rad / 3, 40)), col)
    for f in sl.get("fire", []):
        if 0 <= t - f["t"] <= 0.5 and f.get("from") in sl["actors"] and f.get("to") in sl["actors"]:
            a = project(cp, la, lens, m.pos(f["from"], t), w, h)
            b = project(cp, la, lens, add(m.pos(f["to"], t), f.get("miss", [0, 0, 0])), w, h)
            if a and b:
                cv.line(a[0], a[1], b[0], b[1], (127, 224, 255), 2)
    cv.png(path)
    return path


PACK_WORDS = {
    "cel": "cel-shaded 3D anime look, clean ink outlines, two-tone shading, saturated accents, crisp starfield",
    "real": "photoreal VFX look, physically based materials, volumetric light, film grain",
    "mixed": "realistic planet and space, cel-shaded ships with ink outlines, anime-style effects",
}


def request_md(sid, sl, ts, pack, guides):
    ships = [n for n, a in sl["actors"].items() if a.get("shape", "ship") != "planet"]
    planets = [n for n, a in sl["actors"].items() if a.get("shape") == "planet"]
    lines = [f"# {sid}: key images (Google AI Studio, Nano Banana 3, Web)", "",
             "Attach each guide PNG and paste the prompt under it. Make 2-4 candidates per guide, keep the composition",
             "(where each disc is, its size, which way the nose line points). Original designs only: no existing",
             "franchise ships, names or logos.", "",
             f"Style: {PACK_WORDS.get(pack, pack)}", ""]
    for t, g in zip(ts, guides):
        sh = _shot_at(sl, t)
        lines += [f"## t = {t:.2f} s  ({os.path.basename(g)})", "",
                  f"Space battle frame, 16:9. Camera: {sh.get('camera', {}).get('type', 'fixed')} shot. "
                  f"Ships at the coloured discs ({', '.join(ships)}), the line from each disc is its bow direction; "
                  f"cyan lines are gunfire beams. {('Planet ring = ' + ', '.join(planets) + '.') if planets else ''} "
                  f"Style: {PACK_WORDS.get(pack, pack)}.", ""]
    lines += ["Save the chosen images as look/" + sid + "/key_<t>.png and tell Claude which one to use."]
    return "\n".join(lines)


def prepare(run, only=None):
    """look.keyframe + the look.still request for every scene; look/look.json gets a skeleton entry per scene."""
    plan = load_json(os.path.join(run, "scene_plan.json"))
    clip = load_json(os.path.join(run, "clip.json"))
    pack = clip.get("look", {}).get("style_pack", "cel")
    lj_p = os.path.join(run, "look", "look.json")
    lj = load_json(lj_p) if os.path.exists(lj_p) else {"version": 1, "style_pack": pack, "scenes": {}}
    out = {}
    for s in plan["scenes"]:
        sid = s["id"]
        if only and sid != only:
            continue
        sl = load_json(os.path.join(run, s.get("shotlist", f"scenes/{sid}/shotlist.json")))
        m = Motion(sl)
        ts = keyframes(sl)
        guides = []
        for t in ts:
            g = os.path.join(run, "look", sid, f"guide_t{t:.2f}.png")
            guide_png(sl, t, g, m=m)
            i = next((k for k, sh in enumerate(sl["shots"]) if sh["start"] <= t < sh["end"]), 0)
            open(g[:-4] + ".svg", "w", encoding="utf-8").write(frame_doc(sl, i))
            guides.append(g)
        req = os.path.join(run, "look", sid, "request.md")
        open(req, "w", encoding="utf-8").write(request_md(sid, sl, ts, pack, guides))
        e = lj["scenes"].setdefault(sid, {"key_image": None, "style_pack": pack, "palette": None, "outsource": None,
                                          "candidates": 3})
        e["keyframes"] = ts
        out[sid] = {"keyframes": ts, "guides": [os.path.relpath(g, run) for g in guides], "request": os.path.relpath(req, run)}
    save_json(lj_p, lj)
    return out
