"""Use a high-detail AI re-render (Google Flow) of one of our own scenes as that scene's target, by measurement only.

The pixels of the AI clip are never used (it may drift toward existing designs); only its numbers are: the same
measurements as harness/compare.py (flash area, flashes, contrast, colour, fill, activity) and the colour classes of
harness/palette.py (how much of the frame is fire/light and what colour it is). Our scene composite is measured the
same way at the same moments, and the differences become shortfalls with the mechanism that fixes them -- exactly like
the reference comparison, one scene at a time. Round trip: fix -> re-render -> send the new mock to Flow again ->
measure again, until the gaps stop shrinking (history in work/<S>/ext/target_history.json).

    python -m harness.target_loop <run> <scene> [--target work/<S>/ext/flow.mp4] [--stretch 2.0]

--stretch: how much the mock was slowed before upload (Flow wants >= 3 s); the target is sped back up by it.
"""
import argparse
import json
import os
import subprocess
import time

from . import compare as C
from . import palette as P
from .core import load_config

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def aligned(tools, target, stretch, out):
    """The target sped back up to our timing (setpts=PTS/stretch), at 24 fps."""
    if os.path.isfile(out) and os.path.getmtime(out) > os.path.getmtime(target):
        return out
    subprocess.run([C._ff(tools), "-y", "-v", "error", "-i", target, "-vf", f"setpts=PTS/{stretch},fps=24",
                    "-an", "-c:v", "libx264", "-crf", "16", out], check=True, creationflags=NOWIN)
    return out


def light_stats(path, dur, step=0.25):
    ts = [step * (k + 0.5) for k in range(max(1, int(dur / step)))]
    return P.stats(P.frames_rgb(path, ts))


def run_target(run, sid, target=None, stretch=2.0):
    tools, _ = load_config()
    ext = os.path.join(run, "work", sid, "ext")
    target = target or os.path.join(ext, "flow.mp4")
    ours = os.path.join(run, "work", sid, "comp", "comp.mp4")
    tgt = aligned(tools, target, stretch, os.path.join(ext, "target_aligned.mp4"))
    T = C.measure(C.frames(tools, tgt))
    O = C.measure(C.frames(tools, ours))
    sf = C.shortfalls(T, O)
    dur = min(len(C.frames(tools, tgt)), len(C.frames(tools, ours))) / C.FPS
    lt, lo = light_stats(tgt, dur), light_stats(ours, dur)
    # fire / light: share of the frame and its colour (the target's explosion is the thing we copy)
    for k in ("light", "body", "haze"):
        a, b = lt[k]["share"], lo[k]["share"]
        if a > 0.01 and (b / a < 0.67 or b / a > 1.5):
            sf.append({"metric": f"{k}_share", "reference": a, "ours": b, "ratio": round(b / a, 2) if a else None,
                       "mechanism": "fx_size" if k == "light" else "look",
                       "what": {"light": "炎と光が画面に占める量", "body": "物体（船体・煙）の量", "haze": "暗いもや・煙の量"}[k]})
    ca, cb = lt["light"]["rgb"], lo["light"]["rgb"]
    if ca and cb and max(abs(x - y) for x, y in zip(ca, cb)) > 30:
        sf.append({"metric": "light_rgb", "reference": ca, "ours": cb, "mechanism": "fx_colour",
                   "what": "炎の色"})
    res = {"scene": sid, "target": os.path.relpath(target, run), "stretch": stretch, "time": time.time(),
           "target_metrics": T, "ours_metrics": O, "target_classes": lt, "ours_classes": lo,
           "shortfalls": sf, "count": len(sf)}
    os.makedirs(ext, exist_ok=True)
    json.dump(res, open(os.path.join(ext, "target.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    hp = os.path.join(ext, "target_history.json")
    hist = json.load(open(hp, encoding="utf-8")) if os.path.isfile(hp) else []
    hist.append({"time": res["time"], "count": len(sf), "metrics": [s["metric"] for s in sf]})
    json.dump(hist, open(hp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return res


def fit(run):
    """Turn every scene's target gaps into sprite settings, integrated over rounds -> <run>/look/fx_fit.json
    (fire colour gain per channel, smoke amount), and drop the run's cached sprites so they are redrawn with it."""
    import glob
    import shutil
    fp = os.path.join(run, "look", "fx_fit.json")
    fit_ = json.load(open(fp, encoding="utf-8")) if os.path.isfile(fp) else {"fire_gain": [1.0, 1.0, 1.0], "smoke_gain": 1.0, "rounds": 0}
    gains, smokes = [], []
    for tp in glob.glob(os.path.join(run, "work", "*", "ext", "target.json")):
        r = json.load(open(tp, encoding="utf-8"))
        if r.get("fitted"):
            continue  # already folded in; measure again after the next render
        ta, oa = r["target_classes"]["light"]["rgb"], r["ours_classes"]["light"]["rgb"]
        if ta and oa:
            gains.append([max(0.6, min(1.5, (a + 8) / (b + 8))) for a, b in zip(ta, oa)])
        th, oh = r["target_classes"]["haze"]["share"], r["ours_classes"]["haze"]["share"]
        if th > 0.01 and oh > 0.005:
            smokes.append(max(0.6, min(1.6, th / oh)))
        r["fitted"] = True
        json.dump(r, open(tp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if not gains and not smokes:
        return fit_
    if gains:
        g = [sum(x[i] for x in gains) / len(gains) for i in range(3)]
        fit_["fire_gain"] = [round(max(0.4, min(2.0, a * b)), 3) for a, b in zip(fit_["fire_gain"], g)]
    if smokes:
        fit_["smoke_gain"] = round(max(0.5, min(2.5, fit_["smoke_gain"] * sum(smokes) / len(smokes))), 3)
    fit_["rounds"] += 1
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    json.dump(fit_, open(fp, "w", encoding="utf-8"), indent=1)
    for k in ("explosion_rgba", "smoke_rgba"):
        shutil.rmtree(os.path.join(run, "assets", "fx", k), ignore_errors=True)
    return fit_


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("scene")
    ap.add_argument("--target")
    ap.add_argument("--stretch", type=float, default=2.0)
    ap.add_argument("--fit", action="store_true", help="fold the gaps into look/fx_fit.json (sprite colours, smoke)")
    a = ap.parse_args()
    r = run_target(a.run, a.scene, a.target, a.stretch)
    print(f"{a.scene}: {r['count']} gaps against the target")
    for s in r["shortfalls"]:
        print(" ", s["metric"], "target", s["reference"], "ours", s["ours"], "->", s["mechanism"], s.get("what", ""))
    if a.fit:
        print("fx_fit", fit(a.run))


if __name__ == "__main__":
    main()
