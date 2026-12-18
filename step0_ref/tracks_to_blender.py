# Turn tracks.json (track_ref_clip.py) into keyed empties + a fixed camera with the same field of view,
# so the reference motion can be replayed in Blender and our own ships parented to the empties.
# usage: blender -b -P tracks_to_blender.py -- tracks.json out.blend [--scale 100] [--fps 24]
#   --scale : metres per "own length" (give the real length of the ship that will replace each track)
import bpy, sys, json, math
a = sys.argv[sys.argv.index("--") + 1:]; SRC, OUT = a[0], a[1]
def opt(k, d): return a[a.index(k) + 1] if k in a else d
S = float(opt("--scale", "100")); FPS = int(opt("--fps", "24"))
D = json.load(open(SRC, encoding="utf-8"))
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.fps = FPS
cam = bpy.data.objects.new("REF_CAM", bpy.data.cameras.new("REF_CAM")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.sensor_fit = "HORIZONTAL"; cam.data.angle = math.radians(D["hfov_deg"]); cam.data.clip_end = 1e6
cam.rotation_euler = (math.radians(90), 0, 0)              # camera looks along +Y in Blender
last = 1
for tr in D["tracks"]:
    e = bpy.data.objects.new(tr["id"], None); e.empty_display_type = "ARROWS"; e.empty_display_size = S * 0.5
    sc.collection.objects.link(e)
    for p in tr["points"]:
        f = 1 + round(p["t"] * FPS)
        e.location = (p["X"] * S, p["Z"] * S, p["Y"] * S)     # ref X right, Y up, Z away -> Blender X, Z, Y
        e.keyframe_insert("location", frame=f); last = max(last, f)
    e["heading_yaw_deg"] = tr["heading_yaw_deg"] or 0.0
sc.frame_start, sc.frame_end = 1, last
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("REF_TRACKS_SAVED", OUT, len(D["tracks"]), "frames", last)
