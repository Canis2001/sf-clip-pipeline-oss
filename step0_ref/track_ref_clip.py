# Track moving ships in a short reference shot (frames captured from the screen, fixed or slow camera)
# and turn them into per-time trajectories: screen position, apparent size, and a monocular 3D estimate.
# usage: python track_ref_clip.py <frames_dir> <out_dir> --dt 0.25 --hfov 70 [--sky 30,120] [--minarea 12]
# 3D note: one camera gives direction exactly but distance only up to scale. Distance here is
#   Z = f * L / w  with L = 1 "ship length" per track, so X/Y/Z are in units of that ship's own length.
#   Give real lengths later (or match to our own ship sizes) to get metres.
import sys, os, glob, json, math, cv2, numpy as np
a = sys.argv[1:]; SRC, OUT = a[0], a[1]
def opt(k, d): return a[a.index(k) + 1] if k in a else d
DT = float(opt("--dt", "0.25")); HFOV = float(opt("--hfov", "70")); MINA = int(opt("--minarea", "12"))
Y0, Y1 = [int(v) for v in opt("--sky", "30,120").split(",")]
os.makedirs(OUT, exist_ok=True)
frames = sorted(glob.glob(os.path.join(SRC, "*.png")))
ims = [cv2.imread(p) for p in frames]
H, W = ims[0].shape[:2]; F = (W / 2) / math.tan(math.radians(HFOV / 2)); cx, cy = W / 2, H / 2

def detect(im):
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    m = (g > 85).astype(np.uint8)
    m[:Y0] = 0; m[Y1:] = 0
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))      # drop single-pixel stars
    m = cv2.dilate(m, np.ones((3, 3), np.uint8))                            # join hull pieces of one ship
    n, lab, st, cen = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, n):
        x, y, w, h, ar = st[i]
        if ar < MINA or w > W * 0.5: continue
        out.append({"x": float(cen[i][0]), "y": float(cen[i][1]), "w": float(w), "h": float(h), "area": int(ar)})
    return out

dets = [detect(im) for im in ims]
tracks = []                      # each: list of (frame index, det)
for fi, ds in enumerate(dets):
    used = set()
    for tr in tracks:
        li, ld = tr[-1]
        if li != fi - 1: continue
        # predict with last velocity
        px, py = ld["x"], ld["y"]
        if len(tr) > 1: px += ld["x"] - tr[-2][1]["x"]; py += ld["y"] - tr[-2][1]["y"]
        best, bd = None, 22.0
        for j, d in enumerate(ds):
            if j in used: continue
            dd = math.hypot(d["x"] - px, d["y"] - py) + 0.3 * abs(d["w"] - ld["w"])
            if dd < bd: best, bd = j, dd
        if best is not None: used.add(best); tr.append((fi, ds[best]))
    for j, d in enumerate(ds):
        if j not in used: tracks.append([(fi, d)])

res = []
for k, tr in enumerate(t for t in tracks if len(t) >= 6):
    pts = []
    for fi, d in tr:
        z = F * 1.0 / max(d["w"], 1.0)                                       # distance in own lengths
        X = (d["x"] - cx) / F * z; Y = -(d["y"] - cy) / F * z
        pts.append({"t": round(fi * DT, 3), "px": round(d["x"], 1), "py": round(d["y"], 1), "w_px": d["w"],
                    "az_deg": round(math.degrees(math.atan2(d["x"] - cx, F)), 2),
                    "el_deg": round(math.degrees(math.atan2(cy - d["y"], F)), 2),
                    "X": round(X, 2), "Y": round(Y, 2), "Z": round(z, 2)})
    # smooth Z (size is noisy) with a straight-line fit over time, then heading from the 3D velocity
    ts = np.array([p["t"] for p in pts]); zs = np.array([p["Z"] for p in pts])
    A = np.vstack([ts, np.ones_like(ts)]).T; zc = A @ np.linalg.lstsq(A, zs, rcond=None)[0]
    for p, z in zip(pts, zc):
        s = z / p["Z"]; p["Z"] = round(float(z), 2); p["X"] = round(p["X"] * s, 2); p["Y"] = round(p["Y"] * s, 2)
    v = np.array([pts[-1][c] - pts[0][c] for c in ("X", "Y", "Z")]) / (pts[-1]["t"] - pts[0]["t"])
    sp = float(np.linalg.norm(v))
    res.append({"id": f"obj{k:02d}", "frames": len(pts),
                "screen_motion_px_per_s": [round((pts[-1]["px"] - pts[0]["px"]) / (pts[-1]["t"] - pts[0]["t"]), 1),
                                           round((pts[-1]["py"] - pts[0]["py"]) / (pts[-1]["t"] - pts[0]["t"]), 1)],
                "size_change": round(pts[-1]["w_px"] / pts[0]["w_px"], 2),
                "vel_lengths_per_s": [round(float(c), 2) for c in v],
                "heading_yaw_deg": round(math.degrees(math.atan2(v[0], -v[2])), 1) if sp > 1e-6 else None,
                "points": pts})
json.dump({"source": SRC, "dt": DT, "hfov_deg": HFOV, "image": [W, H], "camera": "fixed (assumed)",
           "units": "X right, Y up, Z away from camera, in each object's own length", "tracks": res},
          open(os.path.join(OUT, "tracks.json"), "w"), indent=1)

vis = ims[-1].copy(); rng = np.random.default_rng(3)
for r in res:
    c = tuple(int(v) for v in rng.integers(80, 255, 3))
    p = [(int(q["px"]), int(q["py"])) for q in r["points"]]
    for i in range(1, len(p)): cv2.line(vis, p[i - 1], p[i], c, 1, cv2.LINE_AA)
    cv2.circle(vis, p[-1], 3, c, -1); cv2.putText(vis, r["id"][3:], (p[-1][0] + 4, p[-1][1] - 4), 0, 0.35, c, 1, cv2.LINE_AA)
cv2.imwrite(os.path.join(OUT, "tracks.png"), cv2.resize(vis, (W * 2, H * 2), interpolation=cv2.INTER_CUBIC))
print("TRACKS", len(res), [(r["id"], r["frames"], r["screen_motion_px_per_s"], r["size_change"]) for r in res])
