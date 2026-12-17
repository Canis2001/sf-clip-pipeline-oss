# 状態別モデル（無傷/破損/残骸）を並べて1枚に撮る確認用。
# usage: blender -b <ship>_states.blend -P preview_states.py -- <out.png> [AS]
import bpy, sys, os, math
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]; out = os.path.abspath(a[0]); AS = a[1] if len(a) > 1 else "blue_hero"
sc = bpy.context.scene
for o in bpy.data.objects:   # show only this ship (models.blend holds every ship)
    if o.type == "MESH" and not o.name.startswith(AS): o.hide_render = True
    if o.name.endswith("engine_glow"): o.hide_render = True
obs = [bpy.data.objects[n] for n in (AS, AS + "_damaged", AS + "_wreck")]
for k, o in enumerate(obs): o.location = (k * 1.25, 0, 0); o.rotation_euler = (0, 0, math.radians(-35))
for o in bpy.data.objects:
    if o.name.startswith(AS + "_wd_"):   # detached parts drift away from the wreck
        o.location = obs[2].location + Vector((-0.45, 0.25, 0.15)); o.rotation_euler = (0.6, 0.4, 0.9)
w = bpy.data.worlds.new("pv"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.02, 0.022, 0.03, 1)
for nm, rot, e in (("k", (50, 0, 30), 5.0), ("r", (-60, 0, 200), 3.0)):
    ld = bpy.data.lights.new(nm, "SUN"); ld.energy = e; ob = bpy.data.objects.new(nm, ld); sc.collection.objects.link(ob); ob.rotation_euler = [math.radians(x) for x in rot]
cd = bpy.data.cameras.new("c"); cd.type = "ORTHO"; cd.ortho_scale = 4.0; cam = bpy.data.objects.new("c", cd); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (1.25, -2.2, 2.4); cam.rotation_euler = (Vector((1.25, 0, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try: sc.render.engine = eng; break
    except Exception: pass
sc.render.resolution_x, sc.render.resolution_y = 1500, 600; sc.view_settings.view_transform = "Standard"
sc.render.filepath = out; bpy.ops.render.render(write_still=True); print("STATES_PREVIEW", out)
