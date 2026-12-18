# Stack the anime layers: ships+background (opaque) + effects (RGBA on transparent), with glow added in 2D.
# The effects layer can be re-rendered, recoloured or swapped for a library clip without touching the ships.
# usage: python layer_comp.py <ships_frames_dir> <fx_frames_dir> <out_dir> [--glow 0.8] [--core 1.0] [--tint 1.0,0.95,0.9] [--offset 0]
#   --offset N : shift the effect timing by N frames (positive = later)
import sys, os, glob, cv2, numpy as np
a = sys.argv[1:]
SH, FX, OUT = a[0], a[1], a[2]
def opt(k, d): return a[a.index(k) + 1] if k in a else d
GLOW = float(opt("--glow", "0.8")); CORE = float(opt("--core", "1.0")); OFF = int(opt("--offset", "0"))
TINT = np.array([float(x) for x in opt("--tint", "1,1,1").split(",")])[::-1]   # given as RGB, OpenCV is BGR
os.makedirs(OUT, exist_ok=True)
ships = sorted(glob.glob(os.path.join(SH, "*.png")))
fxs = {int(os.path.basename(p)[:4]): p for p in glob.glob(os.path.join(FX, "*.png"))}
n = 0
for p in ships:
    f = int(os.path.basename(p)[:4])
    base = cv2.imread(p).astype(np.float32) / 255
    q = fxs.get(f - OFF)
    if q is not None:
        fx = cv2.imread(q, cv2.IMREAD_UNCHANGED).astype(np.float32) / 255
        if fx.shape[2] == 4:
            rgb, al = fx[..., :3] * TINT * CORE, fx[..., 3:4]
        else:
            rgb, al = fx * TINT * CORE, fx.max(axis=2, keepdims=True)
        out = base * (1 - al) + rgb * al                      # effects over the ships (holdout already cut them)
        lum = rgb * al
        h, w = lum.shape[:2]
        g = sum(cv2.GaussianBlur(lum, (0, 0), s * w / 1280) * k for s, k in ((6, 0.5), (18, 0.35), (48, 0.25)))
        out = np.clip(out + g * GLOW, 0, 1)                   # soft light spill only from the effects layer
    else:
        out = base
    cv2.imwrite(os.path.join(OUT, f"{f:04d}.png"), (out * 255 + 0.5).astype(np.uint8)); n += 1
print("LAYER_COMP_DONE", n, OUT)
