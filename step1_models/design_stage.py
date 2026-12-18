# デザイン確認用の撮影台: models.blend の無傷の2隻を 3/4 斜め上から並べ、カメラ・ライトを置いて保存する。
# このあと anime_look.py --still 1 で本番と同じ絵柄で撮る（塗装やベベルの比較用）。
# usage: blender -b models.blend -P design_stage.py -- <out_stage.blend>
import bpy, sys, os, math
from mathutils import Vector
out = os.path.abspath(sys.argv[sys.argv.index("--") + 1]); sc = bpy.context.scene
keep = {"yellow_hero": (-0.75, 0.0, 0.0), "blue_hero": (0.75, 0.1, 0.0)}
hs = bpy.data.collections.get("HERO_SHIPS") or bpy.data.collections.new("HERO_SHIPS")
if hs.name not in sc.collection.children: sc.collection.children.link(hs)
for o in list(bpy.data.objects):
    if o.type == "MESH" and o.name not in keep: o.hide_render = True
for n, p in keep.items():
    o = bpy.data.objects[n]; o.parent = None; o.location = p; o.rotation_euler = (0, 0, math.radians(-38)); o.scale = (1, 1, 1); o.hide_render = False
    if o.name not in hs.objects: hs.objects.link(o)
w = bpy.data.worlds.new("stage"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.01, 0.011, 0.016, 1)
for nm, rot, e in (("key", (52, 0, 35), 4.0), ("rim", (-58, 0, 205), 2.5), ("fill", (70, 0, -120), 0.8)):
    ld = bpy.data.lights.new(nm, "SUN"); ld.energy = e; ob = bpy.data.objects.new(nm, ld); sc.collection.objects.link(ob); ob.rotation_euler = [math.radians(x) for x in rot]
cd = bpy.data.cameras.new("cam"); cd.lens = 42; cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0.4, -3.6, 2.2); cam.rotation_euler = (Vector((0, 0.05, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.frame_start = sc.frame_end = 1
bpy.ops.wm.save_as_mainfile(filepath=out); print("STAGE_SAVED", out)

