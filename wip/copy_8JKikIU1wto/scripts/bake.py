"""設計表を、比較する各秒の状態(カメラ・艦の位置と向き・射撃の線分)に焼いて bake.json に書く。Blender 側はこれを読むだけ。"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import CUTS
from rough import Cut, clip_seg, basis
import numpy as np
out = []
for c in CUTS:
    cut = Cut(c)
    for t in c["cmp"]:
        cp, la, lens = cut.camera(t)
        fr = {"cut": c["id"], "t": t, "cam": [list(map(float, cp)), list(map(float, la)), float(lens)],
              "fill": c.get("fill") if (c.get("fill") is not None and t > c.get("fill_white_until", -1)) else ([0.97, 0.98, 1] if c.get("fill") is not None else None),
              "streaks": c.get("streaks"), "actors": [], "fire": []}
        for n, a in c["actors"].items():
            if a.get("until") and t > a["until"]: continue
            if a.get("after") and t < a["after"]: continue
            if a["shape"] == "point": continue
            d = {"name": n, "shape": a["shape"], "size": a["size"], "color": a.get("color"), "side": a.get("side", "def"),
                 "thick": a.get("thick", 0.08), "pos": list(map(float, cut.pos(n, t)))}
            if a["shape"] == "debris": d["count"] = a["count"]
            if a["shape"] == "ship": d["heading"] = list(map(float, cut.heading(n, t)))
            fr["actors"].append(d)
        for fi in c.get("fire", []):
            if not (fi["t"] <= t <= fi["t"] + fi["dur"]): continue
            a0 = cut.resolve(fi["from"], t); a1 = cut.resolve(fi["to"], t); k = (t - fi["t"]) / fi["dur"]
            for j in range(fi.get("n", 1)):
                off = np.array([0, 0, (j - (fi.get("n", 1) - 1) / 2) * 60.0])
                tip = (a1 if fi.get("beam") else a0 + (a1 - a0) * k) + off
                tail = tip - (tip - (a0 + off)) * (1.0 if fi.get("beam") else 0.25)
                fr["fire"].append({"a": list(map(float, tail)), "b": list(map(float, tip)), "color": fi["color"], "width": fi.get("width", 1), "beam": bool(fi.get("beam"))})
        out.append(fr)
json.dump(out, open(sys.argv[1], "w"), indent=0)
print(len(out), "frames baked")
