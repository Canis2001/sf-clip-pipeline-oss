# Detailed hero ships in metres (ship length 140 m, nose +Y, +Z up) matching sfcp-fleet lib/hero_lib.py proportions
# (hero unit 1.0 == 140 m; turret house 0.05 == 7 m). usage: blender -b -P build_ships.py -- yellow|blue [render]
import bpy, bmesh, math, random, sys, os
from mathutils import Vector
SHIP = sys.argv[sys.argv.index("--") + 1]
DO_RENDER = "render" in sys.argv
S = 140.0
random.seed(11 if SHIP == "yellow" else 23)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---- reuse the triplanar panel material from build_turret.py
src = open("D:/ai_tmp/turret_closeup/build_turret.py", encoding="utf8").read()
a = src.index("def node_mat"); b = src.index("M_HULL = ")
exec(src[a:b])
def srgb(c):
    f = lambda v: (v/255/12.92) if v/255 <= 0.04045 else ((v/255 + 0.055)/1.055) ** 2.4
    return tuple(f(v) for v in c)
LIV = {"yellow": dict(top=(226,172,58), bot=(44,46,54), acc=(214,70,38), spine=(238,232,214)),
       "blue": dict(top=(46,96,186), bot=(150,158,172), acc=(70,220,255), spine=(232,238,246), tip=(22,40,92))}[SHIP]
M_TOP = hull_metal("paint_top", base=srgb(LIV["top"]), panel=2.2, rough=0.45)
M_BOT = hull_metal("paint_bot", base=srgb(LIV["bot"]), panel=2.2, rough=0.5)
for m in (M_TOP, M_BOT): m.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.2
M_DARK = plain("dark", srgb((44,46,54)), 0.8, 0.5)
M_BOLT = plain("bolt", (0.25,0.25,0.26), 1.0, 0.25)
M_ACC = plain("accent", srgb(LIV["acc"]), 0.1, 0.4, emit=srgb(LIV["acc"]) + (), strength=0.0) if False else plain("accent", srgb(LIV["acc"]), 0.1, 0.4)
M_SPINE = plain("spine", srgb(LIV["spine"]), 0.1, 0.5)
M_WIN = window_mat()
M_GLOW = plain("engine_glow", (0.2,0.5,1), 0.0, 0.3, emit=(0.35, 0.7, 1.0), strength=30.0 if SHIP == "blue" else 18.0)
M_HOT = plain("engine_hot", (0.3,0.1,0.02), 0.0, 0.3, emit=(1.0, 0.5, 0.15), strength=25.0)
M_RED = plain("redlamp", (0.4,0.02,0.02), 0.0, 0.4, emit=(1,0.08,0.04), strength=12)
M_GLASS = plain("canopy", (0.02,0.05,0.09), 0.9, 0.08, emit=(0.05,0.2,0.5), strength=0.15)

def link(o): sc.collection.objects.link(o); return o
def mk(name, bm):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); link(o)
    for p in me.polygons: p.use_smooth = False
    return o
def box(name, loc, dims, mat, bevel=0.0, rot=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; o.scale = dims; bpy.ops.object.transform_apply(scale=True)
    if bevel:
        md = o.modifiers.new("b", 'BEVEL'); md.width = bevel; md.segments = 2; md.limit_method = 'ANGLE'
    o.data.materials.append(mat); o.data.shade_smooth(); return o
def cyl(name, loc, r, depth, mat, rot=(0,0,0), verts=32, r2=None, bevel=0.0):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r if r2 is None else r2, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name
    if bevel:
        md = o.modifiers.new("b", 'BEVEL'); md.width = bevel; md.segments = 2; md.limit_method = 'ANGLE'
    o.data.materials.append(mat); o.data.shade_smooth(); return o

def loft(name, st, mat_top, mat_bot, ch_scale=1.0):
    """st = [(y, w, zb, zt, ch)] in hero units -> metres. Top faces get mat_top, lower faces mat_bot."""
    bm = bmesh.new(); rings = []
    for y, w, zb, zt, ch in st:
        y, w, zb, zt = y*S, w*S, zb*S, zt*S
        c = ch * ch_scale * min(w, (zt - zb) / 2)
        pts = [(-w + c, zb), (w - c, zb), (w, zb + c), (w, zt - c), (w - c, zt), (-w + c, zt), (-w, zt - c), (-w, zb + c)]
        rings.append([bm.verts.new((x, y, z)) for x, z in pts])
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(8): faces.append((bm.faces.new((r0[i], r0[(i+1)%8], r1[(i+1)%8], r1[i])), i))
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = mk(name, bm); o.data.materials.append(mat_top); o.data.materials.append(mat_bot)
    for p in o.data.polygons:
        zc = sum(o.data.vertices[v].co.z for v in p.vertices) / len(p.vertices)
        p.material_index = 0 if p.normal.z > -0.2 and zc > -0.01 * S else 1
    md = o.modifiers.new("b", 'BEVEL'); md.width = 0.18; md.segments = 2; md.limit_method = 'ANGLE'
    return o

def interp(st, y):
    y /= S
    for a, b in zip(st, st[1:]):
        if a[0] <= y <= b[0]:
            t = (y - a[0]) / (b[0] - a[0]); return [(a[i] + (b[i] - a[i]) * t) * S for i in range(1, 4)]
    return None

def deck_detail(st, y0, y1, z_extra=0.0, bands=(0.25, 0.55, 0.8), n=70, wmax=1.0):
    for k in range(n):
        y = random.uniform(y0, y1); hw, zb, zt = interp(st, y) or (0, 0, 0)
        if hw <= 1: continue
        x = random.choice((-1, 1)) * hw * random.choice(bands) * random.uniform(0.85, 1.05)
        h = random.uniform(0.25, 1.3); w = random.uniform(0.8, 3.2) * wmax; d = random.uniform(0.8, 3.8) * wmax
        box(f"gr{k}", (x, y, zt + h / 2 + z_extra), (w, d, h), random.choice([M_TOP, M_TOP, M_DARK, M_BOT]), 0.05)
    # recessed hatches / vent rows
    for k in range(18):
        y = random.uniform(y0, y1); hw, zb, zt = interp(st, y) or (0, 0, 0)
        if hw <= 1: continue
        x = random.uniform(-0.8, 0.8) * hw
        for j in range(4):
            box(f"vent{k}_{j}", (x + j * 0.45, y, zt + 0.04), (0.25, 1.0, 0.08), M_DARK)

def flank_armour(st, y0, y1, step=6.0):
    y = y0
    while y < y1:
        hw, zb, zt = interp(st, y) or (0, 0, 0)
        if hw > 1:
            zc = zb + (zt - zb) * 0.72
            for s in (-1, 1):
                box("arm", (s * (hw + 0.15), y, zc), (0.4, step * 0.9, (zt - zb) * 0.3), M_TOP, 0.06)
                for b in range(3):
                    cyl("ab", (s * (hw + 0.38), y - step * 0.3 + b * step * 0.3, zc + (zt - zb) * 0.14), 0.12, 0.12, M_BOLT, rot=(0, math.pi/2, 0), verts=8)
        y += step

def stripe_lines(st, y0, y1):
    # accent line along the hull split + two thin spine lines on the deck
    n = 40
    for s in (-1, 1):
        for i in range(n):
            ya = y0 + (y1 - y0) * i / n; yb = y0 + (y1 - y0) * (i + 1) / n
            hw, zb, zt = interp(st, (ya + yb) / 2) or (0, 0, 0)
            if hw <= 1: continue
            box("acc", (s * (hw + 0.45), (ya + yb) / 2, 0.0), (0.2, (yb - ya) * 1.02, 0.7), M_ACC)
    for s in (-1, 1):
        for i in range(n):
            ya = y0 + (y1 - y0) * i / n; yb = y0 + (y1 - y0) * (i + 1) / n
            hw, zb, zt = interp(st, (ya + yb) / 2) or (0, 0, 0)
            if hw <= 1: continue
            box("spine", (s * 3.2, (ya + yb) / 2, zt + 0.03), (0.8, (yb - ya) * 1.02, 0.06), M_SPINE)

def engines(spots, r, depth, rr=1.0):
    for k, (x, y, z) in enumerate(spots):
        cyl(f"noz{k}", (x, y - depth / 2, z), r, depth, M_DARK, rot=(math.pi/2, 0, 0), r2=r * 0.8, bevel=0.05)
        for j in range(3):
            cyl(f"nzr{k}_{j}", (x, y - depth * (0.15 + 0.3 * j), z), r * (1.04 - 0.06 * j), depth * 0.08, M_BOLT, rot=(math.pi/2, 0, 0), verts=32)
        cyl(f"glow{k}", (x, y - depth - 0.1, z), r * 0.75, 0.3, M_GLOW, rot=(math.pi/2, 0, 0))

# ---- pass 2: deck trenches, belly detail, damage swap parts
def trenches(st, y0, y1, xs):
    for fx in xs:
        for s in (-1, 1):
            n = 24
            for i in range(n):
                ya = y0 + (y1 - y0) * i / n; yb = y0 + (y1 - y0) * (i + 1) / n
                hw, zb, zt = interp(st, (ya + yb) / 2) or (0, 0, 0)
                if hw < 2: continue
                box("trench", (s * hw * fx, (ya + yb) / 2, zt + 0.02), (0.45, (yb - ya) * 0.9, 0.05), M_DARK)
                if i % 3 == 0:
                    box("tcross", (s * hw * fx, (ya + yb) / 2, zt + 0.04), (1.1, 0.35, 0.09), M_BOLT)
def belly(st, y0, y1):
    for i in range(18):
        y = y0 + (y1 - y0) * (i + 0.5) / 18; hw, zb, zt = interp(st, y) or (0, 0, 0)
        if hw < 2: continue
        box(f"belly{i}", (0, y, zb - 0.25), (hw * 1.3, (y1 - y0) / 18 * 0.82, 0.5), random.choice([M_BOT, M_DARK]), 0.05)
        for s in (-1, 1):
            box(f"bvent{i}{s}", (s * hw * 0.5, y, zb - 0.55), (hw * 0.25, 1.2, 0.12), M_DARK)
    box("keel", (0, (y0 + y1) / 2, zb - 1.2), (0.6, (y1 - y0) * 0.8, 1.6), M_BOT, 0.1)
    for s in (-1, 1):
        for i in range(5):
            y = y0 + (y1 - y0) * (0.2 + 0.15 * i); hw, zb2, zt2 = interp(st, y) or (0, 0, 0)
            box(f"kfin{s}{i}", (s * hw * 0.7, y, zb2 - 0.9), (0.25, 5.0, 1.8), M_BOT, 0.05)
def damage_parts(st, y0, y1):
    dcol = bpy.data.collections.new("DAMAGE_PARTS"); sc.collection.children.link(dcol)
    M_SCORCH = plain("scorch", (0.02, 0.018, 0.015), 0.4, 0.8)
    M_ELEC = plain("exposed", (0.05, 0.05, 0.06), 0.9, 0.35, emit=(1.0, 0.35, 0.1), strength=3.0)
    made = []
    for i in range(10):
        y = random.uniform(y0, y1); hw, zb, zt = interp(st, y) or (0, 0, 0)
        if hw < 3: continue
        x = random.uniform(-0.7, 0.7) * hw; r = random.uniform(4.0, 9.0)
        crater = cyl(f"dmg_scorch{i}", (x, y, zt + 0.05), r, 0.1, M_SCORCH, verts=24)
        core = cyl(f"dmg_core{i}", (x, y, zt + 0.1), r * 0.45, 0.12, M_ELEC, verts=16)
        for k in range(5):
            a = random.uniform(0, math.tau); d = r * random.uniform(0.7, 1.2)
            sh = box(f"dmg_shard{i}_{k}", (x + math.cos(a) * d, y + math.sin(a) * d, zt + 0.35), (random.uniform(0.6, 1.6), random.uniform(0.6, 1.6), 0.25), random.choice([M_TOP, M_DARK]), 0.04,
                     rot=(random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), random.uniform(0, 3)))
            made.append(sh)
        made += [crater, core]
    for o in made:
        for c in list(o.users_collection): c.objects.unlink(o)
        dcol.objects.link(o)
    dcol.hide_render = True; dcol.hide_viewport = True   # swap in by unhiding
    return dcol
# ---- turret asset instances
with bpy.data.libraries.load("D:/ai_tmp/turret_closeup/asset/turret_yellow_asset.blend") as (df, dt):
    dt.collections = ["TURRET_ASSET"]
tcol = dt.collections[0]; sc.collection.children.link(tcol)
if SHIP == "blue":   # retint the appended turret to the blue livery
    def sr(c): return srgb(c) + (1,)
    for m in bpy.data.materials:
        if not m.use_nodes: continue
        if m.name.startswith("turret"):
            for n in m.node_tree.nodes:
                if n.type == 'TEX_BRICK':
                    n.inputs["Color1"].default_value = sr(LIV["top"]); n.inputs["Color2"].default_value = sr((34, 74, 150)); n.inputs["Mortar"].default_value = sr((16, 32, 70))
        elif m.name.startswith("dark"):
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = sr((22, 40, 92))
        elif m.name.startswith("redlamp"):
            m.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = sr(LIV["acc"])
bpy.context.view_layer.layer_collection.children[tcol.name].exclude = True
for o in tcol.all_objects:
    if o.animation_data: o.animation_data_clear()
    if o.data and getattr(o.data, "animation_data", None): o.data.animation_data_clear()
for o in tcol.all_objects:   # freeze at rest pose, no recoil, barrels level
    pass
def put_turret(name, loc, scale, facing=0.0, barrels=3):
    e = bpy.data.objects.new(name, None); e.instance_type = 'COLLECTION'; e.instance_collection = tcol
    e.location = loc; e.scale = (scale,) * 3; e.rotation_euler = (0, 0, facing); link(e); return e

if SHIP == "yellow":
    st = [(-0.5, 0.11, -0.05, 0.05, 0.4), (-0.35, 0.16, -0.07, 0.07, 0.35), (0.0, 0.15, -0.065, 0.075, 0.35),
          (0.25, 0.1, -0.05, 0.06, 0.35), (0.42, 0.05, -0.03, 0.04, 0.3), (0.5, 0.03, -0.02, 0.025, 0.2)]
    hull = loft("Y_hull", st, M_TOP, M_BOT)
    # pods
    for s in (-1, 1):
        pst = [(-0.42, 0.035, -0.03, 0.03, 0.4), (-0.2, 0.045, -0.035, 0.04, 0.4), (0.15, 0.04, -0.03, 0.035, 0.4), (0.25, 0.015, -0.01, 0.012, 0.3)]
        p = loft(f"Y_pod{s}", pst, M_TOP, M_BOT); p.location.x = s * 0.21 * S
        box(f"pylon{s}", (s * 0.15 * S, -0.12 * S, 0.0), (0.09 * S, 0.18 * S, 0.03 * S), M_TOP, 0.2)
        flank_armour(pst, -0.38 * S, 0.12 * S, 5.0) if False else None
        for k in range(14):   # pod deck detail
            y = random.uniform(-0.38, 0.12) * S; hw, zb, zt = interp(pst, y) or (0, 0, 0)
            if hw < 1: continue
            box("pg", (s * 0.21 * S + random.uniform(-0.6, 0.6) * hw, y, zt + 0.4), (random.uniform(0.6, 1.8), random.uniform(0.8, 2.4), 0.8), random.choice([M_TOP, M_DARK]), 0.05)
        engines([(s * 0.21 * S, -0.42 * S, 0)], 0.024 * S * 0.6, 0.08 * S * 0.8)
        put_turret(f"Y_tp{s}", (s * 0.21 * S, 0.02 * S, 0.04 * S), 0.7)
    deck_detail(st, -0.40 * S, 0.40 * S, n=220)
    flank_armour(st, -0.42 * S, 0.40 * S, 7.0)
    stripe_lines(st, -0.45 * S, 0.45 * S)
    trenches(st, -0.42 * S, 0.40 * S, (0.45, 0.72)); belly(st, -0.45 * S, 0.45 * S); damage_parts(st, -0.35 * S, 0.35 * S)
    # bow band (charcoal)
    for i in range(10):
        y = (0.36 + 0.014 * i) * S; hw, zb, zt = interp(st, y) or (0, 0, 0)
        if hw > 1: box("bow", (0, y, zt + 0.03), (hw * 1.9, 0.014 * S * 1.6, 0.06), M_DARK)
    # command bridge: tiers, windows, mast, radar, lamps
    by = -0.12 * S
    tiers = [(0.12 * S, 0.16 * S, 0.04 * S, 0.095 * S), (0.08 * S, 0.1 * S, 0.035 * S, 0.13 * S), (0.05 * S, 0.06 * S, 0.03 * S, 0.16 * S)]
    for i, (w, d, h, z) in enumerate(tiers):
        box(f"br{i}", (0, by - i * 0.01 * S, z * 1.0 + h * 0.5 * 0), (w, d, h, ), M_TOP, 0.25)
        for sd in (-1, 1):
            box(f"brwin{i}{sd}", (sd * (w / 2 + 0.05), by - i * 0.01 * S, z), (0.1, d * 0.8, h * 0.45), M_WIN)
        box(f"brwf{i}", (0, by + d / 2 + 0.05 - i * 0.01 * S, z), (w * 0.8, 0.1, h * 0.4), M_WIN)
        box(f"brrim{i}", (0, by - i * 0.01 * S, z + h / 2 + 0.1), (w * 1.04, d * 1.04, 0.2), M_DARK, 0.04)
    cyl("mast", (0, by - 0.02 * S, 0.2 * S), 0.35, 0.1 * S, M_BOLT, verts=12)
    cyl("radar", (0, by - 0.02 * S, 0.245 * S), 2.2, 0.25, M_DARK, rot=(math.radians(20), 0, 0), r2=2.0)
    for sd in (-1, 1):
        for k in range(3): box(f"ant{sd}{k}", (sd * (1.5 + k), by - 0.05 * S, 0.17 * S + k * 0.6), (0.12, 0.12, 3.5), M_BOLT)
        box(f"lamp{sd}", (sd * 3.2, by + 0.02 * S, 0.16 * S + 1), (0.35, 0.35, 0.35), M_RED)
    # spinal cannon
    cyl("spinal", (0, 0.52 * S, -0.005 * S), 0.018 * S, 0.08 * S, M_DARK, rot=(math.pi/2, 0, 0), bevel=0.05)
    for k in range(7): cyl(f"sring{k}", (0, 0.49 * S + k * 0.0125 * S, -0.005 * S), 0.0205 * S, 0.01 * S, M_TOP, rot=(math.pi/2, 0, 0), verts=40)
    cyl("spinal_in", (0, 0.5605 * S, -0.005 * S), 0.011 * S, 0.3, M_HOT, rot=(math.pi/2, 0, 0))
    # main turrets
    put_turret("Y_t1", (0, 0.16 * S, 0.07 * S), 1.0)
    put_turret("Y_t2", (0, 0.03 * S, 0.078 * S), 1.0)
    put_turret("Y_t3", (0, -0.33 * S, 0.07 * S), 1.0, facing=math.pi)
    engines([(x * S, -0.5 * S, z * S) for x in (-0.06, 0.06) for z in (-0.025, 0.025)], 0.024 * S, 0.08 * S)
    CAMS = {"34front": ((70, 120, 50), (0, 10, 6)), "bridge": ((-26, -52, 24), (0, -16, 10)), "side": ((120, 10, 10), (0, 0, 0)), "belly": ((70, 150, -80), (0, 0, -4))}
else:
    st = [(-0.5, 0.07, -0.05, 0.05, 0.4), (-0.3, 0.08, -0.05, 0.06, 0.4), (0.05, 0.06, -0.04, 0.05, 0.4), (0.35, 0.03, -0.02, 0.025, 0.4), (0.5, 0.005, -0.004, 0.004, 0.2)]
    hull = loft("B_hull", st, M_TOP, M_BOT)
    for s in (-1, 1):
        bm = bmesh.new()
        pts = [(s * 0.06, -0.35, 0), (s * 0.42, -0.48, -0.01), (s * 0.42, -0.4, -0.01), (s * 0.06, 0.0, 0)]
        vs = [bm.verts.new((x * S, y * S, (z - 0.006) * S)) for x, y, z in pts] + [bm.verts.new((x * S, y * S, (z + 0.006) * S)) for x, y, z in pts]
        bmesh.ops.convex_hull(bm, input=vs); w = mk(f"B_wing{s}", bm); w.data.materials.append(M_TOP)
        md = w.modifiers.new("b", 'BEVEL'); md.width = 0.15; md.segments = 2
        # tip colour block + leading-edge accent + panel plates on wings
        box(f"tip{s}", (s * 0.41 * S, -0.44 * S, -0.01 * S), (0.05 * S, 0.1 * S, 0.02 * S * 1.1), plain("tip", srgb(LIV["tip"]), 0.2, 0.5), 0.1)
        for k in range(12):
            t = k / 11; x = s * (0.08 + 0.32 * t) * S; y = (-0.1 - 0.33 * t) * S
            box(f"wp{s}{k}", (x, y, 0.012 * S + 0.1), (0.04 * S, 0.035 * S, 0.2), random.choice([M_TOP, M_DARK]), 0.03, rot=(0, 0, s * 0.2))
        box(f"fin{s}", (s * 0.4 * S, -0.45 * S, 0.03 * S), (0.006 * S, 0.08 * S, 0.06 * S), M_TOP, 0.1)
        box(f"finacc{s}", (s * 0.4 * S, -0.45 * S, 0.055 * S), (0.5, 0.075 * S, 0.5), M_ACC)
        for k in range(5):   # leading-edge lights
            box(f"le{s}{k}", (s * (0.1 + 0.07 * k) * S, (-0.02 - 0.075 * k) * S, 0.8), (0.5, 0.5, 0.5), M_GLOW)
    deck_detail(st, -0.4 * S, 0.2 * S, bands=(0.2, 0.5), n=60, wmax=0.8)
    flank_armour(st, -0.4 * S, 0.3 * S, 6.0)
    stripe_lines(st, -0.45 * S, 0.4 * S)
    trenches(st, -0.4 * S, 0.3 * S, (0.4,)); belly(st, -0.45 * S, 0.4 * S); damage_parts(st, -0.3 * S, 0.25 * S)
    # canopy bridge (glass) + frame ribs
    cyl("canopy", (0, 0.08 * S, 0.05 * S), 0.03 * S, 0.1 * S, M_GLASS, rot=(math.pi/2, 0, 0), r2=0.012 * S, verts=40)
    for k in range(5): cyl(f"rib{k}", (0, (0.035 + 0.02 * k) * S, 0.05 * S), (0.03 - 0.0036 * k) * S * 1.02, 0.25, M_TOP, rot=(math.pi/2, 0, 0), verts=40)
    box("cw", (0, 0.06 * S, 0.08 * S), (0.05 * S, 0.06 * S, 0.01 * S), M_DARK, 0.1)
    put_turret("B_t1", (0, -0.3 * S, 0.055 * S), 0.7, facing=math.pi)
    engines([(0, -0.5 * S, 0.02 * S), (-0.045 * S, -0.5 * S, -0.02 * S), (0.045 * S, -0.5 * S, -0.02 * S)], 0.035 * S, 0.1 * S)
    CAMS = {"34front": ((55, 80, 40), (0, 0, 2)), "rear": ((-40, -100, 25), (0, -20, 0)), "side": ((110, 0, 8), (0, 0, 0)), "belly": ((50, 160, -70), (0, 0, -3))}

# ---- nav lights + window point lights (real lights, so they cast glow on the hull)
def nav_light(name, loc, col, power, r=0.35):
    ld = bpy.data.lights.new(name, 'POINT'); ld.color = col; ld.energy = power; ld.shadow_soft_size = r
    o = bpy.data.objects.new(name, ld); o.location = loc; link(o)
    em = plain(name + "_m", (0, 0, 0), 0, 1, emit=col, strength=40.0)
    box(name + "_bulb", loc, (r, r, r), em)
if SHIP == "yellow":
    for s, col in ((-1, (1, 0.05, 0.05)), (1, (0.05, 1, 0.1))):
        nav_light(f"nav_pod{s}", (s * 0.21 * S, 0.25 * S, 0.9), col, 4000)
        nav_light(f"nav_stern{s}", (s * 0.11 * S, -0.49 * S, 0.8), col, 2500)
    nav_light("nav_mast", (0, -0.17 * S, 0.215 * S + 3.2), (1, 1, 1), 5000)
    for i, z in enumerate((0.095 * S, 0.13 * S, 0.16 * S)):
        for sd in (-1, 1):
            ld = bpy.data.lights.new(f"win{i}{sd}", 'AREA'); ld.color = (1, 0.72, 0.42); ld.energy = 6000; ld.size = 8
            o = bpy.data.objects.new(f"win{i}{sd}", ld); o.location = (sd * (0.06 * S + 3), -0.12 * S, z); o.rotation_euler = (0, sd * math.radians(90), 0); link(o)
else:
    for s, col in ((-1, (1, 0.05, 0.05)), (1, (0.05, 1, 0.1))):
        nav_light(f"nav_wing{s}", (s * 0.42 * S, -0.44 * S, 0.5), col, 4000)
    nav_light("nav_fin", (0, -0.47 * S, 0.075 * S), (1, 1, 1), 3000)
    ld = bpy.data.lights.new("canopy_glow", 'POINT'); ld.color = (0.3, 0.6, 1.0); ld.energy = 8000; ld.shadow_soft_size = 2
    o = bpy.data.objects.new("canopy_glow", ld); o.location = (0, 0.07 * S, 0.06 * S); link(o)
# ---- preview scene helpers
root = bpy.data.objects.new(f"{SHIP.upper()}_SHIP_ROOT", None); link(root)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.012, 0.013, 0.02, 1)
sd = bpy.data.lights.new("key", 'SUN'); sd.energy = 5; k = bpy.data.objects.new("key", sd); link(k); k.rotation_euler = (math.radians(50), 0, math.radians(35))
sd2 = bpy.data.lights.new("rim", 'SUN'); sd2.energy = 2.5; sd2.color = (0.6, 0.75, 1); k2 = bpy.data.objects.new("rim", sd2); link(k2); k2.rotation_euler = (math.radians(-60), 0, math.radians(200))
sd3 = bpy.data.lights.new("under", 'SUN'); sd3.energy = 3.5; k3 = bpy.data.objects.new("under", sd3); link(k3); k3.rotation_euler = (math.radians(-120), 0, math.radians(20))
cd = bpy.data.cameras.new("c"); cd.lens = 40; cam = bpy.data.objects.new("c", cd); link(cam); sc.camera = cam
r = sc.render; r.engine = 'CYCLES'; sc.cycles.device = 'GPU'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
r.resolution_x, r.resolution_y = 1280, 720
sc.view_settings.view_transform = 'AgX'
for lk in ('AgX - Punchy', 'Punchy'):
    try: sc.view_settings.look = lk; break
    except Exception: pass
prefs = bpy.context.preferences.addons["cycles"].preferences
for t in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = t; prefs.get_devices()
        for d in prefs.devices: d.use = (d.type != 'CPU')
        break
    except Exception: continue

OUTD = "D:/ai_tmp/turret_closeup/asset"
DMG = "damage" in sys.argv
if DMG:
    for c in bpy.data.collections:
        if c.name == "DAMAGE_PARTS": c.hide_render = False; c.hide_viewport = False
    for o in bpy.data.objects:
        if o.name.startswith("dmg_") and o.parent is None: o.parent = root
# parent everything except preview rig to ROOT
for o in list(sc.collection.objects):
    if o.name not in ("key", "rim", "c", "under") and o is not root and o.parent is None and not o.name.startswith("dmg_"): o.parent = root
root["spec"] = f"{SHIP} ship, 140 m long, nose +Y, +Z up. hero unit 1.0 = 140 m -> scale ROOT by 1/140 to match sfcp-fleet lib/hero_lib.py. Delete lights 'key','rim' and camera 'c' on import."
if not DMG: bpy.ops.wm.save_as_mainfile(filepath=f"{OUTD}/{SHIP}_ship_asset.blend")
if DO_RENDER:
    for name, (cp, tg) in CAMS.items():
        cam.location = cp; d = Vector(tg) - Vector(cp); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        sfx = "_dmg" if DMG else ""; r.filepath = f"{OUTD}/{SHIP}_{name}{sfx}.png"; bpy.ops.render.render(write_still=True)
print("SHIP_DONE", SHIP)
