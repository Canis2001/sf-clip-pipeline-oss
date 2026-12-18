# AI auto-framing + cinematic lighting pass (reference: theatrical 3DCG space anime look)
# Measured gap vs reference: our ships fill ~2-5% of the frame, reference fills 30-70%,
# shot on long lenses, backlit with coloured haze. This pass rewrites the camera so the
# subjects fill a target fraction, keeps the original camera direction (so the director's
# blocking survives), smooths the motion, and adds rim / haze lighting.
# usage: blender -b fx.blend -P cine_camera.py -- out.blend [--fill 0.5] [--lens 70]
import bpy, sys, math
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
out = argv[0]
def opt(k, d):
    return type(d)(argv[argv.index(k) + 1]) if k in argv else d
FILL = opt("--fill", 0.5)      # subject span / frame width
LENS = opt("--lens", 70.0)
SMOOTH = opt("--smooth", 6)    # frames, moving average
sc = bpy.context.scene
cam = sc.camera
dg = bpy.context.evaluated_depsgraph_get()

def subjects():
    names = ("yellow_hero", "blue_hero")
    res = []
    for o in sc.objects:
        if o.type != "MESH" or not o.name.startswith(names): continue
        if "_wd_" in o.name: continue
        ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        if o.hide_render or ev.hide_render: continue
        res.append(o)
    return res

def sphere(objs):
    pts = []
    for o in objs:
        mw = o.matrix_world
        pts += [mw @ Vector(c) for c in o.bound_box]
    if not pts: return None, 0
    c = sum(pts, Vector()) / len(pts)
    r = max((p - c).length for p in pts)
    return c, r

# 1) sample both ships per frame (they fly ~150-250 m apart, so framing both at once makes them tiny)
F0, F1 = sc.frame_start, sc.frame_end
def ship(prefix):
    objs = [o for o in subjects() if o.name.startswith(prefix)]
    return sphere(objs)
samples = []
for f in range(F0, F1 + 1):
    sc.frame_set(f)
    yc, yr = ship("yellow_hero"); bc, br = ship("blue_hero")
    loc = cam.matrix_world.translation.copy()
    samples.append((f, loc, yc or loc, yr or 1, bc or loc, br or 1))

# 2) AI shot plan: pick a shot type per segment like an anime storyboard
#   chase  : long lens from behind/below the yellow ship looking at the blue one (both big, compressed)
#   target : the blue ship alone, close, beams arriving (used around hits and the shield break)
#   hero   : the yellow ship alone, low side angle (firing)
hits = list(sc.get("fx_shield_hits", [])) + [sc.get("fx_final_hit", 219)]
plan_txt = opt("--plan", "")
if plan_txt:
    plan = [(int(a_), int(b_), k) for a_, b_, k in (p.split(":") for p in plan_txt.split(","))]
else:
    plan, f = [], F0
    # varied lengths, not a fixed 48/36 metronome: long opening chase, shorter cuts as the fight heats up
    cycle = ["chase", "hero", "chase", "target", "chase", "target", "hero", "target"]
    lens_ = [72, 30, 54, 40, 44, 36, 26, 40]
    i = 0
    while f <= F1:
        L_ = lens_[i % len(lens_)]
        plan.append((f, min(F1, f + L_ - 1), cycle[i % len(cycle)])); f += L_; i += 1
    # force target shots around shield hits / break
    for h in hits:
        plan = [(a_, b_, ("target" if a_ - 6 <= h <= b_ + 6 and k != "chase" else k)) for a_, b_, k in plan]
def kind_at(f):
    for a_, b_, k in plan:
        if a_ <= f <= b_: return k, (f - a_) / max(1, b_ - a_)
    return "chase", 0.0
print("SHOT_PLAN", plan)

sensor = cam.data.sensor_width
def dist_for(r, lens, fill):
    hf = 2 * math.atan(sensor / (2 * lens))
    return r / (fill * math.tan(hf / 2))
raw = []
for f, loc, yc, yr, bc, br in samples:
    k, u = kind_at(f)
    ax = (bc - yc); sep = ax.length; ax = ax.normalized() if sep > 1e-3 else Vector((0, 1, 0))
    side = ax.cross(Vector((0, 0, 1))).normalized()
    up = Vector((0, 0, 1))
    if k == "chase":
        # over the shoulder of the yellow ship (like a camera locked to the attacker): both ships on screen,
        # yellow big in the lower foreground, blue ahead. The lens is solved so both fit (not a fixed 85 mm).
        d = dist_for(yr, 50, 0.38)
        pos = yc - ax * (0.95 * d) + side * (0.42 * d) + up * (0.30 * d)
        vy = (yc - pos).normalized(); vb = (bc - pos).normalized()
        aim = pos + (vy + vb).normalized() * (yc - pos).length
        half = vy.angle(vb) / 2 + math.atan(yr / max((yc - pos).length, 1e-3)) * 0.8 + math.atan(br / max((bc - pos).length, 1e-3))
        lens = max(24.0, min(70.0, sensor / (2 * math.tan(min(half / 0.80, 1.35)))))   # both inside the middle 80 %
    elif k == "target":
        lens = 60
        d = dist_for(br, lens, 0.45 + 0.1 * u)       # slow push-in
        pos = bc + ax * (0.55 * d) + side * (-0.75 * d) + up * (0.12 * d)
        aim = bc
    else:
        lens = 45
        d = dist_for(yr, lens, 0.6)
        pos = yc + side * (0.95 * d) + ax * (0.25 * d - 0.3 * d * u) + up * (-0.22 * d)   # low side, tracking past
        aim = yc + ax * (0.15 * yr)
    raw.append((f, pos, aim, lens))

# smooth inside each shot (cuts stay hard)
def seg_smooth(vals, k):
    res = []
    for i in range(len(vals)):
        ki = kind_at(raw[i][0])[0]; acc = []; 
        for j in range(max(0, i - k), min(len(vals), i + k + 1)):
            same = plan_index(raw[j][0]) == plan_index(raw[i][0])
            if same: acc.append(vals[j])
        s = acc[0]
        for v in acc[1:]: s = s + v
        res.append(s / len(acc))
    return res
def plan_index(f):
    for n, (a_, b_, k) in enumerate(plan):
        if a_ <= f <= b_: return n
    return -1
# smooth the camera RELATIVE to the ship it follows (anchor), not in world space: a world-space average lags a
# fast ship, so it slides across the frame and leaves it. Anchor = yellow for chase/hero, blue for target.
anchor = [s_[2] if kind_at(s_[0])[0] != "target" else s_[4] for s_ in samples]
P = [an + o for an, o in zip(anchor, seg_smooth([r_[1] - an for r_, an in zip(raw, anchor)], SMOOTH))]
A = [an + o for an, o in zip(anchor, seg_smooth([r_[2] - an for r_, an in zip(raw, anchor)], SMOOTH))]
LS = seg_smooth([Vector((r_[3], 0, 0)) for r_ in raw], SMOOTH)
raw = [(r_[0], r_[1], r_[2], l_.x) for r_, l_ in zip(raw, LS)]

if cam.animation_data: cam.animation_data_clear()
if cam.data.animation_data: cam.data.animation_data_clear()
for c_ in list(cam.constraints): cam.constraints.remove(c_)
cam.data.clip_end = 100000; cam.rotation_mode = "XYZ"
for (f, _, _, lens), pos, aim in zip(raw, P, A):
    cam.location = pos
    cam.rotation_euler = (aim - pos).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.data.dof.focus_distance = (aim - pos).length
    for path in ("location", "rotation_euler"):
        cam.keyframe_insert(path, frame=f)
    cam.data.keyframe_insert("lens", frame=f); cam.data.keyframe_insert("dof.focus_distance", frame=f)
cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = 2.8
samples = [(f, None, (a - p).normalized(), a, 0) for (f, _, _, _), p, a in zip(raw, P, A)]
centers = [s[3] for s in samples]; dirs = [s[2] for s in samples]
# 2b) camera shake on hits (effects.py keyed a shake on CAM, but the camera is rebuilt here, so add it again)
import random
rnd = random.Random(7)
fin = int(sc.get("fx_final_hit", 219)); hitset = [int(h) for h in sc.get("fx_shield_hits", [])]
for (f, _, _, lens), pos, aim in zip(raw, P, A):
    amp = 0.0
    for h in hitset + [fin]:
        k = 2.5 if h == fin else 1.0
        if 0 <= f - h < 14: amp = max(amp, k * 0.006 * (1 - (f - h) / 14))
    if amp <= 0: continue
    sc.frame_set(f)
    r = cam.rotation_euler.copy()
    cam.rotation_euler = (r.x + rnd.uniform(-amp, amp), r.y + rnd.uniform(-amp, amp) * 0.5, r.z + rnd.uniform(-amp, amp))
    cam.keyframe_insert("rotation_euler", frame=f)

# 3) lighting: warm key + strong coloured back/rim light that follows the camera
def sun(name, energy, col):
    ld = bpy.data.lights.get(name) or bpy.data.lights.new(name, "SUN")
    ld.energy = energy; ld.color = col
    ob = bpy.data.objects.get(name) or bpy.data.objects.new(name, ld)
    if ob.name not in sc.collection.objects: sc.collection.objects.link(ob)
    return ob
key = sun("cine_key", 3.0, (1.0, 0.86, 0.70))
rim = sun("cine_rim", 6.0, (0.35, 0.85, 1.0))
for (f, loc, fwd, c, r), cs, d in zip(samples, centers, dirs):
    d = d.normalized()
    # key from camera-left/top, rim from behind the subject toward the camera
    side = d.cross(Vector((0, 0, 1))).normalized()
    kd = (d + side * 0.6 + Vector((0, 0, -0.5))).normalized()
    key.rotation_euler = kd.to_track_quat("-Z", "Y").to_euler(); key.keyframe_insert("rotation_euler", frame=f)
    rd = (-d + Vector((0, 0, -0.25))).normalized()
    rim.rotation_euler = rd.to_track_quat("-Z", "Y").to_euler(); rim.keyframe_insert("rotation_euler", frame=f)

# 4) world: deep teal haze + nebula instead of flat black (procedural, no downloaded image)
w = sc.world
if w and w.use_nodes:
    nt = w.node_tree; N = nt.nodes; L = nt.links
    bg = next((n for n in N if n.type == "BACKGROUND"), None)
    if bg is not None:
        prev = bg.inputs["Color"].links[0].from_socket if bg.inputs["Color"].is_linked else None
        tc = N.new("ShaderNodeTexCoord"); no = N.new("ShaderNodeTexNoise")
        no.inputs["Scale"].default_value = 1.6; no.inputs["Detail"].default_value = 8; no.inputs["Roughness"].default_value = 0.62
        L.new(tc.outputs["Generated"], no.inputs["Vector"])
        cr = N.new("ShaderNodeValToRGB"); E = cr.color_ramp.elements
        E[0].position = 0.52; E[0].color = (0.0, 0.0, 0.002, 1)
        E[1].position = 0.86; E[1].color = (0.02, 0.10, 0.15, 1)
        e = cr.color_ramp.elements.new(0.68); e.color = (0.018, 0.008, 0.035, 1)
        L.new(no.outputs["Fac"], cr.inputs["Fac"])
        if prev is not None:
            ad = N.new("ShaderNodeMix"); ad.data_type = "RGBA"; ad.blend_type = "ADD"; ad.inputs["Factor"].default_value = 1
            L.new(prev, ad.inputs["A"]); L.new(cr.outputs["Color"], ad.inputs["B"]); L.new(ad.outputs["Result"], bg.inputs["Color"])
        else:
            L.new(cr.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 1.0
    sc["cine_world"] = 1

sc.render.motion_blur_shutter = 0.35
try: sc.render.use_motion_blur = True
except Exception: pass
bpy.ops.wm.save_as_mainfile(filepath=out)
print("CINE_CAM_SAVED", out, "frames", F0, F1, "lens", LENS, "fill", FILL)
