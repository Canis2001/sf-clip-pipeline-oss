# 機体の塗装デザイン（リバリー）。セル調シェーダーの「色」を、1色塗りから塗り分けに変える。
#   上面/下面の2トーン、境目の細い差し色ライン、背骨のストライプ、艦首の帯、パネルライン（細い溝）。
#   座標は機体ローカル（全長およそ1、艦首+Y、上+Z、右舷+X）。anime_look.py が paint_* を差し替えるときに使う。
#   つまみは LIVERIES を書き換えるか、scene_plan.json の "livery" で上書きする。デザインはオリジナル（既存作品の塗装は写さない）。
import bpy

def srgb(c):
    return tuple(((v / 255) / 12.92) if v / 255 <= 0.04045 else (((v / 255) + 0.055) / 1.055) ** 2.4 for v in c)

LIVERIES = {
    # 重装甲戦艦: マスタード黄の上面、炭色の下面と艦底、境目に朱の差し色、艦首に炭色の帯、上面に細い白線2本
    "yellow": dict(top=(226, 172, 58), bottom=(44, 46, 54), split_z=-0.005, accent=(214, 70, 38), accent_w=0.012,
                   spine=(238, 232, 214), spine_w=0.006, spine_gap=0.05, bow_band=(44, 46, 54), bow_y=0.36,
                   panel=14.0, panel_dark=0.78, rim=0.25),
    # 高速巡洋艦: コバルトの上面、明るいグレーの腹、背骨に白い太線、境目にシアンの差し色、翼端は濃紺
    "blue": dict(top=(46, 96, 186), bottom=(150, 158, 172), split_z=-0.01, accent=(70, 220, 255), accent_w=0.01,
                 spine=(232, 238, 246), spine_w=0.022, spine_gap=0.0, bow_band=(22, 40, 92), bow_y=0.42,
                 tip=(22, 40, 92), tip_x=0.3, panel=18.0, panel_dark=0.8, rim=0.35),
}

def toon_livery(name, L, shade_mul=0.62, deep_mul=0.42):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; N.clear(); lk = nt.links.new
    def math(op, a, b=None, clamp=False):
        n = N.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: lk(v, n.inputs[i])
        return n.outputs[0]
    def mix(fac, a, b):
        n = N.new("ShaderNodeMix"); n.data_type = "RGBA"; lk(fac, n.inputs["Factor"])
        for sock, v in (("A", a), ("B", b)):
            if isinstance(v, tuple): n.inputs[sock].default_value = (*srgb(v), 1)
            else: lk(v, n.inputs[sock])
        return n.outputs["Result"]
    o = N.new("ShaderNodeOutputMaterial"); tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ"); lk(tc.outputs["Object"], sep.inputs["Vector"]); X, Y, Z = sep.outputs["X"], sep.outputs["Y"], sep.outputs["Z"]
    ax = math("ABSOLUTE", X)
    # 2-tone: top colour above split_z, bottom below
    col = mix(math("LESS_THAN", Z, L["split_z"]), L["top"], L["bottom"])
    # accent line along the split
    near = math("LESS_THAN", math("ABSOLUTE", math("SUBTRACT", Z, L["split_z"])), L["accent_w"])
    col = mix(near, col, L["accent"])
    # spine stripe(s) on the top surface: one wide stripe (gap 0) or two thin lines at +-gap
    on_top = math("GREATER_THAN", Z, L["split_z"] + 0.02)
    sp = math("LESS_THAN", math("ABSOLUTE", math("SUBTRACT", ax, L["spine_gap"])), L["spine_w"])
    col = mix(math("MULTIPLY", sp, on_top), col, L["spine"])
    # bow band and (optional) dark wing tips
    col = mix(math("GREATER_THAN", Y, L["bow_y"]), col, L["bow_band"])
    if "tip" in L: col = mix(math("GREATER_THAN", ax, L["tip_x"]), col, L["tip"])
    # panel lines: thin grooves from a brick grid laid over the hull (top view), darker by panel_dark
    br = N.new("ShaderNodeTexBrick"); br.inputs["Scale"].default_value = L["panel"]; br.inputs["Mortar Size"].default_value = 0.012
    br.inputs["Color1"].default_value = br.inputs["Color2"].default_value = (1, 1, 1, 1); br.inputs["Mortar"].default_value = (L["panel_dark"],) * 3 + (1,)
    br.offset = 0.5; br.squash = 1.0
    mp = N.new("ShaderNodeCombineXYZ"); lk(Y, mp.inputs["X"]); lk(X, mp.inputs["Y"]); lk(mp.outputs["Vector"], br.inputs["Vector"])
    pm = N.new("ShaderNodeMix"); pm.data_type = "RGBA"; pm.blend_type = "MULTIPLY"; pm.inputs["Factor"].default_value = 1
    lk(col, pm.inputs["A"]); lk(br.outputs["Color"], pm.inputs["B"]); col = pm.outputs["Result"]
    # cel light: 3 constant steps (deep / shade / lit) times the livery colour, + cool rim
    d = N.new("ShaderNodeBsdfDiffuse"); s2r = N.new("ShaderNodeShaderToRGB"); lk(d.outputs["BSDF"], s2r.inputs["Shader"])
    bw = N.new("ShaderNodeRGBToBW"); lk(s2r.outputs["Color"], bw.inputs["Color"])
    cr = N.new("ShaderNodeValToRGB"); cr.color_ramp.interpolation = "CONSTANT"; E = cr.color_ramp.elements
    E[0].position = 0.0; E[0].color = (deep_mul,) * 3 + (1,); E[1].position = 0.12; E[1].color = (shade_mul,) * 3 + (1,); e = E.new(0.35); e.color = (1, 1, 1, 1)
    lk(bw.outputs["Val"], cr.inputs["Fac"])
    lit = N.new("ShaderNodeMix"); lit.data_type = "RGBA"; lit.blend_type = "MULTIPLY"; lit.inputs["Factor"].default_value = 1
    lk(col, lit.inputs["A"]); lk(cr.outputs["Color"], lit.inputs["B"]); out = lit.outputs["Result"]
    # metallic cel highlight (theatrical 3DCG anime look): a hard-edged specular patch on top of the cel steps
    if L.get("spec", 0.35):
        gl = N.new("ShaderNodeBsdfGlossy")
        if "Roughness" in gl.inputs: gl.inputs["Roughness"].default_value = 0.28
        s2 = N.new("ShaderNodeShaderToRGB"); lk(gl.outputs[0], s2.inputs["Shader"])
        b2 = N.new("ShaderNodeRGBToBW"); lk(s2.outputs["Color"], b2.inputs["Color"])
        hr = N.new("ShaderNodeValToRGB"); hr.color_ramp.interpolation = "CONSTANT"; H2 = hr.color_ramp.elements
        H2[0].color = (0, 0, 0, 1); H2[1].position = 0.55; sp_ = L.get("spec", 0.35); H2[1].color = (sp_, sp_, sp_ * 0.95, 1)
        lk(b2.outputs["Val"], hr.inputs["Fac"])
        ad0 = N.new("ShaderNodeMix"); ad0.data_type = "RGBA"; ad0.blend_type = "ADD"; ad0.inputs["Factor"].default_value = 1
        lk(out, ad0.inputs["A"]); lk(hr.outputs["Color"], ad0.inputs["B"]); out = ad0.outputs["Result"]
    if L.get("rim"):
        lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.2
        rr = N.new("ShaderNodeValToRGB"); rr.color_ramp.interpolation = "CONSTANT"; rr.color_ramp.elements[1].position = 0.75
        rr.color_ramp.elements[0].color = (0, 0, 0, 1); r = L["rim"]; rr.color_ramp.elements[1].color = (r, r, r * 1.1, 1)
        lk(lw.outputs["Facing"], rr.inputs["Fac"])
        ad = N.new("ShaderNodeMix"); ad.data_type = "RGBA"; ad.blend_type = "ADD"; ad.inputs["Factor"].default_value = 1
        lk(out, ad.inputs["A"]); lk(rr.outputs["Color"], ad.inputs["B"]); out = ad.outputs["Result"]
    em = N.new("ShaderNodeEmission"); lk(out, em.inputs["Color"]); lk(em.outputs["Emission"], o.inputs["Surface"])
    return m

def hull_bevel(ob, width=0.004):
    """Small bevel on hard edges: catches a bright cel highlight and makes the ink line read as a machined edge."""
    if ob.type != "MESH" or ob.modifiers.get("liv_bevel"): return
    bv = ob.modifiers.new("liv_bevel", "BEVEL"); bv.width = width; bv.segments = 1; bv.limit_method = "ANGLE"; bv.angle_limit = 0.6
    try: bv.harden_normals = True
    except Exception: pass
