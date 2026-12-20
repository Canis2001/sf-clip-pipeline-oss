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

_auto = {}
KEEP_DETAIL = H.opt(argv, "--hull-detail", 1, "keep") == "keep"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
def _sock_col(s, depth=0):
    """The colour a socket really gets: follow links through mix / ramp / RGB nodes to the first plain colour."""
    if not s.is_linked or depth > 6:
        v = s.default_value; return (v[0], v[1], v[2])
    n = s.links[0].from_node
    if n.type == "RGB": v = n.outputs[0].default_value; return (v[0], v[1], v[2])
    if n.type == "VALTORGB":
        es = n.color_ramp.elements; cs = [e.color for e in es]
        return tuple(sum(c[i] for c in cs) / len(cs) for i in range(3))
    cols = [i for i in n.inputs if i.type == "RGBA"]
    if cols:  # mix: average of its colour inputs (base paint and its wear / panel tone)
        got = [_sock_col(i, depth + 1) for i in cols]
        sat = lambda c: max(c) - min(c)
        best = max(got, key=sat)  # the paint is the saturated one; wear / panel tones are grey
        return best if sat(best) > 0.05 else tuple(sum(g[k] for g in got) / len(got) for k in range(3))
    return (0.5, 0.5, 0.5)
def auto_toon(m):
    """A ship modelled elsewhere names its materials its own way: read each one's colour and make the cel version.
    Glowing parts (windows, engines) stay flat emission; everything else gets the lit / shadow / deep ramp.
    Without this the imported hulls kept their PBR shaders and rendered dark and muddy next to the cel planet."""
    if m.name in _auto: return _auto[m.name]
    col, emit = (0.5, 0.5, 0.5), 0.0
    if m.use_nodes:
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                col = _sock_col(n.inputs["Base Color"])
                if "Emission Strength" in n.inputs: emit = max(emit, n.inputs["Emission Strength"].default_value * max(n.inputs["Emission Color"].default_value[:3]))
            elif n.type == "EMISSION":
                c = n.inputs["Color"].default_value; col = (c[0], c[1], c[2]); emit = max(emit, n.inputs["Strength"].default_value)
    else:
        col = tuple(m.diffuse_color[:3])
    if "window" in m.name.lower() and emit <= 0.5:   # window strips are lights, even when modelled as paint
        emit, col = 1.0, tuple(min(1.0, v * 1.6 + 0.1) for v in col)
    if emit <= 0.5 and KEEP_DETAIL:
        import toon_tex  # the hull keeps its own panel seams, edge wear and grime under the cel light steps
        kept = toon_tex.toon_keep(m, deep=0.42, shade=0.66, rim=0.22, name="toon_keep_" + m.name)
        if kept is not None:
            _auto[m.name] = kept; return kept
    if emit > 0.5:
        out, nt = H.mat("toon_glow_" + m.name); N = nt.nodes
        o = N.new("ShaderNodeOutputMaterial"); e = N.new("ShaderNodeEmission"); e.inputs["Color"].default_value = (*col, 1); e.inputs["Strength"].default_value = 3
        link(nt, e.outputs[0], o.inputs["Surface"])
    else:
        lum = 0.2126 * col[0] + 0.7152 * col[1] + 0.0722 * col[2]
        lift = 1.0 if lum > 0.08 else 1.8          # near-black PBR metals read as holes in cel: lift them to a dark grey
        out = toon("toon_auto_" + m.name, tuple(min(1.0, v * lift + 0.015) for v in col), 0.66, 0.46, rim=0.22)
    _auto[m.name] = out; return out

PAL = {"yellow": srgb((222, 170, 64)), "blue": srgb((52, 98, 178)), "gray": srgb((120, 124, 130)),
       "dark": srgb((52, 54, 60)), "window": srgb((40, 200, 255)), "planet": srgb((70, 110, 170)), "char": srgb((25, 20, 18))}
swap = {"paint_yellow": toon("toon_yellow", PAL["yellow"], rim=0.25), "paint_blue": toon("toon_blue", PAL["blue"], rim=0.35),
        "paint_blue_damaged": toon("toon_blue", PAL["blue"], rim=0.35), "gunmetal": toon("toon_gray", PAL["gray"], 0.6, 0.35),
        "char": toon("toon_char", PAL["char"], 1, 1), "planet": toon("toon_planet", PAL["planet"], 0.45, 0.18)}
# livery (two-tone paint, accent lines, stripes, panel lines) instead of one flat colour; --livery off keeps the old flat paint
if H.opt(argv, "--livery", 1, "on") != "off":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import livery as LV
    swap["paint_yellow"] = LV.toon_livery("toon_yellow_livery", LV.LIVERIES["yellow"])
    swap["paint_blue"] = swap["paint_blue_damaged"] = LV.toon_livery("toon_blue_livery", LV.LIVERIES["blue"])
    for ob in bpy.data.objects:
        if ob.type == "MESH" and ob.name.startswith(("yellow_hero", "blue_hero")): LV.hull_bevel(ob)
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
        if not slot.material: continue
        base = slot.material.name.rsplit(".", 1)[0] if slot.material.name.rsplit(".", 1)[-1].isdigit() else slot.material.name   # appended ships get ".001"
        if base in swap: slot.material = swap[base]
        elif ob.name.startswith(("yellow_hero", "blue_hero")):
            slot.material = auto_toon(slot.material)


# --planet still: photoreal stills chosen per phase and turned to the sun inside the shader (planet_still.py)
if H.opt(argv, "--planet", 1, "toon") == "still":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import planet_still
    if not planet_still.apply(sc, H.opt(argv, "--planet-json", 1, "-")):
        argv[argv.index("--planet") + 1] = "real"   # no still ready yet: the realistic procedural planet instead
# --planet real: realistic planet (ocean, clouds, city lights, atmosphere) behind cel-shaded ships
if H.opt(argv, "--planet", 1, "toon") == "real":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import planet_real
    _pj_path = H.opt(argv, "--planet-json", 1, "-")   # colours measured from the reference (harness/palette.py)
    _pov = None
    if _pj_path not in ("-", "") and os.path.isfile(_pj_path):
        import json as _json
        _pov = {k: (tuple(v) if isinstance(v, list) else v) for k, v in _json.load(open(_pj_path, encoding="utf-8")).get("planet", {}).items()}
    planet_real.apply(sc, _pov)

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
import json   # explosion colours and lumpiness follow the effect preset chosen in effects.py (scene["fx_preset"])
_pj = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "fx_presets.json"), encoding="utf-8"))
_ex = dict(_pj["default"]["explosion"]); _ex.update(_pj.get(sc.get("fx_preset", "default"), {}).get("explosion", {}))
fire_m = cel_emit("cel_fire", [(p, tuple(c)) for p, c in _ex["cel_colors"]])
smoke_m = toon("cel_smoke", srgb((92, 86, 98)), 0.7, 0.5, rim=0.0)
tex = bpy.data.textures.new("lumps", "CLOUDS"); tex.noise_scale = 0.35; tex.noise_depth = 1
# --smoke volume (default): smoke stays a soft GPU volume (EEVEE volumetrics), lit by the scene, no ink line.
# The flat cel smoke read as dark opaque discs floating in space (2026-12-20 review: "grey discs", "flat smoke").
SMOKE = H.opt(argv, "--smoke", 1, "volume")
def vol_smoke(name, col=(0.30, 0.29, 0.33), density=0.9):
    m = H.smoke_mat(name, density=density, fire=0.0)
    for n in m.node_tree.nodes:
        if n.type == "PRINCIPLED_VOLUME":
            n.inputs["Color"].default_value = (*col, 1)
            try: n.inputs["Anisotropy"].default_value = 0.35   # forward scatter: rim-lit edges
            except KeyError: pass
    return m
_vsm = vol_smoke("vol_smoke") if SMOKE == "volume" else None
if _vsm is not None:
    try:
        sc.eevee.volumetric_tile_size = "4"; sc.eevee.volumetric_samples = 48; sc.eevee.volumetric_end = max(sc.eevee.volumetric_end, 6000)  # smoke sits within a few km; further out it would reach the planet's atmosphere shell
        sc.eevee.use_volumetric_shadows = True
    except Exception as e: print("VOL_SETTINGS_SKIP", e)
for ob in list(sc.objects):
    if _vsm is not None and ob.type == "MESH" and ob.name.startswith("smoke") and ob.name != "smoke0":
        ob.data.materials.clear(); ob.data.materials.append(_vsm)
        continue   # no lumps, no ink: a volume has no surface to outline
    if ob.type == "MESH" and (ob.name.startswith("smoke") or ob.name.startswith("fireball")):
        ob.data.materials.clear(); ob.data.materials.append(fire_m if ob.name.startswith("fireball") or ob.name == "smoke0" else smoke_m)
        if not ob.modifiers.get("lumps"):
            sd = ob.modifiers.new("sub", "SUBSURF"); sd.levels = sd.render_levels = 2
            dp = ob.modifiers.new("lumps", "DISPLACE"); dp.texture = tex; dp.strength = _ex["lumps"]; dp.mid_level = 0.5
        for p in ob.data.polygons: p.use_smooth = True
        # smoke and fire get only an outer contour (their own line set below): crease/inner lines on the lumpy
        # surface drew black specks all over the smoke (speckle 20-27 in S5/S6)
        sm_col = bpy.data.collections.get("FX_INK") or bpy.data.collections.new("FX_INK")
        if sm_col.name not in sc.collection.children: sc.collection.children.link(sm_col)
        if ob.name not in sm_col.objects: sm_col.objects.link(ob)
        hs = bpy.data.collections.get("HERO_SHIPS")
        if hs and ob.name in hs.objects: hs.objects.unlink(ob)

# ink lines on hulls only (not on beams, smoke, shield, stars)
ink = bpy.data.collections.get("HERO_SHIPS") or bpy.data.collections.new("HERO_SHIPS")
sc.render.use_freestyle = True; sc.render.line_thickness_mode = "ABSOLUTE"
sc.render.line_thickness = float(H.opt(argv, "--line", 1, "1.4")) * sc.render.resolution_y / 1080 if False else float(H.opt(argv, "--line", 1, "1.4"))
vl = sc.view_layers[0]; vl.use_freestyle = True; fs = vl.freestyle_settings; fs.crease_angle = 2.2  # ~126 deg: only strong folds
for ls in list(fs.linesets): fs.linesets.remove(ls)
# dense hulls (modelled elsewhere, 10k+ faces): crease and material-boundary lines on every greeble turned turrets
# into black blobs. Those get the outline only; coarse spec-built hulls keep the full ink.
fine = bpy.data.collections.get("INK_FINE") or bpy.data.collections.new("INK_FINE")
if fine.name not in sc.collection.children: sc.collection.children.link(fine)
for ob in list(ink.objects):
    if ob.type == "MESH" and len(ob.data.polygons) > 10000:
        fine.objects.link(ob); ink.objects.unlink(ob)
lsf = fs.linesets.new("ink_fine"); lsf.select_by_collection = True; lsf.collection = fine; lsf.select_by_edge_types = True
for k in ("select_crease", "select_material_boundary", "select_border"): setattr(lsf, k, False)
lsf.select_silhouette = True; lsf.select_contour = True
lsf.linestyle.color = srgb((24, 18, 16)); lsf.linestyle.thickness = 0.9
ls = fs.linesets.new("ink"); ls.select_by_collection = True; ls.collection = ink
ls.select_silhouette = True; ls.select_border = True; ls.select_crease = True; ls.select_contour = True
lst = ls.linestyle; lst.color = srgb((20, 16, 14)); lst.thickness = 1.0
# theatrical 3DCG anime (Pencil+ style): thin inner lines on paint/material boundaries, not only the silhouette
ls2 = fs.linesets.new("inner"); ls2.select_by_collection = True; ls2.collection = ink
ls2.select_by_edge_types = True
for k in ("select_silhouette", "select_border", "select_contour", "select_crease"): setattr(ls2, k, False)
ls2.select_material_boundary = True
_fx = bpy.data.collections.get("FX_INK")
if _fx:
    ls3 = fs.linesets.new("fx_contour"); ls3.select_by_collection = True; ls3.collection = _fx; ls3.select_by_edge_types = True
    for k in ("select_border", "select_crease", "select_contour", "select_material_boundary"): setattr(ls3, k, False)
    ls3.select_silhouette = True; ls3.linestyle.color = srgb((40, 30, 34)); ls3.linestyle.thickness = 1.1
l2 = ls2.linestyle; l2.color = srgb((46, 34, 30)); l2.thickness = 0.55; l2.alpha = 0.85
try:   # thinner lines far away (keeps distant ships from turning into black blobs)
    # ranges in metres (ships are 180-320 m): full ink up close, a hairline far away, inner lines gone beyond 1.5 km.
    # With the old 40..900 range every ship past 900 m was drawn with heavy ink: a mess of black specks (speckle 40)
    dm = lst.thickness_modifiers.new("dist", "DISTANCE_FROM_CAMERA"); dm.range_min = 300; dm.range_max = 4000; dm.value_min = 1.4; dm.value_max = 0.25; dm.mapping = "LINEAR"
    am = l2.alpha_modifiers.new("dist", "DISTANCE_FROM_CAMERA"); am.range_min = 300; am.range_max = 1500; am.value_min = 1.0; am.value_max = 0.0; am.mapping = "LINEAR"
except Exception as e: print("THICK_MOD_SKIP", e)
for ob in sc.objects:  # debris chunks get lines too
    if ob.name.startswith(("debris", "breach_hole")) and ob.name not in ink.objects: ink.objects.link(ob)

# --ink hull (default): the outline is drawn by the GPU as part of the mesh (inverted hull: a slightly larger copy,
# inside out, black, back faces only). Measured 2026-12-20 on S6 f30: Freestyle took 18.3 of 19.6 s per frame
# (it runs on the CPU, so Colab's L4 sat at 0 %); without it the frame took 1.3 s. --ink freestyle keeps the old lines.
INK = H.opt(argv, "--ink", 1, "hull")
if INK == "hull":
    sc.render.use_freestyle = False; vl.use_freestyle = False
    def ink_mat(name, rgb):
        m = bpy.data.materials.get(name)
        if m: return m
        m, nt = H.mat(name); N = nt.nodes; o = N.new("ShaderNodeOutputMaterial"); e = N.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = (*srgb(rgb), 1); link(nt, e.outputs[0], o.inputs["Surface"])
        m.use_backface_culling = True
        try: m.use_backface_culling_shadow = True
        except AttributeError: pass
        return m
    hull_ink, fx_ink = ink_mat("ink_hull", (22, 17, 15)), ink_mat("ink_fx", (40, 30, 34))
    # no shell on fire and smoke: they fade out (alpha / scale) while a shell stays opaque, so a spent fireball left
    # a dark ball the size of the blast on screen (S5, S6 2026-12-20). Their own glow separates them from space.
    groups = [(ink, hull_ink, 0.0045), (fine, hull_ink, 0.0030)]
    for colx, im, rel in groups:
        if not colx: continue
        for ob in colx.objects:
            if ob.type != "MESH" or ob.modifiers.get("ink_hull"): continue
            # no shell on see-through things: the inverted hull of the shield (a closed ellipsoid around the ship)
            # showed through its transparent front as a dark disc, and filled the frame when the camera was inside it
            if ob.name.startswith(("shield", "beam", "breach_glow", "spark", "wound_emitter")) or \
                    (ob.name.startswith("smoke") and SMOKE == "volume"):
                continue
            if ob.data.users > 1: ob.data = ob.data.copy()
            ob.data.materials.append(im)
            size = max(ob.dimensions[k] / max(abs(ob.scale[k]), 1e-6) for k in range(3))   # local size
            sm = ob.modifiers.new("ink_hull", "SOLIDIFY")
            sm.thickness = rel * size; sm.offset = 1.0; sm.use_flip_normals = True; sm.use_rim = False
            sm.material_offset = len(ob.data.materials) - 1; sm.material_offset_rim = sm.material_offset
            sm.use_quality_normals = False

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
# --layer ships|fx|all : render ships+background and the effects as separate layers, then stack them with
# step6_finish/layer_comp.py. Effects can then be retimed / re-coloured / re-glowed without re-rendering the ships.
LAYER = H.opt(argv, "--layer", 1, "all")
FX_PREFIX = ("beam", "breach_glow", "fireball", "smoke", "spark", "shield", "wound_emitter")
def is_fx(o): return o.name.startswith(FX_PREFIX)
if LAYER == "ships":
    for o in sc.objects:
        if o.type == "MESH" and is_fx(o): o.hide_render = True
elif LAYER == "fx":
    for o in sc.objects:
        if o.type == "MESH" and not is_fx(o): o.is_holdout = True      # ships still hide the effects behind them
    sc.render.film_transparent = True; sc.render.use_freestyle = False
    sc.render.image_settings.color_mode = "RGBA"
    if sc.world and sc.world.node_tree:
        for n in sc.world.node_tree.nodes:
            if n.type == "BACKGROUND": n.inputs["Strength"].default_value = 0.0
if LAYER != "all": OUT = os.path.join(OUT, LAYER); os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "anime.blend")); print("ANIME_SAVED", os.path.join(OUT, "anime.blend"), sc.render.engine)
H.render_out(argv, OUT, "anime")
