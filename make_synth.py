# Blender script: render a synthetic reference clip with known ground truth.
# usage: blender -b -P make_synth.py -- <out_dir>
import bpy, sys, os, json, math, random
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

out = sys.argv[sys.argv.index("--") + 1]
os.makedirs(os.path.join(out, "frames"), exist_ok=True)
W, H, N, FPS = 640, 360, 120, 24

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "FLAT"
sc.display.shading.color_type = "OBJECT"
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.resolution_percentage = 100
sc.render.fps = FPS
sc.frame_start, sc.frame_end = 1, N
sc.render.image_settings.file_format = "PNG"
world = bpy.data.worlds.new("w"); world.color = (0, 0, 0); sc.world = world

cam_data = bpy.data.cameras.new("cam"); cam_data.lens = 35; cam_data.sensor_width = 36
cam = bpy.data.objects.new("cam", cam_data); sc.collection.objects.link(cam); sc.camera = cam

def lerp(a, b, t): return [a[i] + (b[i] - a[i]) * t for i in range(3)]

random.seed(7)
for i in range(400):  # star field
    yaw = math.radians(random.uniform(-60, 60)); pit = math.radians(random.uniform(-40, 40))
    d = Vector((math.sin(yaw) * math.cos(pit), math.cos(yaw) * math.cos(pit), math.sin(pit))) * 900
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.5, location=d)
    bpy.context.object.color = (1, 1, 1, 1)

objs = [
    dict(name="宇宙船1", shape="ship", size=4.0, color=(0.85, 0.85, 0.9, 1), p0=(-25, 80, -3), p1=(20, 50, 4)),
    dict(name="宇宙船2", shape="ship", size=5.0, color=(1.0, 0.55, 0.1, 1), p0=(15, 120, 6), p1=(-10, 140, 2)),
    dict(name="惑星1", shape="planet", size=60.0, color=(0.2, 0.5, 1.0, 1), p0=(60, 400, 10), p1=(60, 400, 10)),
]
for o in objs:
    if o["shape"] == "ship":
        bpy.ops.mesh.primitive_cone_add(radius1=o["size"] * 0.3, depth=o["size"], location=(0, 0, 0))
    else:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=o["size"] / 2, segments=48, ring_count=24)
    ob = bpy.context.object; ob.name = o["name"]; ob.color = o["color"]; o["ob"] = ob
    ob.rotation_mode = "QUATERNION"
    v = Vector(o["p1"]) - Vector(o["p0"])
    if v.length > 0: ob.rotation_quaternion = v.to_track_quat("Z", "Y")

def bbox2d(ob):
    pts = [world_to_camera_view(sc, cam, ob.matrix_world @ v.co) for v in ob.data.vertices]
    xs = [p.x * W for p in pts]; ys = [(1 - p.y) * H for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    return [(x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0]

gt = dict(fps=FPS, W=W, H=H, lens=35, sensor=36, frames=[])
for f in range(N):
    t = f / (N - 1); s = t * t * (3 - 2 * t)
    cam.location = (0, 0, 0)
    cam.rotation_euler = (math.radians(90) + math.radians(-4) * s, 0, math.radians(-12) * s)
    for o in objs: o["ob"].location = lerp(o["p0"], o["p1"], s)
    bpy.context.view_layer.update()
    sc.render.filepath = os.path.join(out, "frames", f"{f:04d}.png")
    bpy.ops.render.render(write_still=True)
    gt["frames"].append(dict(
        cam=[list(r) for r in cam.matrix_world.to_3x3()],
        objects={o["name"]: dict(pos=list(o["ob"].location), bbox=bbox2d(o["ob"])) for o in objs}))

json.dump(gt, open(os.path.join(out, "gt.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
f0 = gt["frames"][0]["objects"]
tags = [dict(name=o["name"], shape=o["shape"], size=o["size"],
             box=[f0[o["name"]]["bbox"][0] - f0[o["name"]]["bbox"][2] / 2, f0[o["name"]]["bbox"][1] - f0[o["name"]]["bbox"][3] / 2,
                  f0[o["name"]]["bbox"][2], f0[o["name"]]["bbox"][3]]) for o in objs]
json.dump(tags, open(os.path.join(out, "tags.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("SYNTH_DONE", out)
