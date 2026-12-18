# Step 3: lift 2D tracks to absolute 3D coordinates (world = camera at frame 0, Blender axes).
# depth from apparent size: Z = fx * real_size / max(w, h)   (real_size from tags; scale is relative if unknown)
# usage: python lift3d.py <tracks.json> <scene3d.json>
import json, sys, numpy as np
from scipy.ndimage import median_filter, uniform_filter1d

tr = json.load(open(sys.argv[1], encoding="utf-8"))
K = np.array(tr["K"]); Ki = np.linalg.inv(K); fx = K[0, 0]
C = np.diag([1.0, -1.0, -1.0])  # OpenCV camera axes -> Blender camera axes
N = len(tr["R_t0"])
cams = [(C @ np.array(R).T @ C).tolist() for R in tr["R_t0"]]

def interp(arr):
    arr = np.array([np.nan if v is None else v for v in arr], float)
    idx = np.arange(len(arr)); ok = ~np.isnan(arr)
    return np.interp(idx, idx[ok], arr[ok]) if ok.any() else arr

objs = {}
for t in tr["tags"]:
    b = tr["boxes"][t["name"]]
    cx = interp([v[0] + v[2] / 2 if v else None for v in b])
    cy = interp([v[1] + v[3] / 2 if v else None for v in b])
    ext = interp([max(v[2], v[3]) if v else None for v in b])
    ext = uniform_filter1d(median_filter(ext, 9, mode="nearest"), 5, mode="nearest")
    Z = fx * t.get("size", 1.0) / np.maximum(ext, 1.0)
    pos = []
    for f in range(N):
        pc = Z[f] * (Ki @ np.array([cx[f], cy[f], 1.0]))
        pw = C @ (np.array(tr["R_t0"][f]).T @ pc)
        pos.append(pw.tolist())
    objs[t["name"]] = dict(shape=t.get("shape", "ship"), size=t.get("size", 1.0), pos=pos,
                           lost=[v is None for v in b])

json.dump(dict(W=tr["W"], H=tr["H"], fps=tr["fps"], lens=fx / tr["W"] * 36, sensor=36, cams=cams, objects=objs),
          open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False)
print("LIFT_DONE", {n: [round(x, 1) for x in o["pos"][0]] for n, o in objs.items()})
