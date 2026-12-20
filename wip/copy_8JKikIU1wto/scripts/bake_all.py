"""全フレーム(24fps)の状態を焼く。カットの外(隙間)は黒。 usage: bake_all.py out.json [fps] [start_s] [end_s]"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import CUTS
from rough import Cut
import numpy as np
fps = int(sys.argv[2]) if len(sys.argv) > 2 else 24
t0 = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0; t1 = float(sys.argv[4]) if len(sys.argv) > 4 else 257.0
L = lambda x: [float(v) for v in x]
out = []
for f in range(int(round(t0 * fps)), int(round(t1 * fps))):
    t = f / fps; c = next((c for c in CUTS if c["start"] <= t < c["end"]), None)
    if c is None:
        out.append({"f": f, "cut": "GAP", "t": t, "cam": [[0, 0, 0], [0, 1, 0], 35.0], "fill": [0, 0, 0], "actors": [], "fire": []}); continue
    cut = Cut(c); cp, la, lens = cut.camera(t)
    fill = None
    if c.get("fill") is not None: fill = c["fill"] if t > c.get("fill_white_until", -1) else [0.97, 0.98, 1]
    fr = {"f": f, "cut": c["id"], "t": t, "cam": [L(cp), L(la), float(lens)], "fill": fill, "streaks": c.get("streaks"), "actors": [], "fire": []}
    for n, a in c["actors"].items():
        if a.get("until") and t > a["until"]: continue
        if a.get("after") and t < a["after"]: continue
        if a["shape"] == "point": continue
        d = {"name": n, "shape": a["shape"], "size": a["size"], "color": a.get("color"), "side": a.get("side", "def"), "thick": a.get("thick", 0.08), "pos": L(cut.pos(n, t))}
        if a["shape"] == "debris": d["count"] = a["count"]
        if a["shape"] == "ship": d["heading"] = L(cut.heading(n, t))
        fr["actors"].append(d)
    for fi in c.get("fire", []):
        if not (fi["t"] <= t <= fi["t"] + fi["dur"]): continue
        a0 = cut.resolve(fi["from"], t); a1 = cut.resolve(fi["to"], t); k = (t - fi["t"]) / fi["dur"]
        for j in range(fi.get("n", 1)):
            off = np.array([0, 0, (j - (fi.get("n", 1) - 1) / 2) * 60.0])
            tip = (a1 if fi.get("beam") else a0 + (a1 - a0) * k) + off
            tail = tip - (tip - (a0 + off)) * (1.0 if fi.get("beam") else 0.25)
            fr["fire"].append({"a": L(tail), "b": L(tip), "color": fi["color"], "width": fi.get("width", 1), "beam": bool(fi.get("beam"))})
    out.append(fr)
json.dump(out, open(sys.argv[1], "w"))
print(len(out), "frames baked")
