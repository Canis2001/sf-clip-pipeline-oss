"""bake.json の各秒を Blender (EEVEE) で描く。比較用なので比較する秒だけを小さく描き、GPU を長く占有しない。
usage: blender -b --factory-startup -P render_cmp.py -- bake.json out_dir [cut_ids,...] [WxH]
艦: 人類側は step1_models の独自設計(frigate/carrier)を灰色にして使う。侵攻側は楕円体を組んだ独自の有機形。
"""
import bpy, json, math, os, random, sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
BAKE = json.load(open(argv[0])); OUT = argv[1]; os.makedirs(OUT, exist_ok=True)
ONLY = set(argv[2].split(",")) if len(argv) > 2 and argv[2] != "all" else None
RES = tuple(int(x) for x in (argv[3] if len(argv) > 3 else "480x270").split("x"))
MODELS = os.environ.get("MODELS", r"D:\ai_tmp\copy_8JKikIU1wto\models")

sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE_NEXT"
sc.render.resolution_x, sc.render.resolution_y = RES; sc.render.resolution_percentage = 100
try: sc.eevee.taa_render_samples = 16
except Exception: pass
if os.environ.get("ENGINE") == "CYCLES":  # Colab: EEVEE は GL が無く遅いので Cycles GPU
    sc.render.engine = "CYCLES"; sc.cycles.samples = int(os.environ.get("SAMPLES", "24")); sc.cycles.use_denoising = True
    pr = bpy.context.preferences.addons["cycles"].preferences
    for dt in ("OPTIX", "CUDA"):
        try:
            pr.compute_device_type = dt; pr.get_devices(); [setattr(d, "use", True) for d in pr.devices]; break
        except Exception: pass
    sc.cycles.device = "GPU"; print("CYCLES", pr.compute_device_type, [d.name for d in pr.devices if d.use], flush=True)
    sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 92
sc.view_settings.view_transform = "Standard"

# ---- 素材(独自設計の艦)を読み込む ----
SRC = {}
for key, fn, obj, glow in [("frigate", "frigate_hero_states.blend", "frigate_hero", "frigate_engine_glow"),
                           ("carrier", "carrier_hero_states.blend", "carrier_hero", "carrier_engine_glow")]:
    with bpy.data.libraries.load(os.path.join(MODELS, fn)) as (src, dst):
        dst.objects = [n for n in src.objects if n in (obj, glow)]
    SRC[key] = [o for o in dst.objects if o]
for m in bpy.data.materials:  # 塗装は灰色に(参考の配色に合わせる)
    if m.name.startswith(("paint_", "trim_")) and m.node_tree:
        for b in m.node_tree.nodes:
            if b.type == "BSDF_PRINCIPLED": b.inputs["Base Color"].default_value = (0.42, 0.43, 0.45, 1) if m.name.startswith("paint_") else (0.25, 0.26, 0.28, 1)
            if b.type == "RGB": b.outputs[0].default_value = (0.42, 0.43, 0.45, 1)

def mat_emit(name, col, strength):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = (*col, 1); e.inputs[1].default_value = strength
    o = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(e.outputs[0], o.inputs[0]); return m

def mat_metal(name, col, rough=0.25):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Metallic"].default_value = 0.5; b.inputs["Roughness"].default_value = max(rough, 0.35); return m

def mat_planet():
    m = bpy.data.materials.new("planet"); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.9
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 40; nz.inputs["Detail"].default_value = 12
    L.new(tc.outputs["Generated"], nz.inputs["Vector"]); nz.inputs["Scale"].default_value = 90
    cr = N.new("ShaderNodeValToRGB"); cr.color_ramp.elements[0].position = 0.45; cr.color_ramp.elements[0].color = (0.03, 0.08, 0.22, 1)
    cr.color_ramp.elements[1].position = 0.62; cr.color_ramp.elements[1].color = (0.85, 0.88, 0.92, 1)
    L.new(nz.outputs["Fac"], cr.inputs["Fac"]); L.new(cr.outputs["Color"], b.inputs["Base Color"])
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.08
    em = N.new("ShaderNodeEmission"); em.inputs[0].default_value = (0.3, 0.55, 1.0, 1); em.inputs[1].default_value = 1.2
    add = N.new("ShaderNodeMixShader"); L.new(lw.outputs["Fresnel"], add.inputs[0]); L.new(b.outputs[0], add.inputs[1]); L.new(em.outputs[0], add.inputs[2])
    L.new(add.outputs[0], N["Material Output"].inputs[0]); return m

def world(fill=None):
    w = bpy.data.worlds.get("W") or bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True; nt = w.node_tree; N = nt.nodes; N.clear(); L = nt.links
    bg = N.new("ShaderNodeBackground"); out = N.new("ShaderNodeOutputWorld"); L.new(bg.outputs[0], out.inputs[0])
    if fill is not None:
        bg.inputs[0].default_value = (*fill, 1); bg.inputs[1].default_value = 1.0 if max(fill) > 0.5 else 0.0; return
    tc = N.new("ShaderNodeTexCoord"); vn = N.new("ShaderNodeTexVoronoi"); vn.inputs["Scale"].default_value = 400
    L.new(tc.outputs["Generated"], vn.inputs["Vector"])
    cr = N.new("ShaderNodeValToRGB"); cr.color_ramp.elements[0].position = 0.0; cr.color_ramp.elements[0].color = (1, 1, 1, 1)
    cr.color_ramp.elements[1].position = 0.03; cr.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1)
    L.new(vn.outputs["Distance"], cr.inputs["Fac"]); L.new(cr.outputs["Color"], bg.inputs[0]); bg.inputs[1].default_value = 0.6

def look_quat(d):
    return Vector(d).normalized().to_track_quat("Y", "Z")

def human(a):
    key = "carrier" if a["size"] >= 1200 else "frigate"; s = a["size"] / 1.04; objs = []
    for src in SRC[key]:
        o = src.copy(); sc.collection.objects.link(o); o.rotation_mode = "QUATERNION"; o.rotation_quaternion = look_quat(a["heading"])
        for i, sl in enumerate(o.material_slots):
            mn = sl.material.name if sl.material else ""
            if mn.startswith(("paint_", "trim_")):
                sl.link = "OBJECT"; sl.material = GRAY if mn.startswith("paint_") else DARK
        o.scale = (s, s, s); q = look_quat(a["heading"]); o.rotation_quaternion = q @ src.matrix_basis.to_quaternion()
        o.location = Vector(a["pos"]) + (q @ (src.location * s)); objs.append(o)
    return objs

GRAY = None; DARK = None
def loft_body(name, L, stations, mat):
    """stations: [(y, x_off, z_off, rx, rz)] を楕円断面でつないだ有機的な胴(侵攻側の独自形)"""
    import bmesh
    bm = bmesh.new(); rings = []; n = 20
    for (y, xo, zo, rx, rz) in stations:
        ring = [bm.verts.new((xo + rx * math.cos(2 * math.pi * k / n), y, zo + rz * math.sin(2 * math.pi * k / n) * (1.0 if math.sin(2 * math.pi * k / n) > 0 else 0.7))) for k in range(n)]
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(n): bm.faces.new((r0[k], r0[(k + 1) % n], r1[(k + 1) % n], r1[k]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); me.materials.append(mat)
    for poly in me.polygons: poly.use_smooth = True
    o.scale = (L, L, L); return o

def mat_alien(name):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; Lk = nt.links; b = N["Principled BSDF"]
    b.inputs["Metallic"].default_value = 0.85; b.inputs["Roughness"].default_value = 0.3
    tc = N.new("ShaderNodeTexCoord"); vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 60
    Lk.new(tc.outputs["Object"], vo.inputs["Vector"])
    cr = N.new("ShaderNodeValToRGB"); cr.color_ramp.elements[0].color = (0.08, 0.08, 0.1, 1); cr.color_ramp.elements[1].color = (0.62, 0.62, 0.68, 1)
    cr.color_ramp.elements[0].position = 0.05; cr.color_ramp.elements[1].position = 0.35
    Lk.new(vo.outputs["Distance"], cr.inputs["Fac"]); Lk.new(cr.outputs["Color"], b.inputs["Base Color"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; Lk.new(vo.outputs["Distance"], bp.inputs["Height"]); Lk.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m

def enemy(a):
    L = a["size"]; q = look_quat(a["heading"]); mat = mat_alien("alien_hull"); objs = []
    # 胴: 艦首(+Y)へ細く、中央が膨らみ、艦尾でくびれて二股の尾へ
    body = [(-0.5, 0, 0, 0.03, 0.02), (-0.42, 0, 0.0, 0.07, 0.05), (-0.3, 0, 0.01, 0.1, 0.07), (-0.15, 0, 0.02, 0.08, 0.06),
            (0.0, 0, 0.02, 0.11, 0.07), (0.18, 0, 0.015, 0.09, 0.06), (0.33, 0, 0.0, 0.05, 0.04), (0.5, 0, -0.01, 0.008, 0.008)]
    objs.append(loft_body("en_body", L, body, mat))
    for sgn in (1, -1):  # 前へ弧を描く左右の腕
        arm = [(-0.2, sgn * 0.08, 0, 0.04, 0.03), (-0.05, sgn * 0.2, 0, 0.05, 0.03), (0.12, sgn * 0.24, 0, 0.04, 0.025), (0.28, sgn * 0.19, 0, 0.025, 0.018), (0.38, sgn * 0.12, 0, 0.005, 0.005)]
        objs.append(loft_body("en_arm", L, arm, mat))
    for o in objs:
        o.rotation_mode = "QUATERNION"; o.rotation_quaternion = q; o.location = a["pos"]
    for y, xo in ((-0.46, 0), (0.05, 0.16), (0.05, -0.16)):  # 紫の発光点
        bpy.ops.mesh.primitive_uv_sphere_add(radius=L * 0.012); o = bpy.context.active_object
        o.location = Vector(a["pos"]) + q @ (Vector((xo, y, 0.03)) * L); o.data.materials.append(mat_emit("purple", (0.8, 0.3, 1.0), 6)); objs.append(o)
    return objs

def plasma(f, cam):
    """桃色の射撃は光る棒でなく粒の帯(煙状のプラズマ)にする"""
    a, b = Vector(f["a"]), Vector(f["b"]); rnd = random.Random(int(abs(a.x) + abs(b.y))); objs = []
    d = (b - a); n = 40; base = min(max(3.0, 0.004 * ((a + b) / 2 - cam).length), 0.012 * d.length + 0.5) * f["width"]
    m_hot = mat_emit("plasma_hot", (1.0, 0.75, 0.95), 6); m = mat_emit("plasma", f["color"], 3)
    for i in range(n):
        u = i / (n - 1); p = a + d * u + Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))) * base * (0.6 + 1.5 * (1 - u))
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=base * (0.6 + 1.6 * u)); o = bpy.context.active_object; o.location = p
        o.data.materials.append(m_hot if u > 0.92 else m); objs.append(o)
    return objs

def sphere(a):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128 if a["shape"] == "planet" else 48, ring_count=64 if a["shape"] == "planet" else 24, radius=a["size"])
    o = bpy.context.active_object; o.location = a["pos"]; bpy.ops.object.shade_smooth()
    if a["shape"] == "planet": o.data.materials.append(mat_planet())
    elif a["name"] in ("portal", "flash", "glow"): o.data.materials.append(mat_emit("fx_" + a["name"], a["color"], 3.0 if a["name"] == "glow" else 1.0))
    else: o.data.materials.append(mat_metal("orb_" + a["name"], a["color"], 0.3))
    return [o]

def beam(f, cam):
    a, b = Vector(f["a"]), Vector(f["b"]); d = b - a; mid = (a + b) / 2
    r = max(1.5, 0.0015 * (mid - cam).length) * f["width"]
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=r, depth=d.length); o = bpy.context.active_object
    o.rotation_mode = "QUATERNION"; o.rotation_quaternion = d.normalized().to_track_quat("Z", "Y"); o.location = mid
    o.data.materials.append(mat_emit("beam_%d" % hash(tuple(f["color"])), f["color"], 4)); return [o]

def streaks(col, cp, la):
    f = (Vector(la) - Vector(cp)).normalized(); r = f.orthogonal().normalized(); u = f.cross(r); rnd = random.Random(3); objs = []
    m = mat_emit("streak", col, 4)
    for _ in range(60):
        ang = rnd.uniform(0, 6.283); rad = rnd.uniform(40, 200); z0 = rnd.uniform(60, 900); ln = rnd.uniform(150, 500)
        p = Vector(cp) + (r * math.cos(ang) + u * math.sin(ang)) * rad + f * (z0 + ln / 2)
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.6, depth=ln); o = bpy.context.active_object
        o.rotation_mode = "QUATERNION"; o.rotation_quaternion = f.to_track_quat("Z", "Y"); o.location = p; o.data.materials.append(m); objs.append(o)
    return objs

camd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", camd); sc.collection.objects.link(cam); sc.camera = cam
camd.sensor_width = 36; camd.clip_start = 1.0; camd.clip_end = 3.0e6
sund = bpy.data.lights.new("sun", "SUN"); sund.energy = 4.0; sun = bpy.data.objects.new("sun", sund); sc.collection.objects.link(sun)
sun.rotation_euler = (math.radians(55), math.radians(-20), math.radians(140))
fd = bpy.data.lights.new("fill", "SUN"); fd.energy = 2.0; fd.color = (0.6, 0.7, 1.0); fil = bpy.data.objects.new("fill", fd); sc.collection.objects.link(fil)
fil.rotation_euler = (math.radians(-120), 0, math.radians(-30))
keep = {"cam", "sun", "fill"}
eng = bpy.data.materials.get("engine")  # エンジン光を青く強く
if eng and eng.node_tree:
    for n in eng.node_tree.nodes:
        if n.type == "EMISSION": n.inputs[0].default_value = (0.35, 0.65, 1.0, 1); n.inputs[1].default_value = 25
        if n.type == "BSDF_PRINCIPLED":
            n.inputs["Emission Color"].default_value = (0.35, 0.65, 1.0, 1); n.inputs["Emission Strength"].default_value = 25
try:  # グロー(ブルーム)
    ng = bpy.data.node_groups.new("comp", "CompositorNodeTree"); sc.compositing_node_group = ng
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers"); gl = ng.nodes.new("CompositorNodeGlare"); go = ng.nodes.new("NodeGroupOutput")
    print("GLARE inputs", [i.name for i in gl.inputs])
    if "Type" in gl.inputs: gl.inputs["Type"].default_value = "Bloom"
    else: gl.glare_type = "BLOOM"
    for k, v in (("Threshold", 0.6), ("Strength", 0.8), ("Size", 0.7)):
        if k in gl.inputs: gl.inputs[k].default_value = v
    ng.links.new(rl.outputs["Image"], gl.inputs["Image"]); ng.links.new(gl.outputs["Image"], go.inputs[0])
    print("BLOOM ok")
except Exception as e:
    print("BLOOM fail", e); sc.compositing_node_group = None
GRAY = bpy.data.materials.new("hull_gray"); GRAY.use_nodes = True; GRAY.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.45, 0.46, 0.48, 1)
GRAY.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.4; GRAY.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.5
DARK = mat_metal("hull_dark", (0.2, 0.21, 0.23), 0.5)

sc.render.use_persistent_data = True  # 端末とシーンを描画ごとに作り直さない
from mathutils import Matrix
def actor_matrix(a):
    q = look_quat(a["heading"]) if a.get("heading") else Vector((0, 1, 0)).to_track_quat("Y", "Z")
    return Matrix.Translation(Vector(a["pos"])) @ q.to_matrix().to_4x4()
CACHE = {"cut": None, "actors": {}}
def clear(all_=True):
    for o in [o for o in sc.objects if o.name not in keep and (all_ or o.get("transient"))]: bpy.data.objects.remove(o, do_unlink=True)

for fr in BAKE:
    if ONLY and fr["cut"] not in ONLY: continue
    sc.render.filepath = os.path.join(OUT, ("f%05d.jpg" % fr["f"]) if "f" in fr else ("%s_%07.2f.png" % (fr["cut"], fr["t"])))
    if "f" in fr and os.path.exists(sc.render.filepath): continue  # 再開できるように描いた分は飛ばす
    cp, la, lens = fr["cam"]; cam.location = cp; cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = (Vector(la) - Vector(cp)).to_track_quat("-Z", "Y"); camd.lens = lens
    if CACHE["cut"] != fr["cut"] or "f" not in fr:  # カットが変わった時だけ組み直す
        clear(True); CACHE["cut"] = fr["cut"]; CACHE["actors"] = {}; world(fr["fill"])
    else:
        clear(False)
        if fr["fill"] is not None: world(fr["fill"])
    if fr["fill"] is None:
        for a in fr["actors"]:
            M = actor_matrix(a)
            if a["name"] in CACHE["actors"]:
                M0inv, objs = CACHE["actors"][a["name"]]
                for o, mw in objs: o.matrix_world = M @ M0inv @ mw
                continue
            before = set(sc.objects)
            if a["shape"] in ("planet", "sphere"): sphere(a)
            elif a["shape"] == "ship": (enemy if a["side"] == "enemy" else human)(a)
            elif a["shape"] == "debris":
                rr = random.Random(7); dm = mat_alien("alien_hull")
                for _ in range(a["count"]):
                    bpy.ops.mesh.primitive_cube_add(size=a["size"] * rr.uniform(0.03, 0.12)); o = bpy.context.active_object
                    o.location = Vector(a["pos"]) + Vector((rr.gauss(0, 1), rr.gauss(0, 1), rr.gauss(0, 0.4))) * a["size"] / 2
                    o.rotation_euler = (rr.uniform(0, 6), rr.uniform(0, 6), rr.uniform(0, 6)); o.scale = (1, rr.uniform(0.2, 1), rr.uniform(0.1, 0.5)); o.data.materials.append(dm)
            bpy.context.view_layer.update()
            new = [o for o in sc.objects if o not in before]
            CACHE["actors"][a["name"]] = (M.inverted(), [(o, o.matrix_world.copy()) for o in new])
        names = {a["name"] for a in fr["actors"]}
        for n, (_, objs) in CACHE["actors"].items():
            for o, _m in objs: o.hide_render = n not in names
        before = set(sc.objects)
        for f in fr["fire"]: (plasma if (f["color"][0] > 0.9 and f["color"][2] > 0.6 and not f["beam"]) else beam)(f, Vector(cp))
        if fr.get("streaks"): streaks(fr["streaks"], cp, la)
        for o in sc.objects:
            if o not in before: o["transient"] = 1
    bpy.ops.render.render(write_still=True)
    print("RENDERED", sc.render.filepath, flush=True)
