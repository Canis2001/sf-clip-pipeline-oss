# 工程③ マージ: 工程②の動き(stage1_blocking.blend)に、工程①のモデル(models.blend)を載せ、惑星・宇宙・ライトを本番化する。
# エフェクト(損傷・煙・ビーム発光・爆発)はまだ付けない = 工程④。
# usage: blender -b <stage1_blocking.blend> -P merge.py -- <models.blend> <out_dir> [--still F] [--res W H] [--samples N] [--device OPTIX]
import bpy, sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import hero_lib as H
from mathutils import Vector, Matrix

argv = H.args(); MODELS = os.path.abspath(argv[0]); OUT = os.path.abspath(argv[1]); os.makedirs(OUT, exist_ok=True)
sc = H.scene(); link = H.link

for o in list(sc.objects):  # blocking star balls -> stars come from the world shader
    if o.name.startswith("Icosphere"): bpy.data.objects.remove(o, do_unlink=True)

# ---- detailed ship assets (assets/ships/<fac>_ship_asset.blend, SPEC_ships.md): metres, +Z up, bow +Y, 140 m long.
# The whole hull (+ pods, antennas, greebles: ~900 small meshes with bevels) is baked into ONE mesh so the ink shell, the cull
# (by name prefix) and the camera framing see a single ship; turrets stay collection instances of TURRET_ASSET.
# --no-ship-asset keeps the old models.blend hulls.
SHIPDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "ships")
USE_ASSET = "--no-ship-asset" not in argv
ASSET_LEN = 140.0
import bmesh, re
def _build_asset(fac):
    path = os.path.join(SHIPDIR, f"{fac}_ship_asset.blend")
    if not (USE_ASSET and os.path.isfile(path)): return None
    with bpy.data.libraries.load(path, link=False) as (s_, d_):
        d_.objects = list(s_.objects); d_.collections = ["TURRET_ASSET", "DAMAGE_PARTS"]
    objs = [o for o in d_.objects if o]
    root = next((o for o in objs if o.name.startswith(fac.upper() + "_SHIP_ROOT")), None)
    if root is None: return None
    tcoll = next((c for c in d_.collections if c and c.name.startswith("TURRET_ASSET")), None)
    dmg = next((c for c in d_.collections if c and c.name.startswith("DAMAGE_PARTS")), None)
    skip = set(tcoll.objects) | (set(dmg.objects) if dmg else set())
    # the asset's own beams / muzzle flashes / preview lights / camera are not used (the pipeline draws beams itself)
    drop = [o for o in objs if o.type in ("LIGHT", "CAMERA") or o.name.startswith(("beam", "beamhalo"))]
    objs = [o for o in objs if o not in drop]
    for o in drop: bpy.data.objects.remove(o, do_unlink=True)
    def _under_root(o):
        while o.parent:
            o = o.parent
            if o == root: return True
        return False
    parts = [o for o in objs if o.type == "MESH" and o not in skip and _under_root(o)]
    insts = [o for o in objs if o.type == "EMPTY" and o.instance_type == "COLLECTION" and o not in skip and o.parent == root]
    for o in insts: o["_base"] = re.sub(r"\.\d{3}$", "", o.name)
    tmp = bpy.data.collections.new("_asset_tmp"); sc.collection.children.link(tmp)
    for o in parts + [root]: tmp.objects.link(o)
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new(); mats = []
    for o in parts:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg); me.transform(root.matrix_world.inverted() @ o.matrix_world)
        remap = []
        for sl in o.material_slots:
            if sl.material not in mats: mats.append(sl.material)
            remap.append(mats.index(sl.material) if sl.material else 0)
        n0 = len(bm.faces); bm.from_mesh(me); bm.faces.ensure_lookup_table()
        for f in bm.faces[n0:]: f.material_index = remap[f.material_index] if f.material_index < len(remap) else 0
        # outward normals per part (the inverted-hull ink shell and back-face culling both rely on them; mirrored parts and some
        # primitives of the asset come out inside-out). Each part is its own island, so this orients every closed part on its own.
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces[n0:]))
        bpy.data.meshes.remove(me)
    hull = bpy.data.meshes.new(f"{fac}_ship_asset_mesh"); bm.to_mesh(hull); bm.free()
    for m in mats: hull.materials.append(m)
    cc = Vector((0, 0, 0))   # centre of the main hull block, asset metres (the whole mesh's centre is skewed by masts and pods)
    core = next((o for o in parts if o.name in ("Y_hull", "B_hull")), None)
    if core:
        P = [root.matrix_world.inverted() @ core.matrix_world @ Vector(b) for b in core.bound_box]
        cc = Vector(((min(p[i] for p in P) + max(p[i] for p in P)) / 2) for i in range(3))
    for o in parts: bpy.data.objects.remove(o, do_unlink=True)
    tmp.objects.unlink(root); sc.collection.children.unlink(tmp); bpy.data.collections.remove(tmp)
    print("SHIP_ASSET", fac, "parts", len(parts), "polys", len(hull.polygons), "mats", len(mats), "turret instances", [o.name for o in insts], "hull centre", tuple(round(v, 2) for v in cc))
    return {"fac": fac, "root": root, "mesh": hull, "insts": insts, "tcoll": tcoll, "centre": cc, "used": 0}
ASSET = {}
def _asset(fac):
    if fac not in ASSET: ASSET[fac] = _build_asset(fac)
    return ASSET[fac]
def _ink_mat():
    m = bpy.data.materials.get("ink_hull")
    if m is None:   # same material anime_look.py makes for --ink hull (it reuses an existing one of that name)
        m, nt = H.mat("ink_hull"); N = nt.nodes; o = N.new("ShaderNodeOutputMaterial"); e = N.new("ShaderNodeEmission")
        srgb = lambda c: tuple(((v / 255) / 12.92) if v / 255 <= 0.04045 else (((v / 255) + 0.055) / 1.055) ** 2.4 for v in c)
        e.inputs["Color"].default_value = (*srgb((22, 17, 15)), 1); link(nt, e.outputs[0], o.inputs["Surface"])
        m.use_backface_culling = True
        try: m.use_backface_culling_shadow = True
        except AttributeError: pass
    return m
def _ink_shell(hull, k, root, name):
    """Outline for the cel render. anime_look.py (--ink hull) wraps every *_hero* mesh in an inverted-hull shell whose thickness is a fixed
    fraction of the model (~1.3 m on a 256 m ship): fine from afar, a wall of black on a deck seen from 20 m (cut 3). It also re-materials
    every slot of a *_hero* object (its ink slot would turn into a glowing toon material), so the shell is built here as a separate
    object (flipped faces, ink material, Displace along the normals) whose thickness follows the camera distance (constant screen-space
    line, capped at the old 1.3 m). The hull gets a no-op modifier called 'ink_hull' so anime_look leaves it alone."""
    if not sc.camera: return
    hull.modifiers.new("ink_hull", "DISPLACE").strength = 0.0
    A = ASSET[name]
    if "ink_mesh" not in A:
        sh = A["mesh"].copy(); sh.name = A["mesh"].name + "_ink"
        bm2 = bmesh.new(); bm2.from_mesh(sh); bmesh.ops.reverse_faces(bm2, faces=list(bm2.faces))
        for f in bm2.faces: f.material_index = 0
        bm2.to_mesh(sh); bm2.free(); sh.materials.clear(); sh.materials.append(_ink_mat()); A["ink_mesh"] = sh
    ob = bpy.data.objects.new(hull.name.replace("_hero_", "_ink_"), A["ink_mesh"])
    icol = bpy.data.collections.get("ASSET_INK") or bpy.data.collections.new("ASSET_INK")
    if icol.name not in sc.collection.children: sc.collection.children.link(icol)
    icol.objects.link(ob); ob.parent = root; ob.matrix_parent_inverse = Matrix.Identity(4)
    dm = ob.modifiers.new("ink_shell", "DISPLACE"); dm.direction = "NORMAL"; dm.mid_level = 0.0; dm.strength = -0.0045 * 160
    fc = dm.driver_add("strength"); d = fc.driver; d.type = "SCRIPTED"
    v = d.variables.new(); v.name = "d"; v.type = "LOC_DIFF"; v.targets[0].id = ob; v.targets[1].id = sc.camera
    d.expression = f"-max(0.04, min(1.3, d * 0.0016)) / {k:.6f}"
def _place_asset(fac, proxy, old_hero, rootname, hullname):
    """Asset ROOT parented to the proxy (no rotation: bow +Y like the old hull), scaled ship_size/140 and moved so the asset's
    hull block centre lands where the old hull's bounding-box centre was (proxy space)."""
    A = _asset(fac); s = max(proxy.dimensions); k = s / ASSET_LEN
    first = A["used"] == 0; A["used"] += 1
    root = A["root"] if first else A["root"].copy()
    if not first: root.animation_data_clear()
    col.objects.link(root)
    root.name = rootname; root.parent = proxy; root.matrix_parent_inverse = Matrix.Identity(4); root.rotation_euler = (0, 0, 0); root.scale = (k, k, k)
    # default: the asset's own frame (= hero_lib frame, SPEC_ships.md) sits on the proxy origin. That is the frame the cut-3 camera,
    # the turret rig stations and the beam aim points were built in. --ship-align-old puts the hull block centre where the old
    # models.blend hull's bounding-box centre was (it sat ~0.13 L ahead of the proxy origin).
    root.location = (0, 0, 0)
    if "--ship-align-old" in argv and old_hero is not None:
        bb = [Vector(c) for c in old_hero.bound_box]
        oc = (Vector(sum(b[i] for b in bb) / 8 for i in range(3)) + Vector(old_hero.get("rest", (0, 0, 0)))) * s
        oc.x = 0.0; cc = Vector(A["centre"]); cc.x = 0.0
        root.location = oc - cc * k
    hull = bpy.data.objects.new(hullname, A["mesh"]); col.objects.link(hull); hull.parent = root; hull.matrix_parent_inverse = Matrix.Identity(4)
    inst = []
    for t in A["insts"]:
        c = t if first else t.copy()
        col.objects.link(c)
        c.parent = root; c.matrix_parent_inverse = Matrix.Identity(4); c.name = rootname + "_" + t["_base"]; inst.append(c)
    _ink_shell(hull, k, root, fac)
    print("SHIP_ASSET_PLACED", proxy.name, "k", round(k, 4), "root", tuple(round(v, 1) for v in root.location))
    return root, hull, inst

# ---- append the hero ships
with bpy.data.libraries.load(MODELS, link=False) as (src, dst):
    # each ship plus its state variants (<ship>_damaged / _wreck / _wd_<part>) from build_from_spec.py
    dst.objects = [n for n in src.objects if n in ("yellow_engine_glow", "blue_engine_glow") or n.startswith(("yellow_hero", "blue_hero"))]
col = bpy.data.collections.new("HERO_SHIPS"); sc.collection.children.link(col)
for ob in dst.objects: col.objects.link(ob)
ships = {o.name: o for o in dst.objects}
ABSENT = []
for nm in ("blue", "yellow"):  # a scene may hold only one hero (an opening or a closing shot): park a stand-in far away
    if nm not in sc.objects:
        bpy.ops.mesh.primitive_cube_add(size=200, location=(0, 0, -1.0e6)); ph_ = bpy.context.active_object; ph_.name = nm
        ABSENT.append(nm)
blue_proxy, yellow_proxy = sc.objects["blue"], sc.objects["yellow"]
SHIP_ROOTS = {}   # faction -> (asset root, hull object, turret instance empties) of the main proxy
for pre, proxy in (("yellow", yellow_proxy), ("blue", blue_proxy)):
    s = max(proxy.dimensions)
    for n in [n for n in ships if n.startswith(pre + "_")]:
        ob = ships[n]; ob.location = tuple(v * s for v in ob.get("rest", (0, 0, 0))); ob.parent = proxy; ob.matrix_parent_inverse = Matrix.Identity(4); ob.scale = (s, s, s)
    proxy.hide_render = True; proxy.display_type = "WIRE"
    proxy["hero_size"] = s
    if pre not in ABSENT and _asset(pre):
        # the old hull stays (hidden) because later steps look up <fac>_hero (hit points, victim choice); the detailed asset renders instead.
        # Its damaged / wreck / detached-part variants would pop the old hull back in at the hits, so they are dropped.
        for n in [n for n in ships if n.startswith(pre + "_hero_") and n != pre + "_hero"]:
            bpy.data.objects.remove(ships.pop(n), do_unlink=True)
        for n in [n for n in ships if n.startswith(pre + "_")]: ships[n].hide_render = True
        SHIP_ROOTS[pre] = _place_asset(pre, proxy, ships.get(pre + "_hero"), f"{pre}_SHIP_ROOT", f"{pre}_hero_asset")
# escorts and other extra ships in the shotlist (esc1, esc2, ...): a copy of the yellow hull at the proxy's size, same faction
import re
def _faction(name):  # yellow2 / blue_3 -> that side's hull; esc / wing / fighter -> the yellow side
    m = re.match(r"^(yellow|blue)[_\-]?\d+$", name.lower())
    return m.group(1) if m else ("yellow" if name.lower().startswith(("esc", "wing", "fighter")) else None)
for proxy in [o for o in sc.objects if o.type == "MESH" and _faction(o.name)]:
    s = max(proxy.dimensions)
    fac = _faction(proxy.name)
    if _asset(fac):
        _place_asset(fac, proxy, ships.get(f"{fac}_hero"), f"{proxy.name}_SHIP_ROOT", f"{proxy.name}_hero_asset")
        proxy.hide_render = True; proxy.display_type = "WIRE"
        continue
    for n in (f"{fac}_hero", f"{fac}_engine_glow"):
        if n in ships:
            c = ships[n].copy(); c.animation_data_clear(); col.objects.link(c); c.name = f"{proxy.name}_{n}"
            c.parent = proxy; c.matrix_parent_inverse = Matrix.Identity(4)
            c.location = tuple(v * s for v in ships[n].get("rest", (0, 0, 0))); c.scale = (s, s, s)
    proxy.hide_render = True; proxy.display_type = "WIRE"
for nm in ABSENT:  # its ship stays in the file (later steps look it up) but never renders
    for ob in [o for o in sc.objects if o.name.startswith(nm + "_")]: ob.hide_render = True
    sc.objects[nm]["absent"] = True
print("MERGED", "absent:", ABSENT, {n: tuple(round(v, 1) for v in o.matrix_world.translation) for n, o in ships.items()})

# ---- turret rig (assets/turret): the yellow flagship's fore main turret as a real articulated part (yaw / elevation /
# recoil), slewing to its target and recoiling on every shot. Only when the scene asks for it (scene property turret_rig).
_TUR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "turret", "turret_yellow_asset.blend")
_rig_on = "absent" not in sc.objects["yellow"] and sc.get("turret_rig", True) and any(b.get("shooter") == "yellow" for b in sc.objects if b.name.startswith("beam_"))
_AY = SHIP_ROOTS.get("yellow")
_fore = next((t for t in _AY[2] if t.name.endswith("_Y_t1")), None) if _AY else None
T = {}; root = None; root_loc = None
if _rig_on and _fore is not None and ASSET["yellow"]["tcoll"]:
    # the new yellow ship asset already carries its turrets (collection instances of TURRET_ASSET): make the FORE one real
    # (Make Instances Real) and animate its own turret_yaw / gun_pivot / recoil; the separate turret append below is skipped.
    tcol = bpy.data.collections.new("TURRET_YELLOW"); sc.collection.children.link(tcol)
    src_ = [o for o in ASSET["yellow"]["tcoll"].objects if o.type != "LIGHT"]
    cp = {o: o.copy() for o in src_}
    for o, c in cp.items():
        c.animation_data_clear(); tcol.objects.link(c)
        if o.parent in cp: c.parent = cp[o.parent]; c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
    T = {re.sub(r"\.\d{3}$", "", o.name): c for o, c in cp.items()}
    root = T.get("TURRET_ROOT")
    if root:
        root.parent = _fore.parent; root.matrix_parent_inverse = Matrix.Identity(4)
        root.location = _fore.location; root.rotation_euler = _fore.rotation_euler; root.scale = _fore.scale
        _fore.hide_render = True; _fore.hide_viewport = True
        root_loc = _fore.parent.matrix_basis @ _fore.location       # fore turret station in the yellow proxy's space
        print("TURRET_RIG asset-instance made real at", tuple(round(v, 1) for v in root_loc))
elif os.path.isfile(_TUR) and _rig_on:
    with bpy.data.libraries.load(_TUR, link=False) as (s_, d_):
        d_.objects = list(s_.objects)
    tcol = bpy.data.collections.new("TURRET_YELLOW"); sc.collection.children.link(tcol)
    for ob in d_.objects:
        if ob.type in ("LIGHT", "CAMERA"):
            continue
        ob.animation_data_clear(); tcol.objects.link(ob)
    T = {o.name: o for o in d_.objects if o}
    root = T.get("TURRET_ROOT")
    if root:
        s = yellow_proxy["hero_size"]
        root.parent = yellow_proxy; root.matrix_parent_inverse = Matrix.Identity(4)
        root.location = (0, 0.16 * s, 0.075 * s)       # the fore turret station of the yellow hull
        k_ = 0.05 * s / 7.0                              # asset house is 7 m wide; hull's turret house is 0.05 L
        root.scale = (k_, k_, k_)
        root_loc = Vector(root.location)
        print("TURRET_RIG separate turret asset, scale", round(k_, 4))
if root:
    for n_ in ("mpt-0.85", "mpt0.85"):                   # the asset's own beams/lights are not used here
        for c_ in list(T[n_].children) if n_ in T else []:
            bpy.data.objects.remove(c_, do_unlink=True)
    yaw, gun, rec = T.get("turret_yaw"), T.get("gun_pivot"), T.get("recoil")
    shots = sorted(b["fire_t"] for b in sc.objects if b.name.startswith("beam_") and b.get("shooter") == "yellow")
    tgt = next((b["target"] for b in sc.objects if b.name.startswith("beam_") and b.get("shooter") == "yellow"), None)
    tob = sc.objects.get(tgt) if tgt else None
    fps_ = sc.render.fps; prev_yaw = prev_pit = None
    for fr in range(sc.frame_start, sc.frame_end + 1):
        sc.frame_set(fr)
        if not (tob and yaw and gun):
            break
        d = yellow_proxy.matrix_world.inverted() @ tob.matrix_world.translation - root_loc
        want_yaw = math.atan2(-d.x, d.y); want_pit = math.atan2(d.z, math.hypot(d.x, d.y))
        if prev_yaw is None:
            prev_yaw, prev_pit = want_yaw, want_pit
        lim = math.radians(28) / fps_             # a heavy turret slews at ~28 deg/s, it does not snap
        dy = (want_yaw - prev_yaw + math.pi) % (2 * math.pi) - math.pi
        prev_yaw += max(-lim, min(lim, dy)); prev_pit += max(-lim, min(lim, want_pit - prev_pit))
        yaw.rotation_euler[2] = prev_yaw; yaw.keyframe_insert("rotation_euler", index=2, frame=fr)
        gun.rotation_euler[0] = prev_pit; gun.keyframe_insert("rotation_euler", index=0, frame=fr)
        if rec:
            age = min([(fr - 1) / fps_ - t0 for t0 in shots if (fr - 1) / fps_ >= t0] or [9])
            rec.location[1] = -0.9 * math.exp(-age * 9) * (1 if age < 0.8 else 0)   # a metre back, then returns
            rec.keyframe_insert("location", index=1, frame=fr)
    sc.frame_set(sc.frame_start)
    print("TURRET_RIG", len(shots), "shots")

# ---- planet: smooth + subdivided (no visible facets), banded surface, dark night side, thin atmosphere rim
pl = sc.objects.get("planet1")
if pl:
    for p in pl.data.polygons: p.use_smooth = True
    sd = pl.modifiers.new("subd", "SUBSURF"); sd.levels = sd.render_levels = 3
    m, nt = H.mat("planet"); N = nt.nodes; o = N.new("ShaderNodeOutputMaterial"); b = N.new("ShaderNodeBsdfPrincipled")
    tc = N.new("ShaderNodeTexCoord"); wv = N.new("ShaderNodeTexWave"); wv.inputs["Scale"].default_value = 2.2
    wv.inputs["Distortion"].default_value = 9; wv.inputs["Detail"].default_value = 8; link(nt, tc.outputs["Object"], wv.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 6; nz.inputs["Detail"].default_value = 12
    link(nt, tc.outputs["Object"], nz.inputs["Vector"])
    mixf = N.new("ShaderNodeMix"); mixf.inputs["Factor"].default_value = 0.35
    link(nt, wv.outputs["Fac"], mixf.inputs["A"]); link(nt, nz.outputs["Fac"], mixf.inputs["B"])
    cr = N.new("ShaderNodeValToRGB"); E = cr.color_ramp.elements
    E[0].position = 0.25; E[0].color = (0.015, 0.035, 0.09, 1); E[1].position = 0.8; E[1].color = (0.22, 0.32, 0.45, 1)
    e = E.new(0.55); e.color = (0.07, 0.13, 0.22, 1)
    link(nt, mixf.outputs["Result"], cr.inputs["Fac"]); link(nt, cr.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85; link(nt, b.outputs["BSDF"], o.inputs["Surface"])
    pl.data.materials.clear(); pl.data.materials.append(m)
    at = pl.copy(); at.data = pl.data.copy(); at.name = "atmosphere"; sc.collection.objects.link(at); at.scale = pl.scale * 1.025
    m2, nt2 = H.mat("atmo"); N2 = nt2.nodes; o2 = N2.new("ShaderNodeOutputMaterial")
    lw = N2.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.12
    pw = N2.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 3; link(nt2, lw.outputs["Facing"], pw.inputs[0])
    em = N2.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.3, 0.55, 1.0, 1)
    ms = N2.new("ShaderNodeMath"); ms.operation = "MULTIPLY"; ms.inputs[1].default_value = 1.5; link(nt2, pw.outputs[0], ms.inputs[0])
    link(nt2, ms.outputs[0], em.inputs["Strength"])
    tr = N2.new("ShaderNodeBsdfTransparent"); add = N2.new("ShaderNodeAddShader")
    link(nt2, em.outputs["Emission"], add.inputs[0]); link(nt2, tr.outputs["BSDF"], add.inputs[1]); link(nt2, add.outputs["Shader"], o2.inputs["Surface"])
    at.data.materials.clear(); at.data.materials.append(m2); at.visible_shadow = False

# ---- world: star field + faint nebula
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

# ---- lights: warm key sun, cool rim sun, faint fill, plus a rim light riding behind the blue ship so it reads on black space
def sun(name, rot, energy, color, angle=0.5):
    ld = bpy.data.lights.new(name, "SUN"); ld.energy = energy; ld.color = color; ld.angle = math.radians(angle)
    ob = bpy.data.objects.new(name, ld); sc.collection.objects.link(ob); ob.rotation_euler = [math.radians(a) for a in rot]; return ob
sun("key", (40, 10, 35), 8.0, (1.0, 0.93, 0.82)); sun("rim", (-60, 0, 200), 5.0, (0.55, 0.7, 1.0)); sun("fill", (110, 0, -40), 1.6, (0.4, 0.55, 0.9), 10)
sb = blue_proxy["hero_size"]
ld = bpy.data.lights.new("blue_rim", "AREA"); ld.shape = "DISK"; ld.size = sb * 1.5; ld.color = (0.6, 0.8, 1.0)
ld.energy = 25 * sb * sb; ld.use_shadow = False
rl = bpy.data.objects.new("blue_rim", ld); sc.collection.objects.link(rl); rl.parent = blue_proxy; rl.matrix_parent_inverse = Matrix.Identity(4)
rl.location = (0.0, -0.9 * sb, 0.9 * sb)   # behind and above the ship (proxy is unscaled, mesh is full size)
rl.rotation_euler = (Vector((0, 0, 0)) - Vector(rl.location)).to_track_quat("-Z", "Y").to_euler()

# ---- render + camera
H.render_setup(argv)
for c in [o for o in sc.objects if o.type == "CAMERA"]:
    c.data.clip_end = 500000; c.data.dof.use_dof = "--lookdev" not in argv; c.data.dof.aperture_fstop = 5.6; c.data.dof.focus_object = blue_proxy
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "merged.blend")); print("MERGE_SAVED", os.path.join(OUT, "merged.blend"))
H.render_out(argv, OUT, "merge")
