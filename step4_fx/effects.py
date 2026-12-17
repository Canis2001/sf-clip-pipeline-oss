# 工程④ エフェクト: マージ済みシーン(merged.blend)に、損傷(焦げ・破孔・残り火)、煙と炎、火花、ビーム発光、
# 最終命中の火球と破片、命中カットの手ぶれ、発光のにじみ(Glare)を付ける。
# usage: blender -b <merged.blend> -P effects.py -- <out_dir> [--still F | --frames a b] [--res W H] [--samples N] [--device OPTIX]
import bpy, bmesh, sys, os, math, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import hero_lib as H
from mathutils import Vector, Matrix

argv = H.args(); OUT = os.path.abspath(argv[0]); os.makedirs(OUT, exist_ok=True)
sc = H.scene(); link = H.link; rnd = random.Random(11)
blu = sc.objects["blue_hero"]; dark = bpy.data.materials["gunmetal"]

# ---- engine glow: saturated, moderate (white blow-out came from too much strength)
eng = bpy.data.materials.get("engine")
if eng:
    em = [n for n in eng.node_tree.nodes if n.type == "EMISSION"][0]; em.inputs["Strength"].default_value = 6

# ---- hit points on the blue ship (unit-model space): drive scorch, breaches, smoke
hits = []
for k, (p, r) in enumerate([((0.05, -0.1, 0.06), 0.12), ((-0.07, 0.12, 0.04), 0.09), ((0.25, -0.42, 0.0), 0.1)]):
    e = bpy.data.objects.new(f"hit{k}", None); sc.collection.objects.link(e)
    e.parent = blu; e.matrix_parent_inverse = Matrix.Identity(4); e.location = p; e["r"] = r; hits.append(e)
scorched = H.hull_paint("paint_blue_damaged", (0.08, 0.22, 0.6), scorch_targets=hits)
for slot in blu.material_slots:
    if slot.material and slot.material.name.startswith("paint_blue"): slot.material = scorched

# ---- breaches: charred crater disc + ember rim at two hits
for k, e in enumerate(hits[:2]):
    rot = Vector(e.location).normalized().to_track_quat("Z", "Y").to_euler()
    crater = H.cyl(f"breach_hole{k}", e.location, e["r"] * 0.22, 0.012); crater.parent = blu
    crater.data.materials.append(H.simple("char", (0.01, 0.01, 0.01), 0.0, 0.9)); crater.rotation_euler = rot
    rim = H.cyl(f"breach_glow{k}", e.location, e["r"] * 0.3, 0.01); rim.parent = blu
    rim.data.materials.append(H.emission(f"ember{k}", (1, 0.3, 0.04), 12)); rim.rotation_euler = rot

# ---- smoke trails: thin, dark, streaming aft; only the first breach still burns
for k, e in enumerate(hits):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=24, ring_count=12)
    sm = bpy.context.object; sm.name = f"smoke{k}"; sm.parent = blu; sm.matrix_parent_inverse = Matrix.Identity(4)
    sm.location = Vector(e.location) + Vector((0, -e["r"] * 1.6, 0.02)); sm.scale = (e["r"] * 0.5, e["r"] * 2.2, e["r"] * 0.5)
    sm.data.materials.append(H.smoke_mat(f"smoke_mat{k}", density=1.0, fire=0.5 if k == 0 else 0.0))

# ---- sparks from the breaches
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.002); spark = bpy.context.object; spark.name = "spark"
spark.data.materials.append(H.emission("spark", (1.0, 0.55, 0.15), 40)); spark.location = (0, 0, -9999)
for k in range(2):
    src = sc.objects[f"breach_glow{k}"]
    ps = src.modifiers.new(f"sparks{k}", "PARTICLE_SYSTEM").particle_system; st = ps.settings
    st.count = 300; st.frame_start = sc.frame_start; st.frame_end = sc.frame_end; st.lifetime = 8
    st.normal_factor = 0.6; st.factor_random = 0.5; st.effector_weights.gravity = 0.0
    st.render_type = "OBJECT"; st.instance_object = spark; st.particle_size = 1.0; st.size_random = 0.6

# ---- beams: thin white-hot core + soft orange sheath that fades toward its silhouette (not a solid white tube)
core = H.emission("beam_core", (1.0, 0.92, 0.7), 40)
gm, gnt = H.mat("beam_sheath"); G = gnt.nodes
go = G.new("ShaderNodeOutputMaterial"); lw = G.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5
inv = G.new("ShaderNodeMath"); inv.operation = "POWER"; inv.inputs[1].default_value = 2.5; link(gnt, lw.outputs["Facing"], inv.inputs[0])
one = G.new("ShaderNodeMath"); one.operation = "SUBTRACT"; one.inputs[0].default_value = 1; link(gnt, inv.outputs[0], one.inputs[1])
ge = G.new("ShaderNodeEmission"); ge.inputs["Color"].default_value = (1.0, 0.42, 0.08, 1); ge.inputs["Strength"].default_value = 12
tr = G.new("ShaderNodeBsdfTransparent"); mx = G.new("ShaderNodeMixShader")
link(gnt, one.outputs[0], mx.inputs["Fac"]); link(gnt, tr.outputs["BSDF"], mx.inputs[1]); link(gnt, ge.outputs["Emission"], mx.inputs[2])
link(gnt, mx.outputs["Shader"], go.inputs["Surface"]); gm.blend_method = "BLEND" if hasattr(gm, "blend_method") else None
beams = [o for o in sc.objects if o.name.startswith("beam_") and o.type == "MESH"]
for b in beams:
    sheath = b.copy(); sheath.data = b.data.copy(); sheath.name = b.name + "_sheath"; sc.collection.objects.link(sheath)
    sheath.animation_data_clear(); sheath.parent = b; sheath.matrix_parent_inverse = Matrix.Identity(4)
    sheath.location = (0, 0, 0); sheath.rotation_mode = "QUATERNION"; sheath.rotation_quaternion = (1, 0, 0, 0); sheath.scale = (1, 1, 1)
    sheath.data.materials.clear(); sheath.data.materials.append(gm)
    for v in sheath.data.vertices: v.co.x *= 1.2; v.co.y *= 1.2      # sheath: original width +20% (beam scale is keyed, so edit the mesh)
    b.data.materials.clear(); b.data.materials.append(core)
    for v in b.data.vertices: v.co.x *= 0.3; v.co.y *= 0.3           # core: thin white-hot line
    for o in (b, sheath): o.visible_shadow = False
print("FX_BEAMS", len(beams))

# ---- final hit: fireball + debris at the last beam's impact; camera shake on the shot that sees it
last = max(beams, key=lambda o: int(o.name.split("_")[1]), default=None)
f0 = None
if last:
    fc = [f for f in H.fcurves_of(last) if f.data_path == "hide_render"]
    on = [int(k.co[0]) for k in fc[0].keyframe_points if k.co[1] < 0.5] if fc else []
    if on: f0 = on[0] + 2
if f0:
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=32, ring_count=16); fb = bpy.context.object; fb.name = "fireball"
    fb.parent = blu; fb.matrix_parent_inverse = Matrix.Identity(4); fb.location = hits[2].location
    fb.data.materials.append(H.smoke_mat("fireball_mat", density=5.0, fire=20.0))
    for f, s in [(f0 - 1, 0.001), (f0, 0.05), (f0 + 6, 0.14), (f0 + 20, 0.22)]:
        fb.scale = (s, s, s); fb.keyframe_insert("scale", frame=f)
    fl = bpy.data.lights.new("impact_flash", "POINT"); fl.color = (1.0, 0.6, 0.25); fl.shadow_soft_size = 0.5
    flo = bpy.data.objects.new("impact_flash", fl); sc.collection.objects.link(flo); flo.parent = blu; flo.matrix_parent_inverse = Matrix.Identity(4)
    flo.location = hits[2].location; s_b = max(sc.objects["blue"].dimensions)
    for f, e in [(f0 - 1, 0), (f0, 4e5 * s_b * s_b / 900), (f0 + 4, 1.5e5 * s_b * s_b / 900), (f0 + 18, 0)]:
        fl.energy = e; fl.keyframe_insert("energy", frame=f)
    for d in range(40):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rnd.uniform(0.004, 0.012))
        for v in bm.verts: v.co *= 1 + rnd.uniform(-0.4, 0.4)
        db = H.new_obj(f"debris{d}", bm); db.data.materials.append(dark); db.parent = blu; db.matrix_parent_inverse = Matrix.Identity(4)
        start = Vector(hits[2].location); vel = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized() * rnd.uniform(0.01, 0.03)
        db.location = start; db.scale = (0, 0, 0); db.keyframe_insert("location", frame=f0 - 1); db.keyframe_insert("scale", frame=f0 - 1)
        db.scale = (1, 1, 1); db.keyframe_insert("scale", frame=f0)
        db.location = start + vel * 30; db.rotation_euler = (rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.uniform(0, 6))
        db.keyframe_insert("location", frame=f0 + 30); db.keyframe_insert("rotation_euler", frame=f0 + 30)
    marks = sorted([m for m in sc.timeline_markers if m.camera and m.frame <= f0], key=lambda m: m.frame)
    cam = marks[-1].camera if marks else sc.camera
    if not [f for f in H.fcurves_of(cam) if f.data_path.startswith("rotation_")]:
        cam.keyframe_insert("rotation_euler", frame=sc.frame_start)
    for fcu in [f for f in H.fcurves_of(cam) if f.data_path.startswith("rotation_")]:
        nz = fcu.modifiers.new("NOISE"); nz.scale = 2.0; nz.strength = 0.015; nz.phase = rnd.uniform(0, 100)
        nz.use_restricted_range = True; nz.frame_start = f0; nz.frame_end = f0 + 24; nz.blend_in = 1; nz.blend_out = 16
    print("FX_FINAL_HIT", f0, "shake on", cam.name)

# ---- compositor: Fog Glow on everything above a threshold (beams, engines, embers, fireball)
try:
    ng = bpy.data.node_groups.new("fx_comp", "CompositorNodeTree")
    if hasattr(sc, "compositing_node_group"): sc.compositing_node_group = ng
    else: sc.use_nodes = True; ng = sc.node_tree; ng.nodes.clear()
    rl = ng.nodes.new("CompositorNodeRLayers"); gl = ng.nodes.new("CompositorNodeGlare")
    def setv(node, key, val):
        if key in node.inputs: node.inputs[key].default_value = val
        else:
            attr = {"Type": "glare_type", "Quality": "quality", "Threshold": "threshold", "Size": "size", "Strength": "mix"}[key]
            setattr(node, attr, val if key != "Strength" else val - 1)
    setv(gl, "Type", "Fog Glow" if "Type" in gl.inputs else "FOG_GLOW"); setv(gl, "Quality", "High" if "Quality" in gl.inputs else "HIGH")
    setv(gl, "Threshold", 1.0); setv(gl, "Strength", 0.6)
    if "Size" in gl.inputs: gl.inputs["Size"].default_value = 0.6
    link(ng, rl.outputs["Image"], gl.inputs["Image"])
    if hasattr(sc, "compositing_node_group"):
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        go_ = ng.nodes.new("NodeGroupOutput"); link(ng, gl.outputs["Image"], go_.inputs[0])
    else:
        co = ng.nodes.new("CompositorNodeComposite"); link(ng, gl.outputs["Image"], co.inputs["Image"])
    print("FX_GLARE ok")
except Exception as ex:
    print("FX_GLARE failed:", ex)

H.render_setup(argv)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "fx.blend")); print("FX_SAVED", os.path.join(OUT, "fx.blend"))
H.render_out(argv, OUT, "fx")
