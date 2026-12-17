# 工程④b 絵柄: エフェクト済みシーン(fx.blend)を「CGアニメ調」にする。
#   セル陰影(2〜3段の色)＋輪郭線(Freestyle)＋平らな発光、EEVEEで高速レンダ。
#   色は Nano Banana の立ち絵(マスタード黄・グレー・オレンジの差し色・黒い線)に合わせる。
# usage: blender -b <fx.blend> -P anime_look.py -- <out_dir> [--still F | --frames a b] [--res W H] [--line 1.4]
import bpy, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import hero_lib as H

argv = H.args(); OUT = os.path.abspath(argv[0]); os.makedirs(OUT, exist_ok=True)
sc = H.scene(); link = H.link

def srgb(c):  # palette picked in sRGB from the design sheet -> linear
    return tuple(((v / 255) / 12.92) if v / 255 <= 0.04045 else (((v / 255) + 0.055) / 1.055) ** 2.4 for v in c)

def toon(name, base, shade_mul=0.62, deep_mul=0.42, rim=0.0, emit=None):
    """Cel shading: light -> constant colour ramp (deep shadow / shadow / lit) + optional cool rim; EEVEE only (Shader to RGB)."""
    m, nt = H.mat(name); N = nt.nodes
    o = N.new("ShaderNodeOutputMaterial"); d = N.new("ShaderNodeBsdfDiffuse"); d.inputs["Color"].default_value = (1, 1, 1, 1)
    s2r = N.new("ShaderNodeShaderToRGB"); link(nt, d.outputs["BSDF"], s2r.inputs["Shader"])
    bw = N.new("ShaderNodeRGBToBW"); link(nt, s2r.outputs["Color"], bw.inputs["Color"])
    cr = N.new("ShaderNodeValToRGB"); cr.color_ramp.interpolation = "CONSTANT"; E = cr.color_ramp.elements
    b = base
    E[0].position = 0.0; E[0].color = (*(v * deep_mul for v in b), 1)
    E[1].position = 0.12; E[1].color = (*(v * shade_mul for v in b), 1)
    e = E.new(0.35); e.color = (*b, 1)
    link(nt, bw.outputs["Val"], cr.inputs["Fac"]); col = cr.outputs["Color"]
    if rim:
        lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.2
        rr = N.new("ShaderNodeValToRGB"); rr.color_ramp.interpolation = "CONSTANT"; rr.color_ramp.elements[1].position = 0.75
        rr.color_ramp.elements[0].color = (0, 0, 0, 1); rr.color_ramp.elements[1].color = (rim, rim, rim * 1.1, 1)
        link(nt, lw.outputs["Facing"], rr.inputs["Fac"])
        ad = N.new("ShaderNodeMix"); ad.data_type = "RGBA"; ad.blend_type = "ADD"; ad.inputs["Factor"].default_value = 1
        link(nt, col, ad.inputs["A"]); link(nt, rr.outputs["Color"], ad.inputs["B"]); col = ad.outputs["Result"]
    em = N.new("ShaderNodeEmission"); link(nt, col, em.inputs["Color"]); em.inputs["Strength"].default_value = 1.0
    link(nt, em.outputs["Emission"], o.inputs["Surface"])
    return m

PAL = {"yellow": srgb((222, 170, 64)), "blue": srgb((52, 98, 178)), "gray": srgb((120, 124, 130)),
       "dark": srgb((52, 54, 60)), "window": srgb((40, 200, 255)), "planet": srgb((70, 110, 170)), "char": srgb((25, 20, 18))}
swap = {"paint_yellow": toon("toon_yellow", PAL["yellow"], rim=0.25), "paint_blue": toon("toon_blue", PAL["blue"], rim=0.35),
        "paint_blue_damaged": toon("toon_blue", PAL["blue"], rim=0.35), "gunmetal": toon("toon_gray", PAL["gray"], 0.6, 0.35),
        "char": toon("toon_char", PAL["char"], 1, 1), "planet": toon("toon_planet", PAL["planet"], 0.45, 0.18)}
def toon_planet():
    """Teal banded planet (neither ship colour): painted bands x cel light (lit / dusk / night)."""
    m, nt = H.mat("toon_planet_banded"); N = nt.nodes
    o = N.new("ShaderNodeOutputMaterial"); tc = N.new("ShaderNodeTexCoord")
    wv = N.new("ShaderNodeTexWave"); wv.bands_direction = "Z"; wv.inputs["Scale"].default_value = 1.6; wv.inputs["Distortion"].default_value = 6; wv.inputs["Detail"].default_value = 3
    link(nt, tc.outputs["Generated"], wv.inputs["Vector"])
    bands = N.new("ShaderNodeValToRGB"); bands.color_ramp.interpolation = "CONSTANT"; E = bands.color_ramp.elements
    E[0].color = (*srgb((72, 118, 122)), 1); E[1].position = 0.7; E[1].color = (*srgb((120, 166, 150)), 1)
    e = E.new(0.4); e.color = (*srgb((52, 86, 100)), 1)
    link(nt, wv.outputs["Fac"], bands.inputs["Fac"])
    d = N.new("ShaderNodeBsdfDiffuse"); s2r = N.new("ShaderNodeShaderToRGB"); link(nt, d.outputs["BSDF"], s2r.inputs["Shader"])
    bw = N.new("ShaderNodeRGBToBW"); link(nt, s2r.outputs["Color"], bw.inputs["Color"])
    li = N.new("ShaderNodeValToRGB"); li.color_ramp.interpolation = "CONSTANT"; L = li.color_ramp.elements
    L[0].color = (0.05, 0.04, 0.08, 1); L[1].position = 0.25; L[1].color = (1, 1, 1, 1); l2 = L.new(0.06); l2.color = (0.35, 0.25, 0.4, 1)
    link(nt, bw.outputs["Val"], li.inputs["Fac"])
    mul = N.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1
    link(nt, bands.outputs["Color"], mul.inputs["A"]); link(nt, li.outputs["Color"], mul.inputs["B"])
    em = N.new("ShaderNodeEmission"); link(nt, mul.outputs["Result"], em.inputs["Color"]); link(nt, em.outputs["Emission"], o.inputs["Surface"])
    return m
swap["planet"] = toon_planet()
atmo = bpy.data.materials.get("atmo")   # thin cyan rim stays; tint it warmer-neutral so it frames the warm planet
if atmo:
    for n in atmo.node_tree.nodes:
        if n.type == "EMISSION": n.inputs["Color"].default_value = (*srgb((140, 200, 255)), 1)

for ob in sc.objects:
    if ob.type != "MESH": continue
    for slot in ob.material_slots:
        if slot.material and slot.material.name in swap: slot.material = swap[slot.material.name]

# flat, saturated glows (anime beams / engines): just emission colour, no physical intensity
for name, col, st in (("beam_core", (1.0, 1.0, 0.85), 6), ("engine", srgb((120, 200, 255)), 4), ("spinal_glow", srgb((255, 170, 80)), 4), ("spark", srgb((255, 200, 90)), 6)):
    m = bpy.data.materials.get(name)
    if m:
        for n in m.node_tree.nodes:
            if n.type == "EMISSION": n.inputs["Color"].default_value = (*col[:3], 1); n.inputs["Strength"].default_value = st

# anime explosion + smoke: lumpy surfaces with flat cel colours instead of physical volumes
def cel_emit(name, stops):
    """stops = [(pos, (r,g,b) sRGB 0..255)] by facing: centre (facing camera) -> rim."""
    m, nt = H.mat(name); N = nt.nodes; o = N.new("ShaderNodeOutputMaterial")
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.4
    cr = N.new("ShaderNodeValToRGB"); cr.color_ramp.interpolation = "CONSTANT"; E = cr.color_ramp.elements
    E[0].position, E[0].color = stops[0][0], (*srgb(stops[0][1]), 1); E[1].position, E[1].color = stops[1][0], (*srgb(stops[1][1]), 1)
    for p, c in stops[2:]: e = E.new(p); e.color = (*srgb(c), 1)
    link(nt, lw.outputs["Facing"], cr.inputs["Fac"])
    em = N.new("ShaderNodeEmission"); link(nt, cr.outputs["Color"], em.inputs["Color"]); link(nt, em.outputs["Emission"], o.inputs["Surface"])
    return m
fire_m = cel_emit("cel_fire", [(0.0, (255, 250, 210)), (0.35, (255, 205, 70)), (0.6, (255, 120, 30)), (0.85, (190, 50, 25))])
smoke_m = toon("cel_smoke", srgb((92, 86, 98)), 0.7, 0.5, rim=0.0)
tex = bpy.data.textures.new("lumps", "CLOUDS"); tex.noise_scale = 0.35; tex.noise_depth = 1
for ob in list(sc.objects):
    if ob.type == "MESH" and (ob.name.startswith("smoke") or ob.name == "fireball"):
        ob.data.materials.clear(); ob.data.materials.append(fire_m if ob.name in ("fireball", "smoke0") else smoke_m)
        if not ob.modifiers.get("lumps"):
            sd = ob.modifiers.new("sub", "SUBSURF"); sd.levels = sd.render_levels = 2
            dp = ob.modifiers.new("lumps", "DISPLACE"); dp.texture = tex; dp.strength = 0.35; dp.mid_level = 0.5
        for p in ob.data.polygons: p.use_smooth = True
        hs = bpy.data.collections.get("HERO_SHIPS")
        if hs and ob.name not in hs.objects: hs.objects.link(ob)

# ink lines on hulls only (not on beams, smoke, shield, stars)
ink = bpy.data.collections.get("HERO_SHIPS") or bpy.data.collections.new("HERO_SHIPS")
sc.render.use_freestyle = True; sc.render.line_thickness_mode = "ABSOLUTE"
sc.render.line_thickness = float(H.opt(argv, "--line", 1, "1.4")) * sc.render.resolution_y / 1080 if False else float(H.opt(argv, "--line", 1, "1.4"))
vl = sc.view_layers[0]; vl.use_freestyle = True; fs = vl.freestyle_settings; fs.crease_angle = 2.2  # ~126 deg: only strong folds
for ls in list(fs.linesets): fs.linesets.remove(ls)
ls = fs.linesets.new("ink"); ls.select_by_collection = True; ls.collection = ink
ls.select_silhouette = True; ls.select_border = True; ls.select_crease = True; ls.select_contour = True
lst = ls.linestyle; lst.color = srgb((20, 16, 14)); lst.thickness = 1.0
for ob in sc.objects:  # debris chunks get lines too
    if ob.name.startswith(("debris", "breach_hole")) and ob.name not in ink.objects: ink.objects.link(ob)

# render: EEVEE, Standard view (flat colours), no motion blur, keep the Glare compositor from step 4
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try: sc.render.engine = eng; break
    except TypeError: pass
res = [int(x) for x in H.opt(argv, "--res", 2, ["1920", "1080"])]
sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
sc.eevee.taa_render_samples = int(H.opt(argv, "--samples", 1, "16"))
sc.render.use_motion_blur = False
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.view_settings.exposure = 0
for c in [o for o in sc.objects if o.type == "CAMERA"]: c.data.dof.use_dof = False
fr = H.opt(argv, "--frames", 2)
if fr: sc.frame_start, sc.frame_end = int(fr[0]), int(fr[1])
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_depth = "8"
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "anime.blend")); print("ANIME_SAVED", os.path.join(OUT, "anime.blend"), sc.render.engine)
H.render_out(argv, OUT, "anime")
