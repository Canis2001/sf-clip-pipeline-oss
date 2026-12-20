# 工程④ エフェクト: マージ済みシーン(merged.blend)に、損傷(焦げ・破孔・残り火)、煙と炎、火花、ビーム発光、
# 最終命中の火球と破片、命中カットの手ぶれ、発光のにじみ(Glare)を付ける。
# usage: blender -b <merged.blend> -P effects.py -- <out_dir> [--still F | --frames a b] [--res W H] [--samples N] [--device OPTIX]
import bpy, bmesh, sys, os, math, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import hero_lib as H
from mathutils import Vector, Matrix

argv = H.args(); OUT = os.path.abspath(argv[0]); os.makedirs(OUT, exist_ok=True)
sc = H.scene(); link = H.link; rnd = random.Random(11)
# effect knobs: assets/fx_presets.json, preset chosen with --fx-preset (default "default"); missing keys fall back to default
import json
_pj = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "fx_presets.json"), encoding="utf-8"))
_pn = H.opt(argv, "--fx-preset", 1, "default"); FX = {k: dict(v) for k, v in _pj["default"].items() if not k.startswith("_")}
for k, v in _pj.get(_pn, {}).items():
    if not k.startswith("_"): FX[k].update(v)
sc["fx_preset"] = _pn; print("FX_PRESET", _pn)
def _victim():
    """The ship the last beam of the scene ends on (the one that takes the final hit). The storyboard decides who
    blows up (a yellow destroyer in one cut, a blue cruiser in another); nothing here assumes a side.
    --victim <actor> overrides."""
    v = H.opt(argv, "--victim", 1, None)
    if v:
        return v
    cands = [o for o in sc.objects if o.get("_", 0) == 0 and sc.objects.get(o.name + "_hero") is not None]
    bs = [o for o in sc.objects if o.name.startswith("beam_") and o.type == "MESH" and not o.name.endswith("_sheath")]
    if not bs or not cands:
        return "blue"
    lb = max(bs, key=lambda o: int(o.name.split("_")[1]))
    fc = [f for f in H.fcurves_of(lb) if f.data_path == "hide_render"]
    on = [int(k.co[0]) for k in fc[0].keyframe_points if k.co[1] < 0.5] if fc else []
    if on:
        sc.frame_set(on[0])
    end = lb.matrix_world @ Vector((0, 0, 0.5))
    return min(cands, key=lambda o: (o.matrix_world.translation - end).length).name
VIC = _victim(); print("FX_VICTIM", VIC)
blu = sc.objects[VIC + "_hero"]; dark = bpy.data.materials.get("gunmetal") or next((m for m in bpy.data.materials if m.name.lower().startswith(("gunmetal", "mat_gunmetal", "dark"))), None) \
    or next((m for m in bpy.data.materials if "gun" in m.name.lower() or "metal" in m.name.lower()), None)
if dark is None:  # a ship modelled elsewhere names its materials its own way
    dark = bpy.data.materials.new("gunmetal"); dark.diffuse_color = (0.03, 0.035, 0.04, 1)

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
core = H.emission("beam_core", tuple(FX["beam"]["core_color"]), FX["beam"]["core_strength"])
gm, gnt = H.mat("beam_sheath"); G = gnt.nodes
go = G.new("ShaderNodeOutputMaterial"); lw = G.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5
inv = G.new("ShaderNodeMath"); inv.operation = "POWER"; inv.inputs[1].default_value = 2.5; link(gnt, lw.outputs["Facing"], inv.inputs[0])
one = G.new("ShaderNodeMath"); one.operation = "SUBTRACT"; one.inputs[0].default_value = 1; link(gnt, inv.outputs[0], one.inputs[1])
ge = G.new("ShaderNodeEmission"); ge.inputs["Color"].default_value = (*FX["beam"]["sheath_color"], 1); ge.inputs["Strength"].default_value = FX["beam"]["sheath_strength"]
tr = G.new("ShaderNodeBsdfTransparent"); mx = G.new("ShaderNodeMixShader")
link(gnt, one.outputs[0], mx.inputs["Fac"]); link(gnt, tr.outputs["BSDF"], mx.inputs[1]); link(gnt, ge.outputs["Emission"], mx.inputs[2])
link(gnt, mx.outputs["Shader"], go.inputs["Surface"])
if hasattr(gm, "surface_render_method"): gm.surface_render_method = "BLENDED"   # EEVEE Next: see-through glow, not a solid tube
elif hasattr(gm, "blend_method"): gm.blend_method = "BLEND"
beams = [o for o in sc.objects if o.name.startswith("beam_") and o.type == "MESH"]
for b in beams:
    sheath = b.copy(); sheath.data = b.data.copy(); sheath.name = b.name + "_sheath"; sc.collection.objects.link(sheath)
    sheath.animation_data_clear(); sheath.parent = b; sheath.matrix_parent_inverse = Matrix.Identity(4)
    sheath.location = (0, 0, 0); sheath.rotation_mode = "QUATERNION"; sheath.rotation_quaternion = (1, 0, 0, 0); sheath.scale = (1, 1, 1)
    sheath.data.materials.clear(); sheath.data.materials.append(gm)
    for v in sheath.data.vertices: v.co.x *= FX["beam"]["sheath_width"]; v.co.y *= FX["beam"]["sheath_width"]      # sheath: original width +20% (beam scale is keyed, so edit the mesh)
    b.data.materials.clear(); b.data.materials.append(core)
    for v in b.data.vertices: v.co.x *= FX["beam"]["core_width"]; v.co.y *= FX["beam"]["core_width"]           # core: thin white-hot line
    for o in (b, sheath): o.visible_shadow = False
    # the sheath is parented (follows the beam) but hide_render does not inherit: copy the beam's on/off keys
    for fc in [f for f in H.fcurves_of(b) if f.data_path == "hide_render"]:
        for kp in fc.keyframe_points:
            sheath.hide_render = kp.co[1] > 0.5; sheath.keyframe_insert("hide_render", frame=int(kp.co[0]))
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
    fb.data.materials.append(H.smoke_mat("fireball_mat", density=FX["explosion"]["density"], fire=FX["explosion"]["fire"]))
    for f, s in [(f0 + int(df), s) for df, s in FX["explosion"]["scale_keys"]]:   # blast, then a small fire keeps burning
        fb.scale = (s, s, s); fb.keyframe_insert("scale", frame=f)
    # the blast turns into dark smoke that keeps the ship hidden, and smaller secondary blasts pop around it
    _bl = FX["explosion"].get("smoke_keys", [[8, 0.04], [20, 0.36], [50, 0.5], [90, 0.46]])
    # a cluster of puffs of different sizes and timing (one sphere reads as a flat disc in the cel look)
    for k3, (off, sz, dl) in enumerate([((0, 0, 0.04), 0.8, 0), ((0.42, -0.2, 0.16), 0.55, 3), ((-0.4, 0.3, 0.05), 0.6, 5),
                                         ((0.1, 0.52, -0.12), 0.45, 8), ((-0.22, -0.5, 0.2), 0.5, 10)]):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=32, ring_count=16); sb_ = bpy.context.object; sb_.name = f"smoke_blast{k3}"
        sb_.parent = blu; sb_.matrix_parent_inverse = Matrix.Identity(4); sb_.location = Vector(hits[2].location) + Vector(off)
        sb_.data.materials.append(H.smoke_mat(f"smoke_blast_mat{k3}", density=FX["explosion"]["density"], fire=0.0))
        sb_.hide_render = True; sb_.keyframe_insert("hide_render", frame=sc.frame_start)
        sb_.hide_render = False; sb_.keyframe_insert("hide_render", frame=f0 + int(_bl[0][0]) + dl)
        for df, s in _bl:
            sb_.scale = (s * sz, s * sz, s * sz); sb_.keyframe_insert("scale", frame=f0 + int(df) + dl)
    for k2, (df, off, s2) in enumerate(FX["explosion"].get("secondary", [[5, [0.18, -0.2, 0.05], 0.16], [11, [-0.15, 0.25, 0.0], 0.13], [18, [0.05, -0.35, -0.04], 0.11]])):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=24, ring_count=12); f2 = bpy.context.object; f2.name = f"fireball_{k2}"
        f2.parent = blu; f2.matrix_parent_inverse = Matrix.Identity(4); f2.location = Vector(hits[2].location) + Vector(off)
        f2.data.materials.append(H.smoke_mat(f"fireball_mat_{k2}", density=FX["explosion"]["density"], fire=FX["explosion"]["fire"]))
        for f, sc2 in [(f0 + df - 1, 0.001), (f0 + df, s2 * 0.4), (f0 + df + 4, s2), (f0 + df + 14, s2 * 0.6), (f0 + df + 26, 0.001)]:
            f2.scale = (sc2, sc2, sc2); f2.keyframe_insert("scale", frame=f)
    fl = bpy.data.lights.new("impact_flash", "POINT"); fl.color = tuple(FX["explosion"]["flash_color"]); fl.shadow_soft_size = 0.5
    flo = bpy.data.objects.new("impact_flash", fl); sc.collection.objects.link(flo); flo.parent = blu; flo.matrix_parent_inverse = Matrix.Identity(4)
    flo.location = hits[2].location; s_b = max(sc.objects[VIC].dimensions)
    _fe = FX["explosion"]["flash_energy"]; _ff = int(FX["explosion"]["flash_frames"])
    for f, e in [(f0 - 1, 0), (f0, _fe * s_b * s_b / 900), (f0 + max(2, _ff // 4), 0.375 * _fe * s_b * s_b / 900), (f0 + _ff, 0)]:
        fl.energy = e; fl.keyframe_insert("energy", frame=f)
    for d in range(int(FX["debris"]["count"])):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rnd.uniform(*FX["debris"]["size"]))
        for v in bm.verts: v.co *= 1 + rnd.uniform(-0.4, 0.4)
        db = H.new_obj(f"debris{d}", bm); db.data.materials.append(dark); db.parent = blu; db.matrix_parent_inverse = Matrix.Identity(4)
        start = Vector(hits[2].location); vel = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized() * rnd.uniform(*FX["debris"]["speed"])
        db.location = start; db.scale = (0, 0, 0); db.keyframe_insert("location", frame=f0 - 1); db.keyframe_insert("scale", frame=f0 - 1)
        db.scale = (1, 1, 1); db.keyframe_insert("scale", frame=f0)
        _dfr = int(FX["debris"]["frames"]); db.location = start + vel * _dfr; db.rotation_euler = (rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.uniform(0, 6))
        db.keyframe_insert("location", frame=f0 + _dfr); db.keyframe_insert("rotation_euler", frame=f0 + _dfr)
    marks = sorted([m for m in sc.timeline_markers if m.camera and m.frame <= f0], key=lambda m: m.frame)
    cam = marks[-1].camera if marks else sc.camera
    if not [f for f in H.fcurves_of(cam) if f.data_path.startswith("rotation_")]:
        cam.keyframe_insert("rotation_euler", frame=sc.frame_start)
    for fcu in [f for f in H.fcurves_of(cam) if f.data_path.startswith("rotation_")]:
        # the jolt is a share of what the lens sees, not a fixed angle: 0.015 rad on a 215 mm lens (9.6 deg of view)
        # threw every ship 50-80 px per frame for a second (S1, 2026-12-20: "the ships are trembling").
        # Also slower (scale 5 frames) so it reads as an impact, not a vibration.
        fov = 2 * math.atan(cam.data.sensor_width / (2 * max(cam.data.lens, 1.0)))
        nz = fcu.modifiers.new("NOISE"); nz.scale = 5.0; nz.strength = FX["shake"].get("fov_frac", 0.006) * fov; nz.phase = rnd.uniform(0, 100)
        nz.use_restricted_range = True; nz.frame_start = f0; nz.frame_end = f0 + int(FX["shake"]["frames"]); nz.blend_in = 1; nz.blend_out = 16
    print("FX_FINAL_HIT", f0, "shake on", cam.name)

# ---- shield: a hex-cell energy shell around the blue ship. Flashes where beams hit, then shatters at the final hit;
#      after that the ship flees trailing debris and sparks that stay behind in world space.
shield_fx = "--shield" in argv  # the benchmark reference has no shields; ask for one with --shield
if shield_fx:
    sm_, snt = H.mat("shield"); S = snt.nodes
    so = S.new("ShaderNodeOutputMaterial"); tc = S.new("ShaderNodeTexCoord")
    vo = S.new("ShaderNodeTexVoronoi"); vo.feature = "DISTANCE_TO_EDGE"; vo.inputs["Scale"].default_value = FX["shield"]["cell_scale"]
    link(snt, tc.outputs["Object"], vo.inputs["Vector"])
    edge = S.new("ShaderNodeMapRange"); edge.inputs["From Min"].default_value = FX["shield"]["edge"]; edge.inputs["From Max"].default_value = 0.0
    link(snt, vo.outputs["Distance"], edge.inputs["Value"])
    fr = S.new("ShaderNodeLayerWeight"); fr.inputs["Blend"].default_value = 0.35
    rim = S.new("ShaderNodeMath"); rim.operation = "MULTIPLY_ADD"; rim.inputs[2].default_value = FX["shield"].get("fill", 0.15)   # glow inside the cells (0 = only the cell edges)
    link(snt, edge.outputs["Result"], rim.inputs[0]); link(snt, fr.outputs["Facing"], rim.inputs[1])
    amt = S.new("ShaderNodeValue"); amt.name = "flash"; amt.outputs[0].default_value = 0.0     # keyed below
    tot = S.new("ShaderNodeMath"); tot.operation = "MULTIPLY"; link(snt, rim.outputs[0], tot.inputs[0]); link(snt, amt.outputs[0], tot.inputs[1])
    se = S.new("ShaderNodeEmission"); se.inputs["Color"].default_value = (*FX["shield"]["color"], 1)
    sstr = S.new("ShaderNodeMath"); sstr.operation = "MULTIPLY"; sstr.inputs[1].default_value = FX["shield"]["strength"]; link(snt, tot.outputs[0], sstr.inputs[0])
    link(snt, sstr.outputs[0], se.inputs["Strength"])
    st_ = S.new("ShaderNodeBsdfTransparent"); mx_ = S.new("ShaderNodeMixShader"); cl = S.new("ShaderNodeClamp")
    link(snt, tot.outputs[0], cl.inputs["Value"]); link(snt, cl.outputs[0], mx_.inputs["Fac"])
    link(snt, st_.outputs["BSDF"], mx_.inputs[1]); link(snt, se.outputs["Emission"], mx_.inputs[2]); link(snt, mx_.outputs["Shader"], so.inputs["Surface"])
    R = Vector(FX["shield"]["radii"])                                  # ellipsoid radii in the unit ship model
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1); sh = bpy.context.object; sh.name = "shield"
    sh.parent = blu; sh.matrix_parent_inverse = Matrix.Identity(4); sh.location = (0, 0, 0); sh.scale = R
    for p in sh.data.polygons: p.use_smooth = True
    sh.data.materials.append(sm_); sh.visible_shadow = False
    # flash at every beam that reaches the blue ship (beam on-frames), stronger as the shield weakens
    hit_frames = []
    for b in beams:
        fc = [f for f in H.fcurves_of(b) if f.data_path == "hide_render"]
        on = [int(k.co[0]) for k in fc[0].keyframe_points if k.co[1] < 0.5] if fc else []
        if on: hit_frames.append(on[0] + 1)
    hit_frames = sorted(hit_frames)
    # damage appears only once the shield has let a hit through: smoke/breach k after the 2nd, 4th, last hit
    appear = [hit_frames[min(1, len(hit_frames) - 1)], hit_frames[min(3, len(hit_frames) - 1)], (f0 or hit_frames[-1])] if hit_frames else []
    for k, fa in enumerate(appear):
        for nm in (f"smoke{k}", f"breach_hole{k}", f"breach_glow{k}"):
            ob = sc.objects.get(nm)
            if not ob: continue
            ob.hide_render = True; ob.keyframe_insert("hide_render", frame=sc.frame_start)
            ob.hide_render = False; ob.keyframe_insert("hide_render", frame=fa)
            if nm.startswith("smoke"):
                s1 = tuple(ob.scale); ob.scale = (s1[0] * 0.05, s1[1] * 0.05, s1[2] * 0.05); ob.keyframe_insert("scale", frame=fa)
                ob.scale = s1; ob.keyframe_insert("scale", frame=fa + 12)
    print("FX_DAMAGE_APPEARS", appear)
    # state assets (build_from_spec.py): intact -> damaged at the 2nd hit -> wreck at the final hit, cut on the flash frame.
    # No destruction is simulated; the swap is hidden by the hit flash, and the same assets serve every scene.
    st_d, st_w = sc.objects.get(VIC + "_hero_damaged"), sc.objects.get(VIC + "_hero_wreck")
    if st_d and st_w and appear:
        for o in (st_d, st_w):
            for slot in o.material_slots:
                if slot.material and slot.material.name.startswith("paint_blue"): slot.material = scorched
        plan = [(blu, sc.frame_start, appear[0]), (st_d, appear[0], f0 or 10**6), (st_w, f0 or 10**6, None)]
        for o, a, b in plan:
            o.hide_render = a != sc.frame_start; o.keyframe_insert("hide_render", frame=sc.frame_start)
            if a != sc.frame_start: o.hide_render = False; o.keyframe_insert("hide_render", frame=a)
            if b: o.hide_render = True; o.keyframe_insert("hide_render", frame=b)
        # detached parts: hidden until the final hit, then spin away from the wreck
        for k, d in enumerate([o for o in sc.objects if o.name.startswith(VIC + "_hero_wd_")]):
            if not f0: d.hide_render = True; continue
            d.hide_render = True; d.keyframe_insert("hide_render", frame=sc.frame_start)
            d.hide_render = False; d.keyframe_insert("hide_render", frame=f0)
            p0 = Vector(d.location); out_dir = (p0.normalized() if p0.length > 1e-6 else Vector((1, 0, 0))) + Vector((0, -0.4, 0.3))
            d.keyframe_insert("location", frame=f0); d.keyframe_insert("rotation_euler", frame=f0)
            d.location = p0 + out_dir * max(sc.objects[VIC].dimensions) * FX["debris"]["detached_reach"]
            d.rotation_euler = (rnd.uniform(3, 7), rnd.uniform(2, 5), rnd.uniform(4, 8)); d.keyframe_insert("location", frame=f0 + int(FX["debris"]["detached_frames"])); d.keyframe_insert("rotation_euler", frame=f0 + int(FX["debris"]["detached_frames"]))
        print("FX_STATE_SWAP", {o.name: (a, b) for o, a, b in plan})
    def key_flash(f, v):
        amt.outputs[0].default_value = v; amt.outputs[0].keyframe_insert("default_value", frame=f)
    key_flash(sc.frame_start, 0.0)   # invisible until hit
    for i, hf in enumerate(hit_frames[:-1] if f0 else hit_frames):
        peak = FX["shield"]["flash_first"] + (FX["shield"]["flash_last"] - FX["shield"]["flash_first"]) * i / max(len(hit_frames) - 1, 1)
        key_flash(hf - 1, 0.0); key_flash(hf, peak); key_flash(hf + int(FX["shield"]["flash_frames"]), 0.0)
    if f0:  # final hit: overload flash, then the shell is gone and its shards fly out and fade
        key_flash(f0 - 2, 0.0); key_flash(f0 - 1, FX["shield"]["overload"])
        sh.hide_render = False; sh.keyframe_insert("hide_render", frame=f0 - 1)
        sh.hide_render = True; sh.keyframe_insert("hide_render", frame=f0)
        shard_m = sm_.copy(); shard_m.name = "shield_shard"; shard_m.node_tree.animation_data_clear()   # a copy shares the action; give the shards their own
        sv = shard_m.node_tree.nodes["flash"].outputs[0]
        _sf = int(FX["shield"]["shard_frames"]); _sg = FX["shield"]["shard_glow"]
        for f, v in [(f0 - 1, 0.0), (f0, _sg), (f0 + max(4, _sf // 3), 0.3 * _sg), (f0 + _sf, 0.0)]:
            sv.default_value = v; sv.keyframe_insert("default_value", frame=f)
        for k in range(int(FX["shield"]["shards"])):
            d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
            p = Vector((d.x * R.x, d.y * R.y, d.z * R.z)); s = rnd.uniform(*FX["shield"]["shard_size"])
            bm = bmesh.new(); vs = [bm.verts.new((s * math.cos(a + rnd.uniform(-0.3, 0.3)), s * math.sin(a), 0)) for a in (0, 2.1, 4.2)]
            bm.faces.new(vs); shard = H.new_obj(f"shield_shard{k}", bm); shard.data.materials.append(shard_m)
            shard.parent = blu; shard.matrix_parent_inverse = Matrix.Identity(4); shard.visible_shadow = False
            shard.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
            shard.location = p; shard.scale = (0, 0, 0)
            for path in ("location", "scale", "rotation_euler"): shard.keyframe_insert(path, frame=f0 - 1)
            shard.scale = (1, 1, 1); shard.keyframe_insert("scale", frame=f0)
            shard.location = p + d * rnd.uniform(*FX["shield"]["shard_reach"]); shard.rotation_euler = (rnd.uniform(0, 9), rnd.uniform(0, 9), rnd.uniform(0, 9))
            shard.keyframe_insert("location", frame=f0 + _sf); shard.keyframe_insert("rotation_euler", frame=f0 + _sf)
        # trailing debris + sparks while fleeing: emitted at the wound, left behind in world space
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.03); em_ = bpy.context.object; em_.name = "wound_emitter"
        em_.parent = blu; em_.matrix_parent_inverse = Matrix.Identity(4); em_.location = hits[2].location; em_.show_instancer_for_render = False
        sz = max(sc.objects[VIC].dimensions)
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.012 * sz)
        for v in bm.verts: v.co *= 1 + rnd.uniform(-0.45, 0.45)
        tpl = H.new_obj("debris_tpl", bm); tpl.data.materials.append(dark); tpl.location = (0, 0, -99999)
        for name, inst, count, speed, life, size in (("trail_debris", tpl, int(FX["trail"]["debris"]), FX["trail"]["debris_speed"], int(FX["trail"]["debris_life"]), 1.0), ("trail_sparks", spark, int(FX["trail"]["sparks"]), 1.0, int(FX["trail"]["spark_life"]), 0.6 * sz)):
            ps = em_.modifiers.new(name, "PARTICLE_SYSTEM").particle_system; st = ps.settings
            st.count = count; st.frame_start = f0; st.frame_end = sc.frame_end; st.lifetime = life; st.lifetime_random = 0.5
            st.normal_factor = speed * sz; st.factor_random = speed * sz
            st.effector_weights.gravity = 0.0; st.render_type = "OBJECT"; st.instance_object = inst
            st.particle_size = size; st.size_random = 0.7; st.use_rotations = True; st.angular_velocity_mode = "RAND"; st.angular_velocity_factor = 3
    print("FX_SHIELD hits", hit_frames, "break", f0)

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
