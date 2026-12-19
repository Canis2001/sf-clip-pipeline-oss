# Shared pieces for the 5-stage pipeline: materials, procedural ship models, render setup.
# Imported by step1_models/build_models.py, step3_merge/merge.py, stage4_fx/effects.py.
import bpy, bmesh, sys, os, math, random
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def opt(argv, name, n=1, default=None):
    if name in argv:
        i = argv.index(name); v = argv[i + 1:i + 1 + n]; return v if n > 1 else v[0]
    return default
def scene(): return bpy.context.scene
GREEBLE_SCALE = 1.0   # anime look uses far fewer surface blocks (set by build_models --greebles)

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
    vor = N.new("ShaderNodeTexBrick"); vor.inputs["Scale"].default_value = 6; vor.inputs["Mortar Size"].default_value = 0.008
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
    link(nt, paint.outputs["Result"], seams.inputs["A"]); seams.inputs["B"].default_value = (0.5, 0.5, 0.5, 1)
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
    ob = bpy.data.objects.new(name, me); scene().collection.objects.link(ob); return ob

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
    # Designed, not sprinkled: detail sits in a few lengthwise bands, evenly spaced along the hull, mirrored left/right,
    # one block size per band, in the hull's own paint. Random scatter with dark blocks read as black spots ("disease")
    # in close shots, and every tiny block got its own outline in the cel look.
    n = max(1, int(n * 0.25))
    bands = [r.uniform(0.12, 0.42) for _ in range(3)]
    per = max(2, n // (2 * len(bands)))
    for bi, fx in enumerate(bands):
        s = Vector((0.004 + 0.002 * bi, 0.012 + 0.004 * bi, 0.0025))
        for k in range(per):
            y = mn.y + (mx.y - mn.y) * (0.12 + 0.76 * (k + 0.5) / per)
            for side in (-1, 1):
                x = side * fx * max(abs(mn.x), abs(mx.x))
                hit, nrm, _, _ = bvh.ray_cast(Vector((x, y, mx.z + 0.1)), Vector((0, 0, -1)))
                if hit is None or hit.z < zmin or nrm.z < 0.5:
                    continue
                g = box(f"{target.name}_gr{len(out)}", hit + nrm * s.z * 0.5, s)
                g.rotation_euler = nrm.to_track_quat("Z", "Y").to_euler(); g.data.materials.append(mats["paint"])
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
    gr = greeble(base, max(int(600 * GREEBLE_SCALE), 1), mats, seed=5)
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
    gr = greeble(base, max(int(350 * GREEBLE_SCALE), 1), mats, seed=9)
    ship = join([base] + tur + gr + [can], "blue_hero")
    glow_ob = join(glow, "blue_engine_glow")
    return ship, glow_ob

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

# ---------------------------------------------------------------- stage-shared setup
def base_materials():
    """Materials every ship uses. Engine glow kept saturated and moderate so it does not blow out to white."""
    M = {"dark": simple("gunmetal", (0.06, 0.06, 0.065), 0.9, 0.38),
         "window": simple("window", (0.02, 0.03, 0.05), 0.0, 0.1, (0.3, 0.6, 1.0), 1.5),
         "engine": emission("engine", (0.25, 0.55, 1.0), 14), "engine_hot": emission("spinal_glow", (1.0, 0.6, 0.2), 25)}
    M["paint_yellow"] = hull_paint("paint_yellow", (0.85, 0.58, 0.08))
    M["paint_blue"] = hull_paint("paint_blue", (0.08, 0.22, 0.6))
    return M

def render_setup(argv, default_res=("1920", "1080"), default_samples="128"):
    sc = scene()
    res = [int(x) for x in opt(argv, "--res", 2, list(default_res))]
    device = opt(argv, "--device", 1, "OPTIX")
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = device if device != "CPU" else "NONE"; prefs.get_devices()
        for d in prefs.devices: d.use = d.type != "CPU" or device == "CPU"
        sc.cycles.device = "GPU" if device != "CPU" else "CPU"
    except Exception as ex:
        print("GPU setup failed, CPU:", ex); sc.cycles.device = "CPU"
    print("DEVICES", [(d.name, d.type, d.use) for d in prefs.devices])
    sc.cycles.samples = int(opt(argv, "--samples", 1, default_samples))
    sc.cycles.use_denoising = True; sc.cycles.use_adaptive_sampling = True
    sc.cycles.max_bounces = 6; sc.cycles.volume_bounces = 1; sc.cycles.volume_step_rate = 2.0
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.render.use_motion_blur = "--lookdev" not in argv; sc.render.motion_blur_shutter = 0.5
    sc.view_settings.view_transform = "AgX"
    for look in ("AgX - Punchy", "Punchy"):
        try: sc.view_settings.look = look; break
        except TypeError: pass
    sc.view_settings.exposure = float(opt(argv, "--exposure", 1, "0.0"))
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_depth = "16"
    fr = opt(argv, "--frames", 2)
    if fr: sc.frame_start, sc.frame_end = int(fr[0]), int(fr[1])

def render_out(argv, out, tag):
    """--still F renders one PNG; otherwise the frame range into out/frames/."""
    sc = scene(); still = opt(argv, "--still")
    if opt(argv, "--preset"):  # named render settings (config/render_presets.json), applied last so they win
        import render_settings; render_settings.apply(sc, opt(argv, "--preset"))
    if "--save-only" in argv: return
    if not still:  # a full range render owns out/frames: frames from an older, longer cut must not survive into the edit
        fd = os.path.join(out, "frames")
        keep = {f"{f:04d}.png" for f in range(sc.frame_start, sc.frame_end + 1)}
        for n in (os.listdir(fd) if os.path.isdir(fd) else []):
            if n.endswith(".png") and n not in keep:
                os.remove(os.path.join(fd, n))
    if still and "," in still:   # --still 70,150,225 : several checks with one scene load (was one Blender start per still)
        for f in [int(x) for x in still.split(",") if x]:
            sc.frame_set(f); sc.render.filepath = os.path.join(out, f"{tag}_{f:04d}.png")
            bpy.ops.render.render(write_still=True); print(tag.upper() + "_STILL", sc.render.filepath)
    elif still:
        sc.frame_set(int(still)); sc.render.filepath = os.path.join(out, f"{tag}_{int(still):04d}.png")
        bpy.ops.render.render(write_still=True); print(tag.upper() + "_STILL", sc.render.filepath)
    elif opt(argv, "--hide") not in (None, "", "-") or opt(argv, "--skip-frames") not in (None, "", "-"):
        _render_culled(sc, out, _runs_arg(opt(argv, "--hide")), _runs_arg(opt(argv, "--skip-frames")).get("", []))
        print(tag.upper() + "_FRAMES_DONE")
    else:
        sc.render.filepath = os.path.join(out, "frames", ""); bpy.ops.render.render(animation=True); print(tag.upper() + "_FRAMES_DONE")


def _runs_arg(s):
    """"blue:47-68,80-90;yellow2:3-9" -> {"blue": [[47, 68], [80, 90]], ...}; "12-20" -> {"": [[12, 20]]}."""
    out = {}
    if not s or s == "-":
        return out
    for part in s.split(";"):
        name, _, rs = part.rpartition(":")
        out[name] = [[int(x) for x in r.split("-")] for r in rs.split(",") if r]
    return out


def _render_culled(sc, out, hide, skip):
    """harness/occlusion.py: ships hidden by an explosion's opaque core (or off-frame) are switched off on those
    frames; skipped frames are not rendered (the composite repeats the frame before)."""
    inr = lambda f, rs: any(a <= f <= b for a, b in rs)
    objs = {a: [o for o in sc.objects if o.name == a or o.name.startswith(a + "_")] for a in hide}
    was = {o.name: o.hide_render for os_ in objs.values() for o in os_}
    skipped = hidden = 0
    for f in range(sc.frame_start, sc.frame_end + 1):
        if inr(f, skip):
            skipped += 1
            continue
        for a, os_ in objs.items():
            off = inr(f, hide[a])
            hidden += off * len(os_) > 0
            for o in os_:
                o.hide_render = True if off else was[o.name]
        sc.frame_set(f)
        sc.render.filepath = os.path.join(out, "frames", f"{f:04d}.png")
        bpy.ops.render.render(write_still=True)
    print("CULL frames skipped", skipped, "ship-frames hidden", hidden)
