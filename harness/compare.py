"""Reference vs result, cut by cut: what is worse in ours, measured, and which part of the harness owns the fix.

Each made scene is compared with the reference video, and every shortfall is listed the same way every time. A
shortfall names a *mechanism* (camera rig, staging, framing, effects, look, cutting), not a number to tweak: the
measured reference values are also written to run/reference/targets.json, which the harness reads as defaults, so
the fix is "follow the reference" rather than a new constant.

Pure Python on ffmpeg's raw output (tiny frames), so it runs in the harness's own Python and in CI.

Measures, per time range:
  image_motion   how far the picture slides per second (global shift, % of width / s): a moving camera or a
                 subject crossing the frame
  activity       what changes once that slide is removed (mean abs difference, 0..255): moving ships, beams, fire
  fill           share of the frame that is not empty space (ships, planet, fx)
  subject        share of the frame taken by small bright-coloured objects (ships) without the planet-sized areas
  flashes_per_10s   beats of light (beams, hits, explosions)
  contrast, colour  spread of brightness, saturation
  shot_s         mean shot length (scene changes inside the range)
"""
import math
import os
import subprocess

from .core import load_json, save_json

W, H = 96, 54
FPS = 12

# metric -> (worse when ours is "lower"/"higher"/"different", tolerance ratio, mechanism, what the shortfall means)
METRICS = {
    "image_motion": ("lower", 0.6, "camera",
                     "カメラ（または被写体）の動きが参考より小さい：画面が止まって見える"),
    "activity": ("lower", 0.6, "staging",
                 "画面の中の動き（艦・ビーム・炎）が参考より少ない"),
    "fill": ("lower", 0.6, "framing",
             "画面が参考よりスカスカ（被写体・惑星が小さい）"),
    "subject": ("lower", 0.5, "framing",
                "艦が参考より小さく映っている"),
    "flashes_per_10s": ("lower", 0.5, "fx",
                        "見せ場の光（射撃・被弾・爆発）が参考より少ない"),
    "flash_area": ("lower", 0.5, "fx_size",
                   "光が参考より小さい（当たっても画面が光らない）"),
    "contrast": ("lower", 0.75, "look",
                 "明暗の差が参考より弱い（眠い絵）"),
    "colour": ("lower", 0.6, "look",
               "色が参考より薄い"),
    "shot_s": ("different", 1.6, "cutting",
               "カットの長さが参考と違いすぎる（間延び／せわしない）"),
}
METRICS["speckle"] = ("higher", 2.0, "surface",
                      "船体など明るい面に小さな黒い斑点が散っている（寄りで病気のように見える）")
OWNER = {
    "camera": "harness/camera.py（カメラの軌道 x(t)：参考のカメラ速度 targets.image_motion に合わせる）",
    "staging": "harness/features.py motion_paths（動きの量：参考の activity に合わせる）",
    "framing": "harness/camera.py lens_to_fit（画面に占める大きさ：参考の subject/fill に合わせる）",
    "fx": "harness/decompose.py overlay_events（光の拍数：参考の flashes_per_10s に合わせる）",
    "fx_size": "harness/decompose.py overlay_events（閃光・爆炎の大きさ：calibration.flash_scale で参考の flash_area に寄せる）",
    "look": "harness/merge.py edit_timeline の grade（calibration.grade_contrast で参考の contrast に寄せる）",
    "cutting": "harness/camera.py の切り方（参考の shot_s に合わせる）",
    "surface": "lib/hero_lib.py greeble / step1_models/build_from_spec.py（表面の部品の並べ方と色）",
    "motion": "harness/camera.py envelope_smooth・harness/sketch.py の隊形の向き（艦の震え：jitter が 1 px 以下）",
}


def jitter_rows(run, rows):
    """Shaking, measured on our motion (harness/jitter.py), added to the cut it falls in: the reference is steady."""
    try:
        from .jitter import JITTER_PX, run_jitter
        js = run_jitter(run)
    except Exception:
        return
    for r in rows:
        a, b = r["start"] or 0.0, r["end"] or 1e9
        over = [j for j in js if min(b, j[1]) - max(a, j[0]) > 0.1]  # the scenes that really share the cut
        worst = max(over, key=lambda j: j[4]) if over else None
        r["ours"]["jitter_px"] = worst[4] if worst else 0.0
        r["reference"]["jitter_px"] = None
        if worst and worst[4] > JITTER_PX:
            r["shortfalls"].append({"metric": "jitter_px", "reference": JITTER_PX, "ours": worst[4], "ratio": round(JITTER_PX / worst[4], 2),
                                    "mechanism": "motion", "owner": OWNER["motion"],
                                    "what": f"艦が震えている（{worst[2]} の {worst[3]}、フレーム間 {worst[4]} px）"})


def _ff(tools):
    return (tools or {}).get("ffmpeg") or "ffmpeg"


def frames(tools, path, start=None, end=None):
    """RGB frames at W x H, FPS per second, as bytes objects."""
    cmd = [_ff(tools), "-v", "error"]
    if start is not None:
        cmd += ["-ss", f"{start:.3f}"]
    if end is not None:
        cmd += ["-to", f"{end:.3f}"] if start is None else ["-t", f"{end - start:.3f}"]
    cmd += ["-i", path, "-vf", f"fps={FPS},scale={W}:{H}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = W * H * 3
    return [raw[i:i + n] for i in range(0, len(raw) - n + 1, n)]


def _gray(f):
    return [(f[i] * 30 + f[i + 1] * 59 + f[i + 2] * 11) // 100 for i in range(0, len(f), 3)]


def _shift(a, b, r=4):
    """Global shift of b against a (pixels), by the smallest mean abs difference over a +-r window."""
    best = (1e9, 0, 0)
    for dy in range(-r, r + 1, 1):
        for dx in range(-r, r + 1, 1):
            s = n = 0
            for y in range(max(0, -dy) + r, min(H, H - dy) - r, 2):
                ra, rb = y * W, (y + dy) * W
                for x in range(max(0, -dx) + r, min(W, W - dx) - r, 2):
                    s += abs(a[ra + x] - b[rb + x + dx])
                    n += 1
            if n and s / n < best[0]:
                best = (s / n, dx, dy)
    return best


def measure(fr, cuts_inside=0, dur=None):
    """Numbers for one range of frames (see module doc)."""
    if len(fr) < 2:
        return {}
    gs = [_gray(f) for f in fr]
    mot, act, fill, subj, bright, con, col = [], [], [], [], [], [], []
    for k, f in enumerate(fr):
        g = gs[k]
        lit = sum(1 for v in g if v > 40) / len(g)
        fill.append(lit)
        m = sum(g) / len(g)
        con.append(math.sqrt(sum((v - m) ** 2 for v in g) / len(g)))
        sat = []
        for i in range(0, len(f), 3):
            mx, mn = max(f[i], f[i + 1], f[i + 2]), min(f[i], f[i + 1], f[i + 2])
            if mx > 40:
                sat.append((mx - mn) / mx)
        col.append(sum(sat) / len(sat) if sat else 0.0)
        bright.append(sum(1 for v in g if v > 225) / len(g))
        # small bright-coloured blobs: lit pixels in rows/columns that are not mostly lit (a planet fills whole rows)
        rows_full = {y for y in range(H) if sum(1 for x in range(W) if g[y * W + x] > 40) > 0.6 * W}
        subj.append(sum(1 for y in range(H) if y not in rows_full for x in range(W) if g[y * W + x] > 60) / len(g))
        if k:
            e, dx, dy = _shift(gs[k - 1], g)
            mot.append(math.hypot(dx, dy))
            act.append(e)
    secs = dur or len(fr) / FPS
    flashes, on, peaks = 0, False, []
    base = sorted(bright)[len(bright) // 2]
    for b in bright:
        if not on and b > base + 0.004:
            flashes, on = flashes + 1, True
            peaks.append(b - base)
        elif on and b <= base + 0.002:
            on = False
        elif on:
            peaks[-1] = max(peaks[-1], b - base)
    med = lambda xs: sorted(xs)[len(xs) // 2] if xs else 0.0
    mean = lambda xs: sum(xs) / len(xs) if xs else 0.0
    return {"image_motion": round(100 * mean(mot) * FPS / W, 2), "activity": round(med(act), 2),
            "fill": round(mean(fill), 3), "subject": round(mean(subj), 4),
            "flashes_per_10s": round(10 * flashes / secs, 2), "flash_area": round(mean(peaks), 4) if peaks else None,
            "contrast": round(mean(con), 1),
            "colour": round(mean(col), 3), "shot_s": round(secs / (cuts_inside + 1), 2)}


SW, SH = 320, 180  # tuned on the spotted hull the person flagged (15 per 1000) vs clean hulls (1.5-6) and the reference (0-0.5)


def speckle(tools, path, start=None, end=None, step=0.5):
    """Small dark specks on bright surfaces, per 1000 bright pixels, at 320x180: a dark pixel whose ring 3 px away is
    much brighter on (almost) all sides. A hull covered in dark dots scores high; panel lines (dark on two sides only)
    and the dark sky (no bright ring) do not."""
    cmd = [_ff(tools), "-v", "error"]
    if start is not None:
        cmd += ["-ss", f"{start:.3f}"]
    if end is not None:
        cmd += ["-to", f"{end:.3f}"] if start is None else ["-t", f"{end - start:.3f}"]
    cmd += ["-i", path, "-vf", ("" if path.lower().endswith((".png", ".jpg")) else f"fps={1 / step},") + f"scale={SW}:{SH}:flags=area,format=gray", "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = SW * SH
    vals = []
    for i in range(0, len(raw) - n + 1, n):
        g = raw[i:i + n]
        bright = specks = 0
        for y in range(3, SH - 3):
            row = y * SW
            for x in range(3, SW - 3):
                v = g[row + x]
                if v > 90:
                    bright += 1
                    continue
                ring = (g[row + x - 3], g[row + x + 3], g[row - 3 * SW + x], g[row + 3 * SW + x], g[row - 3 * SW + x - 3],
                        g[row + 3 * SW + x + 3], g[row - 3 * SW + x + 3], g[row + 3 * SW + x - 3])
                if sum(1 for r in ring if v + 60 < r < 225) >= 7:  # a glowing ring (engine nozzle, window) is not paint: skip it
                    specks += 1
        vals.append(1000 * specks / max(bright, 1) if bright > 0.01 * n else 0.0)
    return round(sum(vals) / len(vals), 2) if vals else None


def _same_picture(tools, path, t, d=0.3, limit=22.0):
    """A flash, a fireball or a hit is not a cut: most of the picture just before and just after it is the same."""
    try:
        a, b = frames(tools, path, max(0.0, t - d), max(0.0, t - d) + 0.09), frames(tools, path, t + d, t + d + 0.09)
    except Exception:
        return False
    if not a or not b:
        return False
    ga, gb = _gray(a[0]), _gray(b[0])
    changed = sum(1 for x, y in zip(ga, gb) if abs(x - y) > 40) / len(ga)
    return changed < 0.45  # a cut replaces most of the frame; a flash, a fireball or a beam changes part of it


_CUTS = {}


def _cuts_in(tools, path, a, b):
    from .video import cut_times
    key = (os.path.abspath(path), os.path.getmtime(path) if os.path.exists(path) else 0)
    if key not in _CUTS:
        try:
            _CUTS[key] = cut_times(tools, path)
        except Exception:
            _CUTS[key] = []
    return len([c for c in _CUTS[key] if a + 0.1 < c < b - 0.1])


def shortfalls(ref, ours):
    out = []
    for k, (way, tol, mech, words) in METRICS.items():
        r, o = ref.get(k), ours.get(k)
        if r is None or o is None:
            continue
        if way == "lower":
            bad = r > 0 and o < r * tol
        elif way == "higher":
            bad = o > max(r * tol, 8.0)  # a few dark fittings are fine; a spotted hull is not
        else:
            bad = (r > 0 and o > 0) and (o / r > tol or r / o > tol)
        if bad:
            out.append({"metric": k, "reference": r, "ours": o, "ratio": round(o / r, 2) if r else None,
                        "mechanism": mech, "owner": OWNER[mech], "what": words})
    return out


def compare(tools, run, reference=None, result=None):
    """Per reference cut (from video_study), the same time range of the result; with no study, the whole videos.
    Writes run/compare.json and run/reference/targets.json; returns the list of shortfalls per cut."""
    st_path = os.path.join(run, "reference", "study.json")
    st = load_json(st_path) if os.path.exists(st_path) else None
    reference = reference or (st and st["source"])
    if not reference:
        raise ValueError("no reference: run video_study first or pass reference")
    result = result or os.path.join(run, "edit", "final.mp4")
    ranges = [(c["cut"], c["start"], c["end"]) for c in st["cuts"]] if st else None
    if not ranges:
        ranges = [(0, None, None)]
    rows, targets = [], {}
    for cut, a, b in ranges:
        rf, of = frames(tools, reference, a, b), frames(tools, result, a, b)
        dur = (b - a) if a is not None else None
        R = measure(rf, _cuts_in(tools, reference, a or 0, b or 1e9), dur)
        O = measure(of, _cuts_in(tools, result, a or 0, b or 1e9), dur)
        R["speckle"], O["speckle"] = speckle(tools, reference, a, b), speckle(tools, result, a, b)
        sf = shortfalls(R, O)
        rows.append({"cut": cut, "start": a, "end": b, "reference": R, "ours": O, "shortfalls": sf})
        targets[str(cut)] = R
    jitter_rows(run, rows)
    worst = {}
    for r in rows:
        for s in r["shortfalls"]:
            worst.setdefault(s["mechanism"], []).append(r["cut"])
    out = {"reference": reference, "result": result, "cuts": rows,
           "by_mechanism": {m: {"cuts": c, "owner": OWNER[m]} for m, c in worst.items()},
           "count": sum(len(r["shortfalls"]) for r in rows)}
    cal = calibrate(run, rows)
    if cal:
        out["calibration"] = cal
    save_json(os.path.join(run, "compare.json"), out)
    os.makedirs(os.path.join(run, "reference"), exist_ok=True)
    save_json(os.path.join(run, "reference", "targets.json"), targets)
    return out


def calibrate(run, rows):
    """measured / predicted picture motion of this run (harness.pace predicts from the shot lists), so the next
    decompose turns the reference's measured motion into prediction units. Saved to reference/calibration.json."""
    import glob
    from .pace import predicted, predicted_size, _subjects
    sls = sorted(glob.glob(os.path.join(run, "scenes", "*", "shotlist.json")))
    res = os.path.join(run, "edit", "final.mp4")
    if os.path.exists(res) and any(os.path.getmtime(p) > os.path.getmtime(res) for p in sls):
        return None  # re-planned since that video was made: these shot lists did not make it
    if not sls:
        return None
    pred, size, fires, secs = [], [], 0, 0.0
    for p in sls:
        sl = load_json(p)
        fires += len(sl.get("fire") or [])
        secs += float(sl.get("duration_s", 0))
        for sh in sl.get("shots", []):
            cam = sh["camera"] if isinstance(sh["camera"], dict) else sl.get("cameras", {}).get(sh["camera"], {})
            try:
                pred.append(predicted(sl, sh, _subjects(sl, cam))[0])
                size.append(predicted_size(sl, sh, _subjects(sl, cam)))
            except Exception:
                pass
    meas = [r["ours"].get("image_motion") for r in rows if r["ours"].get("image_motion") is not None]
    if not pred or not meas or sum(pred) <= 0:
        return None
    cal = {"image_motion": round((sum(meas) / len(meas)) / (sum(pred) / len(pred)), 3),
           "measured": round(sum(meas) / len(meas), 2), "predicted": round(sum(pred) / len(pred), 2)}
    fl = [r["ours"].get("flashes_per_10s") for r in rows if r["ours"].get("flashes_per_10s") is not None]
    bf = []  # planet share measured / planned, per scene that placed a backdrop (scene i <-> cut i + 1)
    for i, p in enumerate(sls):
        plan_ = load_json(p).get("backdrop_fill")
        row = next((r for r in rows if r["cut"] == i + 1), None)
        if plan_ and row:
            bf.append(max(0.0, row["ours"]["fill"] - row["ours"]["subject"]) / plan_)
    if bf:
        cal["fill"] = round(sum(bf) / len(bf), 3)
    sb = [r["ours"].get("subject") for r in rows if r["ours"].get("subject") is not None]
    if size and sb and sum(size) > 0:  # measured ship share per predicted disc share
        cal["subject"] = round((sum(sb) / len(sb)) / (sum(size) / len(size)), 3)
    if fires and secs and fl:  # measured light beats per planned shot (thin beams far away barely register)
        cal["flashes_per_10s"] = round(max(0.15, (sum(fl) / len(fl)) / (10 * fires / secs)), 3)
    cal.update(feedback(run, rows))
    save_json(os.path.join(run, "reference", "calibration.json"), cal)
    return cal


def _ratio(rows, k, missing=None):
    """Median over cuts of reference / ours (one big fireball must not outvote every cut that has no light at all).
    `missing`: what ours counts as when the reference has the number and ours has none."""
    rs = []
    for r in rows:
        a, b = r["reference"].get(k), r["ours"].get(k)
        if a and not b and missing:
            b = missing
        if a and b:
            rs.append(a / b)
    rs.sort()
    return rs[len(rs) // 2] if rs else None


def feedback(run, rows):
    """Settings the pipeline cannot predict, stepped toward the reference after every compare (a closed loop, so
    no constant has to be right): flash_scale sizes the edit-layer flashes (area goes with size squared),
    grade_contrast is the edit layer's contrast gain. Each step is clamped so one odd measurement cannot run away."""
    cp = os.path.join(run, "reference", "calibration.json")
    prev = load_json(cp) if os.path.exists(cp) else {}
    clamp = lambda v, a, b: max(a, min(b, v))
    res = os.path.join(run, "edit", "final.mp4")
    made = round(os.path.getmtime(res), 1) if os.path.exists(res) else None
    if made is not None and prev.get("fed_from") == made:  # one step per video: comparing the same video again changes nothing
        return {k: prev[k] for k in ("flash_scale", "grade_contrast", "fed_from", "flash_area_ref") if k in prev}
    out = {"fed_from": made}
    ra = sorted(r["reference"]["flash_area"] for r in rows if r["reference"].get("flash_area"))
    if ra:  # how big one beat of light is in the reference: the floor that makes every hit of ours read as one
        out["flash_area_ref"] = ra[len(ra) // 2]
    # size only from cuts where both have light: a cut with none of ours is a count problem (hits now have a visible
    # floor, decompose.hit_floor), and counting it as tiny would blow the big fireballs up instead
    fa = _ratio(rows, "flash_area")
    if fa:
        out["flash_scale"] = round(clamp(prev.get("flash_scale", 1.0) * clamp(math.sqrt(fa), 0.67, 1.8), 0.5, 4.0), 3)
    cr = _ratio(rows, "contrast")
    if cr:
        out["grade_contrast"] = round(clamp(prev.get("grade_contrast", 1.0) * clamp(cr, 0.8, 1.35), 0.7, 2.0), 3)
    return out


def side_by_side(tools, run, out, every_s=1.0, width=240):
    """Reference (top) and ours (bottom), one frame per `every_s`, as run/compare.png."""
    from .video import probe
    dur = min(probe(tools, out["reference"])["duration_s"], probe(tools, out["result"])["duration_s"])
    n = max(1, int(dur / every_s))
    dst = os.path.join(run, "compare.png")
    vf = f"fps=1/{every_s},scale={width}:-2,tile={n}x1"
    subprocess.run([_ff(tools), "-y", "-v", "error", "-i", out["reference"], "-i", out["result"], "-filter_complex",
                    f"[0]{vf}[a];[1]{vf}[b];[a][b]vstack", "-frames:v", "1", dst], check=True)
    return dst


def report_text(out):
    lines = [f"参考より劣る点：{out['count']}件"]
    for r in out["cuts"]:
        for s in r["shortfalls"]:
            lines.append(f"- カット{r['cut']}：{s['what']}（{s['metric']} 参考 {s['reference']} / 今回 {s['ours']}）→ {s['mechanism']}")
    return "\n".join(lines)
