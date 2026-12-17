# Step 4: build a simple proxy scene (cones = ships, spheres = planets) + camera, keyframed in absolute coords,
# render a fast preview and export the projected 2D boxes for the match check.
# usage: blender -b -P build_blender.py -- <scene3d.json> <out_dir> [--no-render]
import bpy, sys, os, json
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

argv = sys.argv[sys.argv.index("--") + 1:]
S = json.load(open(argv[0], encoding="utf-8")); out = argv[1]; do_render = "--no-render" not in argv
os.makedirs(os.path.join(out, "preview"), exist_ok=True)
W, H, N = S["W"], S["H"], len(S["cams"])

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "FLAT"; sc.display.shading.color_type = "OBJECT"
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.fps = int(round(S["fps"])); sc.frame_start, sc.frame_end = 1, N
sc.render.image_settings.file_format = "PNG"
world = bpy.data.worlds.new("w"); world.color = (0, 0, 0); sc.world = world

cd = bpy.data.cameras.new("cam"); cd.lens = S["lens"]; cd.sensor_width = S["sensor"]
cam = bpy.data.objects.new("CAM", cd); sc.collection.objects.link(cam); sc.camera = cam
palette = [(0.9, 0.9, 0.9, 1), (1, 0.55, 0.1, 1), (0.2, 0.5, 1, 1), (0.3, 1, 0.4, 1), (1, 0.3, 0.6, 1)]
obs = {}
for i, (name, o) in enumerate(S["objects"].items()):
    if o["shape"] == "planet":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=o["size"] / 2, segments=48, ring_count=24)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=o["size"] * 0.3, depth=o["size"])
    ob = bpy.context.object; ob.name = name; ob.color = palette[i % len(palette)]
    ob.rotation_mode = "QUATERNION"; obs[name] = ob

def heading(pos, f, k=6):
    a = Vector(pos[max(0, f - k)]); b = Vector(pos[min(len(pos) - 1, f + k)])
    return b - a

proj = {n: [] for n in obs}
for f in range(N):
    sc.frame_set(f + 1)
    cam.matrix_world = Matrix(S["cams"][f]).to_4x4()
    cam.keyframe_insert("location", frame=f + 1); cam.keyframe_insert("rotation_euler", frame=f + 1)
    for n, ob in obs.items():
        o = S["objects"][n]
        ob.location = o["pos"][f]; ob.keyframe_insert("location", frame=f + 1)
        v = heading(o["pos"], f)
        if o["shape"] != "planet" and v.length > 1e-3:
            ob.rotation_quaternion = v.to_track_quat("Z", "Y"); ob.keyframe_insert("rotation_quaternion", frame=f + 1)
    bpy.context.view_layer.update()
    for n, ob in obs.items():
        mw = ob.matrix_world  # project the real silhouette (mesh vertices), not bounding-box corners
        pts = [world_to_camera_view(sc, cam, mw @ v.co) for v in ob.data.vertices]
        xs = [p.x * W for p in pts]; ys = [(1 - p.y) * H for p in pts]
        proj[n].append([(min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(xs) - min(xs), max(ys) - min(ys)])

json.dump(proj, open(os.path.join(out, "proj2d.json"), "w", encoding="utf-8"), ensure_ascii=False)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "proxy_scene.blend"))
if do_render:
    sc.render.filepath = os.path.join(out, "preview", "")
    bpy.ops.render.render(animation=True)
print("BUILD_DONE", out)
