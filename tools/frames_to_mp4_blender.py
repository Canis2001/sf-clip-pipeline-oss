# Encode a PNG frame folder to H.264 mp4 with Blender's bundled FFmpeg (Windows has no ffmpeg on PATH).
# usage: blender -b --factory-startup -P frames_to_mp4_blender.py -- <frames_dir> <out.mp4> [fps] [crf: HIGH|PERC_LOSSLESS|MEDIUM]
import bpy, sys, os, glob
a = sys.argv[sys.argv.index("--") + 1:]
src, out = os.path.abspath(a[0]), os.path.abspath(a[1]); fps = int(a[2]) if len(a) > 2 else 24; q = a[3] if len(a) > 3 else "HIGH"
files = sorted(glob.glob(os.path.join(src, "*.png")))
sc = bpy.context.scene; sc.sequence_editor_create()
img = bpy.data.images.load(files[0]); w, h = img.size
seq = sc.sequence_editor.strips if hasattr(sc.sequence_editor, "strips") else sc.sequence_editor.sequences
st = seq.new_image("frames", files[0], channel=1, frame_start=1)
for f in files[1:]: st.elements.append(os.path.basename(f))
sc.frame_start, sc.frame_end = 1, len(files); sc.render.fps = fps
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
sc.view_settings.view_transform = "Standard"
r = sc.render
if hasattr(r.image_settings, "media_type"): r.image_settings.media_type = "VIDEO"   # Blender 5: video output is a media type
r.image_settings.file_format = "FFMPEG"; r.ffmpeg.format = "MPEG4"; r.ffmpeg.codec = "H264"
r.ffmpeg.constant_rate_factor = q; r.ffmpeg.ffmpeg_preset = "GOOD"; r.filepath = out
bpy.ops.render.render(animation=True)
print("MP4_DONE", out, len(files), "frames", w, "x", h)
