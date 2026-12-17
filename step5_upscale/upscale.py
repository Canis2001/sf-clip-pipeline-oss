# 工程⑤ AIアップスケーリング: レンダ済みフレーム(PNG)を Real-ESRGAN で拡大し、mp4 にまとめる。
# 主に Colab GPU 上で動かす(torch がある環境)。モデルは spandrel で読む(basicsr 不要)。
# usage: python upscale.py <in_frames_dir> <out_dir> [--scale 2|4] [--target 3840x2160] [--fps 24] [--tile 512] [--weights DIR]
#   --scale 2 : RealESRGAN_x2plus (1080p -> 4K) / --scale 4 : RealESRGAN_x4plus
#   torch が無い環境では止まる(AIでない拡大で代用しない。代用したいときは --allow-classic を付ける)
import sys, os, glob, subprocess, urllib.request
import numpy as np, cv2

a = sys.argv[1:]
def opt(n, d=None): return a[a.index(n) + 1] if n in a else d
SRC, OUT = a[0], a[1]; os.makedirs(OUT, exist_ok=True)
SCALE = int(opt("--scale", "2")); FPS = opt("--fps", "24"); TILE = int(opt("--tile", "512")); TARGET = opt("--target")
WDIR = opt("--weights", os.path.join(OUT, "_weights")); os.makedirs(WDIR, exist_ok=True)
URL = {2: "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth",
       4: "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth"}[SCALE]
frames = sorted(glob.glob(os.path.join(SRC, "*.png")))
if not frames: sys.exit(f"no PNG frames in {SRC}")

try:
    import torch, spandrel
    have_ai = torch.cuda.is_available() or "--cpu" in a
except ImportError:
    have_ai = False
if not have_ai and "--allow-classic" not in a:
    sys.exit("UPSCALE_ABORT: torch+spandrel+GPU not available here (run on Colab, or pass --allow-classic for a non-AI Lanczos resize)")

def read(p):
    im = cv2.imread(p, cv2.IMREAD_UNCHANGED)
    if im.ndim == 3 and im.shape[2] == 4: im = im[:, :, :3]
    return im.astype(np.float32) / (65535.0 if im.dtype == np.uint16 else 255.0)

if have_ai:
    wp = os.path.join(WDIR, os.path.basename(URL))
    if not os.path.exists(wp): urllib.request.urlretrieve(URL, wp)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model = spandrel.ModelLoader().load_from_file(wp).model.to(dev).eval()
    half = dev == "cuda"
    if half: model = model.half()
    print("UPSCALE_MODEL", os.path.basename(wp), dev, flush=True)

    @torch.no_grad()
    def upscale(img):  # img HxWx3 BGR float 0..1, tiled with overlap to fit VRAM
        h, w, _ = img.shape; pad = 16; s = SCALE
        out = np.zeros((h * s, w * s, 3), np.float32)
        t = torch.from_numpy(img[:, :, ::-1].copy()).permute(2, 0, 1)[None].to(dev)
        if half: t = t.half()
        for y in range(0, h, TILE):
            for x in range(0, w, TILE):
                y0, x0 = max(y - pad, 0), max(x - pad, 0); y1, x1 = min(y + TILE + pad, h), min(x + TILE + pad, w)
                r = model(t[:, :, y0:y1, x0:x1]).float().clamp(0, 1)[0].permute(1, 2, 0).cpu().numpy()[:, :, ::-1]
                ty, tx = (y - y0) * s, (x - x0) * s; hh, ww = min(TILE, h - y) * s, min(TILE, w - x) * s
                out[y * s:y * s + hh, x * s:x * s + ww] = r[ty:ty + hh, tx:tx + ww]
        return out
else:
    print("UPSCALE_CLASSIC (not AI): Lanczos + light unsharp", flush=True)
    def upscale(img):
        up = cv2.resize(img, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_LANCZOS4)
        bl = cv2.GaussianBlur(up, (0, 0), 1.2); return np.clip(up * 1.4 - bl * 0.4, 0, 1)

for i, p in enumerate(frames):
    o = os.path.join(OUT, os.path.basename(p))
    if os.path.exists(o): continue
    up = upscale(read(p))
    if TARGET:
        tw, th = [int(v) for v in TARGET.split("x")]
        if up.shape[1] != tw: up = cv2.resize(up, (tw, th), interpolation=cv2.INTER_AREA)
    cv2.imwrite(o, (up * 65535).astype(np.uint16))
    if i % 10 == 0: print(f"UPSCALE_PROGRESS {i + 1}/{len(frames)}", flush=True)
print("UPSCALE_FRAMES_DONE", len(frames), flush=True)

mp4 = os.path.join(OUT, "upscaled.mp4"); first = os.path.basename(frames[0]); digits = len(os.path.splitext(first)[0])
cmd = ["ffmpeg", "-y", "-framerate", FPS, "-start_number", str(int(os.path.splitext(first)[0])), "-i", os.path.join(OUT, f"%0{digits}d.png"),
       "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", mp4]
try:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); print("UPSCALE_MP4", mp4)
except Exception as ex:
    print("UPSCALE_MP4 failed (ffmpeg):", ex)
