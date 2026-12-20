# Make an "opaque-ish" fireball: the volume is emission-dominated, so its film alpha is near 0 (additive light).
# For a plain premultiplied OVER, raise alpha from brightness: a' = max(a, clip((max(rgb) - lo) / span, 0, 1)); RGB untouched.
# usage: blender -b --factory-startup -P alpha_boost.py -- <in_dir> <out_dir> [lo] [span]
import os, sys, glob
import bpy, numpy as np
a = sys.argv[sys.argv.index("--") + 1:]
IN, OUT = a[0], a[1]
LO = float(a[2]) if len(a) > 2 else 0.02
SPAN = float(a[3]) if len(a) > 3 else 0.8
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
s = sc.render.image_settings
s.file_format = "OPEN_EXR"; s.color_depth = "16"; s.exr_codec = "ZIP"; s.color_mode = "RGBA"   # ZIP: lossless, some readers (ffmpeg) mishandle DWAA
for p in sorted(glob.glob(os.path.join(IN, "cut05_expl_*.exr"))):
    im = bpy.data.images.load(p)
    w, h = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape(-1, 4)
    lum = px[:, :3].max(1)
    px[:, 3] = np.maximum(px[:, 3], np.clip((lum - LO) / SPAN, 0, 1))
    o = bpy.data.images.new("o", w, h, alpha=True, float_buffer=True)
    o.colorspace_settings.name = "Linear Rec.709"
    o.pixels[:] = px.ravel()
    o.save_render(os.path.join(OUT, os.path.basename(p)), scene=sc)
    bpy.data.images.remove(o); bpy.data.images.remove(im)
    print("OUT", os.path.basename(p), flush=True)


