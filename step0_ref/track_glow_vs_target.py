# Track engine glows (bright red/orange spots) of attacking fighters in a moving-camera shot, and express
# their motion relative to the big target ship by removing the camera motion (homography on the target's surface).
# usage: python track_glow_vs_target.py <frames_dir> <out_dir> --dt 0.25 [--hue red]
import sys, os, glob, json, math, cv2, numpy as np
a = sys.argv[1:]; SRC, OUT = a[0], a[1]
def opt(k, d): return a[a.index(k) + 1] if k in a else d
DT = float(opt("--dt", "0.25")); os.makedirs(OUT, exist_ok=True)
ims = [cv2.imread(p) for p in sorted(glob.glob(os.path.join(SRC, "*.png")))]
H, W = ims[0].shape[:2]

def glows(im):
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    m = (((hsv[..., 0] < 12) | (hsv[..., 0] > 165)) & (hsv[..., 1] > 70) & (hsv[..., 2] > 150)).astype(np.uint8)
    m = cv2.dilate(m, np.ones((3, 3), np.uint8))
    n, lab, st, cen = cv2.connectedComponentsWithStats(m)
    return [(float(cen[i][0]), float(cen[i][1]), int(st[i][4])) for i in range(1, n) if st[i][4] >= 6], m

# camera motion: features on everything except the glows, frame k -> frame 0 (the target's surface dominates)
orb = cv2.ORB_create(1500); bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
Hs = [np.eye(3)]
for k in range(1, len(ims)):
    g0 = cv2.cvtColor(ims[k - 1], cv2.COLOR_BGR2GRAY); g1 = cv2.cvtColor(ims[k], cv2.COLOR_BGR2GRAY)
    mk0 = 255 - cv2.dilate(glows(ims[k - 1])[1] * 255, np.ones((9, 9), np.uint8))
    mk1 = 255 - cv2.dilate(glows(ims[k])[1] * 255, np.ones((9, 9), np.uint8))
    k0, d0 = orb.detectAndCompute(g0, mk0); k1, d1 = orb.detectAndCompute(g1, mk1)
    mt = sorted(bf.match(d1, d0), key=lambda m: m.distance)[:400]
    p1 = np.float32([k1[m.queryIdx].pt for m in mt]); p0 = np.float32([k0[m.trainIdx].pt for m in mt])
    Hk, inl = cv2.findHomography(p1, p0, cv2.RANSAC, 2.0)
    Hs.append(Hs[-1] @ Hk)                                # maps frame k into frame 0 coordinates
    print("cam", k, "inliers", int(inl.sum()), "shift_px", np.round(Hk[:2, 2], 1).tolist())

dets = [glows(im)[0] for im in ims]
tracks = []
for fi, ds in enumerate(dets):
    used = set()
    for tr in tracks:
        li, (lx, ly, _) = tr[-1]
        if li != fi - 1: continue
        best, bd = None, 18.0
        for j, (x, y, ar) in enumerate(ds):
            if j in used: continue
            dd = math.hypot(x - lx, y - ly)
            if dd < bd: best, bd = j, dd
        if best is not None: used.add(best); tr.append((fi, ds[best]))
    for j, d in enumerate(ds):
        if j not in used: tracks.append([(fi, d)])

res = []
for k, tr in enumerate(t for t in tracks if len(t) >= 6):
    pts = []
    for fi, (x, y, ar) in tr:
        q = Hs[fi] @ np.array([x, y, 1.0]); q = q[:2] / q[2]
        pts.append({"t": round(fi * DT, 3), "screen": [round(x, 1), round(y, 1)], "on_target": [round(float(q[0]), 1), round(float(q[1]), 1)]})
    d = np.array(pts[-1]["on_target"]) - np.array(pts[0]["on_target"]); T = pts[-1]["t"] - pts[0]["t"]
    res.append({"id": f"glow{k:02d}", "frames": len(pts), "vs_target_px_per_s": [round(float(d[0] / T), 1), round(float(d[1] / T), 1)],
                "direction_deg_on_screen": round(math.degrees(math.atan2(-d[1], d[0])), 1), "points": pts})
json.dump({"source": SRC, "dt": DT, "image": [W, H], "note": "on_target = position in frame-0 coordinates of the target ship (camera motion removed)",
           "tracks": res}, open(os.path.join(OUT, "glow_tracks.json"), "w"), indent=1)
vis = ims[0].copy()
for r in res:
    p = [tuple(int(v) for v in q["on_target"]) for q in r["points"]]
    for i in range(1, len(p)): cv2.line(vis, p[i - 1], p[i], (0, 255, 255), 1, cv2.LINE_AA)
    cv2.circle(vis, p[-1], 3, (0, 255, 0), -1); cv2.putText(vis, r["id"][4:], (p[-1][0] + 4, p[-1][1] - 4), 0, 0.35, (0, 255, 0), 1)
cv2.imwrite(os.path.join(OUT, "glow_tracks.png"), cv2.resize(vis, (W * 2, H * 2), interpolation=cv2.INTER_CUBIC))
print("GLOW_TRACKS", [(r["id"], r["frames"], r["vs_target_px_per_s"], r["direction_deg_on_screen"]) for r in res])
