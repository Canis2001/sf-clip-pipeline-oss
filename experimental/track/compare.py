# Step 5: motion match check. Original tracked boxes vs proxy-scene projected boxes (+ 3D vs ground truth if gt.json).
# usage: python compare.py <tracks.json> <proj2d.json> <scene3d.json> <src_frames_dir_or_video> <preview_dir> <out_dir> [gt.json]
import json, sys, os, glob, cv2, numpy as np

tr, pj, s3 = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:4])
src, prev_dir, out = sys.argv[4], sys.argv[5], sys.argv[6]
gt = json.load(open(sys.argv[7], encoding="utf-8")) if len(sys.argv) > 7 else None
os.makedirs(out, exist_ok=True)
W, H = tr["W"], tr["H"]; N = len(tr["R_t0"])
PASS_CENTER = 0.02 * W   # mean centre error below 2% of width
PASS_SIZE = 0.20         # mean size error below 20%

rep = dict(criteria=dict(center_px=PASS_CENTER, size_rel=PASS_SIZE), objects={})
for n, bx in tr["boxes"].items():
    ce, se = [], []
    for f in range(N):
        b = bx[f]
        if not b: continue
        c = np.array([b[0] + b[2] / 2, b[1] + b[3] / 2]); p = pj[n][f]
        ce.append(float(np.hypot(*(c - np.array(p[:2])))))
        se.append(abs(max(p[2], p[3]) / max(b[2], b[3], 1) - 1))
    r = dict(center_err_mean_px=round(float(np.mean(ce)), 2), center_err_max_px=round(float(np.max(ce)), 2),
             size_err_mean=round(float(np.mean(se)), 3), tracked_frames=len(ce), total_frames=N)
    r["match"] = bool(r["center_err_mean_px"] < PASS_CENTER and r["size_err_mean"] < PASS_SIZE)
    if gt:
        M0 = np.array(gt["frames"][0]["cam"])
        e3 = []
        for f in range(N):
            pg = M0.T @ np.array(gt["frames"][f]["objects"][n]["pos"])
            pr = np.array(s3["objects"][n]["pos"][f])
            e3.append(np.linalg.norm(pr - pg) / np.linalg.norm(pg))
        r["gt_3d_rel_err_mean"] = round(float(np.mean(e3)), 3); r["gt_3d_rel_err_max"] = round(float(np.max(e3)), 3)
        tb = [np.array(gt["frames"][f]["objects"][n]["bbox"][:2]) for f in range(N)]
        r["tracker_vs_gt_center_px"] = round(float(np.mean([np.hypot(*(np.array([bx[f][0] + bx[f][2] / 2, bx[f][1] + bx[f][3] / 2]) - tb[f])) for f in range(N) if bx[f]])), 2)
        r["match_gt"] = bool(r["tracker_vs_gt_center_px"] < PASS_CENTER and r["gt_3d_rel_err_mean"] < 0.15)
        r["match"] = r["match"] and r["match_gt"]
    rep["objects"][n] = r
if gt:  # camera rotation accuracy (relative to frame 0), degrees
    M0 = np.array(gt["frames"][0]["cam"]); C = np.diag([1, -1, -1.0]); errs = []
    for f in range(N):
        Rg = M0.T @ np.array(gt["frames"][f]["cam"]); Rr = np.array(s3["cams"][f])
        d = Rg.T @ Rr; errs.append(np.degrees(np.arccos(np.clip((np.trace(d) - 1) / 2, -1, 1))))
    rep["camera_rot_err_deg"] = dict(mean=round(float(np.mean(errs)), 3), max=round(float(np.max(errs)), 3))
rep["all_match"] = all(o["match"] for o in rep["objects"].values())
json.dump(rep, open(os.path.join(out, "report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# overlay video: left = original + tracked (green) + proxy projection (red), right = proxy preview render
if os.path.isdir(src): orig = [cv2.imread(p) for p in sorted(glob.glob(os.path.join(src, "*.png")))]
else:
    cap = cv2.VideoCapture(src); orig = []
    while True:
        ok, im = cap.read()
        if not ok: break
        orig.append(im)
prev = [cv2.imread(p) for p in sorted(glob.glob(os.path.join(prev_dir, "*.png")))]
vw = cv2.VideoWriter(os.path.join(out, "compare.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), tr["fps"], (W * 2, H))
for f in range(N):
    a = orig[f].copy()
    for n, bx in tr["boxes"].items():
        b = bx[f]
        if b: cv2.rectangle(a, (int(b[0]), int(b[1])), (int(b[0] + b[2]), int(b[1] + b[3])), (0, 255, 0), 1)
        p = pj[n][f]; cv2.rectangle(a, (int(p[0] - p[2] / 2), int(p[1] - p[3] / 2)), (int(p[0] + p[2] / 2), int(p[1] + p[3] / 2)), (0, 0, 255), 1)
    b = prev[f] if f < len(prev) else np.zeros_like(a)
    vw.write(np.hstack([a, b]))
    if f in (0, N // 2, N - 1): cv2.imwrite(os.path.join(out, f"compare_{f:04d}.png"), np.hstack([a, b]))
vw.release()
print("COMPARE_DONE all_match=%s" % rep["all_match"]); print(json.dumps(rep, ensure_ascii=False, indent=1))
