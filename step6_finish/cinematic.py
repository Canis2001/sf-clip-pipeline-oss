# 工程⑥ 映画調の仕上げ（AIアップスケール後の映像にかける）。
# 色調整（暗部は青緑・明部は暖色・S字コントラスト）、光のにじみ（多段ブルーム）、アナモルフィックの横フレア、
# 色収差、周辺減光、フィルム粒子（コマごとに変化、シード固定）、2.39:1 のシネスコ黒帯。
# usage: python cinematic.py <in.mp4 | frames_dir> <out_dir> [--look film|anime] [--letterbox] [--fps 24]
#   --letterbox は監督がショットを 2.39:1 の枠で組んだ時だけ使う（16:9 で組んだカットに帯をかけると被写体が切れる）
#   出力: <out_dir>/frames/%04d.png（mp4 化は tools/frames_to_mp4_blender.py か ffmpeg）
import sys, os, glob, cv2, numpy as np

a = sys.argv[1:]; SRC, OUT = a[0], a[1]
LOOK = a[a.index("--look") + 1] if "--look" in a else "anime"
LETTER = "--letterbox" in a
os.makedirs(os.path.join(OUT, "frames"), exist_ok=True)
P = {"anime": dict(split=0.35, contrast=0.18, bloom=0.55, streak=0.35, ca=1.2, vig=0.28, grain=0.018, sat=1.08),
     "film":  dict(split=0.6,  contrast=0.28, bloom=0.45, streak=0.25, ca=1.6, vig=0.38, grain=0.03,  sat=0.92)}[LOOK]

def frames():
    if os.path.isdir(SRC):
        for f in sorted(glob.glob(os.path.join(SRC, "*.png"))): yield cv2.imread(f, cv2.IMREAD_UNCHANGED)
    else:
        cap = cv2.VideoCapture(SRC)
        while True:
            ok, im = cap.read()
            if not ok: break
            yield im

def to_f(im):
    im = im.astype(np.float32); return im / (65535.0 if im.max() > 255 else 255.0)

def grade(x):
    lum = x @ np.array([0.114, 0.587, 0.299], np.float32)          # BGR
    s = P["split"]
    shadow = np.array([0.06, 0.03, -0.02], np.float32) * s          # blue-teal in the dark (BGR)
    high = np.array([-0.04, 0.01, 0.05], np.float32) * s            # warm highlights
    w = lum[..., None]
    x = x + shadow * (1 - w) ** 2 + high * w ** 2
    c = P["contrast"]; x = np.clip(x, 0, 1)
    x = np.clip(x + c * (x - 0.5) * 4 * x * (1 - x), 0, 1)          # gentle S-curve: steeper mid-tones, ends fixed
    g = (x @ np.array([0.114, 0.587, 0.299], np.float32))[..., None]
    return np.clip(g + (x - g) * P["sat"], 0, 1)

def bloom(x):
    h, w = x.shape[:2]; br = np.clip(x - 0.72, 0, None) / 0.28
    acc = np.zeros_like(x)
    for k, wt in ((0.01, 0.5), (0.03, 0.3), (0.08, 0.2)):
        r = int(max(h, w) * k) | 1; acc += cv2.GaussianBlur(br, (r, r), 0) * wt
    # anamorphic streak: wide horizontal blur of the brightest parts, tinted blue
    hot = np.clip(x - 0.85, 0, None) / 0.15
    st = cv2.blur(hot, (int(w * 0.25) | 1, 3)) * np.array([1.0, 0.55, 0.3], np.float32)
    return np.clip(x + acc * P["bloom"] + st * P["streak"], 0, 1)

def lens(x, n):
    h, w = x.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); cx, cy = w / 2, h / 2
    dx, dy = (xx - cx) / cx, (yy - cy) / cy; r2 = dx * dx + dy * dy
    k = P["ca"] / max(w, h) * 2.0                                   # chromatic aberration: R out, B in
    out = x.copy()
    for ch, s in ((2, 1 + k * 4), (0, 1 - k * 4)):
        mx = (cx + (xx - cx) * s).astype(np.float32); my = (cy + (yy - cy) * s).astype(np.float32)
        out[..., ch] = cv2.remap(x[..., ch], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    out *= (1 - P["vig"] * np.clip(r2 * 0.5, 0, 1) ** 1.5)[..., None]
    rng = np.random.default_rng(1000 + n)                           # grain changes per frame, same every run
    g = rng.normal(0, 1, (h // 2, w // 2)).astype(np.float32); g = cv2.resize(g, (w, h), interpolation=cv2.INTER_LINEAR)
    lum = (out @ np.array([0.114, 0.587, 0.299], np.float32))[..., None]
    out += g[..., None] * P["grain"] * (0.4 + 0.6 * (1 - lum))      # more grain in the darks
    return np.clip(out, 0, 1)

def letterbox(x):
    h, w = x.shape[:2]; bh = int((h - w / 2.39) / 2)
    if bh > 0: x[:bh] = 0; x[h - bh:] = 0
    return x

n = 0
for im in frames():
    n += 1
    x = to_f(im[..., :3]); x = grade(x); x = bloom(x); x = lens(x, n)
    if LETTER: x = letterbox(x)
    cv2.imwrite(os.path.join(OUT, "frames", "%04d.png" % n), (x * 255 + 0.5).astype(np.uint8))
    if n % 24 == 0: print("FINISH_PROGRESS", n, flush=True)
print("FINISH_DONE", n, os.path.join(OUT, "frames"))
