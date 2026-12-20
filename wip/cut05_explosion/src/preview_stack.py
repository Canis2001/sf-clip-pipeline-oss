# Reference (same second) | stack of premultiplied EXR layers (bottom -> top) over black.
# usage: blender -b --factory-startup -P preview_stack.py -- <out.png> <frames,csv> <layer_dir> [<layer_dir> ...]
import os, subprocess, sys
import bpy, numpy as np
a = sys.argv[sys.argv.index("--") + 1:]
OUTP, FR, LAYERS = a[0], [int(x) for x in a[1].split(",")], a[2:]
REF = "D:/ai_tmp/ref_fleet/fleet_ref_hq.mp4"; T0 = 6.625; W, H = 480, 270
rows = []
for fr in FR:
    rp = os.path.join(os.path.dirname(OUTP), f"_ref_{fr:04d}.png")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{T0 + (fr - 1) / 24:.3f}", "-i", REF, "-frames:v", "1", "-vf", f"scale={W}:{H}", rp], creationflags=0x08000000)
    r = np.array(bpy.data.images.load(rp).pixels[:]).reshape(H, W, 4)[:, :, :3]
    c = None
    for d in LAYERS:
        p = os.path.join(d, f"cut05_expl_{fr:04d}.exr")
        if not os.path.exists(p): continue
        im = bpy.data.images.load(p); e = np.array(im.pixels[:]).reshape(im.size[1], im.size[0], 4)
        c = e if c is None else e + c * (1 - e[:, :, 3:4])
    ys = np.linspace(0, c.shape[0] - 1, H).astype(int); xs = np.linspace(0, c.shape[1] - 1, W).astype(int)
    e = c[ys][:, xs, :3]; e = np.clip(e / (1 + e), 0, 1) ** (1 / 2.2)
    rows.append(np.concatenate([r, np.full((H, 4, 3), 1.0), e], 1)); rows.append(np.full((4, 2 * W + 4, 3), 1.0))
img = np.concatenate(rows[::-1], 0); h, w = img.shape[:2]
o = bpy.data.images.new("s", w, h); o.pixels[:] = np.concatenate([img, np.ones((h, w, 1))], 2).ravel()
o.filepath_raw = OUTP; o.file_format = "PNG"; o.save(); print("SHEET", OUTP)
