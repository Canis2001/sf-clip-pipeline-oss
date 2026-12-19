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
for pre, proxy in (("yellow", yellow_proxy), ("blue", blue_proxy)):
    s = max(proxy.dimensions)
    for n in [n for n in ships if n.startswith(pre + "_")]:
        ob = ships[n]; ob.location = tuple(v * s for v in ob.get("rest", (0, 0, 0))); ob.parent = proxy; ob.matrix_parent_inverse = Matrix.Identity(4); ob.scale = (s, s, s)
    proxy.hide_render = True; proxy.display_type = "WIRE"
    proxy["hero_size"] = s
# escorts and other extra ships in the shotlist (esc1, esc2, ...): a copy of the yellow hull at the proxy's size, same faction
import re
def _faction(name):  # yellow2 / blue_3 -> that side's hull; esc / wing / fighter -> the yellow side
    m = re.match(r"^(yellow|blue)[_\-]?\d+$", name.lower())
    return m.group(1) if m else ("yellow" if name.lower().startswith(("esc", "wing", "fighter")) else None)
for proxy in [o for o in sc.objects if o.type == "MESH" and _faction(o.name)]:
    s = max(proxy.dimensions)
    fac = _faction(proxy.name)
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
