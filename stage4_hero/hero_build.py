# Stage 4+5: turn the director's blocking scene into a detailed, damaged, cinematically lit Cycles scene.
# usage: blender -b <stage1_blocking.blend> -P hero_build.py -- <out_dir> [--res 1920 1080] [--samples 128]
#        [--frames 1 240] [--still 150] [--device OPTIX|CUDA|CPU] [--save-only]
import bpy, bmesh, sys, os, math, random
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(argv[0]); os.makedirs(OUT, exist_ok=True)
def opt(name, n=1, default=None):
    if name in argv:
        i = argv.index(name); v = argv[i + 1:i + 1 + n]; return v if n > 1 else v[0]
    return default
RES = [int(x) for x in opt("--res", 2, ["1920", "1080"])]
SAMPLES = int(opt("--samples", 1, "128")); FR = [int(x) for x in opt("--frames", 2, ["1", "0"])]
STILL = opt("--still"); DEVICE = opt("--device", 1, "OPTIX")
sc = bpy.context.scene; rnd = random.Random(11)

# ---------------------------------------------------------------- materials
def mat(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); return m, nt
def link(nt, a, b): nt.links.new(a, b)

def hull_paint(name, base, scorch_targets=None):
    """Painted armour: panel seams (voronoi edges), grime in cavities (AO), worn bare metal on edges (pointiness),
    optional scorch marks around hit points (distance to empties) with glowing embers."""
    m, nt = mat(name); N = nt.nodes
    out = N.new("ShaderNodeOutputMaterial"); bsdf = N.new("ShaderNodeBsdfPrincipled")
    tc = N.new("ShaderNodeTexCoord")
    vor = N.new("ShaderNodeTexBrick"); vor.inputs["Scale"].default_value = 14; vor.inputs["Mortar Size"].default_value = 0.012
    vor.inputs["Brick Width"].default_value = 0.9; vor.inputs["Row Height"].default_value = 0.35; vor.offset = 0.37
    link(nt, tc.outputs["Object"], vor.inputs["Vector"])
    seam = N.new("ShaderNodeMath"); seam.operation = "SUBTRACT"; seam.inputs[0].default_value = 1.0
    link(nt, vor.outputs["Fac"], seam.inputs[1])
    noise = N.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 40; noise.inputs["Detail"].default_value = 8
    link(nt, tc.outputs["Object"], noise.inputs["Vector"])
    ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.04
    geo = N.new("ShaderNodeNewGeometry"); bev = N.new("ShaderNodeBevel"); bev.inputs["Radius"].default_value = 0.004
    dot = N.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"; link(nt, bev.outputs["Normal"], dot.inputs[0]); link(nt, geo.outputs["Normal"], dot.inputs[1])
    wm = N.new("ShaderNodeMapRange"); wm.inputs["From Min"].default_value = 0.98; wm.inputs["From Max"].default_value = 0.9
    link(nt, dot.outputs["Value"], wm.inputs["Value"])
    wear = N.new("ShaderNodeMath"); wear.operation = "MULTIPLY"; link(nt, wm.outputs["Result"], wear.inputs[0])
    wn = N.new("ShaderNodeTexNoise"); wn.inputs["Scale"].default_value = 90; link(nt, tc.outputs["Object"], wn.inputs["Vector"])
    wn2 = N.new("ShaderNodeMapRange"); wn2.inputs["From Min"].default_value = 0.45; wn2.inputs["From Max"].default_value = 0.6
    link(nt, wn.outputs["Fac"], wn2.inputs["Value"]); link(nt, wn2.outputs["Result"], wear.inputs[1])
    # colour = paint * seams * grime, mixed to bare steel where worn
    paint = N.new("ShaderNodeMix"); paint.data_type = "RGBA"; paint.blend_type = "MULTIPLY"
    paint.inputs["Factor"].default_value = 0.35; paint.inputs["A"].default_value = (*base, 1)
    link(nt, noise.outputs["Color"], paint.inputs["B"])
    seams = N.new("ShaderNodeMix"); seams.data_type = "RGBA"; seams.blend_type = "MULTIPLY"
    link(nt, paint.outputs["Result"], seams.inputs["A"]); seams.inputs["B"].default_value = (0.25, 0.25, 0.25, 1)
    inv = N.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1
    link(nt, seam.outputs[0], inv.inputs[1]); link(nt, inv.outputs[0], seams.inputs["Factor"])
    grime = N.new("ShaderNodeMix"); grime.data_type = "RGBA"; grime.blend_type = "MULTIPLY"; grime.inputs["Factor"].default_value = 0.7
    link(nt, seams.outputs["Result"], grime.inputs["A"]); link(nt, ao.outputs["Color"], grime.inputs["B"])
    bare = N.new("ShaderNodeMix"); bare.data_type = "RGBA"
    link(nt, wear.outputs[0], bare.inputs["Factor"]); link(nt, grime.outputs["Result"], bare.inputs["A"])
    bare.inputs["B"].default_value = (0.55, 0.55, 0.58, 1)
    col = bare.outputs["Result"]; rough_in = noise.outputs["Fac"]; emit = None
    if scorch_targets:
        # scorch = 1 near any hit empty; noise-broken edge
        acc = None
        for e in scorch_targets:
            t2 = N.new("ShaderNodeTexCoord"); t2.object = e
            ln = N.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; link(nt, t2.outputs["Object"], ln.inputs[0])
            mr = N.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = e["r"] * 1.0
            mr.inputs["From Max"].default_value = e["r"] * 0.25
            link(nt, ln.outputs["Value"], mr.inputs["Value"])
            if acc is None: acc = mr.outputs["Result"]
            else:
                mx = N.new("ShaderNodeMath"); mx.operation = "MAXIMUM"; link(nt, acc, mx.inputs[0]); link(nt, mr.outputs["Result"], mx.inputs[1]); acc = mx.outputs[0]
        brk = N.new("ShaderNodeMath"); brk.operation = "MULTIPLY"; link(nt, acc, brk.inputs[0])
        n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 18; n2.inputs["Detail"].default_value = 10
        link(nt, tc.outputs["Object"], n2.inputs["Vector"])
        cr = N.new("ShaderNodeMapRange"); cr.inputs["From Min"].default_value = 0.35; cr.inputs["From Max"].default_value = 0.6
        link(nt, n2.outputs["Fac"], cr.inputs["Value"]); link(nt, cr.outputs["Result"], brk.inputs[1])
        sc_mix = N.new("ShaderNodeMix"); sc_mix.data_type = "RGBA"; link(nt, brk.outputs[0], sc_mix.inputs["Factor"])
        link(nt, col, sc_mix.inputs["A"]); sc_mix.inputs["B"].default_value = (0.02, 0.018, 0.015, 1); col = sc_mix.outputs["Result"]
        # embers: hottest core of the scorch, broken by fine noise
        hot = N.new("ShaderNodeMapRange"); hot.inputs["From Min"].default_value = 0.8; hot.inputs["From Max"].default_value = 1.0
        link(nt, brk.outputs[0], hot.inputs["Value"])
        n3 = N.new("ShaderNodeTexNoise"); n3.inputs["Scale"].default_value = 60; link(nt, tc.outputs["Object"], n3.inputs["Vector"])
        hm = N.new("ShaderNodeMath"); hm.operation = "MULTIPLY"; link(nt, hot.outputs["Result"], hm.inputs[0]); link(nt, n3.outputs["Fac"], hm.inputs[1])
        es = N.new("ShaderNodeMath"); es.operation = "MULTIPLY"; es.inputs[1].default_value = 40; link(nt, hm.outputs[0], es.inputs[0])
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.35, 0.05, 1); link(nt, es.outputs[0], bsdf.inputs["Emission Strength"])
    link(nt, col, bsdf.inputs["Base Color"])
    rr = N.new("ShaderNodeMapRange"); rr.inputs["To Min"].default_value = 0.3; rr.inputs["To Max"].default_value = 0.6
    link(nt, rough_in, rr.inputs["Value"]); link(nt, rr.outputs["Result"], bsdf.inputs["Roughness"])
    link(nt, wear.outputs[0], bsdf.inputs["Metallic"])
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.35; bump.inputs["Distance"].default_value = 0.02
    link(nt, seam.outputs[0], bump.inputs["Height"]); link(nt, bump.outputs["Normal"], bsdf.inputs["Normal"])
    link(nt, bsdf.outputs["BSDF"], out.inputs["Surface"]); return m

def simple(name, color, metal=0.8, rough=0.35, emit=None, strength=0):
    m, nt = mat(name); b = nt.nodes.new("ShaderNodeBsdfPrincipled"); o = nt.nodes.new("ShaderNodeOutputMaterial")
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    if emit: b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = strength
    link(nt, b.outputs["BSDF"], o.inputs["Surface"]); return m

def emission(name, color, strength):
    m, nt = mat(name); e = nt.nodes.new("ShaderNodeEmission"); o = nt.nodes.new("ShaderNodeOutputMaterial")
    e.inputs["Color"].default_value = (*color, 1); e.inputs["Strength"].default_value = strength
    link(nt, e.outputs["Emission"], o.inputs["Surface"]); return m

def smoke_mat(name, density=3.0, fire=0.0):
    m, nt = mat(name); N = nt.nodes
    o = N.new("ShaderNodeOutputMaterial"); v = N.new("ShaderNodeVolumePrincipled")
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3; nz.inputs["Detail"].default_value = 12
    link(nt, tc.outputs["Object"], nz.inputs["Vector"])
    ln = N.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; link(nt, tc.outputs["Object"], ln.inputs[0])
    fall = N.new("ShaderNodeMapRange"); fall.inputs["From Min"].default_value = 1.0; fall.inputs["From Max"].default_value = 0.2
    link(nt, ln.outputs["Value"], fall.inputs["Value"])
    d = N.new("ShaderNodeMath"); d.operation = "MULTIPLY"; link(nt, fall.outputs["Result"], d.inputs[0]); link(nt, nz.outputs["Fac"], d.inputs[1])
    d2 = N.new("ShaderNodeMath"); d2.operation = "MULTIPLY"; d2.inputs[1].default_value = density; link(nt, d.outputs[0], d2.inputs[0])
    link(nt, d2.outputs[0], v.inputs["Density"]); v.inputs["Color"].default_value = (0.08, 0.075, 0.07, 1)
    if fire:
        link(nt, d.outputs[0], v.inputs["Blackbody Intensity"]); v.inputs["Temperature"].default_value = 1400
        bb = N.new("ShaderNodeMath"); bb.operation = "MULTIPLY"; bb.inputs[1].default_value = fire; link(nt, d.outputs[0], bb.inputs[0])
        link(nt, bb.outputs[0], v.inputs["Blackbody Intensity"])
    link(nt, v.outputs["Volume"], o.inputs["Volume"]); return m

# ---------------------------------------------------------------- modelling helpers (unit length, nose = +Y)
def new_obj(name, bm):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); return ob

def loft(name, stations):
    """stations = [(y, half_width, z_bottom, z_top, chamfer)], an armoured octagon-ish tube from stern to bow."""
    bm = bmesh.new(); rings = []
    for y, w, zb, zt, ch in stations:
        c = ch * min(w, (zt - zb) / 2)
        pts = [(-w + c, zb), (w - c, zb), (w, zb + c), (w, zt - c), (w - c, zt), (-w + c, zt), (-w, zt - c), (-w, zb + c)]
        rings.append([bm.verts.new((x, y, z)) for x, z in pts])
    for a, b in zip(rings, rings[1:]):
        for i in range(8): bm.faces.new((a[i], a[(i + 1) % 8], b[(i + 1) % 8], b[i]))
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(name, bm)
    bv = ob.modifiers.new("bevel", "BEVEL"); bv.width = 0.003; bv.segments = 2; bv.limit_method = "ANGLE"
    ob.modifiers.new("wn", "WEIGHTED_NORMAL")
    return ob

def box(name, loc, size, rot=(0, 0, 0)):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    ob = new_obj(name, bm); ob.location = loc; ob.rotation_euler = rot
    bv = ob.modifiers.new("bevel", "BEVEL"); bv.width = min(size) * 0.12; bv.segments = 2; return ob

def cyl(name, loc, r, depth, rot=(0, 0, 0), verts=24, r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r if r2 is None else r2, depth=depth)
    ob = new_obj(name, bm); ob.location = loc; ob.rotation_euler = rot; return ob

def turret(prefix, loc, scale, barrels=3, facing=0.0, mats=None):
    parts = [cyl(prefix + "_ring", (loc[0], loc[1], loc[2] + 0.004 * scale), 0.03 * scale, 0.008 * scale)]
    h = box(prefix + "_house", (loc[0], loc[1], loc[2] + 0.014 * scale), (0.05 * scale, 0.05 * scale, 0.018 * scale))
    parts.append(h)
    for k in range(barrels):
        x = loc[0] + (k - (barrels - 1) / 2) * 0.012 * scale
        parts.append(cyl(prefix + f"_gun{k}", (x, loc[1] + 0.05 * scale * math.cos(facing), loc[2] + 0.016 * scale), 0.0035 * scale, 0.07 * scale,
                         rot=(-math.pi / 2 if facing == 0 else math.pi / 2, 0, 0), verts=12))
    for p in parts: p.data.materials.append(mats["dark"])
    return parts

def greeble(target, n, mats, zmin=-1, seed=0):
    """Scatter small machinery blocks on the target's surface (ray-cast from outside)."""
    r = random.Random(seed); dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(target, dg); out = []
    bb = [Vector(c) for c in target.bound_box]; mn = Vector([min(v[i] for v in bb) for i in range(3)]); mx = Vector([max(v[i] for v in bb) for i in range(3)])
    tries = 0
    while len(out) < n and tries < n * 6:
        tries += 1
        y = r.uniform(mn.y, mx.y); x = r.uniform(mn.x, mx.x)
        d = r.choice([Vector((0, 0, -1)), Vector((0, 0, -1)), Vector((-1, 0, 0)), Vector((1, 0, 0))])
        o = Vector((x, y, mx.z + 0.1)) if d.z < 0 else Vector((mx.x + 0.1 if d.x < 0 else mn.x - 0.1, y, r.uniform(mn.z, mx.z)))
        hit, nrm, _, _ = bvh.ray_cast(o, d)
        if hit is None or hit.z < zmin or nrm.dot(d) > -0.35: continue
        s = Vector((r.uniform(0.003, 0.012), r.uniform(0.004, 0.025), r.uniform(0.0015, 0.005)))
        g = box(f"{target.name}_gr{len(out)}", hit + nrm * s.z * 0.5, s)
        g.rotation_euler = nrm.to_track_quat("Z", "Y").to_euler(); g.data.materials.append(mats["dark"] if r.random() < 0.6 else mats["paint"])
        out.append(g)
    return out

def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    for o in objs:
        for md in list(o.modifiers):
            bpy.context.view_layer.objects.active = o
            try: bpy.ops.object.modifier_apply(modifier=md.name)
            except Exception: o.modifiers.remove(md)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); ob = bpy.context.object; ob.name = name
    for p in ob.data.polygons: p.use_smooth = False
    return ob

def engines(prefix, spots, r, mats, depth=0.08):
    parts, glows = [], []
    for k, (x, y, z) in enumerate(spots):
        n = cyl(f"{prefix}_noz{k}", (x, y - depth / 2, z), r, depth, rot=(math.pi / 2, 0, 0), r2=r * 0.8)
        n.data.materials.append(mats["dark"]); parts.append(n)
        g = cyl(f"{prefix}_glow{k}", (x, y - depth - 0.001, z), r * 0.75, 0.004, rot=(math.pi / 2, 0, 0))
        g.data.materials.append(mats["engine"]); glows.append(g)
    return parts, glows

# ---------------------------------------------------------------- ships
def build_battleship(mats):
    """Original yellow battleship: wide arrowhead hull, outrigger gun pods, spinal cannon, low command bridge."""
    hull = loft("Y_hull", [(-0.5, 0.11, -0.05, 0.05, 0.4), (-0.35, 0.16, -0.07, 0.07, 0.35), (0.0, 0.15, -0.065, 0.075, 0.35),
                            (0.25, 0.1, -0.05, 0.06, 0.35), (0.42, 0.05, -0.03, 0.04, 0.3), (0.5, 0.03, -0.02, 0.025, 0.2)])
    hull.data.materials.append(mats["paint"])
    pods = []
    for s in (-1, 1):
        p = loft(f"Y_pod{s}", [(-0.42, 0.035, -0.03, 0.03, 0.4), (-0.2, 0.045, -0.035, 0.04, 0.4), (0.15, 0.04, -0.03, 0.035, 0.4), (0.25, 0.015, -0.01, 0.012, 0.3)])
        p.location.x = s * 0.21; p.data.materials.append(mats["paint"]); pods.append(p)
        pyl = box(f"Y_pylon{s}", (s * 0.15, -0.12, 0.0), (0.09, 0.18, 0.03)); pyl.data.materials.append(mats["paint"]); pods.append(pyl)
    br = [box("Y_br0", (0, -0.12, 0.095), (0.12, 0.16, 0.04)), box("Y_br1", (0, -0.13, 0.13), (0.08, 0.1, 0.035)),
          box("Y_br2", (0, -0.14, 0.16), (0.05, 0.06, 0.03)), cyl("Y_mast", (0, -0.15, 0.2), 0.004, 0.06)]
    for b in br: b.data.materials.append(mats["paint"])
    win = box("Y_windows", (0, -0.075, 0.135), (0.07, 0.004, 0.008)); win.data.materials.append(mats["window"])
    spinal = [cyl("Y_spinal", (0, 0.52, -0.005), 0.018, 0.08, rot=(math.pi / 2, 0, 0)), cyl("Y_spinal_in", (0, 0.561, -0.005), 0.012, 0.004, rot=(math.pi / 2, 0, 0))]
    spinal[0].data.materials.append(mats["dark"]); spinal[1].data.materials.append(mats["engine_hot"])
    tur = turret("Y_t1", (0, 0.16, 0.07), 1.0, 3, mats=mats) + turret("Y_t2", (0, 0.03, 0.078), 1.0, 3, mats=mats) + \
          turret("Y_t3", (0, -0.33, 0.07), 1.0, 3, facing=math.pi, mats=mats)
    for s in (-1, 1): tur += turret(f"Y_tp{s}", (s * 0.21, 0.02, 0.04), 0.7, 2, mats=mats)
    eng, glow = engines("Y", [(x, -0.5, z) for x in (-0.06, 0.06) for z in (-0.025, 0.025)] + [(s * 0.21, -0.42, 0) for s in (-1, 1)], 0.024, mats)
    base = join([hull] + pods + br + spinal + eng, "Y_body")
    gr = greeble(base, 600, mats, seed=5)
    ship = join([base] + tur + gr + [win], "yellow_hero")
    glow_ob = join(glow, "yellow_engine_glow")
    return ship, glow_ob

def build_cruiser(mats):
    """Original blue escape cruiser: needle hull, swept wings, canopy bridge, triple thruster cluster."""
    hull = loft("B_hull", [(-0.5, 0.07, -0.05, 0.05, 0.4), (-0.3, 0.08, -0.05, 0.06, 0.4), (0.05, 0.06, -0.04, 0.05, 0.4),
                            (0.35, 0.03, -0.02, 0.025, 0.4), (0.5, 0.005, -0.004, 0.004, 0.2)])
    hull.data.materials.append(mats["paint_b"])
    wings = []
    for s in (-1, 1):
        bm = bmesh.new()
        pts = [(s * 0.06, -0.35, 0), (s * 0.42, -0.48, -0.01), (s * 0.42, -0.4, -0.01), (s * 0.06, 0.0, 0)]
        vs = [bm.verts.new((x, y, z - 0.006)) for x, y, z in pts] + [bm.verts.new((x, y, z + 0.006)) for x, y, z in pts]
        bmesh.ops.convex_hull(bm, input=vs); w = new_obj(f"B_wing{s}", bm); w.data.materials.append(mats["paint_b"])
        b = w.modifiers.new("bevel", "BEVEL"); b.width = 0.002; wings.append(w)
        fin = box(f"B_fin{s}", (s * 0.4, -0.45, 0.03), (0.006, 0.08, 0.06)); fin.data.materials.append(mats["paint_b"]); wings.append(fin)
    can = cyl("B_canopy", (0, 0.08, 0.05), 0.03, 0.1, rot=(math.pi / 2, 0, 0), r2=0.012); can.data.materials.append(mats["window"])
    tur = turret("B_t1", (0, -0.3, 0.055), 0.7, 2, facing=math.pi, mats=mats)
    eng, glow = engines("B", [(0, -0.5, 0.02), (-0.045, -0.5, -0.02), (0.045, -0.5, -0.02)], 0.035, mats, depth=0.1)
    base = join([hull] + wings + eng, "B_body")
    gr = greeble(base, 350, mats, seed=9)
    ship = join([base] + tur + gr + [can], "blue_hero")
    glow_ob = join(glow, "blue_engine_glow")
    return ship, glow_ob

# ---------------------------------------------------------------- scene assembly
for o in list(sc.objects):  # drop the blocking star balls; stars come from the world shader
    if o.name.startswith("Icosphere"): bpy.data.objects.remove(o, do_unlink=True)

M = {"dark": simple("gunmetal", (0.06, 0.06, 0.065), 0.9, 0.38), "window": simple("window", (0.02, 0.03, 0.05), 0.0, 0.1, (0.5, 0.8, 1.0), 6),
     "engine": emission("engine", (0.55, 0.75, 1.0), 40), "engine_hot": emission("spinal_glow", (1.0, 0.7, 0.3), 60)}

blue_proxy, yellow_proxy = sc.objects["blue"], sc.objects["yellow"]
size_b = max(blue_proxy.dimensions) ; size_y = max(yellow_proxy.dimensions)
# hits on the blue ship (local space of the unit model): empties drive the scorch mask, smoke and fire
hits = []
for k, (p, r) in enumerate([((0.05, -0.1, 0.06), 0.12), ((-0.07, 0.12, 0.04), 0.09), ((0.25, -0.42, 0.0), 0.1)]):
    e = bpy.data.objects.new(f"hit{k}", None); sc.collection.objects.link(e); e.location = p; e["r"] = r; hits.append(e)
M["paint"] = hull_paint("paint_yellow", (0.85, 0.58, 0.08))
M["paint_b"] = hull_paint("paint_blue", (0.08, 0.22, 0.6), scorch_targets=hits)

Ms = dict(M); Ms["paint"] = M["paint"]
yel, yel_glow = build_battleship(Ms)
Mb = dict(M); Mb["paint"] = M["paint_b"]
blu, blu_glow = build_cruiser(Mb)

def attach(model_objs, proxy, size):
    for ob in model_objs:
        ob.parent = proxy; ob.matrix_parent_inverse = Matrix.Identity(4)
        ob.scale = (size, size, size)
    proxy.hide_render = True; proxy.display_type = "WIRE"
attach([yel, yel_glow], yellow_proxy, size_y)
attach([blu, blu_glow], blue_proxy, size_b)
for e in hits: e.parent = blu; e.matrix_parent_inverse = Matrix.Identity(4)

# breaches: dark holes with glowing rims cut into the blue hull at two hit points
for k, e in enumerate(hits[:2]):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=e["r"] * 0.35)
    for v in bm.verts: v.co *= 1 + rnd.uniform(-0.25, 0.25)
    bm.free()
    crater = cyl(f"breach_hole{k}", e.location, e["r"] * 0.22, 0.012); crater.parent = blu; crater.data.materials.append(simple("char", (0.01, 0.01, 0.01), 0.0, 0.9))
    crater.rotation_euler = Vector(e.location).normalized().to_track_quat("Z", "Y").to_euler()
    rim = cyl(f"breach_glow{k}", e.location, e["r"] * 0.3, 0.01); rim.parent = blu; rim.data.materials.append(emission(f"ember{k}", (1, 0.3, 0.04), 25))
    rim.rotation_euler = Vector(e.location).normalized().to_track_quat("Z", "Y").to_euler()
# smoke + fire plumes trailing from the hits (volumes parented to the ship)
for k, e in enumerate(hits):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=24, ring_count=12)
    sm = bpy.context.object; sm.name = f"smoke{k}"; sm.parent = blu
    sm.location = Vector(e.location) + Vector((0, -0.12, 0.03)); sm.scale = (e["r"] * 0.9, e["r"] * 3.0, e["r"] * 0.9)
    sm.data.materials.append(smoke_mat(f"smoke_mat{k}", density=1.5, fire=1.5 if k < 2 else 0.0))
# sparks: particles from the breaches
spark_src = bpy.data.objects.get("breach_glow0")
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.002); spark = bpy.context.object; spark.name = "spark"
spark.data.materials.append(emission("spark", (1.0, 0.6, 0.2), 80)); spark.location = (0, 0, -9999)
for k in range(2):
    src = bpy.data.objects.get(f"breach_glow{k}")
    ps = src.modifiers.new(f"sparks{k}", "PARTICLE_SYSTEM").particle_system; st = ps.settings
    st.count = 400; st.frame_start = sc.frame_start; st.frame_end = sc.frame_end; st.lifetime = 10
    st.normal_factor = 0.6; st.factor_random = 0.5; st.effector_weights.gravity = 0.0
    st.render_type = "OBJECT"; st.instance_object = spark; st.particle_size = 1.0; st.size_random = 0.6

# beams: hot core + soft glow
core = emission("beam_core", (1.0, 0.85, 0.45), 300); glowm = emission("beam_glow", (1.0, 0.45, 0.1), 20)
for b in [o for o in sc.objects if o.name.startswith("beam_")]:
    b.data.materials.clear(); b.data.materials.append(core)
    g = b.copy(); g.data = b.data.copy(); g.name = b.name + "_glow"; sc.collection.objects.link(g)
    g.data.materials.clear(); g.data.materials.append(glowm)
    g.animation_data_clear(); g.parent = b; g.matrix_parent_inverse = Matrix.Identity(4); g.scale = (3.5, 3.5, 1.0)
    g.visible_shadow = False; b.visible_shadow = False

# final hit: fireball + debris at the last beam's impact
def fcurves_of(ob):
    """Blender 5 keeps F-curves in action layers/strips/channel bags; older versions in action.fcurves."""
    ad = ob.animation_data; a = ad.action if ad else None
    if a is None: return []
    if hasattr(a, "fcurves"): return list(a.fcurves)
    out = []
    for layer in a.layers:
        for strip in layer.strips:
            for cb in strip.channelbags: out += list(cb.fcurves)
    return out

last_beam = max((o for o in sc.objects if o.name.startswith("beam_") and not o.name.endswith("_glow")), key=lambda o: int(o.name.split("_")[1]), default=None)
if last_beam:
    fc = [f for f in fcurves_of(last_beam) if f.data_path == "hide_render"]
    on = [int(k.co[0]) for k in fc[0].keyframe_points if k.co[1] < 0.5] if fc else []
    if on:
        f0 = on[0] + 2
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=32, ring_count=16); fb = bpy.context.object; fb.name = "fireball"
        fb.parent = blu; fb.location = hits[2].location
        fb.data.materials.append(smoke_mat("fireball_mat", density=6.0, fire=30.0))
        for f, s in [(f0 - 1, 0.001), (f0, 0.05), (f0 + 6, 0.16), (f0 + 20, 0.25)]:
            fb.scale = (s, s, s); fb.keyframe_insert("scale", frame=f)
        for d in range(40):
            bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rnd.uniform(0.004, 0.012))
            for v in bm.verts: v.co *= 1 + rnd.uniform(-0.4, 0.4)
            db = new_obj(f"debris{d}", bm); db.data.materials.append(M["dark"]); db.parent = blu
            start = Vector(hits[2].location); vel = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized() * rnd.uniform(0.01, 0.03)
            db.location = start; db.scale = (0, 0, 0); db.keyframe_insert("location", frame=f0 - 1); db.keyframe_insert("scale", frame=f0 - 1)
            db.scale = (1, 1, 1); db.keyframe_insert("scale", frame=f0)
            db.location = start + vel * 30; db.rotation_euler = (rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.uniform(0, 6))
            db.keyframe_insert("location", frame=f0 + 30); db.keyframe_insert("rotation_euler", frame=f0 + 30)

# planet: banded noise + thin atmosphere rim
pl = sc.objects.get("planet1")
if pl:
    m, nt = mat("planet"); N = nt.nodes; o = N.new("ShaderNodeOutputMaterial"); b = N.new("ShaderNodeBsdfPrincipled")
    tc = N.new("ShaderNodeTexCoord"); wv = N.new("ShaderNodeTexWave"); wv.inputs["Scale"].default_value = 3; wv.inputs["Distortion"].default_value = 8
    wv.inputs["Detail"].default_value = 6; link(nt, tc.outputs["Object"], wv.inputs["Vector"])
    cr = N.new("ShaderNodeValToRGB"); cr.color_ramp.elements[0].color = (0.05, 0.12, 0.3, 1); cr.color_ramp.elements[1].color = (0.45, 0.6, 0.8, 1)
    link(nt, wv.outputs["Fac"], cr.inputs["Fac"]); link(nt, cr.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.8
    link(nt, b.outputs["BSDF"], o.inputs["Surface"]); pl.data.materials.clear(); pl.data.materials.append(m)
    at = pl.copy(); at.data = pl.data.copy(); at.name = "atmosphere"; sc.collection.objects.link(at); at.scale = pl.scale * 1.03
    m2, nt2 = mat("atmo"); o2 = nt2.nodes.new("ShaderNodeOutputMaterial"); lw = nt2.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.25
    em = nt2.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.35, 0.6, 1.0, 1)
    ms = nt2.nodes.new("ShaderNodeMath"); ms.operation = "MULTIPLY"; ms.inputs[1].default_value = 3
    link(nt2, lw.outputs["Facing"], ms.inputs[0]); link(nt2, ms.outputs[0], em.inputs["Strength"])
    tr = nt2.nodes.new("ShaderNodeBsdfTransparent"); mx = nt2.nodes.new("ShaderNodeAddShader")
    link(nt2, em.outputs["Emission"], mx.inputs[0]); link(nt2, tr.outputs["BSDF"], mx.inputs[1]); link(nt2, mx.outputs["Shader"], o2.inputs["Surface"])
    at.data.materials.clear(); at.data.materials.append(m2)

# world: star field + faint nebula
w = bpy.data.worlds.new("space_hero"); sc.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear(); N = nt.nodes
o = N.new("ShaderNodeOutputWorld"); bg = N.new("ShaderNodeBackground"); tc = N.new("ShaderNodeTexCoord")
vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 400; link(nt, tc.outputs["Generated"], vo.inputs["Vector"])
st = N.new("ShaderNodeMapRange"); st.inputs["From Min"].default_value = 0.12; st.inputs["From Max"].default_value = 0.0
link(nt, vo.outputs["Distance"], st.inputs["Value"])
pw = N.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 6; link(nt, st.outputs["Result"], pw.inputs[0])
sm_ = N.new("ShaderNodeMath"); sm_.operation = "MULTIPLY"; sm_.inputs[1].default_value = 10; link(nt, pw.outputs[0], sm_.inputs[0])
nb = N.new("ShaderNodeTexNoise"); nb.inputs["Scale"].default_value = 1.5; nb.inputs["Detail"].default_value = 6; link(nt, tc.outputs["Generated"], nb.inputs["Vector"])
nr = N.new("ShaderNodeValToRGB"); nr.color_ramp.elements[0].position = 0.55; nr.color_ramp.elements[0].color = (0, 0, 0, 1)
nr.color_ramp.elements[1].color = (0.03, 0.012, 0.05, 1); link(nt, nb.outputs["Fac"], nr.inputs["Fac"])
ad = N.new("ShaderNodeMix"); ad.data_type = "RGBA"; ad.blend_type = "ADD"; ad.inputs["Factor"].default_value = 1
link(nt, nr.outputs["Color"], ad.inputs["A"]); link(nt, sm_.outputs[0], ad.inputs["B"])
link(nt, ad.outputs["Result"], bg.inputs["Color"]); link(nt, bg.outputs["Background"], o.inputs["Surface"])

# lights: hard warm key (the sun), cool rim, faint fill from the planet
def sun(name, rot, energy, color, angle=0.5):
    ld = bpy.data.lights.new(name, "SUN"); ld.energy = energy; ld.color = color; ld.angle = math.radians(angle)
    ob = bpy.data.objects.new(name, ld); sc.collection.objects.link(ob); ob.rotation_euler = [math.radians(a) for a in rot]; return ob
sun("key", (40, 10, 35), 8.0, (1.0, 0.93, 0.82)); sun("rim", (-60, 0, 200), 5.0, (0.55, 0.7, 1.0)); sun("fill", (110, 0, -40), 1.2, (0.4, 0.55, 0.9), 10)

# ---------------------------------------------------------------- render settings
sc.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = DEVICE if DEVICE != "CPU" else "NONE"; prefs.get_devices()
    for d in prefs.devices: d.use = d.type != "CPU" or DEVICE == "CPU"
    sc.cycles.device = "GPU" if DEVICE != "CPU" else "CPU"
except Exception as ex:
    print("GPU setup failed, CPU:", ex); sc.cycles.device = "CPU"
print("DEVICES", [(d.name, d.type, d.use) for d in prefs.devices])
sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True; sc.cycles.use_adaptive_sampling = True
sc.cycles.max_bounces = 6; sc.cycles.volume_bounces = 1; sc.cycles.volume_step_rate = 2.0
sc.render.resolution_x, sc.render.resolution_y = RES; sc.render.resolution_percentage = 100
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
sc.view_settings.view_transform = "AgX"
for look in ("AgX - Punchy", "Punchy"):
    try: sc.view_settings.look = look; break
    except TypeError: pass
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_depth = "16"
cam = sc.camera; cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = 5.6; cam.data.dof.focus_object = blue_proxy
cam.data.clip_end = 50000
if FR[1] > 0: sc.frame_start, sc.frame_end = FR
if "--lookdev" in argv: sc.render.use_motion_blur = False; cam.data.dof.use_dof = False
LD = opt("--lookdev-cam")
if LD and STILL:  # a model-inspection camera: 3/4 view from front-above of the named ship at that frame
    sc.frame_set(int(STILL)); tgt = sc.objects[LD]; m = tgt.matrix_world; sz = size_b if LD == "blue" else size_y
    p = m @ Vector((0.9, 0.9, 0.55)) if False else m.translation + (m.to_3x3() @ Vector((0.8, 0.9, 0.5))).normalized() * sz * 1.5
    cd = bpy.data.cameras.new("lookdev"); cd.lens = 50; cd.clip_end = 50000
    lc = bpy.data.objects.new("LOOKDEV", cd); sc.collection.objects.link(lc); lc.location = p
    lc.rotation_euler = (m.translation - p).to_track_quat("-Z", "Y").to_euler(); sc.camera = lc
    for mk in list(sc.timeline_markers):
        if mk.camera: sc.timeline_markers.remove(mk)
sc.view_settings.exposure = float(opt("--exposure", 1, "0.0"))

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "hero_scene.blend"))
print("HERO_SAVED", os.path.join(OUT, "hero_scene.blend"))
if "--save-only" in argv: sys.exit(0)
if STILL:
    sc.frame_set(int(STILL)); sc.render.filepath = os.path.join(OUT, f"still_{int(STILL):04d}.png")
    bpy.ops.render.render(write_still=True); print("HERO_STILL", sc.render.filepath)
else:
    sc.render.filepath = os.path.join(OUT, "frames", ""); bpy.ops.render.render(animation=True); print("HERO_FRAMES_DONE")


