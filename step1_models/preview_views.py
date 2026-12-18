# 設定画と見比べるための三面図＋斜め図（側面・上面・正面・斜め）を1枚に撮る。並びは設定画と同じ（左上=側面、右上=上面、左下=正面、右下=斜め）。
# usage: blender -b <ship>_states.blend -P preview_views.py -- <out.png> [AS]
import bpy, sys, os, math
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]; out = os.path.abspath(a[0]); AS = a[1] if len(a) > 1 else "yellow_hero"
sc = bpy.context.scene
for o in bpy.data.objects:
    if o.type == "MESH" and o.name != AS: o.hide_render = True
ship = bpy.data.objects[AS]; ship.location = (0, 0, 0); ship.rotation_euler = (0, 0, 0)
w = bpy.data.worlds.new("pv"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.92, 0.92, 0.9, 1)
for nm, rot, e in (("k", (50, 0, 30), 4.0), ("f", (60, 0, 210), 1.5), ("b", (-70, 0, 0), 0.6)):
    ld = bpy.data.lights.new(nm, "SUN"); ld.energy = e; ob = bpy.data.objects.new(nm, ld); sc.collection.objects.link(ob); ob.rotation_euler = [math.radians(x) for x in rot]
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try: sc.render.engine = eng; break
    except Exception: pass
sc.view_settings.view_transform = "Standard"; sc.render.film_transparent = False
cd = bpy.data.cameras.new("c"); cam = bpy.data.objects.new("c", cd); sc.collection.objects.link(cam); sc.camera = cam
views = [("side", "ORTHO", (-6, 0, 0), 1.25), ("top", "ORTHO", (0, 0, 6), 1.25), ("front", "ORTHO", (0, 6, 0), 0.8), ("persp", "PERSP", (1.9, 1.5, 1.0), None)]
sc.render.resolution_x, sc.render.resolution_y = 1200, 675
tmp = []
for name, typ, pos, scale in views:
    cd.type = typ
    if scale: cd.ortho_scale = scale
    else: cd.lens = 50
    cam.location = pos
    up = "Y" if name == "top" else "Z"
    cam.rotation_euler = (Vector((0, 0, 0)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    if name == "side": cam.rotation_euler = (math.radians(90), 0, math.radians(-90))   # look from port side, bow to the left like the sheet
    if name == "top": cam.rotation_euler = (0, 0, math.radians(-90))                    # bow to the left
    p = os.path.join(os.path.dirname(out), f"_view_{name}.png"); sc.render.filepath = p; bpy.ops.render.render(write_still=True); tmp.append(p)
# tile 2x2 with Blender's image API (no cv2 needed)
imgs = [bpy.data.images.load(p) for p in tmp]; W, Hh = 1200, 675
big = bpy.data.images.new("views", W * 2, Hh * 2); px = [0.0] * (W * 2 * Hh * 2 * 4)
for k, im in enumerate(imgs):
    src = list(im.pixels); ox = (k % 2) * W; oy = (1 - k // 2) * Hh
    for y in range(Hh):
        row = src[y * W * 4:(y + 1) * W * 4]; s = ((oy + y) * W * 2 + ox) * 4; px[s:s + W * 4] = row
big.pixels = px; big.filepath_raw = out; big.file_format = "PNG"; big.save(); print("VIEWS_SAVED", out)
