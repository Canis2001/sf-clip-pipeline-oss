# 写実寄りの惑星（アニメ調の宇宙船と混ぜる用）。anime_look.py から --planet real で呼ぶ。
#   海・大陸・極冠・雲・夜側の街明かり・昼夜境界の赤み・大気の縁の光。EEVEE で軽く動く手続き型。
#   つまみ(PARAMS)は scene_plan.json の "planet" から上書きできる: seed, ocean, land, desert, sea_level, clouds, city, atmo
import bpy

PARAMS = dict(seed=3.0, ocean=(0.006, 0.03, 0.09), shallow=(0.02, 0.09, 0.16), land=(0.06, 0.09, 0.035),
              desert=(0.33, 0.24, 0.13), ice=(0.85, 0.88, 0.92), sea_level=0.5, clouds=0.46,
              city=(1.0, 0.62, 0.25), city_strength=1.6, atmo=(0.25, 0.55, 1.0), atmo_strength=2.2, sunset=(1.0, 0.35, 0.12))

def _lit(nt, N, link):
    """0..1 light amount at this point (EEVEE Shader-to-RGB of a white diffuse)."""
    d = N.new("ShaderNodeBsdfDiffuse"); d.inputs["Color"].default_value = (1, 1, 1, 1)
    s = N.new("ShaderNodeShaderToRGB"); link(nt, d.outputs["BSDF"], s.inputs["Shader"])
    bw = N.new("ShaderNodeRGBToBW"); link(nt, s.outputs["Color"], bw.inputs["Color"]); return bw.outputs["Val"]

def _ramp(nt, N, link, fac, stops, interp="LINEAR"):
    cr = N.new("ShaderNodeValToRGB"); cr.color_ramp.interpolation = interp; E = cr.color_ramp.elements
    E[0].position, E[0].color = stops[0][0], (*stops[0][1], 1); E[1].position, E[1].color = stops[-1][0], (*stops[-1][1], 1)
    for p, c in stops[1:-1]: e = E.new(p); e.color = (*c, 1)
    link(nt, fac, cr.inputs["Fac"]); return cr

def _math(nt, N, link, op, a, b=None, clamp=True):
    m = N.new("ShaderNodeMath"); m.operation = op; m.use_clamp = clamp
    (link(nt, a, m.inputs[0]) if not isinstance(a, (int, float)) else m.inputs[0].__setattr__("default_value", a))
    if b is not None: (link(nt, b, m.inputs[1]) if not isinstance(b, (int, float)) else m.inputs[1].__setattr__("default_value", b))
    return m.outputs[0]

def surface_material(P):
    m = bpy.data.materials.new("planet_real"); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; N.clear(); link = lambda _t, a, b: nt.links.new(a, b)
    o = N.new("ShaderNodeOutputMaterial"); tc = N.new("ShaderNodeTexCoord")
    # continents: big noise warped by a second noise; seed moves the noise space
    nv = N.new("ShaderNodeVectorMath"); nv.operation = "SCALE"; nv.inputs["Scale"].default_value = P["inv_r"]; link(nt, tc.outputs["Object"], nv.inputs[0])
    mp = N.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (P["seed"] * 7.1, P["seed"] * 3.3, P["seed"] * 1.7)
    link(nt, nv.outputs["Vector"], mp.inputs["Vector"])
    cont = N.new("ShaderNodeTexNoise"); cont.inputs["Scale"].default_value = 1.6; cont.inputs["Detail"].default_value = 14
    cont.inputs["Roughness"].default_value = 0.62; cont.inputs["Distortion"].default_value = 0.35; link(nt, mp.outputs["Vector"], cont.inputs["Vector"])
    h = cont.outputs["Fac"]
    land = _math(nt, N, link, "GREATER_THAN", h, P["sea_level"])
    # biome: desert near equator band (by |z|), ice at poles
    sep = N.new("ShaderNodeSeparateXYZ"); link(nt, nv.outputs["Vector"], sep.inputs["Vector"])
    lat = _math(nt, N, link, "ABSOLUTE", sep.outputs["Z"], None, False)
    bio = N.new("ShaderNodeTexNoise"); bio.inputs["Scale"].default_value = 4; bio.inputs["Detail"].default_value = 6; link(nt, mp.outputs["Vector"], bio.inputs["Vector"])
    dry = _math(nt, N, link, "MULTIPLY", bio.outputs["Fac"], _math(nt, N, link, "SUBTRACT", 1.0, _math(nt, N, link, "MULTIPLY", lat, 1.8)))
    landc = N.new("ShaderNodeMix"); landc.data_type = "RGBA"; landc.inputs["A"].default_value = (*P["land"], 1); landc.inputs["B"].default_value = (*P["desert"], 1)
    link(nt, _math(nt, N, link, "SMOOTH_MIN" if False else "GREATER_THAN", dry, 0.42), landc.inputs["Factor"])
    seac = _ramp(nt, N, link, h, [(0.0, P["ocean"]), (P["sea_level"] - 0.02, P["shallow"]), (P["sea_level"], P["shallow"])])
    base = N.new("ShaderNodeMix"); base.data_type = "RGBA"; link(nt, land, base.inputs["Factor"])
    link(nt, seac.outputs["Color"], base.inputs["A"]); link(nt, landc.outputs["Result"], base.inputs["B"])
    ice = N.new("ShaderNodeMix"); ice.data_type = "RGBA"; ice.inputs["B"].default_value = (*P["ice"], 1)
    link(nt, _math(nt, N, link, "GREATER_THAN", _math(nt, N, link, "ADD", lat, _math(nt, N, link, "MULTIPLY", bio.outputs["Fac"], 0.12), False), 0.8), ice.inputs["Factor"])
    link(nt, base.outputs["Result"], ice.inputs["A"])
    b = N.new("ShaderNodeBsdfPrincipled"); link(nt, ice.outputs["Result"], b.inputs["Base Color"])
    rough = _math(nt, N, link, "ADD", _math(nt, N, link, "MULTIPLY", land, 0.6), 0.3); link(nt, rough, b.inputs["Roughness"])
    # night side city lights: fine noise on land, only where unlit
    lit = _lit(nt, N, link)
    night = _math(nt, N, link, "SUBTRACT", 1.0, _math(nt, N, link, "MULTIPLY", lit, 12.0))
    cities = N.new("ShaderNodeTexVoronoi"); cities.inputs["Scale"].default_value = 60; link(nt, mp.outputs["Vector"], cities.inputs["Vector"])
    cdots = _math(nt, N, link, "LESS_THAN", cities.outputs["Distance"], 0.12)
    cmask = _math(nt, N, link, "MULTIPLY", _math(nt, N, link, "MULTIPLY", cdots, land), _math(nt, N, link, "MULTIPLY", night, _math(nt, N, link, "LESS_THAN", dry, 0.5)))
    em = N.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*P["city"], 1); link(nt, _math(nt, N, link, "MULTIPLY", cmask, P["city_strength"], False), em.inputs["Strength"])
    add = N.new("ShaderNodeAddShader"); link(nt, b.outputs["BSDF"], add.inputs[0]); link(nt, em.outputs["Emission"], add.inputs[1])
    link(nt, add.outputs["Shader"], o.inputs["Surface"]); return m

def cloud_material(P):
    m = bpy.data.materials.new("planet_clouds"); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; N.clear(); link = lambda _t, a, b: nt.links.new(a, b)
    try: m.surface_render_method = "BLENDED"
    except Exception: pass
    o = N.new("ShaderNodeOutputMaterial"); tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (P["inv_r"], P["inv_r"], P["inv_r"] * 2.2); mp.inputs["Location"].default_value = (P["seed"] * 2.3, 0, 0)
    link(nt, tc.outputs["Object"], mp.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 4.0; nz.inputs["Detail"].default_value = 12; nz.inputs["Distortion"].default_value = 0.5
    link(nt, mp.outputs["Vector"], nz.inputs["Vector"])
    cov = _ramp(nt, N, link, nz.outputs["Fac"], [(1.0 - P["clouds"], (0, 0, 0)), (1.0 - P["clouds"] + 0.18, (1, 1, 1))])
    bw = N.new("ShaderNodeRGBToBW"); link(nt, cov.outputs["Color"], bw.inputs["Color"])
    d = N.new("ShaderNodeBsdfPrincipled"); d.inputs["Base Color"].default_value = (0.42, 0.43, 0.46, 1); d.inputs["Roughness"].default_value = 1
    link(nt, bw.outputs["Val"], d.inputs["Alpha"]); link(nt, d.outputs["BSDF"], o.inputs["Surface"]); return m

def atmo_material(P):
    """Rim glow that follows the light: bright blue on the day limb, orange at the terminator, none on the night limb."""
    m = bpy.data.materials.new("planet_atmo_real"); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; N.clear(); link = lambda _t, a, b: nt.links.new(a, b)
    try: m.surface_render_method = "BLENDED"
    except Exception: pass
    o = N.new("ShaderNodeOutputMaterial"); lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.1
    rim = _math(nt, N, link, "POWER", lw.outputs["Facing"], 2.5)
    lit = _lit(nt, N, link)
    day = _math(nt, N, link, "MULTIPLY", lit, 6.0)
    col = _ramp(nt, N, link, day, [(0.0, P["sunset"]), (0.35, P["atmo"]), (1.0, P["atmo"])])
    strength = _math(nt, N, link, "MULTIPLY", _math(nt, N, link, "MULTIPLY", rim, _math(nt, N, link, "ADD", day, 0.04)), P["atmo_strength"], False)
    em = N.new("ShaderNodeEmission"); link(nt, col.outputs["Color"], em.inputs["Color"]); link(nt, strength, em.inputs["Strength"])
    tr = N.new("ShaderNodeBsdfTransparent"); add = N.new("ShaderNodeAddShader")
    link(nt, em.outputs["Emission"], add.inputs[0]); link(nt, tr.outputs["BSDF"], add.inputs[1]); link(nt, add.outputs["Shader"], o.inputs["Surface"]); return m

def apply(sc, overrides=None):
    P = dict(PARAMS, **(overrides or {}))
    pl = sc.objects.get("planet1")
    if not pl: print("PLANET_REAL no planet1"); return False
    P["inv_r"] = 1.0 / max(max(abs(c) for v in pl.data.vertices for c in v.co), 1e-6)
    pl.data.materials.clear(); pl.data.materials.append(surface_material(P))
    cl = sc.objects.get("planet_clouds")
    if not cl:
        cl = pl.copy(); cl.data = pl.data.copy(); cl.name = "planet_clouds"; sc.collection.objects.link(cl); cl.scale = pl.scale * 1.008
        cl.animation_data_clear()
        if pl.animation_data and pl.animation_data.action: pass
        cl.parent = pl.parent; cl.matrix_world = pl.matrix_world.copy(); cl.scale = [v * 1.008 for v in pl.scale]
    cl.data.materials.clear(); cl.data.materials.append(cloud_material(P)); cl.visible_shadow = False
    at = sc.objects.get("atmosphere")
    if at: at.data.materials.clear(); at.data.materials.append(atmo_material(P)); at.scale = [v * 1.035 for v in pl.scale]
    for ob in (pl, cl, at):   # never ink-lined
        if ob:
            for c in list(ob.users_collection):
                if c.name == "HERO_SHIPS": c.objects.unlink(ob)
    print("PLANET_REAL", {k: P[k] for k in ("seed", "sea_level", "clouds")}); return True
