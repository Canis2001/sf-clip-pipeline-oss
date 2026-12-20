# Cel shading that keeps a ship's own surface detail.
# Imported hulls (OpenClaw v6) paint their armour procedurally: three wave textures for panel seams, ambient
# occlusion and bevel for edge wear, noise for grime, mixed into Base Color. auto_toon used to read one average
# colour from that tree and throw the rest away: the 333 m battleship came out as one flat orange (2026-12-20,
# "the ship surface is flat"). Here the Base Color network stays; only the lighting becomes cel steps:
#   colour = base_colour_network x step(diffuse light) + rim + the material's own emission
import bpy


def _link(nt, a, b):
    nt.links.new(a, b)


def toon_keep(m, deep=0.42, shade=0.66, rim=0.22, name=None):
    """Copy of material m with its Principled BSDF replaced by cel lighting x its own colour network.
    Returns None when m has no Principled BSDF (the caller falls back)."""
    if not (m and m.use_nodes):
        return None
    p = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    out = next((n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) or \
        next((n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if p is None or out is None:
        return None
    t = m.copy()
    t.name = name or ("toon_keep_" + m.name)
    nt = t.node_tree; N = nt.nodes
    p = next(n for n in N if n.type == "BSDF_PRINCIPLED")
    out = next(n for n in N if n.type == "OUTPUT_MATERIAL")
    # the colour: whatever feeds Base Color (panel seams, wear, grime), or its plain value
    bc = p.inputs["Base Color"]
    if bc.is_linked:
        col = bc.links[0].from_socket
    else:
        rgb = N.new("ShaderNodeRGB"); rgb.outputs[0].default_value = bc.default_value; col = rgb.outputs[0]
    # light steps: lit / shade / deep, from a plain diffuse that keeps the normal map / bump of the original
    d = N.new("ShaderNodeBsdfDiffuse")
    if p.inputs["Normal"].is_linked:
        _link(nt, p.inputs["Normal"].links[0].from_socket, d.inputs["Normal"])
    s2r = N.new("ShaderNodeShaderToRGB"); _link(nt, d.outputs["BSDF"], s2r.inputs["Shader"])
    bw = N.new("ShaderNodeRGBToBW"); _link(nt, s2r.outputs["Color"], bw.inputs["Color"])
    cr = N.new("ShaderNodeValToRGB"); cr.color_ramp.interpolation = "CONSTANT"; E = cr.color_ramp.elements
    E[0].position = 0.0; E[0].color = (deep, deep, deep * 1.06, 1)      # a touch of blue in the deep shadow
    E[1].position = 0.12; E[1].color = (shade, shade, shade * 1.03, 1)
    e = E.new(0.35); e.color = (1, 1, 1, 1)
    _link(nt, bw.outputs["Val"], cr.inputs["Fac"])
    mul = N.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1
    _link(nt, col, mul.inputs["A"]); _link(nt, cr.outputs["Color"], mul.inputs["B"])
    res = mul.outputs["Result"]
    if rim:
        lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.2
        rr = N.new("ShaderNodeValToRGB"); rr.color_ramp.interpolation = "CONSTANT"; rr.color_ramp.elements[1].position = 0.75
        rr.color_ramp.elements[0].color = (0, 0, 0, 1); rr.color_ramp.elements[1].color = (rim * 0.9, rim, rim * 1.15, 1)
        _link(nt, lw.outputs["Facing"], rr.inputs["Fac"])
        ad = N.new("ShaderNodeMix"); ad.data_type = "RGBA"; ad.blend_type = "ADD"; ad.inputs["Factor"].default_value = 1
        _link(nt, res, ad.inputs["A"]); _link(nt, rr.outputs["Color"], ad.inputs["B"]); res = ad.outputs["Result"]
    em = N.new("ShaderNodeEmission"); _link(nt, res, em.inputs["Color"]); em.inputs["Strength"].default_value = 1.0
    shader = em.outputs["Emission"]
    # the material's own glow (window strips, running lights painted into the armour) stays on top
    es = p.inputs.get("Emission Strength")
    if es is not None and (es.is_linked or es.default_value > 0.0):
        ec = p.inputs["Emission Color"]
        if ec.is_linked or max(ec.default_value[:3]) > 0.0:
            ge = N.new("ShaderNodeEmission")
            if ec.is_linked:
                _link(nt, ec.links[0].from_socket, ge.inputs["Color"])
            else:
                ge.inputs["Color"].default_value = ec.default_value
            if es.is_linked:
                _link(nt, es.links[0].from_socket, ge.inputs["Strength"])
            else:
                ge.inputs["Strength"].default_value = es.default_value
            add = N.new("ShaderNodeAddShader"); _link(nt, shader, add.inputs[0]); _link(nt, ge.outputs["Emission"], add.inputs[1])
            shader = add.outputs["Shader"]
    for l in list(out.inputs["Surface"].links):
        nt.links.remove(l)
    _link(nt, shader, out.inputs["Surface"])
    return t
