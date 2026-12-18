# Audit a camera animation: per frame, where each ship sits on screen, how big it is, how fast the camera turns,
# and where the cuts are. Prints one line per frame plus a summary of problems.
# usage: blender -b scene.blend -P camera_audit.py -- out.json [yellow_hero blue_hero]
import bpy, sys, json, math
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view as w2c
a = sys.argv[sys.argv.index("--") + 1:]; OUT = a[0]; NAMES = a[1:] or ["yellow_hero", "blue_hero"]
sc = bpy.context.scene; cam = sc.camera
def ship(n):
    obs = [o for o in sc.objects if o.name.startswith(n) and o.type == "MESH" and "_wd_" not in o.name and o.visible_get()]
    return obs
rows = []; prev = None
for f in range(sc.frame_start, sc.frame_end + 1):
    sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
    r = {"f": f, "lens": round(cam.data.lens, 1)}
    fwd = cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))
    if prev is not None:
        r["turn_deg"] = round(math.degrees(fwd.angle(prev[0])), 2); r["move_m"] = round((cam.matrix_world.translation - prev[1]).length, 1)
    prev = (fwd, cam.matrix_world.translation.copy())
    for n in NAMES:
        obs = [o for o in ship(n) if not o.hide_render]
        if not obs: r[n] = None; continue
        pts = [o.matrix_world @ Vector(c) for o in obs for c in o.bound_box]
        sp = [w2c(sc, cam, p) for p in pts]
        xs = [p.x for p in sp]; ys = [p.y for p in sp]; zs = [p.z for p in sp]
        cx = (min(xs) + max(xs)) / 2; cy = (min(ys) + max(ys)) / 2
        r[n] = {"cx": round(cx, 3), "cy": round(cy, 3), "w": round(max(xs) - min(xs), 3), "behind": min(zs) < 0,
                "in": 0 <= cx <= 1 and 0 <= cy <= 1}
    rows.append(r)
json.dump(rows, open(OUT, "w"), indent=0)
cuts = [r["f"] for r in rows if r.get("move_m", 0) > 50 or r.get("turn_deg", 0) > 25]
whip = [r["f"] for r in rows if 6 < r.get("turn_deg", 0) <= 25]
out = {n: [r["f"] for r in rows if r.get(n) and not r[n]["in"]] for n in NAMES}
tiny = {n: [r["f"] for r in rows if r.get(n) and r[n]["in"] and r[n]["w"] < 0.06] for n in NAMES}
huge = {n: [r["f"] for r in rows if r.get(n) and r[n]["w"] > 1.3] for n in NAMES}
def rng(l):
    s = [];
    for x in l:
        if s and x == s[-1][1] + 1: s[-1][1] = x
        else: s.append([x, x])
    return ",".join(f"{a}-{b}" if a != b else f"{a}" for a, b in s)
print("AUDIT cuts", cuts)
print("AUDIT fast_turn(6-25deg/frame)", rng(whip))
for n in NAMES:
    print("AUDIT", n, "off_screen", rng(out[n]), "| tiny", rng(tiny[n]), "| overfill", rng(huge[n]))
