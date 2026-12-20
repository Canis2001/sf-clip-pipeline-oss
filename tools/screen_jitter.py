# Shaking as it will be rendered: every ship's screen position per frame, read from the scene Blender renders
# (fx.blend: after merge, effects, camera shake), not from the 2D sketch.
# jitter = |third difference of screen position| / 2 in pixels at the render size; p90 over frames on screen.
# usage: blender -b <fx.blend> -P screen_jitter.py -- <out.json>
import bpy, sys, json, math
from bpy_extras.object_utils import world_to_camera_view

out = sys.argv[sys.argv.index("--") + 1]
sc = bpy.context.scene; cam = sc.camera
W = sc.render.resolution_x * sc.render.resolution_percentage / 100; H = sc.render.resolution_y * sc.render.resolution_percentage / 100
ships = [o for o in sc.objects if o.type == "MESH" and o.name.split(".")[0] in [p.name for p in sc.objects] and
         o.name.startswith(("yellow", "blue")) and not o.name.endswith(("_damaged", "_wreck")) and "glow" not in o.name and o.parent is None]
track = {o.name: [] for o in ships}
camtrack = []
for f in range(sc.frame_start, sc.frame_end + 1):
    sc.frame_set(f)
    camtrack.append((f, tuple(cam.matrix_world.translation), tuple(cam.matrix_world.to_euler())))
    for o in ships:
        p = world_to_camera_view(sc, cam, o.matrix_world.translation)
        on = p.z > 0 and -0.1 < p.x < 1.1 and -0.1 < p.y < 1.1
        track[o.name].append((f, (p.x * W, (1 - p.y) * H) if on else None))
res = {}
for n, tr in track.items():
    js = []
    for i in range(3, len(tr)):
        q = [tr[i - k][1] for k in range(4)]
        if all(q):
            d3 = [q[0][c] - 3 * q[1][c] + 3 * q[2][c] - q[3][c] for c in range(2)]
            js.append((tr[i][0], math.hypot(*d3) / 2))
    if js:
        v = sorted(j for _, j in js); p90 = v[int(0.9 * (len(v) - 1))]
        worst = max(js, key=lambda x: x[1])
        res[n] = {"p90_px": round(p90, 2), "worst_px": round(worst[1], 2), "worst_frame": worst[0], "frames": len(js)}
cj = []
for i in range(3, len(camtrack)):
    q = [camtrack[i - k][2] for k in range(4)]
    cj.append(max(abs(q[0][c] - 3 * q[1][c] + 3 * q[2][c] - q[3][c]) for c in range(3)) * 180 / math.pi)
res["_camera_rot_jerk_deg_p90"] = round(sorted(cj)[int(0.9 * (len(cj) - 1))], 3) if cj else 0
json.dump(res, open(out, "w"), indent=1)
print("SCREEN_JITTER", json.dumps(res))
