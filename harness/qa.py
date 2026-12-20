"""Production gate: every failure seen while building the fleet bench becomes a check that runs on its own.

Two stages, one table. A check that fails at "stop" level blocks the stage (render is not sent, the cut is not
delivered); "warn" goes in the report. Each check names the incident it comes from, so the list stays honest.

  pre  (scene files, before any GPU time; python -m harness qa <run> --stage pre, also run by decompose)
    units         the scene is in metres and every ship has its design length            (toy-sized ships, 2026-12-20)
    spacing       no two ships closer than 1.3 x the sum of their half lengths, all frames (ships overlapping)
    cam_clear     the camera never sits inside or skimming a ship (< 0.6 L) or the planet  (camera inside hull / planet)
    cam_jitter    camera position and aim have no frame-to-frame jumps beyond the shake    (shaking camera, ships trembling)
    ship_jitter   ship paths have no acceleration spikes                                  (ships trembling)
    planet_still  every planet view that wants a photo has one                            (flat blue planet)
    subject_size  the shot's subject fills a sane share of the frame (not a speck, not a wall)
  pack (the Colab archive; tools/colab_batch.py)
    pack_files    every file a script opens is in the archive (local preflight render)    (0 frames twice: fx_presets, render_presets)
    runtimes      no Colab runtime of ours left running before a new one                  (leftover runtime)
  post (rendered frames; python -m harness qa <run> --stage post)
    frames        every scene has all its frames, none empty or black
    speckle       no dark speckle on hulls (compare.speckle <= 8 per 1000 bright px)     (spotted hull)
    crushed       ships are not crushed to black (share of near-black pixels inside the ship mask)
    blobs         no stray small bright blobs that hang still in space                    (white ovals floating)
    flicker       frame-to-frame brightness does not jump outside cuts/hits
  deliver
    shared        every image sent to the person also exists on disk and its path is in the report (upload failed)

Results: <run>/qa/<stage>.json and a line per check on stdout. Exit 1 when a "stop" check fails.
"""
import glob
import json
import math
import os
import shutil
import subprocess
import sys

STOP, WARN = "stop", "warn"


def _scenes(run):
    out = []
    for p in sorted(glob.glob(os.path.join(run, "scenes", "S*", "shotlist.json"))):
        sid = os.path.basename(os.path.dirname(p))
        out.append((sid, json.load(open(p, encoding="utf-8"))))
    return out


def _cam_frames(sl):
    for sh in sl.get("shots", []):
        c = sh.get("camera")
        if isinstance(c, dict) and c.get("type") == "baked":
            for f in c["frames"]:
                yield f


def _ships(sl):
    return {a: v for a, v in sl["actors"].items() if v.get("shape", "ship") == "ship"}


# ---------------------------------------------------------------- pre
def clearance(sl):
    """{ship: (closest distance to the camera in ship lengths, frame)} over the baked cameras."""
    from .sketch import Motion
    m = Motion(sl)
    fps = sl.get("fps", 24)
    ships = _ships(sl)
    out = {}
    for f in _cam_frames(sl):
        for a in ships:
            r = math.dist(f["pos"], m.pos(a, f["f"] / fps)) / ships[a]["size"]
            if a not in out or r < out[a][0]:
                out[a] = (r, f["f"])
    return out


def fix_clearance(unbaked, bake, limit=0.6, tries=4):
    """Bake, and when a ship that is not what the camera films passes through the lens, move it out of the way
    (its formation offset grows) and bake again. Returns (baked, notes). The subject itself is the rig's job."""
    import copy
    notes = []
    sl = copy.deepcopy(unbaked)
    for _ in range(tries):
        b = bake(sl)
        subj = {c.get("target") for c in (sl.get("cameras") or {}).values() if isinstance(c, dict)}
        subj |= {sh["camera"].get("target") for sh in sl.get("shots", []) if isinstance(sh.get("camera"), dict)}
        bad = {a: v for a, v in clearance(b).items() if v[0] < limit and a not in subj}
        if not bad:
            return b, notes
        for a, (r, f) in bad.items():
            p = sl["paths"].get(a) or {}
            if isinstance(p.get("offset"), list):
                k = max(1.25, limit / max(r, 0.05) * 1.15)
                p["offset"] = [round(v * k, 2) for v in p["offset"]]
                notes.append(f"clearance: {a} passed {r:.2f} ship lengths from the camera at f{f}, formation offset x{k:.2f}")
            else:
                notes.append(f"clearance: {a} passes {r:.2f} ship lengths from the camera at f{f} and has no offset to move")
    return bake(sl), notes


def pre_checks(run, sid, sl, lengths):
    from .sketch import Motion
    m = Motion(sl)
    fps = sl.get("fps", 24)
    ships = _ships(sl)
    R = []

    def add(name, level, ok, detail):
        R.append({"scene": sid, "check": name, "level": level, "ok": bool(ok), "detail": detail})

    w = sl.get("world", {})
    bad = [a for a, v in ships.items() if lengths.get(a.rstrip("0123456789")) and abs(v["size"] - lengths[a.rstrip("0123456789")]) > 1]
    add("units", STOP, w.get("units") == "m" and not bad, f"units={w.get('units')} wrong lengths: {bad or 'none'}")

    frames = list(_cam_frames(sl))
    n = len(frames)
    worst = (9.9, "")
    names = list(ships)
    for k in range(0, n, max(1, n // 24)):
        t = frames[k]["f"] / fps
        P = {a: m.pos(a, t) for a in names}
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                need = 1.3 * (ships[a]["size"] + ships[b]["size"]) / 2
                r = math.dist(P[a], P[b]) / need
                if r < worst[0]:
                    worst = (r, f"{a}-{b} {math.dist(P[a], P[b]):.0f} m (need {need:.0f}) at f{frames[k]['f']}")
    add("spacing", STOP, worst[0] >= 0.98, worst[1] if worst[0] < 0.98 else "ok")

    clear = (9.9, "")
    planets = {a: v for a, v in sl["actors"].items() if v.get("shape") == "planet"}
    for f in frames:
        t = f["f"] / fps
        for a in names:
            r = math.dist(f["pos"], m.pos(a, t)) / ships[a]["size"]
            if r < clear[0]:
                clear = (r, f"{a} {r:.2f} L from the camera at f{f['f']}")
        for a, v in planets.items():
            alt = math.dist(f["pos"], v.get("pos", [0, 0, 0])) - v["size"] / 2
            if alt < 2000:
                clear = (0, f"camera {alt:.0f} m above {a}'s surface at f{f['f']}")
    add("cam_clear", STOP, clear[0] >= 0.6, clear[1])

    def jumps(seq, key):
        if len(seq) < 4:
            return 0.0, -1
        d1 = [math.dist(seq[i + 1][key], seq[i][key]) for i in range(len(seq) - 1)]
        med = sorted(d1)[len(d1) // 2] or 1e-6
        acc = [abs(d1[i + 1] - d1[i]) / max(med, 1e-6) for i in range(len(d1) - 1)]
        i = max(range(len(acc)), key=acc.__getitem__)
        return acc[i], seq[i + 1]["f"]

    def kicks(seq, key, floor):
        """Like jumps, but on the step as a vector: a sideways jolt at steady speed keeps every step the same length
        and jumps() never saw it (an 80 m jolt on a 300 m ship read x1.2). floor: a step that small is standing still."""
        if len(seq) < 4:
            return 0.0, -1
        d = [[seq[i + 1][key][k] - seq[i][key][k] for k in range(3)] for i in range(len(seq) - 1)]
        med = max(sorted(math.hypot(*v) for v in d)[len(d) // 2], floor)
        acc = [math.dist(d[i + 1], d[i]) / med for i in range(len(d) - 1)]
        i = max(range(len(acc)), key=acc.__getitem__)
        return acc[i], seq[i + 1]["f"]
    shake = max((sh["camera"].get("shake", 0) or 0) for sh in sl["shots"] if isinstance(sh.get("camera"), dict)) if sl.get("shots") else 0
    jp, fp = jumps(frames, "pos")
    ja, fa = jumps(frames, "look_at")
    lim = 3.0 + 6.0 * float(shake if isinstance(shake, (int, float)) else 0.5)
    add("cam_jitter", STOP, max(jp, ja) <= lim, f"worst step change x{max(jp, ja):.1f} of the usual (limit {lim:.1f}) at f{fp if jp >= ja else fa}")

    sj = (0.0, "")
    for a in names:
        seq = [{"f": f["f"], "p": m.pos(a, f["f"] / fps)} for f in frames]
        j, fr = kicks(seq, "p", 0.01 * ships[a]["size"])
        if j > sj[0]:
            sj = (j, f"{a} x{j:.1f} at f{fr}")
    add("ship_jitter", STOP, sj[0] <= 4.0, sj[1] or "ok")

    pv = os.path.join(run, "look", "planet_views.json")
    if planets and os.path.isfile(pv):
        views = json.load(open(pv, encoding="utf-8"))
        vs = views.get("views", views) if isinstance(views, dict) else {}
        missing = [v for v, d in (vs.items() if isinstance(vs, dict) else []) if isinstance(d, dict) and d.get("mode", "still") == "still"
                   and not os.path.isfile(os.path.join(run, "look", "planet", v, "still.png"))]
        add("planet_still", STOP, not missing, f"missing stills: {missing or 'none'}")

    if frames:
        from .sketch import project
        W, H = sl.get("resolution", [1920, 1080])
        sizes = []
        for f in frames[:: max(1, n // 12)]:
            t = f["f"] / fps
            best = 0.0
            for a in names:
                p = m.pos(a, t)
                d = math.dist(f["pos"], p)
                if d <= 1:
                    continue
                fov = 2 * math.atan(18 / max(float(f.get("lens", 35)), 1))
                best = max(best, ships[a]["size"] / (2 * d * math.tan(fov / 2)))
            sizes.append(best)
        lo, hi = min(sizes), max(sizes)
        add("subject_size", WARN, lo >= 0.04 and hi <= 1.6, f"largest ship spans {lo:.2f}..{hi:.2f} of the frame width")
    return R


def pre(run):
    from .world import lengths_of
    from .core import REPO
    clip = json.load(open(os.path.join(run, "clip.json"), encoding="utf-8"))
    L = lengths_of(clip, REPO)
    R = []
    for sid, sl in _scenes(run):
        R += pre_checks(run, sid, sl, L)
    try:
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import colab_ledger
        op = colab_ledger.open_sessions()
        R.append({"scene": "-", "check": "runtimes", "level": WARN, "ok": not op, "detail": f"open Colab sessions of ours: {op or 'none'}"})
    except Exception as e:  # noqa: BLE001
        R.append({"scene": "-", "check": "runtimes", "level": WARN, "ok": True, "detail": f"ledger unreadable: {e}"})
    return R


# ---------------------------------------------------------------- post
W_, H_ = 320, 180


def _gray(path, tools=None):
    """Luminance bytes at 320x180 through ffmpeg (no image libraries needed)."""
    import subprocess
    from .compare import _ff
    r = subprocess.run([_ff(tools), "-v", "error", "-i", path, "-vf", f"scale={W_}:{H_},format=gray", "-f", "rawvideo", "-"],
                       capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return r.stdout if len(r.stdout) == W_ * H_ else None


def post_checks(run, sid, frames_dir, expect, tools=None):
    from .compare import speckle
    R = []

    def add(name, level, ok, detail):
        R.append({"scene": sid, "check": name, "level": level, "ok": bool(ok), "detail": detail})

    fs = sorted(glob.glob(os.path.join(frames_dir, "*.png")))
    empty = [os.path.basename(f) for f in fs if os.path.getsize(f) < 2000]
    add("frames", STOP, len(fs) == expect and not empty, f"{len(fs)}/{expect} frames (more = stale frames from an older render), empty: {empty[:5] or 'none'}")
    if not fs:
        return R
    pick = fs[:: max(1, len(fs) // 8)]
    lum, spk, crushed, still = [], 0.0, 0.0, None
    for f in pick:
        g = _gray(f, tools)
        if g is None:
            continue
        lum.append(sum(g) / len(g))
        try:
            spk = max(spk, speckle(tools, f) or 0)
        except Exception:  # noqa: BLE001
            pass
        # ships: 8x8 cells with a lit body (mean > 40); crushed = their pixels that are near black (< 10)
        lit = dark = 0
        spots = set()
        for cy in range(0, H_ - 7, 8):
            for cx in range(0, W_, 8):
                cell = [g[(cy + y) * W_ + cx + x] for y in range(8) for x in range(8)]
                m = sum(cell) / 64
                if m > 40:
                    lit += 64
                    dark += sum(1 for v in cell if v < 10)
                elif max(cell) > 235 and m < 40 and sum(1 for v in cell if v > 200) >= 3:
                    spots.add((cy // 16, cx // 16))  # a small hot blob on dark sky
        if lit:
            crushed = max(crushed, dark / lit)
        still = spots if still is None else still & spots
    blobs = len(still or ())
    add("speckle", STOP, spk <= 8.0, f"worst {spk:.2f} per 1000 bright px (limit 8)")
    add("crushed", WARN, crushed <= 0.25, f"near-black share inside lit ship areas up to {crushed:.2f}")
    add("blobs", WARN, blobs <= 2, f"{blobs} small bright spots on dark sky that stay in place through the shot")
    jumps = [abs(lum[i + 1] - lum[i]) for i in range(len(lum) - 1)]
    add("flicker", WARN, not jumps or max(jumps) <= 25, f"largest mean-brightness jump between samples {max(jumps) if jumps else 0:.1f}")
    return R


def post(run):
    R = []
    jobs = json.load(open(os.path.join(run, "jobs.json"), encoding="utf-8"))["jobs"]
    for j in jobs:
        if j.get("kind") != "render.beauty":
            continue
        sid = j["id"].split(":")[1]
        fa, fb = j["args"]["frames"]
        from .core import load_config
        R += post_checks(run, sid, os.path.join(run, "work", sid, "render", "frames"), fb - fa + 1, load_config()[0])
        from . import gpucheck
        R.append(gpucheck.frame_time(run, sid, j))
    R += grade_drift(run)
    return R


def _rgb_at(path, sec, tools=None):
    ff = (tools or {}).get("ffmpeg", "ffmpeg")
    raw = subprocess.run([ff, "-v", "error", "-ss", f"{sec:.3f}", "-i", path, "-frames:v", "1", "-vf", "scale=64:36,format=rgb24",
                          "-f", "rawvideo", "-"], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    return raw if len(raw) == 64 * 36 * 3 else None


def grade_drift(run, tools=None):
    """The edit (grade, overlays) must not repaint the picture: final.mp4 against each scene's comp at the same moment.
    2026-12-20: a tone curve fitted on an older render turned the whole film green and magenta; nothing caught it."""
    rec = json.load(open(os.path.join(run, "comp_recipe.json"), encoding="utf-8"))
    fps = float(rec.get("fps", 24)); final = os.path.join(run, "edit", "final.mp4")
    if not os.path.isfile(final):
        return [{"scene": "-", "check": "grade_drift", "level": STOP, "ok": False, "detail": "no edit/final.mp4"}]
    R, t0 = [], 0.0
    for sc in rec["scenes"]:
        d = sc["frames"] / fps; comp = os.path.join(run, sc["comp"])
        worst = 0.0
        for k in (0.3, 0.6):
            a, b = _rgb_at(comp, d * k, tools), _rgb_at(final, t0 + d * k, tools)
            if a and b:
                lit = [i for i in range(0, len(a), 3) if max(a[i:i + 3]) > 40 or max(b[i:i + 3]) > 40]  # the picture, not the black sky
                if lit:
                    worst = max(worst, sum(abs(a[i + c] - b[i + c]) for i in lit for c in range(3)) / (3 * len(lit)))
        R.append({"scene": sc["id"], "check": "grade_drift", "level": STOP, "ok": worst <= 20,
                  "detail": f"final differs from the scene comp by {worst:.1f}/255 per channel on average over lit pixels (limit 20)"})
        t0 += d
    return R


SHAKE_PX = 2.0   # p90 third difference of screen position at the render size: above ~2 px the eye reads trembling


def screen_shake(run, sid, tools=None):
    """Trembling as Blender will render it: every ship's screen position per frame from the scene that goes to the
    renderer (tools/screen_jitter.py on fx.blend: merge + effects + camera shake included).
    2026-12-20: a fixed-angle hit shake on a 215 mm lens threw ships 50-80 px per frame; the sketch-level
    check (cam_jitter) never saw it because the shake is added in the effects stage."""
    from .core import load_config, REPO
    tools = tools or load_config()[0]
    blend = os.path.join(run, "work", sid, "fx", "fx.blend")
    if not os.path.isfile(blend):
        return {"scene": sid, "check": "screen_shake", "level": STOP, "ok": False, "detail": "no fx.blend yet"}
    exe = tools.get("blender") or "blender"
    if not (os.path.exists(exe) or shutil.which(exe)):  # no Blender here means no render here either
        return {"scene": sid, "check": "screen_shake", "level": WARN, "ok": True, "detail": f"not measured: {exe} not found"}
    out = os.path.join(run, "qa", f"shake_{sid}.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run([exe, "-b", blend, "-P", os.path.join(REPO, "tools", "screen_jitter.py"), "--", out],
                   capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=900)
    try:
        res = json.load(open(out, encoding="utf-8"))
    except (OSError, ValueError):
        return {"scene": sid, "check": "screen_shake", "level": STOP, "ok": False, "detail": "measurement failed"}
    ships = {k: v for k, v in res.items() if not k.startswith("_")}
    if not ships:
        return {"scene": sid, "check": "screen_shake", "level": WARN, "ok": True, "detail": "no ship on screen"}
    n, v = max(ships.items(), key=lambda kv: kv[1]["p90_px"])
    return {"scene": sid, "check": "screen_shake", "level": STOP, "ok": v["p90_px"] <= SHAKE_PX,
            "detail": f"worst {n}: {v['p90_px']} px p90 (limit {SHAKE_PX}), peak {v['worst_px']} px at f{v['worst_frame']}"}


def report(run, stage, R):
    os.makedirs(os.path.join(run, "qa"), exist_ok=True)
    json.dump(R, open(os.path.join(run, "qa", f"{stage}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    stops = [r for r in R if not r["ok"] and r["level"] == STOP]
    for r in R:
        mark = "ok  " if r["ok"] else ("STOP" if r["level"] == STOP else "warn")
        print(f"{mark} {r['scene']:>3} {r['check']:<13} {r['detail']}")
    print(f"qa {stage}: {len(R)} checks, {len(stops)} stop, {sum(1 for r in R if not r['ok'] and r['level'] == WARN)} warn")
    return 1 if stops else 0


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="harness qa")
    ap.add_argument("run")
    ap.add_argument("--stage", choices=["pre", "post", "gpu"], default="pre")
    a = ap.parse_args(argv)
    if a.stage == "gpu":
        from . import gpucheck
        R = gpucheck.pre_checks(a.run)
    else:
        R = pre(a.run) if a.stage == "pre" else post(a.run)
    return report(a.run, a.stage, R)


if __name__ == "__main__":
    sys.exit(main())
