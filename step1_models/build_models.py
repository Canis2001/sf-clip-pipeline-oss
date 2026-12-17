# 工程① 対象モデリング: 黄色の戦艦と青の巡洋艦を単体で作り、models.blend に保存し、立ち絵(3方向)を撮る。
# usage: blender -b --factory-startup -P build_models.py -- <out_dir> [--res 1280 720] [--samples 64] [--device OPTIX] [--no-render]
import bpy, sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import hero_lib as H
from mathutils import Vector

argv = H.args(); OUT = os.path.abspath(argv[0]); os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
sc = H.scene()

H.GREEBLE_SCALE = float(H.opt(argv, "--greebles", 1, "1.0"))
M = H.base_materials()
My = dict(M); My["paint"] = M["paint_yellow"]
Mb = dict(M); Mb["paint"] = Mb["paint_b"] = M["paint_blue"]
yel, yel_glow = H.build_battleship(My)
blu, blu_glow = H.build_cruiser(Mb)

col = bpy.data.collections.new("HERO_SHIPS"); sc.collection.children.link(col)
for ob in (yel, yel_glow, blu, blu_glow):
    for c in list(ob.users_collection): c.objects.unlink(ob)
    col.objects.link(ob)
# side by side for people looking at models.blend; merge resets location to the proxy
yel.location = yel_glow.location = (-0.7, 0, 0); blu.location = blu_glow.location = (0.7, 0, 0)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "models.blend"))
print("MODELS_SAVED", os.path.join(OUT, "models.blend"), "faces",
      {o.name: len(o.data.polygons) for o in (yel, blu)})
if "--no-render" in argv: sys.exit(0)

# ---- standing pictures: studio lights, dark grey backdrop, 3 views per ship
w = bpy.data.worlds.new("studio"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.012, 0.013, 0.016, 1)
def sun(name, rot, e, c):
    ld = bpy.data.lights.new(name, "SUN"); ld.energy = e; ld.color = c; ld.angle = math.radians(2)
    ob = bpy.data.objects.new(name, ld); sc.collection.objects.link(ob); ob.rotation_euler = [math.radians(a) for a in rot]
sun("key", (45, 0, 35), 6.0, (1, 0.95, 0.88)); sun("rim", (-55, 0, 200), 4.0, (0.6, 0.75, 1)); sun("fill", (100, 0, -60), 1.0, (0.5, 0.6, 0.9))
H.render_setup(argv + ["--lookdev"], default_res=("1280", "720"), default_samples="64")
cd = bpy.data.cameras.new("studio_cam"); cd.lens = 70; cam = bpy.data.objects.new("studio_cam", cd); sc.collection.objects.link(cam); sc.camera = cam
views = {"34front": Vector((0.9, 1.1, 0.55)), "side": Vector((1.4, 0.0, 0.12)), "top34rear": Vector((-0.6, -1.0, 0.9))}
shots = []
for ship, others in ((yel, (blu, blu_glow)), (blu, (yel, yel_glow))):
    for o in others: o.hide_render = True
    for o in (ship, yel_glow if ship is yel else blu_glow): o.hide_render = False
    for vname, d in views.items():
        c = ship.location; cam.location = c + d.normalized() * 2.3
        cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(OUT, f"sheet_{ship.name}_{vname}.png")
        bpy.ops.render.render(write_still=True); shots.append(sc.render.filepath); print("MODEL_VIEW", sc.render.filepath)
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pylib"))
try:  # one contact sheet per ship (cv2 from pylib)
    import cv2, numpy as np
    for name in ("yellow_hero", "blue_hero"):
        ims = [cv2.imread(p) for p in shots if name in p]
        ims = [cv2.resize(i, (640, 360)) for i in ims if i is not None]
        if ims: cv2.imwrite(os.path.join(OUT, f"sheet_{name}.jpg"), np.hstack(ims), [cv2.IMWRITE_JPEG_QUALITY, 92])
    print("MODEL_SHEETS_DONE")
except Exception as ex:
    print("contact sheet skipped:", ex)
