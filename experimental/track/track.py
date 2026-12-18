# Step 1+2: tag & track objects in a reference clip, estimate camera rotation from the background.
# usage: python track.py <video_or_frames_dir> <tags.json> <out_tracks.json> [--lens 35 --sensor 36]
import cv2, numpy as np, json, sys, os, glob, argparse

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("tags"); ap.add_argument("out")
ap.add_argument("--lens", type=float, default=35); ap.add_argument("--sensor", type=float, default=36)
ap.add_argument("--fps", type=float, default=24)
a = ap.parse_args()

def load_frames(src):
    if os.path.isdir(src):
        return [cv2.imread(p) for p in sorted(glob.glob(os.path.join(src, "*.png")))], a.fps
    cap = cv2.VideoCapture(src); fr = []
    fps = cap.get(cv2.CAP_PROP_FPS) or a.fps
    while True:
        ok, im = cap.read()
        if not ok: break
        fr.append(im)
    return fr, fps

frames, fps = load_frames(a.src)
H, W = frames[0].shape[:2]
fx = a.lens / a.sensor * W
K = np.array([[fx, 0, W / 2], [0, fx, H / 2], [0, 0, 1.0]]); Ki = np.linalg.inv(K)
tags = json.load(open(a.tags, encoding="utf-8"))

def lum(im): return im.max(axis=2)

def obj_color(im, box):
    """Typical colour of the object: median of bright pixels in the central part of its tag box."""
    x, y, w, h = box
    c = im[int(y + h * .3):int(y + h * .7) + 1, int(x + w * .3):int(x + w * .7) + 1].reshape(-1, 3).astype(float)
    c = c[c.max(axis=1) > 40]
    return np.median(c, axis=0) if len(c) else None

def refine(im, box, col, prev_ext=None):
    """Snap a rough box to the blob of the object's own colour (separates a ship in front of a planet)."""
    x, y, w, h = box; cx, cy = x + w / 2, y + h / 2
    m = 0.5; x0 = int(max(0, x - w * m)); y0 = int(max(0, y - h * m))
    x1 = int(min(W, x + w * (1 + m))); y1 = int(min(H, y + h * (1 + m)))
    crop = im[y0:y1, x0:x1].astype(float)
    if crop.size == 0: return None
    if col is not None:
        th = ((np.linalg.norm(crop - col, axis=2) < 45) & (crop.max(axis=2) > 30)).astype(np.uint8) * 255
    else:
        l = crop.max(axis=2); th = (l > max(30, l.max() * 0.35)).astype(np.uint8) * 255
    th = cv2.morphologyEx(th, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, lab, st, cen = cv2.connectedComponentsWithStats(th)
    best, bd = None, 1e9
    for i in range(1, n):
        if st[i, 4] < 6: continue
        d = np.hypot(cen[i][0] + x0 - cx, cen[i][1] + y0 - cy) - 0.02 * st[i, 4]
        if d < bd: bd, best = d, i
    if best is None: return None
    bx, by, bw, bh = st[best, :4]
    ext = max(bw, bh)
    if prev_ext and not (0.6 * prev_ext < ext < 1.6 * prev_ext): return None  # implausible jump in size
    return [float(bx + x0), float(by + y0), float(bw), float(bh)]

def new_tracker(im, box):  # CSRT needs opencv-contrib; plain opencv-python has MIL (the colour re-detect corrects drift)
    make = getattr(cv2, "TrackerCSRT_create", None) or getattr(getattr(cv2, "legacy", None), "TrackerCSRT_create", None) \
        or cv2.TrackerMIL_create
    t = make(); t.init(im, tuple(int(round(v)) for v in box)); return t

boxes = {t["name"]: [None] * len(frames) for t in tags}
trk, cols, refined = {}, {}, {t["name"]: 0 for t in tags}
for t in tags:
    cols[t["name"]] = obj_color(frames[0], t["box"])
    b = refine(frames[0], t["box"], cols[t["name"]], max(t["box"][2], t["box"][3])) or t["box"]
    boxes[t["name"]][0] = b; trk[t["name"]] = new_tracker(frames[0], b)

R = np.eye(3); Rs = [R.tolist()]; cam_inliers = [None]
prev_gray = cv2.cvtColor(frames[0], cv2.COLOR_BGR2GRAY)

def bg_mask(fi):
    m = np.full((H, W), 255, np.uint8)
    for n in boxes:
        b = boxes[n][fi]
        if b: x, y, w, h = b; cv2.rectangle(m, (int(x - w * .3 - 4), int(y - h * .3 - 4)), (int(x + w * 1.3 + 4), int(y + h * 1.3 + 4)), 0, -1)
    return m

for fi in range(1, len(frames)):
    im = frames[fi]
    for n, t in trk.items():
        ok, b = t.update(im)
        b = list(map(float, b)) if ok else boxes[n][fi - 1]
        pb = boxes[n][fi - 1]
        r = refine(im, b, cols[n], max(pb[2], pb[3]) if pb else None) if b else None
        if r:
            boxes[n][fi] = r; trk[n] = new_tracker(im, r); refined[n] += 1
        else:
            boxes[n][fi] = b if ok else None
    # camera rotation from background (stars): homography between consecutive frames
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    p0 = cv2.goodFeaturesToTrack(prev_gray, 500, 0.01, 6, mask=bg_mask(fi - 1))
    Rrel = np.eye(3); inl = 0
    if p0 is not None and len(p0) >= 8:
        p1, st, _ = cv2.calcOpticalFlowPyrLK(prev_gray, gray, p0, None, winSize=(21, 21), maxLevel=3)
        g = st.ravel() == 1
        if g.sum() >= 8:
            Hm, msk = cv2.findHomography(p0[g], p1[g], cv2.RANSAC, 1.0)
            if Hm is not None:
                M = Ki @ Hm @ K
                U, S, Vt = np.linalg.svd(M); Rrel = U @ Vt
                if np.linalg.det(Rrel) < 0: Rrel = -Rrel
                inl = int(msk.sum())
    R = Rrel @ R; Rs.append(R.tolist()); cam_inliers.append(inl)
    prev_gray = gray

json.dump(dict(W=W, H=H, fps=fps, K=K.tolist(), R_t0=Rs, cam_inliers=cam_inliers,
               tags=tags, boxes=boxes, refined_frames=refined), open(a.out, "w", encoding="utf-8"), ensure_ascii=False)
lost = {n: sum(b is None for b in v) for n, v in boxes.items()}
print("TRACK_DONE frames=%d lost=%s refined=%s cam_inliers_min=%s" % (len(frames), lost, refined, min(i for i in cam_inliers[1:] if i is not None)))
