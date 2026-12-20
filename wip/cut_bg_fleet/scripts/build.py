# Build the background + fleet layer scene for one shot of the fleet benchmark.
# Reads the main pipeline's shot blend (camera, planet placement, hero ships) and saves a NEW blend here;
# the source blend is never written.  usage:
#   blender -b <runs/fb1/work/Sx/render/anime.blend> -P build.py -- <out.blend> <shot> [--stills f1,f2,..] [--res W H] [--outdir dir]
import bpy, sys, math, random, mathutils
argv = sys.argv[sys.argv.index("--")+1:]
OUT, SHOT = argv[0], argv[1]
def opt(k, d):
    return argv[argv.index(k)+1] if k in argv else d
STILLS = [int(x) for x in opt("--stills", "").split(",") if x]
OUTDIR = opt("--outdir", "")
sc = bpy.context.scene
random.seed(7)

# ---------------- per-shot look, copied from the reference frames (screen units: fraction of W/H, origin top-left)
LOOK = {
 # planet: screen centre, diameter as fraction of W, sun dir in camera space (x right, y up, z to camera)
 "S1": dict(planet=((0.50, 0.22), 0.58), sun=(1.0, 0.35, 0.12), amb=0.045, lock=True,
            band=(0.40, 0.22, 0.10), blobs=[((0.08, 0.38), 0.40, (0.10, 0.22, 0.75), 1.8), ((0.30, 0.80), 0.25, (0.05, 0.10, 0.40), 0.6)]),
 "S6": dict(planet=((0.38, 0.62), 0.55), sun=(0.25, 0.45, 0.85), amb=0.06, glare=0.9, tint=(1.2, 1.0, 0.72), veins=0.5, lock=True,
            band=(0.45, 0.30, 0.35), blobs=[((0.02, 0.45), 0.16, (0.12, 0.25, 0.85), 5.0), ((0.15, 0.95), 0.12, (0.08, 0.15, 0.55), 3.0)]),
 "S2": dict(planet=((0.46, 0.52), 0.52), sun=(1.0, 0.35, 0.25), amb=0.03, lock=True, tint=(0.62, 0.62, 0.55),
            band=(0.55, 0.30, 0.18), blobs=[((0.05, 0.45), 0.25, (0.10, 0.22, 0.75), 2.2), ((0.20, 0.90), 0.20, (0.05, 0.10, 0.40), 1.0)]),
 "S4": dict(planet=None, sun=(0.5, 0.3, 0.5), amb=0.03, lock=True,
            band=(0.55, 0.30, 0.06), blobs=[((0.10, 0.65), 0.20, (0.06, 0.12, 0.45), 1.0), ((0.85, 0.55), 0.15, (0.30, 0.15, 0.08), 0.8)]),
 "S7": dict(planet=None, sun=(0.5, 0.3, 0.5), amb=0.03, lock=True,
            band=(0.42, 0.10, 0.14), blobs=[((0.15, 0.45), 0.15, (0.10, 0.25, 0.80), 2.4), ((0.45, 0.42), 0.12, (0.06, 0.15, 0.50), 1.2)]),
 "S8": dict(planet=None, sun=(0.5, 0.3, 0.5), amb=0.03, lock=True,
            band=(0.40, 0.12, 0.14), blobs=[((0.86, 0.38), 0.035, (0.30, 0.85, 1.0), 6.5), ((0.79, 0.39), 0.06, (0.12, 0.45, 0.85), 3.2), ((0.68, 0.40), 0.09, (0.06, 0.20, 0.55), 2.0), ((0.05, 0.42), 0.30, (0.05, 0.10, 0.35), 0.5)]),
}[SHOT]
# planet framing comes from the main pipeline's single source (scene_table.json); LOOK only keeps the look
import json, os
_ST = r"D:\ai_tmp\sfcp-fleet\examples\fleet_bench\scene_table.json"
if os.path.exists(_ST):
    for _c in json.load(open(_ST, encoding="utf8"))["cuts"]:
        if "S%d" % _c["cut"] == SHOT:
            LOOK["planet"] = ((tuple(_c["planet"]["centre"]), _c["planet"]["diameter_w"]) if "planet" in _c else None)
            print("SCENE_TABLE", SHOT, LOOK["planet"])
cam = sc.camera
FMID = (sc.frame_start + sc.frame_end) // 2
sc.frame_set(FMID)
CM = cam.matrix_world.copy(); R3 = CM.to_3x3().normalized()
W, H = sc.render.resolution_x, sc.render.resolution_y
TX = math.tan(cam.data.angle_x / 2) if W >= H else math.tan(cam.data.angle / 2) * W / H
def screen_dir(u, v):
    x = (u - 0.5) * 2 * TX; y = (0.5 - v) * 2 * TX * H / W
    return (R3 @ mathutils.Vector((x, y, -1))).normalized()
CAM_UP = (R3 @ mathutils.Vector((0, 1, 0))).normalized()
SUN = (R3 @ mathutils.Vector(LOOK["sun"])).normalized()

# nebula detail follows the lens: a long lens sees a small patch of sky, so the noise must be finer to show structure
NS = max(1.0, math.tan(math.radians(20)) / TX)
GLARE = LOOK.get("glare", 0.0)
def mnode(N, L, op, a, b=None):
    m = N.new("ShaderNodeMath"); m.operation = op
    for i, x in enumerate((a, b)):
        if x is None: continue
        if isinstance(x, (int, float)): m.inputs[i].default_value = x
        else: L.new(x, m.inputs[i])
    return m.outputs[0]
def dotc(N, L, vec_out, const):
    d = N.new("ShaderNodeVectorMath"); d.operation = "DOT_PRODUCT"; L.new(vec_out, d.inputs[0]); d.inputs[1].default_value = tuple(const)
    return d.outputs["Value"]

# ---------------- world: dark space, blue nebula wash placed where the reference has it, stars -------------
LOCKS = []
def lock_world():
    """Keep the nebula where the reference has it on screen for every frame (the camera pans during a fly-by)."""
    for fr in range(sc.frame_start, sc.frame_end + 1):
        sc.frame_set(fr)
        r3 = cam.matrix_world.to_3x3().normalized()
        tx = math.tan(cam.data.angle_x / 2)
        sd = lambda u, v: (r3 @ mathutils.Vector(((u - 0.5) * 2 * tx, (0.5 - v) * 2 * tx * H / W, -1))).normalized()
        upv = (r3 @ mathutils.Vector((0, 1, 0))).normalized()
        for kind, dn, sn, p in LOCKS:
            if kind == "band":
                dn.inputs[1].default_value = tuple(upv); dn.inputs[1].keyframe_insert("default_value", frame=fr)
                sn.inputs[1].default_value = sd(0.5, p).dot(upv); sn.inputs[1].keyframe_insert("default_value", frame=fr)
            else:
                dn.inputs[1].default_value = tuple(sd(*p)); dn.inputs[1].keyframe_insert("default_value", frame=fr)

def world():
    w = bpy.data.worlds.new("bgfleet_space"); w.use_nodes = True
    nt = w.node_tree; N = nt.nodes; L = nt.links; N.clear()
    o = N.new("ShaderNodeOutputWorld"); tc = N.new("ShaderNodeTexCoord"); d = tc.outputs["Generated"]
    dstar = d
    LOCK = LOOK.get("lock", False)
    sdir = screen_dir; up = CAM_UP
    n1 = N.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 2.0 * NS; n1.inputs["Detail"].default_value = 12
    n1.inputs["Roughness"].default_value = 0.62; n1.inputs["Distortion"].default_value = 0.8; L.new(d, n1.inputs["Vector"])
    n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 7.0 * NS; n2.inputs["Detail"].default_value = 8; L.new(d, n2.inputs["Vector"])
    t1 = N.new("ShaderNodeMapRange"); t1.inputs["From Min"].default_value = 0.47; t1.inputs["From Max"].default_value = 0.80
    L.new(n1.outputs["Fac"], t1.inputs["Value"])
    t2 = N.new("ShaderNodeMapRange"); t2.inputs["From Min"].default_value = 0.35; t2.inputs["From Max"].default_value = 0.75
    L.new(n2.outputs["Fac"], t2.inputs["Value"])
    tex = mnode(N, L, "MULTIPLY", mnode(N, L, "POWER", t1.outputs[0], 2.0), mnode(N, L, "ADD", mnode(N, L, "MULTIPLY", t2.outputs[0], 0.8), 0.2))
    tex = mnode(N, L, "MULTIPLY", tex, 1.6)
    acc = None
    def addc(col_out):
        nonlocal acc
        if acc is None: acc = col_out; return
        m = N.new("ShaderNodeMix"); m.data_type = "RGBA"; m.blend_type = "ADD"; m.inputs["Factor"].default_value = 1
        L.new(acc, m.inputs["A"]); L.new(col_out, m.inputs["B"]); acc = m.outputs["Result"]
    def colmul(scalar, rgb):
        m = N.new("ShaderNodeMix"); m.data_type = "RGBA"; m.blend_type = "MULTIPLY"; m.inputs["Factor"].default_value = 1
        cv = N.new("ShaderNodeCombineColor"); L.new(scalar, cv.inputs[0]); L.new(scalar, cv.inputs[1]); L.new(scalar, cv.inputs[2])
        L.new(cv.outputs[0], m.inputs["A"]); m.inputs["B"].default_value = (*rgb, 1); return m.outputs["Result"]
    # band across the frame at screen height bv, width bw (in units of the up component)
    bv, bw, bs = LOOK["band"]
    up0 = dotc(N, L, d, up); c0 = sdir(0.5, bv).dot(up)
    subn = mnode(N, L, "SUBTRACT", up0, c0)
    LOCKS.append(("band", up0.node, subn.node, bv))
    x = mnode(N, L, "DIVIDE", subn, bw)
    g = mnode(N, L, "EXPONENT", mnode(N, L, "MULTIPLY", mnode(N, L, "POWER", mnode(N, L, "ABSOLUTE", x), 2.0), -1.0))
    addc(colmul(mnode(N, L, "MULTIPLY", mnode(N, L, "MULTIPLY", g, tex), bs), (0.10, 0.22, 0.70)))
    for (u, v), wdt, rgb, k in LOOK["blobs"]:
        dd = sdir(u, v)
        cang = dotc(N, L, d, dd); LOCKS.append(("blob", cang.node, None, (u, v)))
        f = mnode(N, L, "EXPONENT", mnode(N, L, "DIVIDE", mnode(N, L, "SUBTRACT", cang, 1.0), wdt * wdt))
        addc(colmul(mnode(N, L, "MULTIPLY", mnode(N, L, "MULTIPLY", f, tex), k * 0.35), rgb))
        if wdt < 0.1: addc(colmul(mnode(N, L, "MULTIPLY", mnode(N, L, "POWER", f, 2.0), k * 0.03), rgb))   # smooth core under the clouds (small hot spots only)
    v = N.new("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = 520; L.new(dstar, v.inputs["Vector"])
    st = N.new("ShaderNodeMapRange"); st.inputs["From Min"].default_value = 0.045; st.inputs["From Max"].default_value = 0.0
    L.new(v.outputs["Distance"], st.inputs["Value"])
    sep2 = N.new("ShaderNodeSeparateColor"); L.new(v.outputs["Color"], sep2.inputs[0])
    star = mnode(N, L, "MULTIPLY", mnode(N, L, "POWER", st.outputs[0], 3), mnode(N, L, "MULTIPLY", mnode(N, L, "POWER", sep2.outputs[0], 8), 1.2))
    addc(colmul(star, (0.85, 0.9, 1.0)))
    addc(colmul(mnode(N, L, "ADD", 0.0, 0.0), (0, 0, 0)))
    bg = N.new("ShaderNodeBackground"); L.new(acc, bg.inputs["Color"]); L.new(bg.outputs[0], o.inputs[0])
    sc.world = w

# ---------------- planet: own lighting (emission), so the scene's strong key sun does not blow it out -------------
def lit_term(N, L, wrap):
    geo = N.new("ShaderNodeNewGeometry")
    nd = dotc(N, L, geo.outputs["Normal"], SUN)
    mr = N.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"
    mr.inputs["From Min"].default_value = -wrap; mr.inputs["From Max"].default_value = 1.0
    L.new(nd, mr.inputs["Value"]); return mr.outputs[0]
def planet_mat():
    m = bpy.data.materials.new("bgfleet_planet"); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links; N.clear()
    o = N.new("ShaderNodeOutputMaterial")
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (-0.5, -0.5, -0.5); mp.inputs["Scale"].default_value = (2, 2, 2)
    L.new(tc.outputs["Generated"], mp.inputs[0]); c = mp.outputs[0]
    n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 2.4; n.inputs["Detail"].default_value = 15; n.inputs["Roughness"].default_value = 0.68
    n.inputs["Distortion"].default_value = 0.25; L.new(c, n.inputs["Vector"])
    warp = N.new("ShaderNodeMix"); warp.data_type = "VECTOR"; warp.inputs["Factor"].default_value = 0.4
    L.new(c, warp.inputs["A"]); L.new(n.outputs["Color"], warp.inputs["B"])
    rn = N.new("ShaderNodeTexNoise"); rn.inputs["Scale"].default_value = 4.5; rn.inputs["Detail"].default_value = 6; rn.inputs["Roughness"].default_value = 0.55
    L.new(warp.outputs["Result"], rn.inputs["Vector"])
    rd = mnode(N, L, "ABSOLUTE", mnode(N, L, "SUBTRACT", rn.outputs["Fac"], 0.5))
    vr = N.new("ShaderNodeMapRange"); vr.interpolation_type = "SMOOTHSTEP"; vr.inputs["From Min"].default_value = 0.0; vr.inputs["From Max"].default_value = 0.03
    L.new(rd, vr.inputs["Value"])
    ramp = N.new("ShaderNodeValToRGB"); L.new(n.outputs["Fac"], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].position = 0.30; e[0].color = (0.035, 0.045, 0.022, 1)
    e[1].position = 0.74; e[1].color = (0.30, 0.30, 0.17, 1)
    e.new(0.52).color = (0.13, 0.15, 0.075, 1)
    mul = N.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
    L.new(mnode(N, L, "MULTIPLY", mnode(N, L, "SUBTRACT", 1.0, vr.outputs[0]), LOOK.get("veins", 0.85)), mul.inputs["Factor"])
    L.new(ramp.outputs["Color"], mul.inputs["A"]); mul.inputs["B"].default_value = (0.05, 0.05, 0.035, 1)
    lit = mnode(N, L, "ADD", mnode(N, L, "MULTIPLY", lit_term(N, L, 0.15), 1.3), LOOK["amb"])
    sh = N.new("ShaderNodeMix"); sh.data_type = "RGBA"; sh.blend_type = "MULTIPLY"; sh.inputs["Factor"].default_value = 1
    tn = N.new("ShaderNodeMix"); tn.data_type = "RGBA"; tn.blend_type = "MULTIPLY"; tn.inputs["Factor"].default_value = 1
    L.new(mul.outputs["Result"], tn.inputs["A"]); tn.inputs["B"].default_value = (*LOOK.get("tint", (1, 1, 1)), 1)
    L.new(tn.outputs["Result"], sh.inputs["A"])
    cv = N.new("ShaderNodeCombineColor"); [L.new(lit, cv.inputs[i]) for i in range(3)]; L.new(cv.outputs[0], sh.inputs["B"])
    # thin bright rim on the lit limb (fresnel x light)
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.2
    rim = mnode(N, L, "MULTIPLY", mnode(N, L, "MULTIPLY", mnode(N, L, "POWER", lw.outputs["Facing"], 4.0), lit_term(N, L, 0.4)), 0.12)
    rc = N.new("ShaderNodeMix"); rc.data_type = "RGBA"; rc.blend_type = "ADD"; L.new(rim, rc.inputs["Factor"])
    L.new(sh.outputs["Result"], rc.inputs["A"]); rc.inputs["B"].default_value = (0.55, 0.75, 0.65, 1)
    if GLARE:   # broad warm sun glint (the reference's hot spot on the lit face)
        geo = N.new("ShaderNodeNewGeometry")
        hv = (SUN + (R3 @ mathutils.Vector((0, 0, 1)))).normalized()
        g = mnode(N, L, "MULTIPLY", mnode(N, L, "POWER", mnode(N, L, "MAXIMUM", dotc(N, L, geo.outputs["Normal"], hv), 0.0), 220.0), GLARE)
        gc = N.new("ShaderNodeMix"); gc.data_type = "RGBA"; gc.blend_type = "ADD"; L.new(g, gc.inputs["Factor"])
        L.new(rc.outputs["Result"], gc.inputs["A"]); gc.inputs["B"].default_value = (1.0, 0.92, 0.75, 1)
        col_out = gc.outputs["Result"]
    else:
        col_out = rc.outputs["Result"]
    em = N.new("ShaderNodeEmission"); L.new(col_out, em.inputs["Color"]); em.inputs["Strength"].default_value = 1.0
    L.new(em.outputs[0], o.inputs[0])
    return m

def atmo_mat():
    m = bpy.data.materials.new("bgfleet_atmo"); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links; N.clear()
    o = N.new("ShaderNodeOutputMaterial")
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5
    f = mnode(N, L, "MULTIPLY", mnode(N, L, "POWER", lw.outputs["Facing"], 6.0), mnode(N, L, "ADD", lit_term(N, L, 0.5), 0.03))
    f = mnode(N, L, "MINIMUM", mnode(N, L, "MULTIPLY", f, 0.15), 1.0)
    em = N.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.45, 0.70, 0.62, 1); em.inputs["Strength"].default_value = 1.0
    tr = N.new("ShaderNodeBsdfTransparent")
    ad = N.new("ShaderNodeAddShader"); L.new(tr.outputs[0], ad.inputs[0])
    ems = mnode(N, L, "MULTIPLY", f, 1.0)
    em2 = N.new("ShaderNodeEmission"); em2.inputs["Color"].default_value = (0.40, 0.62, 0.45, 1); L.new(ems, em2.inputs["Strength"])
    L.new(em2.outputs[0], ad.inputs[1]); L.new(ad.outputs[0], o.inputs[0])
    try: m.surface_render_method = "BLENDED"
    except Exception: m.blend_method = "BLEND"
    return m

def place_planet(pl, at):
    if LOOK["planet"] is None:
        for ob in (pl, at):
            if ob: ob.hide_render = True; ob.hide_viewport = True
        return
    (u, v), dw = LOOK["planet"]
    D = 250000.0
    ang = math.atan(dw * TX)            # angular radius for a disc dw*W wide
    R = D * math.sin(ang)
    pos = CM.translation + screen_dir(u, v) * D
    for ob, r in ((pl, R), (at, R * 1.02)):
        if not ob: continue
        ob.animation_data_clear(); ob.parent = None
        ob.location = pos
        ob.scale = (1, 1, 1); bpy.context.view_layer.update()
        dim = max(ob.dimensions); s_ = 2 * r / dim; ob.scale = (s_, s_, s_)
    if LOOK.get("lock"):   # the camera pans during the shot; the reference holds the planet still on screen
        for fr in range(sc.frame_start, sc.frame_end + 1):
            sc.frame_set(fr)
            r3 = cam.matrix_world.to_3x3().normalized(); tx = math.tan(cam.data.angle_x / 2)
            dv = (r3 @ mathutils.Vector(((u - 0.5) * 2 * tx, (0.5 - v) * 2 * tx * H / W, -1))).normalized()
            for ob in (pl, at):
                if ob: ob.location = cam.matrix_world.translation + dv * D; ob.keyframe_insert("location", frame=fr)
    cam.data.clip_end = max(cam.data.clip_end, D * 3)
    print("PLANET", SHOT, "R", round(R), "at", [round(x) for x in pos])

# ---------------- fleet: escorts instanced on formation points (geometry nodes) -------------
HERO = [o for o in bpy.data.objects if o.parent is None and o.type == "MESH" and (o.name.startswith("blue") or o.name.startswith("yellow")) and o.location.z > -1e5]

def proto(src):
    col = bpy.data.collections.new("proto_" + src.name)
    bpy.context.scene.collection.children.link(col)
    def dup(o, parent):
        if o.hide_render:
            c = bpy.data.objects.new(o.name + "_root", None)
        else:
            c = o.copy(); c.animation_data_clear()
        col.objects.link(c)
        if parent: c.parent = parent; c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        else: c.matrix_world = mathutils.Matrix.Identity(4)
        for ch in o.children:
            if ch.type == "MESH" and ch.name.split(".")[0].endswith("_hero"): dup(ch, c)
        return c
    dup(src, None)
    col.hide_render = True  # only the instances render
    lc = bpy.context.view_layer.layer_collection.children[col.name]; lc.exclude = True
    return col

def fleet():
    if not HERO: return None
    sc.frame_set(sc.frame_start)
    side = {"blue": [o for o in HERO if o.name.startswith("blue")], "yellow": [o for o in HERO if o.name.startswith("yellow")]}
    fcol = bpy.data.collections.new("bgfleet_escorts"); sc.collection.children.link(fcol)
    for s, ships in side.items():
        if not ships: continue
        pc = proto(ships[0])
        lead = ships[0]; rot = lead.matrix_world.to_euler()
        fwd = lead.matrix_world.to_3x3() @ mathutils.Vector((0, 1, 0))
        ln = ships[0].dimensions.y
        cen = sum((o.matrix_world.translation for o in ships), mathutils.Vector()) / len(ships)
        # second and third line behind the heroes: echelon, smaller spacing jitter
        pts = []
        across = fwd.cross(mathutils.Vector((0, 0, 1))).normalized()
        n = {"S1": 3, "S6": 3, "S8": 2, "S2": 2, "S4": 3, "S7": 0}.get(SHOT, 5)
        for row in (1, 2, -1.5, -2.5):   # back lines first; lines ahead of the heroes when the camera sits behind them
            for i in range(n):
                k = (i - (n - 1) / 2)
                p = cen - fwd * ln * (3.2 * row + random.uniform(-0.6, 0.6)) + across * ln * (2.6 * k + random.uniform(-0.5, 0.5)) \
                    + mathutils.Vector((0, 0, ln * (0.8 * row + random.uniform(-0.6, 0.6))))
                cp = cam.matrix_world.translation
                behind = (p - cp).length > 1.15 * (lead.matrix_world.translation - cp).length   # escorts stay in the back line, never in the lens
                if behind and min((p - o.matrix_world.translation).length for o in HERO) > ln * 1.6:
                    if len(pts) < 2 * n: pts.append(p)
        me = bpy.data.meshes.new("pts_" + s); me.from_pydata([tuple(p) for p in pts], [], []); me.update()
        po = bpy.data.objects.new("formation_" + s, me); fcol.objects.link(po)
        gm = po.modifiers.new("fleet", "NODES")
        g = bpy.data.node_groups.new("fleet_" + s, "GeometryNodeTree")
        g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        N = g.nodes; Lk = g.links
        gi = N.new("NodeGroupInput"); go = N.new("NodeGroupOutput")
        ci = N.new("GeometryNodeCollectionInfo"); ci.inputs["Collection"].default_value = pc
        ci.inputs["Separate Children"].default_value = False; ci.inputs["Reset Children"].default_value = True
        ip = N.new("GeometryNodeInstanceOnPoints")
        rv = N.new("FunctionNodeRandomValue"); rv.data_type = "FLOAT_VECTOR"
        rv.inputs["Min"].default_value = (rot.x - 0.05, rot.y - 0.08, rot.z - 0.12); rv.inputs["Max"].default_value = (rot.x + 0.05, rot.y + 0.08, rot.z + 0.12)
        sz = N.new("FunctionNodeRandomValue"); sz.data_type = "FLOAT"; [setattr(i,"default_value",{"Min":0.75,"Max":1.15}[i.name]) for i in sz.inputs if i.name in ("Min","Max") and i.type=="VALUE"]
        Lk.new(gi.outputs[0], ip.inputs["Points"]); Lk.new(ci.outputs[0], ip.inputs["Instance"])
        Lk.new(rv.outputs[0], ip.inputs["Rotation"]); Lk.new([x for x in sz.outputs if x.type=="VALUE"][0], ip.inputs["Scale"])
        rz = N.new("GeometryNodeRealizeInstances"); Lk.new(ip.outputs[0], rz.inputs[0]); Lk.new(rz.outputs[0], go.inputs[0])
        gm.node_group = g
        # drift with the lead (same velocity as the hero line)
        if lead.animation_data and lead.animation_data.action:
            sc.frame_set(sc.frame_start); a = lead.matrix_world.translation.copy()
            sc.frame_set(sc.frame_end); b = lead.matrix_world.translation.copy()
            po.location = (0, 0, 0); po.keyframe_insert("location", frame=sc.frame_start)
            po.location = b - a; po.keyframe_insert("location", frame=sc.frame_end)
            for fc in (po.animation_data.action.fcurves if hasattr(po.animation_data.action, "fcurves") else []):
                for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
        print("FLEET", s, len(pts), "escorts")
    return fcol

world()
if LOOK.get("lock"): lock_world()
pl = bpy.data.objects.get("planet1"); at = bpy.data.objects.get("atmosphere")
if pl:
    pl.data.materials.clear(); pl.data.materials.append(planet_mat())
    for p in pl.data.polygons: p.use_smooth = True
if at:
    at.hide_render = True; at.data.materials.clear(); at.data.materials.append(atmo_mat())
    for p in at.data.polygons: p.use_smooth = True
place_planet(pl, at)
fcol = fleet()

# view layers: BG (world+planet), FLEET (escorts + heroes, transparent, planet as holdout)
vl_bg = sc.view_layers[0]; vl_bg.name = "BG"
vl_fl = sc.view_layers.new("FLEET")
ship_cols = [c for c in sc.collection.children if c.name.startswith("bgfleet_escorts")]
bg_names = {"planet1", "atmosphere"}
# BG: hide all non-planet render objects via a holdout-free approach: per-layer collection exclusion needs collections,
# so move objects into two collections
cbg = bpy.data.collections.new("L_bg"); sc.collection.children.link(cbg)
cfl = bpy.data.collections.new("L_main"); sc.collection.children.link(cfl)
for o in list(sc.collection.objects):
    if o.type in ("CAMERA", "LIGHT"): continue
    sc.collection.objects.unlink(o)
    (cbg if o.name in bg_names else cfl).objects.link(o)
for c in list(sc.collection.children):   # the main pipeline's own collections count as main content too
    if c.name not in ("L_bg", "L_main", "bgfleet_escorts") and not c.name.startswith("proto_"):
        sc.collection.children.unlink(c); cfl.children.link(c)
def lc(vl, name):
    return vl.layer_collection.children[name]
lc(vl_bg, "L_main").exclude = True; lc(vl_bg, "bgfleet_escorts").exclude = True
lc(vl_fl, "L_bg").holdout = True; lc(vl_fl, "L_main").holdout = True
def hold_all(l):
    l.holdout = True
    for ch in l.children: hold_all(ch)
lc(vl_fl, "L_main").exclude = True   # escorts are placed farther than the lead ship, so the main heroes composite over them;
# holding the main file out was unreliable (its ink/outline objects leaked grey into the alpha)
# only the hero hulls matter as cut-outs; smoke volumes, sprites and fx of the main file would leak grey into the alpha
for o in cfl.all_objects:
    if o is not None and not (o.type == "MESH" and o.name.split(".")[0].endswith("_hero")):
        o.hide_render = True  # heroes: main renders them; here they only cut escorts
for c in sc.collection.children:
    if c.name.startswith("proto_"):
        lc(vl_fl, c.name).exclude = True; lc(vl_bg, c.name).exclude = True
vl_fl.use_pass_combined = True
sc.render.film_transparent = False
# per-layer world: FLEET goes transparent through film_transparent at render time (set by render.py)
res = opt("--res", None)
bpy.ops.wm.save_as_mainfile(filepath=OUT, copy=False)
print("BUILD_SAVED", OUT)
