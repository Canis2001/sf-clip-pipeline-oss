# Side-by-side check: reference frame (same second) | our layer over black. Uses ffmpeg to grab refs.
# usage: blender -b --factory-startup -P preview_sheet.py -- <exr_dir> <out.png> 1,24,48,72,90
import os, subprocess, sys
import bpy, numpy as np
a = sys.argv[sys.argv.index("--") + 1:]
EXR, OUTP, FR = a[0], a[1], [int(x) for x in a[2].split(",")]
REF = "D:/ai_tmp/ref_fleet/fleet_ref_hq.mp4"; T0 = 6.625
W, H = 480, 270
rows = []
for fr in FR:
    t = T0 + (fr - 1) / 24
    rp = os.path.join(os.path.dirname(OUTP), f"_ref_{fr:04d}.png")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", REF, "-frames:v", "1", "-vf", f"scale={W}:{H}", rp],
                   creationflags=0x08000000)
    ri = bpy.data.images.load(rp); r = np.array(ri.pixels[:]).reshape(H, W, 4)[:, :, :3]
    ei = bpy.data.images.load(os.path.join(EXR, f"cut05_expl_{fr:04d}.exr"))
    e = np.array(ei.pixels[:]).reshape(ei.size[1], ei.size[0], 4)
    ys = np.linspace(0, ei.size[1] - 1, H).astype(int); xs = np.linspace(0, ei.size[0] - 1, W).astype(int)
    if len(a) > 3:   # optional foreground layer: premultiplied over
        fi = bpy.data.images.load(os.path.join(a[3], f"cut05_expl_{fr:04d}.exr"))
        fg = np.array(fi.pixels[:]).reshape(fi.size[1], fi.size[0], 4)
        e = fg + e * (1 - fg[:, :, 3:4])
    e = e[ys][:, xs, :3]
    e = e / (1 + e)                      # simple filmic-ish rolloff for the check
    e = np.clip(e, 0, 1) ** (1 / 2.2)
    rows.append(np.concatenate([r, np.full((H, 4, 3), 1.0), e], 1))
    rows.append(np.full((4, 2 * W + 4, 3), 1.0))
img = np.concatenate(rows[::-1], 0)   # Blender pixels run bottom-up: first frame on top
h, w = img.shape[:2]
out = bpy.data.images.new("sheet", w, h)
out.pixels[:] = np.concatenate([img, np.ones((h, w, 1))], 2).ravel()
out.filepath_raw = OUTP; out.file_format = "PNG"; out.save()
print("SHEET", OUTP)
