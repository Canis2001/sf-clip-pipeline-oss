# composite bg + fleet EXR (linear) -> sRGB PNG, crop 2.35:1 centre. usage: blender -b -P exr2png.py -- <out_png> <bg.exr> <fleet.exr>
import bpy, sys, numpy as np
a = sys.argv[sys.argv.index("--")+1:]
def load(p):
    im = bpy.data.images.load(p); w, h = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4); return px
b = load(a[1]); f = load(a[2])
c = b[..., :3] * (1 - f[..., 3:4]) + f[..., :3]
c = np.clip(c, 0, 1); c = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1/2.4) - 0.055)
h, w = c.shape[:2]; ch = int(w / 2.353); y0 = (h - ch) // 2
c = c[y0:y0+ch]
out = bpy.data.images.new("o", w, ch, alpha=False)
out.pixels[:] = np.concatenate([c, np.ones((ch, w, 1), np.float32)], 2).ravel()
out.filepath_raw = a[0]; out.file_format = "PNG"; out.save()
