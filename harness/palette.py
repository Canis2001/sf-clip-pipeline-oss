"""Match the reference's colours by measurement, not by hand-picked constants.

Each reference still and each of our frames is shrunk to 160 px and its pixels sorted into classes:
  sky   - near-black background (luma < 8)
  haze  - dim glow over the background, nebula or planet night side (8 <= luma < 48)
  body  - lit surfaces of planet and hulls with little colour (48 <= luma <= 200, chroma < 70)
  light - flashes, fire, beams (luma > 200)
For each class: its share of the frame and its median colour. derive() turns the reference's numbers into
  planet: parameters for step4_fx/planet_real.py (surface colours spread around the reference's body colour)
  haze:   colour and strength of a soft background glow added in the edit layer, sized by how much more haze the
          reference has than we do.
Written to <run>/look/palette.json; render jobs read it (anime_look.py --planet real --planet-json ...), the composite
reads the haze. python -m harness.palette <run>
"""
import glob
import json
import os
import subprocess
import sys

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
W = 160
CLASSES = ("sky", "haze", "body", "light")


def _tool(name):
    try:
        from .core import load_config
        return load_config()[0].get(name) or name
    except Exception:
        return name


def _ffmpeg():
    return _tool("ffmpeg")


def frames_rgb(path, times=None, w=W):
    """[(w, h, bytes rgb24)] for an image, or for a video at the given times (s)."""
    ff = _ffmpeg()
    out = []
    for t in (times or [None]):
        a = [ff, "-v", "error"] + (["-ss", f"{t:.3f}"] if t is not None else []) + [
            "-i", path, "-frames:v", "1", "-vf", f"scale={w}:-2", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        r = subprocess.run(a, capture_output=True, creationflags=NOWIN)
        b = r.stdout
        if b and len(b) % (3 * w) == 0:
            out.append((w, len(b) // (3 * w), b))
    return out


def _cls(r, g, b):
    y = 0.299 * r + 0.587 * g + 0.114 * b
    if y < 8:
        return "sky"
    if y < 48:
        return "haze"
    if y > 200:
        return "light"
    if max(r, g, b) - min(r, g, b) < 70:
        return "body"
    return "light"  # saturated mid tones: fire, beams, paint highlights


def _median(vals):
    if not vals:
        return None
    s = sorted(vals)
    return s[len(s) // 2]


def stats(frames):
    """Share of each class and median colour of each class, over all frames."""
    cnt = {c: 0 for c in CLASSES}
    cols = {c: ([], [], []) for c in CLASSES}
    tot = 0
    for w, h, b in frames:
        for i in range(0, len(b), 3):
            r, g, bl = b[i], b[i + 1], b[i + 2]
            c = _cls(r, g, bl)
            cnt[c] += 1
            if (i // 3) % 2 == 0:  # every other pixel is plenty for a median
                cols[c][0].append(r); cols[c][1].append(g); cols[c][2].append(bl)
            tot += 1
    tot = max(tot, 1)
    def y75(c):  # brightness of the lit three quarters (the planet's sunny side, not its terminator)
        ys = sorted(0.299 * r + 0.587 * g + 0.114 * b for r, g, b in zip(*cols[c]))
        return round(ys[int(len(ys) * 0.75)], 1) if ys else None
    return {c: {"share": round(cnt[c] / tot, 4), "y75": y75(c),
                "rgb": [_median(v) for v in cols[c]] if cols[c][0] else None} for c in CLASSES}


QS = (0.05, 0.2, 0.4, 0.6, 0.75, 0.88, 0.95, 0.99)


def quantiles(frames):
    """Per channel r, g, b: the values at QS of all pixels (for histogram matching)."""
    ch = ([], [], [])
    for w, h, b in frames:
        for i in range(0, len(b), 6):
            ch[0].append(b[i]); ch[1].append(b[i + 1]); ch[2].append(b[i + 2])
    out = []
    for v in ch:
        v.sort()
        out.append([v[min(len(v) - 1, int(q * len(v)))] for q in QS] if v else [])
    return out


def ref_frames(run):
    return [f for p in sorted(glob.glob(os.path.join(run, "reference", "cut*_*.png"))) for f in frames_rgb(p)]


def comp_frames(run, every_s=1.0, fps=24):
    """Our scene composites before the edit grade (so the curve is measured against what it will be applied to)."""
    out = []
    for c in sorted(glob.glob(os.path.join(run, "work", "S*", "comp", "comp.mp4"))):
        r = subprocess.run([_tool("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", c],
                           capture_output=True, text=True, creationflags=NOWIN)
        try:
            dur = float(r.stdout.strip())
        except ValueError:
            continue
        out += frames_rgb(c, [every_s * (k + 0.5) for k in range(max(1, int(dur / every_s)))])
    return out


def tone_curve(ref_q, our_q, strength=0.7):
    """ffmpeg curves points per channel mapping our quantiles onto the reference's (0..1, x strictly rising)."""
    pts = []
    for rq, oq in zip(ref_q, our_q):
        p, last = [(0.0, 0.0)], 0.0
        for x, y in zip(oq, rq):
            x, y = x / 255, y / 255
            if x > last + 0.01 and x < 0.99:
                p.append((round(x, 3), round(y, 3))); last = x
        p.append((1.0, 1.0))
        # a partial, smooth match: move 70% of the way, and keep every segment's slope within 0.4..2.5 so different
        # picture content (black space vs a big planet) cannot posterize or crush the image
        q = [(0.0, 0.0)]
        for x, y in p[1:]:
            y = x + strength * (y - x)
            px, py = q[-1]
            y = min(max(y, py + 0.4 * (x - px)), py + 2.5 * (x - px))
            q.append((x, round(min(1.0, y), 3)))
        pts.append(" ".join(f"{x}/{y}" for x, y in q))
    return {"r": pts[0], "g": pts[1], "b": pts[2]}


def ref_stats(run):
    fs = sorted(glob.glob(os.path.join(run, "reference", "cut*_*.png")))
    return stats([f for p in fs for f in frames_rgb(p)])


def our_stats(run, every_s=1.0):
    v = os.path.join(run, "edit", "final.mp4")
    if not os.path.isfile(v):
        return None
    ff = _tool("ffprobe")
    r = subprocess.run([ff, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", v],
                       capture_output=True, text=True, creationflags=NOWIN)
    try:
        dur = float(r.stdout.strip())
    except ValueError:
        return None
    ts = [every_s * (k + 0.5) for k in range(int(dur / every_s))]
    return stats(frames_rgb(v, ts))


def _lin(c):
    """sRGB 0..255 -> linear 0..1 (Blender colours)."""
    v = c / 255
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def _scale(rgb, k):
    return [round(min(1.0, _lin(min(255, v * k))), 4) for v in rgb]


def derive(ref, ours=None, prev_strength=None, prev_gain=None):
    body = ref["body"]["rgb"] or [110, 110, 100]
    haze = ref["haze"]["rgb"] or [20, 28, 50]
    # the reference planet is lit like a rock: one body colour, darker and lighter variants, no bright ocean
    planet = {"ocean": _scale(body, 0.42), "shallow": _scale(body, 0.6), "land": _scale(body, 0.9),
              "desert": _scale(body, 1.15), "ice": _scale(body, 1.05), "sea_level": 0.42, "clouds": 0.12,
              "city_strength": 0.0, "atmo": _scale(haze, 4.0), "atmo_strength": 1.2}
    # surface brightness: lit planet / hull pixels should be as bright as the reference's (luma of the 'body' class);
    # the albedo gain is integrated round over round in linear light (ratio ** 2.2)
    def _y(c):
        return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2] if c else None
    gain = prev_gain or 1.0
    yr, yo = ref["body"].get("y75") or _y(ref["body"]["rgb"]), ((ours or {}).get("body") or {}).get("y75")
    if yr and yo:
        gain = max(0.05, min(4.0, gain * (yr / yo) ** 2.2))
    planet = {k: ([round(min(1.0, x * gain), 4) for x in v] if k in ("ocean", "shallow", "land", "desert", "ice") else v)
              for k, v in planet.items()}
    planet["albedo_gain"] = round(gain, 4)
    # haze strength is integrated round over round: each round adds what is still missing (or takes back the excess)
    gap = ref["haze"]["share"] - ((ours or {}).get("haze", {}).get("share", 0.0))
    k = round(max(0.0, min(0.8, (prev_strength or 0.0) + 0.8 * gap)), 3)
    return {"planet": planet,
            "haze": {"rgb": haze, "strength": 0.0, "would_be": k, "gap": round(gap, 4),
                     "note": "off: the reference's 8-48 luma band is mostly its dark planet; the tone curve covers it"},
            "ref": ref, "ours": ours}


def write(run, probe=None):
    ref = ref_stats(run)
    rq = quantiles(ref_frames(run))
    cf = comp_frames(run)
    oq = quantiles(cf) if cf else None
    ours = our_stats(run)
    prev = load(run)
    fv = os.path.join(run, "edit", "final.mp4")
    # integrate only over a render that already used the previous palette (else re-running would double-count)
    used = prev and os.path.isfile(fv) and os.path.getmtime(fv) > prev.get("written", 0)
    if probe:  # a test still rendered with the current palette stands in for the video
        ours, used = stats(frames_rgb(probe)), True  # (a raw still has no edit-layer haze: haze is not integrated)
    d = derive(ref, ours, ((prev or {}).get("haze") or {}).get("strength") if used and not probe else None,
               ((prev or {}).get("planet") or {}).get("albedo_gain") if used else None)
    import time as _t
    d["written"] = _t.time()
    if oq:
        d["tone"] = {"ref_q": rq, "ours_q": oq, "curves": tone_curve(rq, oq)}
    os.makedirs(os.path.join(run, "look"), exist_ok=True)
    p = os.path.join(run, "look", "palette.json")
    json.dump(d, open(p, "w", encoding="utf-8"), indent=1)
    return p, d


def load(run):
    p = os.path.join(run, "look", "palette.json")
    return json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else None


if __name__ == "__main__":
    p, d = write(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print(p)
    for k in ("ref", "ours"):
        if d[k]:
            print(k, {c: (d[k][c]["share"], d[k][c]["rgb"]) for c in CLASSES})
    print("haze", d["haze"], "albedo_gain", d["planet"]["albedo_gain"])
