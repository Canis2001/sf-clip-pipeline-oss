# Stage 1: build the chase scene in Blender from the director's shot list (shotlist.json) and render a grey preview.
# usage: blender -b -P scene_from_shotlist.py -- <shotlist.json> <out_dir> [--no-render] [--scale 0.5]
import bpy, sys, os, json, math, random
from mathutils import Vector, Matrix, Quaternion
from bpy_extras.object_utils import world_to_camera_view

argv = sys.argv[sys.argv.index("--") + 1:]
SL = json.load(open(argv[0], encoding="utf-8")); OUT = os.path.abspath(argv[1])
DO_RENDER = "--no-render" not in argv
SCALE = float(argv[argv.index("--scale") + 1]) if "--scale" in argv else 0.5
FPS = SL.get("fps", 24); N = int(round(SL["duration_s"] * FPS)); RW, RH = SL.get("resolution", [1280, 720])
os.makedirs(os.path.join(OUT, "preview"), exist_ok=True)
# The pose sheet (harness/poses.py) fixes every frame's position, bow, up, guns and camera before anything is built.
# When it exists Blender keys exactly those numbers; a sheet with a failed stop check is refused here.
_pp = os.path.join(os.path.dirname(os.path.abspath(argv[0])), "poses.json")
PS = json.load(open(_pp, encoding="utf-8")) if os.path.isfile(_pp) else None
if PS is not None and not PS.get("ok", True):
    bad = [c["check"] + ": " + c["detail"] for c in PS["checks"] if c["level"] == "stop" and not c["ok"]]
    raise SystemExit("POSE_SHEET_REFUSED " + " | ".join(bad))
if PS is not None:
    print("POSE_SHEET", _pp, PS["n"], "frames")

# ---------- motion maths ----------
def catmull(keys, t):
    """keys = [[t, [x,y,z]], ...] sorted; Catmull-Rom through the points, clamped at the ends."""
    ts = [k[0] for k in keys]; ps = [Vector(k[1]) for k in keys]
    # Past the ends a ship keeps flying at its end velocity: ships are already moving when a shot starts.
    # Clamped ends made pursuers sit still for their lag, then lurch into motion, and their wing ships swung
    # round with them (S1 f12, 2026-12-20). harness/sketch.py does the same.
    if len(ps) > 1 and t < ts[0]: return ps[0] + (ps[1] - ps[0]) * ((t - ts[0]) / max(ts[1] - ts[0], 1e-6))
    if len(ps) > 1 and t > ts[-1]: return ps[-1] + (ps[-1] - ps[-2]) * ((t - ts[-1]) / max(ts[-1] - ts[-2], 1e-6))
    if t <= ts[0]: return ps[0].copy()
    if t >= ts[-1]: return ps[-1].copy()
    i = max(j for j in range(len(ts) - 1) if ts[j] <= t)
    p1, p2 = ps[i], ps[i + 1]  # end segments: a mirrored phantom point, so the curve leaves the end at the same
    p0 = ps[i - 1] if i > 0 else 2 * p1 - p2  # velocity the straight extrapolation keeps (no speed dip and lurch)
    p3 = ps[i + 2] if i + 2 < len(ps) else 2 * p2 - p1
    u = (t - ts[i]) / (ts[i + 1] - ts[i]); u2, u3 = u * u, u * u * u
    return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2 + (-p0 + 3 * p1 - 3 * p2 + p3) * u3)

cache = {}
def leader_heading(tgt, t, hw):
    """The leader's direction of travel. A leader at rest (or creeping by millimetres) has no heading: the old code
    normalised a millimetre of numeric noise, so the whole formation swung round and wing ships jumped 400 m in one
    frame (S1 f11, 2026-12-20). Below half a metre of travel, look wider in time; still nothing, keep +Y."""
    for w in (hw, 2 * hw, 4 * hw, 8 * hw, 30.0):
        d = pos(tgt, t + w) - pos(tgt, t - w)
        if d.length > 0.5:
            return d.normalized()
    return Vector((0, 1, 0))

def pos(name, t):
    key = (name, round(t, 4))
    if key in cache: return cache[key]
    a = SL["actors"][name]; path = SL.get("paths", {}).get(name)
    if path is None: p = Vector(a.get("pos", (0, 0, 0)))
    elif path["type"] == "keys": p = catmull(path["keys"], t)
    elif path["type"] == "pursuit":  # chase a target: follow its past position + offset, spiralling around the chase axis
        tgt = path["target"]; lag = path.get("lag_s", 1.0)
        base = pos(tgt, t - lag) + Vector(path.get("offset", (0, 0, 0)))
        hw = path.get("heading_s", 0.5)  # the leader's heading over +-hw s, as harness.sketch (no shaking wing ships)
        fwd = leader_heading(tgt, t - lag, hw)
        side = fwd.cross(Vector((0, 0, 1))); side = side.normalized() if side.length > 1e-6 else Vector((1, 0, 0))
        up = side.cross(fwd).normalized()
        if path.get("formation"):  # offset in the leader's own frame (harness.sketch does the same)
            o = path.get("offset", (0, 0, 0)); base = pos(tgt, t - lag) + side * o[0] + fwd * o[1] + up * o[2]
        orb = path.get("orbit")
        if orb:
            ang = 2 * math.pi * t / orb["period_s"] + math.radians(orb.get("phase_deg", 0))
            base += (side * math.cos(ang) + up * math.sin(ang)) * orb["radius"]
        p = base
    else: raise ValueError("unknown path type " + path["type"])
    cache[key] = p; return p

def vel(name, t, h=1 / 48): return (pos(name, t + h) - pos(name, t - h)) / (2 * h)

def orient(name, t):
    """Point the ship's nose (+Y of the proxy) along its velocity and bank into turns."""
    v = vel(name, t)
    if v.length < 1e-6: return Quaternion()
    q = v.to_track_quat("Y", "Z")
    a = (vel(name, t + 1 / 48) - vel(name, t - 1 / 48)) * 24
    lat = a - v.normalized() * a.dot(v.normalized())
    right = q @ Vector((1, 0, 0))
    bank = max(-1.2, min(1.2, -lat.dot(right) / 40.0 * SL["actors"][name].get("bank", 1.0)))
    return q @ Quaternion(Vector((0, 1, 0)), bank)

# ---------- scene ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "OBJECT"
sc.render.resolution_x, sc.render.resolution_y = RW, RH; sc.render.resolution_percentage = int(SCALE * 100)
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, N
sc.render.image_settings.file_format = "PNG"
w = bpy.data.worlds.new("space"); w.color = (0.005, 0.005, 0.015); sc.world = w

random.seed(3)
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1)
star = bpy.context.object; star.color = (1, 1, 1, 1); star.hide_render = True; star.hide_viewport = True
for i in range(500):
    d = Vector((random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1))).normalized() * 6000
    s = star.copy(); s.location = d; s.scale = [random.uniform(4, 9)] * 3; s.hide_render = False; s.hide_viewport = False
    sc.collection.objects.link(s)

obs = {}
for name, a in SL["actors"].items():
    size = a["size"]; col = tuple(a.get("color", (0.7, 0.7, 0.7))) + (1,)
    if a["shape"] == "planet":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=size / 2, segments=64, ring_count=32)
    else:  # grey-box ship: hull + bridge block, nose along +Y
        bpy.ops.mesh.primitive_cube_add(size=1); hull = bpy.context.object
        hull.scale = (size * 0.22, size * 0.5, size * 0.12)
        bpy.ops.mesh.primitive_cone_add(radius1=size * 0.16, depth=size * 0.3, location=(0, size * 0.4, 0), rotation=(-math.pi / 2, 0, 0))
        nose = bpy.context.object
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -size * 0.05, size * 0.12)); br = bpy.context.object
        br.scale = (size * 0.08, size * 0.12, size * 0.1)
        bpy.ops.object.select_all(action="DESELECT")
        for o in (hull, nose, br): o.select_set(True)
        bpy.context.view_layer.objects.active = hull
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        bpy.ops.object.join()
    ob = bpy.context.object; ob.name = name; ob.color = col; ob.rotation_mode = "QUATERNION"; obs[name] = ob

beams = []
for k, f in enumerate(SL.get("fire", [])):
    bpy.ops.mesh.primitive_cylinder_add(radius=f.get("width", 0.6), depth=1, vertices=12)
    b = bpy.context.object; b.name = f"beam_{k}"; b.color = tuple(f.get("color", (1, 0.95, 0.4))) + (1,)
    b.rotation_mode = "QUATERNION"; beams.append((b, f)); b["shooter"] = f["from"]; b["target"] = f["to"]; b["fire_t"] = float(f["t"])
# muzzle flash at every shot: a bright burst at the gun for the first frames of the beam (sized to the firing ship)
_mz = bpy.data.materials.get("muzzle") or bpy.data.materials.new("muzzle"); _mz.use_nodes = True
_en = _mz.node_tree.nodes; _em = _en.get("Emission") or _en.new("ShaderNodeEmission")
_em.inputs["Color"].default_value = (1.0, 0.85, 0.55, 1); _em.inputs["Strength"].default_value = 12
_mo = next(n for n in _en if n.type == "OUTPUT_MATERIAL"); _mz.node_tree.links.new(_em.outputs[0], _mo.inputs["Surface"])
muzzles = []
for k, f in enumerate(SL.get("fire", [])):
    r = SL["actors"][f["from"]]["size"] * 0.012  # = harness/poses.py MUZZLE_R
    bpy.ops.mesh.primitive_ico_sphere_add(radius=r, subdivisions=2); m_ = bpy.context.object; m_.name = f"spark_muzzle_{k}"
    m_.data.materials.append(_mz); muzzles.append((m_, f))

cd = bpy.data.cameras.new("cam"); cd.sensor_width = 36; cd.clip_end = 500000
cam = bpy.data.objects.new("CAM", cd); sc.collection.objects.link(cam); sc.camera = cam

def resolve(p, t):
    return pos(p, t) if isinstance(p, str) else Vector(p)

def handheld(t, shake, dist):
    """A camera operator's drift, not a vibration. The old sin(t*37) moved 1.5 rad of phase per frame at 24 fps:
    a fresh random jolt every frame, and every ship on screen trembled 36 px (S1, measured 2026-12-20).
    Now: sums of slow sines (0.3-1.1 Hz), amplitude a fraction of the distance to what the camera looks at,
    so the picture sways by the same small angle whether the subject is 300 m or 30 km away."""
    a = 0.0035 * float(shake) * max(dist, 1.0)
    return Vector((math.sin(t * 2.1) + 0.5 * math.sin(t * 5.3 + 1.7),
                   math.sin(t * 1.7 + 0.6) + 0.5 * math.sin(t * 6.1 + 2.3),
                   0.6 * math.sin(t * 2.6 + 1.1))) * a

def camera_at(t):
    shot = next((s for s in SL["shots"] if s["start"] <= t < s["end"]), SL["shots"][-1])
    c = shot["camera"]; lens = c.get("lens", 35); typ = c["type"]; ts = t - shot["start"]
    if typ == "baked":  # per-frame camera solved by harness/camera.py (over_shoulder, follow, auto lens)
        fr = c["frames"]; k = min(len(fr) - 1, max(0, int(round(t * FPS)) - fr[0]["f"]))
        cp, la = Vector(fr[k]["pos"]), Vector(fr[k]["look_at"])
        if "shake" in c: cp = cp + handheld(t, c["shake"], (la - cp).length)
        return cp, (la - cp).to_track_quat("-Z", "Y"), fr[k]["lens"], shot
    if typ == "fixed":
        cp = Vector(c["pos"])
    elif typ == "chase":  # rides behind/above a ship in the ship's own frame
        tg = c["target"]; v = vel(tg, t).normalized(); side = v.cross(Vector((0, 0, 1))).normalized(); up = side.cross(v)
        o = c.get("offset", (0, -60, 15)); cp = pos(tg, t) + side * o[0] + v * o[1] + up * o[2]
    elif typ == "orbit":
        ang = math.radians(c.get("start_deg", 0) + c.get("deg_per_s", 20) * ts)
        cp = resolve(c["target"], t) + Vector((math.cos(ang) * c["radius"], math.sin(ang) * c["radius"], c.get("height", 0)))
    elif typ == "track":  # follows the target at a fixed world-space offset (target-relative, no roll with the ship)
        cp = pos(c["target"], t) + Vector(c.get("offset", (0, -60, 15)))
    elif typ == "dolly":
        u = ts / max(shot["end"] - shot["start"], 1e-6); cp = Vector(c["from"]).lerp(Vector(c["to"]), u * u * (3 - 2 * u))
    else: raise ValueError("unknown camera type " + typ)
    look = c.get("look_at", c.get("target"))
    la = resolve(look, t) if not (isinstance(look, list) and isinstance(look[0], str)) else sum((pos(n, t) for n in look), Vector()) / len(look)
    if "shake" in c: cp = cp + handheld(t, c["shake"], (la - cp).length)
    q = (la - cp).to_track_quat("-Z", "Y")
    return cp, q, lens, shot

log = []
if PS is not None:  # the sheet is the only source: positions and headings come from it, not from pos()/orient()
    def pos(name, t):
        i = min(len(PS["frames"]) - 1, max(0, int(round(t * FPS))))
        return Vector(PS["frames"][i]["actors"][name]["pos"])

    def vel(name, t, h=1 / 48):
        i = min(len(PS["frames"]) - 1, max(0, int(round(t * FPS))))
        a = PS["frames"][i]["actors"][name]
        return Vector(a.get("bow", (0, 1, 0)))
for fi in range(N):
    t = fi / FPS; fr = fi + 1
    for n, ob in obs.items():
        if PS is not None and fi < len(PS["frames"]):
            pa = PS["frames"][fi]["actors"][n]
            ob.location = Vector(pa["pos"]); ob.keyframe_insert("location", frame=fr)
            if SL["actors"][n]["shape"] != "planet":
                ob.rotation_quaternion = Quaternion(pa["q"]); ob.keyframe_insert("rotation_quaternion", frame=fr)
            continue
        ob.location = pos(n, t); ob.keyframe_insert("location", frame=fr)
        if SL["actors"][n]["shape"] != "planet":
            ob.rotation_quaternion = orient(n, t); ob.keyframe_insert("rotation_quaternion", frame=fr)
    for b, f in beams:  # a beam is a stretched cylinder from the shooter's bow to the (aim point + miss)
        on = f["t"] <= t < f["t"] + f.get("dur", 0.35)
        tu = PS["frames"][fi]["turrets"].get(f"{f['from']}#{beams.index((b, f))}") if PS is not None and fi < len(PS["frames"]) else None
        src = Vector(tu["muzzle"]) if tu else pos(f["from"], t) + vel(f["from"], t).normalized() * SL["actors"][f["from"]]["size"] * 0.26
        dst = pos(f["to"], t) + Vector(f.get("miss", (0, 0, 0)))
        d = dst - src
        b.location = src + d / 2; b.rotation_quaternion = d.to_track_quat("Z", "Y")
        b.scale = (1, 1, d.length if on else 0.001); b.hide_render = not on
        for path in ("location", "rotation_quaternion", "scale", "hide_render"): b.keyframe_insert(path, frame=fr)
    for m_, f in muzzles:
        age = (t - f["t"]) * FPS
        on = 0 <= age < 4
        tu = PS["frames"][fi]["turrets"].get(f"{f['from']}#{muzzles.index((m_, f))}") if PS is not None and fi < len(PS["frames"]) else None
        m_.location = Vector(tu["muzzle"]) if tu else pos(f["from"], t) + vel(f["from"], t).normalized() * SL["actors"][f["from"]]["size"] * 0.26
        s_ = (1.6 - 0.3 * age) if on else 0.001
        m_.scale = (s_, s_, s_); m_.hide_render = not on
        for path in ("location", "scale", "hide_render"): m_.keyframe_insert(path, frame=fr)
    cp, q, lens, shot = camera_at(t)
    if PS is not None and fi < len(PS["frames"]):
        pc = PS["frames"][fi]["camera"]
        cp, q, lens = Vector(pc["pos"]), Quaternion(pc["q"]), pc["lens"]
    cam.location = cp; cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = q; cd.lens = lens
    cam.keyframe_insert("location", frame=fr); cam.keyframe_insert("rotation_quaternion", frame=fr); cd.keyframe_insert("lens", frame=fr)
    sc.frame_set(fr); bpy.context.view_layer.update()
    scr = {}
    for n, ob in obs.items():  # where is each actor on screen (0..1) and how big (fraction of frame height)
        pts = [world_to_camera_view(sc, cam, ob.matrix_world @ Vector(c)) for c in ob.bound_box]
        xs = [p.x for p in pts]; ys = [p.y for p in pts]; zs = [p.z for p in pts]
        vis = max(zs) > 0 and max(xs) > 0 and min(xs) < 1 and max(ys) > 0 and min(ys) < 1
        scr[n] = dict(visible=bool(vis), cx=round((min(xs) + max(xs)) / 2, 3), cy=round((min(ys) + max(ys)) / 2, 3),
                      h=round(max(ys) - min(ys), 3))
    log.append(dict(frame=fr, t=round(t, 3), shot=shot.get("name", ""), cam=list(cp), screen=scr,
                    **{n: list(pos(n, t)) for n in obs}))

for a in bpy.data.actions:  # cuts must be hard cuts, not smooth blends
    for fc in getattr(a, "fcurves", []):
        for kp in fc.keyframe_points: kp.interpolation = "LINEAR"

json.dump(log, open(os.path.join(OUT, "motion_log.json"), "w", encoding="utf-8"), ensure_ascii=False)
rep = []
for s in SL["shots"]:  # framing report the director reads before looking at stills
    fr_s = [r for r in log if r["shot"] == s.get("name", "")]
    line = {"shot": s.get("name", ""), "frames": len(fr_s)}
    for n in obs:
        if SL["actors"][n]["shape"] == "planet": continue
        v = [r["screen"][n] for r in fr_s if r["screen"][n]["visible"]]
        line[n] = dict(on_screen=round(len(v) / max(len(fr_s), 1), 2),
                       size_avg=round(sum(x["h"] for x in v) / len(v), 3) if v else 0)
    rep.append(line)
json.dump(rep, open(os.path.join(OUT, "framing_report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("FRAMING", json.dumps(rep, ensure_ascii=False))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "stage1_blocking.blend"))
if DO_RENDER:
    sc.render.filepath = os.path.join(OUT, "preview", "")
    bpy.ops.render.render(animation=True)
print("STAGE1_DONE frames=%d out=%s" % (N, OUT))
