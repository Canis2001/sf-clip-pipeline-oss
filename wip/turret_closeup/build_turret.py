# Turret close-up shot. Units: metres, +Z up. Blender 5.x, Cycles.
# Shot sheet (frames @24fps, 36 frames = 1.5 s):
#   f1-20 : turret yaw  +75deg -> -8deg (ease in/out), around world Z at origin
#   f8-22 : gun pitch     0deg -> 14deg (barrels rise), pivot at turret-local (0, 2.6, 1.9)
#   f24   : fire. muzzle flash light f24-27, beam emission f24-36 extends +barrel axis
#   f22-30: recoil 0.6 m back then return
#   camera: low deck-skimming, (7.2,-5.0,0.75) -> (6.2,-3.6,0.85), target (0,1.6,2.1), 24mm
import bpy, math, random, sys, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUALITY = argv[0] if argv else "preview"
OUT = argv[1] if len(argv) > 1 else "//frames/f_"
FRAMES = argv[2] if len(argv) > 2 else ""

random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system = 'METRIC'
sc.frame_start, sc.frame_end = 1, 36
sc.render.fps = 24

# ---------------- materials ----------------
def node_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree
    return m, nt, nt.nodes, nt.links

def hull_metal(name, base=(0.11, 0.115, 0.12), scale=1.0, rough=0.42, panel=1.6):
    m, nt, N, L = node_mat(name)
    bsdf = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale, scale, scale)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    # panel grid: triplanar brick (three projections blended by object-space normal)
    sx = N.new("ShaderNodeSeparateXYZ"); L.new(mp.outputs["Vector"], sx.inputs[0])
    nrm = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Normal"], nrm.inputs[0])
    def mkbrick(a, b):
        cb = N.new("ShaderNodeCombineXYZ"); L.new(sx.outputs[a], cb.inputs[0]); L.new(sx.outputs[b], cb.inputs[1])
        br = N.new("ShaderNodeTexBrick")
        br.inputs["Scale"].default_value = 2.2 / panel
        br.inputs["Mortar Size"].default_value = 0.007
        br.inputs["Mortar Smooth"].default_value = 0.1
        br.inputs["Brick Width"].default_value = 1.4 * panel
        br.inputs["Row Height"].default_value = 0.7 * panel
        br.inputs["Color1"].default_value = (*base, 1)
        br.inputs["Color2"].default_value = (base[0]*0.75, base[1]*0.78, base[2]*0.82, 1)
        br.inputs["Mortar"].default_value = (0.02, 0.02, 0.022, 1)
        L.new(cb.outputs[0], br.inputs["Vector"]); return br
    bz, bx, by = mkbrick("X", "Y"), mkbrick("Y", "Z"), mkbrick("X", "Z")
    def absn(ch):
        a = N.new("ShaderNodeMath"); a.operation = "ABSOLUTE"; L.new(nrm.outputs[ch], a.inputs[0])
        p = N.new("ShaderNodeMath"); p.operation = "POWER"; p.inputs[1].default_value = 6; L.new(a.outputs[0], p.inputs[0]); return p
    wx, wy, wz = absn("X"), absn("Y"), absn("Z")
    def mixc(c1, c2, w2, w1, sock):
        tot = N.new("ShaderNodeMath"); tot.operation = "ADD"; L.new(w1, tot.inputs[0]); L.new(w2.outputs[0], tot.inputs[1])
        f = N.new("ShaderNodeMath"); f.operation = "DIVIDE"; L.new(w2.outputs[0], f.inputs[0]); L.new(tot.outputs[0], f.inputs[1])
        m = N.new("ShaderNodeMix"); m.data_type = 'RGBA'; L.new(f.outputs[0], m.inputs["Factor"])
        L.new(c1, m.inputs[6]); L.new(c2.outputs[sock], m.inputs[7]); return m, tot
    m1, t1 = mixc(bz.outputs["Color"], bx, wx, wz.outputs[0], "Color")
    m2, _ = mixc(m1.outputs[2], by, wy, t1.outputs[0], "Color")
    f1, t1f = mixc(bz.outputs["Fac"], bx, wx, wz.outputs[0], "Fac")
    f2, _ = mixc(f1.outputs[2], by, wy, t1f.outputs[0], "Fac")
    class _B: pass
    br = _B(); br.outputs = {"Color": m2.outputs[2], "Fac": f2.outputs[2]}    # grime noise
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0
    nz.inputs["Detail"].default_value = 8
    L.new(mp.outputs["Vector"], nz.inputs["Vector"])
    mix = N.new("ShaderNodeMix"); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
    mix.inputs["Factor"].default_value = 0.35
    L.new(br.outputs["Color"], mix.inputs[6]); L.new(nz.outputs["Color"], mix.inputs[7])
    L.new(mix.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.85
    rr = N.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = rough - 0.15; rr.inputs["To Max"].default_value = rough + 0.2
    L.new(nz.outputs["Fac"], rr.inputs["Value"]); L.new(rr.outputs["Result"], bsdf.inputs["Roughness"])
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.01
    L.new(br.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m

def plain(name, col, metal=0.9, rough=0.3, emit=None, strength=0.0):
    m, nt, N, L = node_mat(name)
    b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m

def window_mat():
    m, nt, N, L = node_mat("windows")
    b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.05, 0.05, 0.055, 1)
    b.inputs["Metallic"].default_value = 0.8; b.inputs["Roughness"].default_value = 0.35
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.2, 1.2, 3.0)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 0.9
    vo.feature = 'F1'; vo.distance = 'CHEBYCHEV'
    L.new(mp.outputs["Vector"], vo.inputs["Vector"])
    lt = N.new("ShaderNodeMath"); lt.operation = 'LESS_THAN'; lt.inputs[1].default_value = 0.3
    L.new(vo.outputs["Distance"], lt.inputs[0])
    gt = N.new("ShaderNodeMath"); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = 0.55
    L.new(vo.outputs["Color"], gt.inputs[0])
    mul = N.new("ShaderNodeMath"); mul.operation = 'MULTIPLY'
    L.new(lt.outputs[0], mul.inputs[0]); L.new(gt.outputs[0], mul.inputs[1])
    s = N.new("ShaderNodeMath"); s.operation = 'MULTIPLY'; s.inputs[1].default_value = 6.0
    L.new(mul.outputs[0], s.inputs[0])
    b.inputs["Emission Color"].default_value = (1.0, 0.72, 0.42, 1)
    L.new(s.outputs[0], b.inputs["Emission Strength"])
    return m

M_HULL = hull_metal("hull", base=(0.10, 0.105, 0.115), panel=2.0)
M_TUR = hull_metal("turret", base=(0.16, 0.165, 0.17), panel=1.3, rough=0.35)
M_DARK = plain("dark", (0.03, 0.03, 0.033), 0.9, 0.45)
M_BARREL = plain("barrel", (0.09, 0.09, 0.095), 0.95, 0.22)
M_BOLT = plain("bolt", (0.25, 0.25, 0.26), 1.0, 0.25)
M_RED = plain("redlamp", (0.4, 0.02, 0.02), 0.0, 0.4, emit=(1, 0.08, 0.04), strength=12)
M_WIN = window_mat()
M_BORE = plain("bore", (0.02, 0.02, 0.02), 0.0, 0.9, emit=(0.4, 0.8, 1.0), strength=0.0)
M_BEAM = plain("beam", (0, 0, 0), 0.0, 1.0, emit=(0.45, 0.85, 1.0), strength=0.0)

def link(o, coll=None):
    (coll or sc.collection).objects.link(o); return o

def box(name, loc, dims, mat, bevel=0.04, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name
    o.scale = dims; bpy.ops.object.transform_apply(scale=True)
    if bevel:
        md = o.modifiers.new("bev", 'BEVEL'); md.width = bevel; md.segments = 2
        md.limit_method = 'ANGLE'
    o.data.materials.append(mat)
    for p in o.data.polygons: p.use_smooth = True
    o.data.shade_smooth() if hasattr(o.data, "shade_smooth") else None
    if parent: o.parent = parent
    return o

def cyl(name, loc, r, depth, mat, rot=(0, 0, 0), verts=48, bevel=0.02, parent=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name
    if bevel:
        md = o.modifiers.new("bev", 'BEVEL'); md.width = bevel; md.segments = 2
        md.limit_method = 'ANGLE'
    o.data.materials.append(mat)
    for p in o.data.polygons: p.use_smooth = True
    if parent: o.parent = parent
    return o

def set_parent_keep(child, parent):
    mw = child.matrix_world.copy(); child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted(); child.matrix_world = mw

# ---------------- deck / hull ----------------
box("deck", (0, 10, -1.5), (34, 140, 3), M_HULL, bevel=0.2)
# raised deck plating strips + trenches
for i in range(-6, 7):
    box(f"strip{i}", (i * 2.6, 10, 0.02), (0.18, 140, 0.08), M_DARK, bevel=0.0)
# deck greebles
for i in range(140):
    x = random.uniform(-16, 16); y = random.uniform(-40, 60)
    if math.hypot(x, y) < 6.2: continue
    w, d, h = random.uniform(0.3, 2.2), random.uniform(0.3, 2.2), random.uniform(0.08, 0.7)
    box(f"g{i}", (x, y, h / 2), (w, d, h), random.choice([M_TUR, M_HULL, M_DARK]), bevel=0.02)
# small vents/pipes along edge
for i in range(40):
    y = -30 + i * 2.2
    cyl(f"pipe{i}", (15.6, y, 0.25), 0.12, 2.0, M_BOLT, rot=(math.pi/2, 0, 0), verts=16, bevel=0)
# superstructure behind with windows
box("tower", (-11, 26, 7), (9, 16, 14), M_HULL, bevel=0.15)
box("tower_win", (-6.45, 26, 7.5), (0.1, 15, 11), M_WIN, bevel=0)
box("tower2", (-9, 40, 11), (7, 10, 22), M_HULL, bevel=0.15)
box("tower2_win", (-5.45, 40, 12), (0.1, 9, 18), M_WIN, bevel=0)
box("tower2_cap", (-9, 40, 22.4), (7.6, 10.6, 0.8), M_TUR, bevel=0.1)
cyl("antenna", (-9, 40, 26), 0.08, 7, M_BOLT, verts=12, bevel=0)
box("lamp1", (-9, 40, 29.6), (0.25, 0.25, 0.25), M_RED, bevel=0)

# ---------------- turret ----------------
yaw = bpy.data.objects.new("turret_yaw", None); link(yaw)
# barbette ring (fixed)
cyl("barbette", (0, 0, 0.35), 4.6, 0.7, M_TUR, verts=96, bevel=0.05)
cyl("barbette_lip", (0, 0, 0.74), 4.25, 0.12, M_DARK, verts=96, bevel=0.01)
for i in range(72):  # bolts around barbette
    a = i / 72 * math.tau
    cyl(f"bolt{i}", (4.45 * math.cos(a), 4.45 * math.sin(a), 0.72), 0.06, 0.06, M_BOLT, verts=8, bevel=0)

def turret_part(*a, **k):
    o = box(*a, **k); o.parent = yaw; return o

# main housing: tiered, sloped front built from parts (local coords: front = +Y)
base = cyl("t_base", (0, 0, 0.95), 4.1, 0.45, M_TUR, verts=96, bevel=0.04); base.parent = yaw
body = turret_part("t_body", (0, -0.4, 1.75), (7.0, 6.2, 1.6), M_TUR, bevel=0.12)
roof = turret_part("t_roof", (0, -0.9, 2.75), (6.2, 4.6, 0.5), M_TUR, bevel=0.1)
front = turret_part("t_front", (0, 2.65, 1.85), (6.4, 1.2, 1.3), M_TUR, bevel=0.12, rot=(math.radians(-28), 0, 0))
rear = turret_part("t_rear", (0, -3.9, 1.55), (6.6, 1.0, 1.2), M_DARK, bevel=0.06)
for s in (-1, 1):
    turret_part(f"t_cheek{s}", (s * 3.55, 0.2, 1.6), (0.5, 4.8, 1.1), M_TUR, bevel=0.08)
    turret_part(f"t_rangefinder{s}", (s * 3.9, -1.6, 2.35), (1.2, 0.8, 0.6), M_DARK, bevel=0.05)
    turret_part(f"t_lens{s}", (s * 4.52, -1.6, 2.35), (0.05, 0.5, 0.35), M_WIN, bevel=0)
# roof hatches, vents, panels
turret_part("hatch", (-1.4, -1.8, 3.08), (1.2, 1.0, 0.18), M_DARK, bevel=0.03)
turret_part("hatch2", (1.6, -2.0, 3.08), (0.9, 0.9, 0.16), M_TUR, bevel=0.03)
for i in range(6):
    turret_part(f"vent{i}", (-2.4 + i * 0.95, -3.0, 3.06), (0.7, 0.35, 0.1), M_DARK, bevel=0.01)
for i in range(10):
    turret_part(f"rplate{i}", (random.uniform(-2.6, 2.6), random.uniform(-2.8, 0.8), 3.03),
                (random.uniform(0.3, 1.1), random.uniform(0.3, 1.1), 0.06), random.choice([M_TUR, M_DARK]), bevel=0.01)
# extra detail: side armour plates with bolt rows, rear lockers, handrails
for s in (-1, 1):
    for k in range(4):
        y0 = -2.6 + k * 1.35
        turret_part(f"splate{s}{k}", (s * 3.84, y0, 1.55), (0.08, 1.2, 0.8), M_TUR, bevel=0.015)
        for b in range(4):
            c = cyl(f"sb{s}{k}{b}", (s * 3.89, y0 - 0.45 + b * 0.3, 1.9), 0.035, 0.04, M_BOLT, rot=(0, math.pi/2, 0), verts=8, bevel=0); c.parent = yaw
    for k in range(5):
        c = cyl(f"rail{s}{k}", (s * 2.9, -3.0 + k * 0.9, 3.25), 0.03, 0.4, M_BOLT, verts=8, bevel=0); c.parent = yaw
    c = cyl(f"railtop{s}", (s * 2.9, -1.2, 3.45), 0.03, 3.7, M_BOLT, rot=(math.pi/2, 0, 0), verts=8, bevel=0); c.parent = yaw
for k in range(5):
    turret_part(f"locker{k}", (-2.6 + k * 1.3, -4.5, 1.3), (1.1, 0.35, 0.8), random.choice([M_TUR, M_DARK]), bevel=0.03)
for k in range(24):
    turret_part(f"ftile{k}", (random.uniform(-2.8, 2.8), random.uniform(-3.4, -0.5), 3.04), (random.uniform(0.15, 0.5), random.uniform(0.15, 0.5), 0.04), M_BOLT if k % 5 == 0 else M_DARK, bevel=0.005)
sensor = cyl("sensor", (0.4, 0.4, 3.35), 0.35, 0.5, M_DARK, verts=24); sensor.parent = yaw
turret_part("sensor_eye", (0.4, 0.76, 3.4), (0.3, 0.05, 0.15), M_RED, bevel=0)
# turret front armour blocks (on sloped glacis) + vision slits
for k in range(6):
    turret_part(f"gblk{k}", (-2.6 + k * 1.04, 3.05, 2.32), (0.9, 0.45, 0.12), M_TUR, bevel=0.02, rot=(math.radians(-28), 0, 0))
for k in range(4):
    turret_part(f"slit{k}", (-2.9 + k * 0.35, 2.4, 2.75), (0.25, 0.05, 0.06), M_WIN, bevel=0)
# bolts on turret front rim
for i in range(14):
    x = -3.0 + i * 6.0 / 13
    c = cyl(f"tbolt{i}", (x, -3.42, 2.4), 0.05, 0.06, M_BOLT, rot=(math.pi/2, 0, 0), verts=8, bevel=0); c.parent = yaw

# gun pivot + barrels  (all children built directly in parent-local coords, identity parent inverse)
pivot = bpy.data.objects.new("gun_pivot", None); link(pivot)
pivot.parent = yaw; pivot.location = (0, 2.6, 1.9)
recoil = bpy.data.objects.new("recoil", None); link(recoil); recoil.parent = pivot
mantlet = box("mantlet", (0, 0, 0), (3.2, 1.1, 1.1), M_DARK, bevel=0.1); mantlet.parent = pivot
MUZZLES = []
for s in (-0.85, 0.85):
    segs = [(0.42, 3.0, 2.0), (0.36, 4.0, 5.4), (0.31, 3.4, 9.0)]  # radius, length, centre Y (pivot local)
    for j, (r, ln, cy) in enumerate(segs):
        c = cyl(f"barrel{s}_{j}", (s, cy, 0), r, ln, M_BARREL, rot=(math.pi/2, 0, 0), verts=48, bevel=0.03); c.parent = recoil
        ring = cyl(f"ring{s}_{j}", (s, cy - ln / 2 + 0.1, 0), r + 0.06, 0.18, M_TUR, rot=(math.pi/2, 0, 0), verts=48, bevel=0.02); ring.parent = recoil
    mz = cyl(f"muzzle{s}", (s, 10.95, 0), 0.42, 0.5, M_TUR, rot=(math.pi/2, 0, 0), verts=48, bevel=0.04); mz.parent = recoil
    bore = cyl(f"bore{s}", (s, 11.21, 0), 0.2, 0.02, M_BORE, rot=(math.pi/2, 0, 0), verts=32, bevel=0); bore.parent = recoil
    e = bpy.data.objects.new(f"mpt{s}", None); link(e); e.parent = pivot
    e.location = (s, 11.3, 0.0); MUZZLES.append(e)
# ---- detail pass 2 ----
M_HAZ = bpy.data.materials.new("hazard"); M_HAZ.use_nodes = True
_hn = M_HAZ.node_tree.nodes; _hl = M_HAZ.node_tree.links; _hb = _hn["Principled BSDF"]
_tc = _hn.new("ShaderNodeTexCoord"); _wv = _hn.new("ShaderNodeTexWave"); _wv.wave_type = 'BANDS'; _wv.bands_direction = 'DIAGONAL'
_wv.inputs["Scale"].default_value = 3.0
_hl.new(_tc.outputs["Object"], _wv.inputs["Vector"])
_cr = _hn.new("ShaderNodeValToRGB"); _cr.color_ramp.interpolation = 'CONSTANT'
_cr.color_ramp.elements[0].color = (0.02, 0.02, 0.02, 1); _cr.color_ramp.elements[1].position = 0.5
_cr.color_ramp.elements[1].color = (0.55, 0.36, 0.03, 1)
_hl.new(_wv.outputs["Fac"], _cr.inputs["Fac"]); _hl.new(_cr.outputs["Color"], _hb.inputs["Base Color"])
_hb.inputs["Roughness"].default_value = 0.55; _hb.inputs["Metallic"].default_value = 0.3
for s in (-0.85, 0.85):
    # cooling fins on middle barrel segment
    for k in range(9):
        c = cyl(f"fin{s}_{k}", (s, 4.0 + k * 0.32, 0), 0.43, 0.06, M_TUR, rot=(math.pi/2, 0, 0), verts=40, bevel=0.005); c.parent = recoil
    # muzzle brake: stepped collars + side slots
    for k, (rr, yy) in enumerate([(0.36, 10.45), (0.47, 10.75), (0.40, 11.15)]):
        c = cyl(f"mcol{s}_{k}", (s, yy, 0), rr, 0.12, M_DARK, rot=(math.pi/2, 0, 0), verts=40, bevel=0.01); c.parent = recoil
    for side in (-1, 1):
        for k in range(3):
            b = box(f"slot{s}_{side}_{k}", (s + side * 0.43, 10.7 + k * 0.17, 0), (0.06, 0.09, 0.28), M_BORE, bevel=0); b.parent = recoil
    # cable from mantlet to barrel base
    c = cyl(f"cable{s}", (s + 0.35 * (1 if s > 0 else -1), 0.9, 0.38), 0.06, 1.8, M_DARK, rot=(math.pi/2, 0, 0), verts=12, bevel=0); c.parent = recoil
    for k in range(4):
        cl = cyl(f"clamp{s}_{k}", (s + 0.35 * (1 if s > 0 else -1), 0.2 + k * 0.45, 0.38), 0.085, 0.07, M_BOLT, rot=(math.pi/2, 0, 0), verts=12, bevel=0); cl.parent = recoil
# mantlet face armour blocks + bolts
for k in range(5):
    b = box(f"mblk{k}", (-1.3 + k * 0.65, 0.58, 0.32), (0.55, 0.08, 0.3), M_TUR, bevel=0.01); b.parent = pivot
    for bb in (-0.2, 0.2):
        c = cyl(f"mbolt{k}{bb}", (-1.3 + k * 0.65 + bb, 0.63, 0.32), 0.03, 0.04, M_BOLT, rot=(math.pi/2, 0, 0), verts=8, bevel=0); c.parent = pivot

# hazard ring on deck around barbette + deck grooves
haz = cyl("hazard_ring", (0, 0, 0.015), 5.4, 0.03, M_HAZ, verts=128, bevel=0)
cyl("hazard_inner", (0, 0, 0.02), 4.75, 0.035, M_DARK, verts=128, bevel=0)
for k in range(30):
    a = k / 30 * math.tau
    box(f"dgroove{k}", (6.4 * math.cos(a), 6.4 * math.sin(a), 0.01), (0.12, 0.9, 0.03), M_DARK, bevel=0, rot=(0, 0, a))
for i in range(60):
    x = random.uniform(-15, 15); y = random.uniform(-25, 40)
    if math.hypot(x, y) < 7: continue
    cyl(f"dvent{i}", (x, y, 0.06), random.uniform(0.15, 0.4), 0.12, random.choice([M_DARK, M_BOLT]), verts=16, bevel=0.01)# beams + muzzle lights (children of muzzle points)
for i, mpnt in enumerate(MUZZLES):
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.22, depth=1, location=(0, 0, 0))
    bm = bpy.context.active_object; bm.name = f"beam{i}"
    for v in bm.data.vertices: v.co = Vector((v.co.x, v.co.z + 0.5, -v.co.y))          # origin at base, extends +Y
    bm.data.materials.append(M_BEAM); bm.parent = mpnt
    bm.visible_shadow = False
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.55, depth=1, location=(0, 0, 0))
    hl = bpy.context.active_object; hl.name = f"beamhalo{i}"
    for v in hl.data.vertices: v.co = Vector((v.co.x, v.co.z + 0.5, -v.co.y))
    hm = bpy.data.materials.new(f"halo{i}"); hm.use_nodes = True
    hn = hm.node_tree.nodes; hn.remove(hn["Principled BSDF"])
    em = hn.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.3, 0.65, 1.0, 1)
    tr = hn.new("ShaderNodeBsdfTransparent"); mx = hn.new("ShaderNodeMixShader")
    lw = hn.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.3
    hm.node_tree.links.new(lw.outputs["Facing"], mx.inputs[0])
    hm.node_tree.links.new(em.outputs[0], mx.inputs[2]); hm.node_tree.links.new(tr.outputs[0], mx.inputs[1])
    hm.node_tree.links.new(mx.outputs[0], hn["Material Output"].inputs["Surface"])
    hl.data.materials.append(hm); hl.parent = mpnt; hl.visible_shadow = False
    ld = bpy.data.lights.new(f"flash{i}", 'POINT'); ld.color = (0.55, 0.85, 1.0); ld.shadow_soft_size = 0.4
    lo = bpy.data.objects.new(f"flash{i}", ld); link(lo); lo.parent = mpnt; lo.location = (0, 0.4, 0)
    # keyframes
    for f, ln, en, hs in [(1, 0.001, 0.0, 0.0), (23, 0.001, 0.0, 0.0), (24, 60, 60.0, 4.0), (26, 220, 45.0, 3.0),
                          (32, 220, 25.0, 1.5), (36, 220, 12.0, 0.8)]:
        bm.scale = (1, ln, 1); bm.keyframe_insert("scale", frame=f)
        hl.scale = (1, ln, 1); hl.keyframe_insert("scale", frame=f)
    for f, w in [(1, 0), (23, 0), (24, 60000), (25, 35000), (27, 6000), (30, 0)]:
        ld.energy = w; ld.keyframe_insert("energy", frame=f)
    hs_in = em.inputs["Strength"]
    for f, v in [(1, 0), (23, 0), (24, 60), (27, 30), (36, 8)]:
        hs_in.default_value = v; hs_in.keyframe_insert("default_value", frame=f)
beam_es = M_BEAM.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
for f, v in [(1, 0), (23, 0), (24, 120), (27, 80), (36, 40)]:
    beam_es.default_value = v; beam_es.keyframe_insert("default_value", frame=f)
bore_es = M_BORE.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
for f, v in [(1, 0), (20, 0), (23, 30), (24, 200), (30, 20), (36, 6)]:
    bore_es.default_value = v; bore_es.keyframe_insert("default_value", frame=f)

# ---------------- animation ----------------
def key(obj, path, idx, frames):
    for f, v in frames:
        getattr(obj, path)[idx] = v; obj.keyframe_insert(path, index=idx, frame=f)
key(yaw, "rotation_euler", 2, [(1, math.radians(40)), (20, math.radians(-30))])
key(pivot, "rotation_euler", 0, [(1, 0), (8, 0), (22, math.radians(14))])
key(recoil, "location", 1, [(1, 0), (24, 0), (25, -0.6), (30, 0)])

# ---------------- camera ----------------
cam_d = bpy.data.cameras.new("cam"); cam_d.lens = 26; cam_d.sensor_width = 36
cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = 4.0
cam = bpy.data.objects.new("cam", cam_d); link(cam); sc.camera = cam
tgt = bpy.data.objects.new("cam_target", None); link(tgt); tgt.location = (0, 1.6, 2.1)
cam_d.dof.focus_object = tgt
tc = cam.constraints.new('TRACK_TO'); tc.target = tgt; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
for f, loc in [(1, (12.5, -10.5, 0.9)), (36, (10.8, -8.6, 1.0))]:
    cam.location = loc; cam.keyframe_insert("location", frame=f)
for f, loc in [(1, (0.5, 2.0, 2.4)), (24, (2.6, 5.5, 3.3)), (36, (3.0, 6.0, 3.4))]:
    tgt.location = loc; tgt.keyframe_insert("location", frame=f)

# ---------------- lights / world ----------------
sun_d = bpy.data.lights.new("sun", 'SUN'); sun_d.energy = 5.5; sun_d.angle = math.radians(0.6)
sun_d.color = (1.0, 0.95, 0.88)
sun = bpy.data.objects.new("sun", sun_d); link(sun); sun.rotation_euler = (math.radians(62), 0, math.radians(35))
rim_d = bpy.data.lights.new("rim", 'AREA'); rim_d.energy = 30000; rim_d.size = 8; rim_d.color = (0.5, 0.7, 1.0)
rim = bpy.data.objects.new("rim", rim_d); link(rim); rim.location = (-10, 14, 9)
rc = rim.constraints.new('TRACK_TO'); rc.target = yaw; rc.track_axis = 'TRACK_NEGATIVE_Z'; rc.up_axis = 'UP_Y'
fill_d = bpy.data.lights.new("fill", 'AREA'); fill_d.energy = 1500; fill_d.size = 10; fill_d.color = (0.6, 0.65, 0.8)
fill = bpy.data.objects.new("fill", fill_d); link(fill); fill.location = (12, -10, 3)
fc = fill.constraints.new('TRACK_TO'); fc.target = yaw; fc.track_axis = 'TRACK_NEGATIVE_Z'; fc.up_axis = 'UP_Y'

w = bpy.data.worlds.new("space"); sc.world = w; w.use_nodes = True
WN = w.node_tree.nodes; WL = w.node_tree.links
bg = WN["Background"]
tcw = WN.new("ShaderNodeTexCoord")
vor = WN.new("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 300
WL.new(tcw.outputs["Generated"], vor.inputs["Vector"])
st = WN.new("ShaderNodeMapRange"); st.inputs["From Min"].default_value = 0.0; st.inputs["From Max"].default_value = 0.06
st.inputs["To Min"].default_value = 3.0; st.inputs["To Max"].default_value = 0.0; st.clamp = True
WL.new(vor.outputs["Distance"], st.inputs["Value"])
neb = WN.new("ShaderNodeTexNoise"); neb.inputs["Scale"].default_value = 2.5; neb.inputs["Detail"].default_value = 6
WL.new(tcw.outputs["Generated"], neb.inputs["Vector"])
nr = WN.new("ShaderNodeValToRGB"); nr.color_ramp.elements[0].color = (0.002, 0.003, 0.008, 1)
nr.color_ramp.elements[1].color = (0.03, 0.02, 0.06, 1)
WL.new(neb.outputs["Fac"], nr.inputs["Fac"])
add = WN.new("ShaderNodeMix"); add.data_type = 'RGBA'; add.blend_type = 'ADD'; add.inputs["Factor"].default_value = 1
WL.new(nr.outputs["Color"], add.inputs[6]); WL.new(st.outputs["Result"], add.inputs[7])
WL.new(add.outputs[2], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 1.0

# ---------------- render settings ----------------
r = sc.render
r.engine = 'CYCLES'
cy = sc.cycles
cy.device = 'GPU'
prefs = bpy.context.preferences.addons["cycles"].preferences
for t in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = t; prefs.get_devices()
        for d in prefs.devices: d.use = (d.type != 'CPU')
        break
    except Exception:
        continue
if QUALITY == "preview":
    r.resolution_x, r.resolution_y = 1280, 720; cy.samples = 32
else:
    r.resolution_x, r.resolution_y = 1920, 1080; cy.samples = 128
cy.use_denoising = True
cy.max_bounces = 6
r.use_motion_blur = True; r.motion_blur_shutter = 0.5
sc.view_settings.view_transform = 'AgX'
for lk in ('AgX - Punchy', 'Punchy'):
    try: sc.view_settings.look = lk; break
    except Exception: pass
r.image_settings.file_format = 'PNG'
r.filepath = OUT

# compositor glare (Blender 5 node-group API, fallback silently)
try:
    ng = bpy.data.node_groups.new("comp", 'CompositorNodeTree')
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = ng.nodes.new("CompositorNodeRLayers")
    gl = ng.nodes.new("CompositorNodeGlare")
    try:
        gl.inputs["Type"].default_value = 'Bloom'
    except Exception:
        try: gl.glare_type = 'BLOOM'
        except Exception: pass
    for nm, v in (("Threshold", 1.5), ("Strength", 0.45), ("Size", 0.55)):
        if nm in gl.inputs:
            try: gl.inputs[nm].default_value = v
            except Exception: pass
    out = ng.nodes.new("NodeGroupOutput")
    ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
    ng.links.new(gl.outputs["Image"], out.inputs[0])
    sc.compositing_node_group = ng
    print("COMPOSITOR_OK")
except Exception as e:
    print("COMPOSITOR_FAIL", e)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(bpy.data.filepath) or "D:/ai_tmp/turret_closeup", "turret.blend"))
if FRAMES:
    for f in [int(x) for x in FRAMES.split(",")]:
        sc.frame_set(f); r.filepath = OUT + f"{f:04d}"
        bpy.ops.render.render(write_still=True)
else:
    bpy.ops.render.render(animation=True)
