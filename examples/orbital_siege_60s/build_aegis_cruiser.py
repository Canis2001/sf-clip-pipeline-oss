import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# ==============================================================================
# AEGIS Exploration Cruiser (~300m) - Turn 1b Hollywood Lookdev Upgrade
# Right-handed meters: +Z up, +Y bow (forward), +X starboard
# ==============================================================================

OUTPUT_BLEND = "aegis_cruiser.blend"

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def ensure_collection(name, parent=None):
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col

def link_obj(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)

def set_smooth_with_bevel(obj, bevel_width=0.08, segments=2, angle_limit=35.0):
    mesh = obj.data
    for p in mesh.polygons:
        p.use_smooth = True
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = bevel_width
    bev.segments = segments
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(angle_limit)
    bev.harden_normals = False
    wn = obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
    wn.keep_sharp = True

def create_mesh_obj(name, bm, col, parent, mat=None, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, col)
    obj.parent = parent
    if mat is not None:
        obj.data.materials.append(mat)
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    return obj

# ------------------------------------------------------------------------------
# Materials
# ------------------------------------------------------------------------------
def build_aztec_hull_material(name="AEGIS_Aztec_Titanium"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (1100, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (800, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    texcoord = nt.nodes.new("ShaderNodeTexCoord")
    texcoord.location = (-900, 0)

    # Layer 1: Large Aztec Brick grid (Object coords)
    brick1 = nt.nodes.new("ShaderNodeTexBrick")
    brick1.location = (-550, 260)
    brick1.offset = 0.5
    brick1.offset_frequency = 2
    brick1.squash = 1.0
    brick1.inputs["Scale"].default_value = 0.14
    brick1.inputs["Mortar Size"].default_value = 0.014
    brick1.inputs["Mortar Smooth"].default_value = 0.15
    brick1.inputs["Bias"].default_value = 0.0
    brick1.inputs["Brick Width"].default_value = 1.8
    brick1.inputs["Row Height"].default_value = 0.85
    brick1.inputs["Color1"].default_value = (0.68, 0.72, 0.77, 1.0)   # Cool pearl-silver
    brick1.inputs["Color2"].default_value = (0.76, 0.74, 0.70, 1.0)   # Pale warm titanium
    brick1.inputs["Mortar"].default_value = (0.28, 0.31, 0.35, 1.0)   # Crisp panel seam
    nt.links.new(texcoord.outputs["Object"], brick1.inputs["Vector"])

    # Layer 2: Secondary mid-slate panel Voronoi (randomness=0.0)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.location = (-550, -60)
    vor.feature = 'F1'
    vor.inputs["Scale"].default_value = 0.22
    vor.inputs["Randomness"].default_value = 0.0
    nt.links.new(texcoord.outputs["Object"], vor.inputs["Vector"])

    ramp_vor = nt.nodes.new("ShaderNodeValToRGB")
    ramp_vor.location = (-300, -60)
    ramp_vor.color_ramp.elements[0].position = 0.15
    ramp_vor.color_ramp.elements[0].color = (0.48, 0.53, 0.59, 1.0)
    ramp_vor.color_ramp.elements[1].position = 0.65
    ramp_vor.color_ramp.elements[1].color = (0.78, 0.80, 0.83, 1.0)
    nt.links.new(vor.outputs["Color"], ramp_vor.inputs["Fac"])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = 'RGBA'
    mix_col.blend_type = 'MIX'
    mix_col.location = (-40, 180)
    mix_col.inputs["Factor"].default_value = 0.32
    nt.links.new(brick1.outputs["Color"], mix_col.inputs["A"])
    nt.links.new(ramp_vor.outputs["Color"], mix_col.inputs["B"])

    # Layer 3: Fine micro-panel Brick
    brick2 = nt.nodes.new("ShaderNodeTexBrick")
    brick2.location = (-550, -340)
    brick2.offset = 0.25
    brick2.inputs["Scale"].default_value = 0.45
    brick2.inputs["Mortar Size"].default_value = 0.012
    brick2.inputs["Mortar Smooth"].default_value = 0.1
    brick2.inputs["Brick Width"].default_value = 2.2
    brick2.inputs["Row Height"].default_value = 0.7
    brick2.inputs["Color1"].default_value = (0.95, 0.96, 0.98, 1.0)
    brick2.inputs["Color2"].default_value = (0.85, 0.87, 0.90, 1.0)
    brick2.inputs["Mortar"].default_value = (0.35, 0.38, 0.42, 1.0)
    nt.links.new(texcoord.outputs["Object"], brick2.inputs["Vector"])

    mix_fine = nt.nodes.new("ShaderNodeMix")
    mix_fine.data_type = 'RGBA'
    mix_fine.blend_type = 'MULTIPLY'
    mix_fine.location = (180, 180)
    mix_fine.inputs["Factor"].default_value = 0.35
    nt.links.new(mix_col.outputs["Result"], mix_fine.inputs["A"])
    nt.links.new(brick2.outputs["Color"], mix_fine.inputs["B"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (180, 380)
    ao.samples = 8
    ao.inputs["Distance"].default_value = 2.5
    nt.links.new(mix_fine.outputs["Result"], ao.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = 'RGBA'
    mix_ao.blend_type = 'MULTIPLY'
    mix_ao.location = (450, 220)
    mix_ao.inputs["Factor"].default_value = 0.40
    nt.links.new(mix_fine.outputs["Result"], mix_ao.inputs["A"])
    nt.links.new(ao.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    map_met = nt.nodes.new("ShaderNodeMapRange")
    map_met.location = (450, 0)
    map_met.inputs["From Min"].default_value = 0.0
    map_met.inputs["From Max"].default_value = 1.0
    map_met.inputs["To Min"].default_value = 0.68
    map_met.inputs["To Max"].default_value = 0.88
    nt.links.new(brick1.outputs["Fac"], map_met.inputs["Value"])
    nt.links.new(map_met.outputs["Result"], bsdf.inputs["Metallic"])

    map_rough = nt.nodes.new("ShaderNodeMapRange")
    map_rough.location = (450, -200)
    map_rough.inputs["From Min"].default_value = 0.0
    map_rough.inputs["From Max"].default_value = 1.0
    map_rough.inputs["To Min"].default_value = 0.22
    map_rough.inputs["To Max"].default_value = 0.44
    nt.links.new(vor.outputs["Distance"], map_rough.inputs["Value"])
    nt.links.new(map_rough.outputs["Result"], bsdf.inputs["Roughness"])

    math_bump = nt.nodes.new("ShaderNodeMath")
    math_bump.operation = 'ADD'
    math_bump.location = (220, -340)
    nt.links.new(brick1.outputs["Fac"], math_bump.inputs[0])
    nt.links.new(brick2.outputs["Fac"], math_bump.inputs[1])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (500, -380)
    bump.inputs["Strength"].default_value = 0.11
    bump.inputs["Distance"].default_value = 0.15
    nt.links.new(math_bump.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat

def build_gunmetal_mat(name="AEGIS_Dark_Gunmetal"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.14, 0.16, 0.19, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.88
    bsdf.inputs["Roughness"].default_value = 0.28
    return mat

def build_emission_mat(name, color, strength):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.1
    bsdf.inputs["Roughness"].default_value = 0.15
    bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat

def build_cobalt_coil_mat(name="AEGIS_Cobalt_Plasma"):
    """Rich deep cobalt-sapphire plasma coil with subtle vertical energy falloff (AgX-safe)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (700, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (420, 0)
    bsdf.inputs["Base Color"].default_value = (0.04, 0.16, 0.45, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.15
    bsdf.inputs["Roughness"].default_value = 0.12
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Subtle Fresnel/Facing falloff so edges of each coil segment look recessed inside dark housing
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-220, -100)
    lw.inputs["Blend"].default_value = 0.35

    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.location = (0, -100)
    inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-100, 120)
    ramp.color_ramp.elements[0].position = 0.2
    ramp.color_ramp.elements[0].color = (0.03, 0.18, 0.72, 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.10, 0.44, 1.0, 1.0)
    nt.links.new(inv.outputs["Value"], ramp.inputs["Fac"])

    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    mul.location = (200, -100)
    mul.inputs[1].default_value = 3.8
    nt.links.new(inv.outputs["Value"], mul.inputs[0])

    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(mul.outputs["Value"], bsdf.inputs["Emission Strength"])
    return mat

def build_glass_shell_mat(name="AEGIS_Amber_Glass"):
    """Glossy dark-tinted glass dome over the amber-crimson collector core."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.85, 0.22, 0.04, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.05
    bsdf.inputs["Roughness"].default_value = 0.04
    bsdf.inputs["Transmission Weight"].default_value = 0.88
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Emission Color"].default_value = (1.0, 0.24, 0.03, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 0.35
    return mat

def build_clustered_window_mat(name="AEGIS_Clustered_Windows", scale_brick=0.38):
    """Clustered decks of warm-cream (1.0, 0.86, 0.65) and cool-white (0.85, 0.94, 1.0)
    cabin windows with ~38% lit bays and irregular dark unlit bays (deterministic, zero speckle)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (620, 0)
    bsdf.inputs["Base Color"].default_value = (0.03, 0.035, 0.045, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.75
    bsdf.inputs["Roughness"].default_value = 0.18
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-700, 0)

    # Fine window bricks (cabin bays)
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.location = (-360, 140)
    brick.offset = 0.5
    brick.inputs["Scale"].default_value = scale_brick
    brick.inputs["Mortar Size"].default_value = 0.18
    brick.inputs["Mortar Smooth"].default_value = 0.02
    brick.inputs["Brick Width"].default_value = 1.8
    brick.inputs["Row Height"].default_value = 0.45
    brick.inputs["Color1"].default_value = (1.0, 0.86, 0.65, 1.0)   # Warm cream
    brick.inputs["Color2"].default_value = (0.85, 0.94, 1.0, 1.0)   # Cool white
    brick.inputs["Mortar"].default_value = (0.01, 0.01, 0.015, 1.0) # Dark frame
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])

    # Deterministic cluster mask (Voronoi randomness=0.0 -> crisp bay clusters, ~40% lit)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.location = (-360, -180)
    vor.feature = 'F1'
    vor.inputs["Scale"].default_value = 0.14
    vor.inputs["Randomness"].default_value = 0.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])

    # Threshold Voronoi Color.R so ~40% of clusters are ON, 60% OFF
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.location = (-140, -180)
    nt.links.new(vor.outputs["Color"], sep.inputs["Color"])

    gt = nt.nodes.new("ShaderNodeMath")
    gt.operation = 'GREATER_THAN'
    gt.location = (60, -180)
    gt.inputs[1].default_value = 0.58
    nt.links.new(sep.outputs["Red"], gt.inputs[0])

    # Brick active = 1.0 - Mortar Fac
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.location = (60, 0)
    inv.inputs[0].default_value = 1.0
    nt.links.new(brick.outputs["Fac"], inv.inputs[1])

    mask = nt.nodes.new("ShaderNodeMath")
    mask.operation = 'MULTIPLY'
    mask.location = (240, -80)
    nt.links.new(inv.outputs["Value"], mask.inputs[0])
    nt.links.new(gt.outputs["Value"], mask.inputs[1])

    strength = nt.nodes.new("ShaderNodeMath")
    strength.operation = 'MULTIPLY'
    strength.location = (420, -80)
    strength.inputs[1].default_value = 3.8
    nt.links.new(mask.outputs["Value"], strength.inputs[0])

    nt.links.new(brick.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(strength.outputs["Value"], bsdf.inputs["Emission Strength"])
    return mat

# ------------------------------------------------------------------------------
# Geometry Builders
# ------------------------------------------------------------------------------
def build_saucer(col, root, mats):
    """Primary Saucer Hull: ~136m diameter at y=+68, z=+26, 96 radial segments."""
    cy, cz = 68.0, 26.0
    segs = 96

    profile = [
        (0.0,   12.8),
        (11.0,  12.4),
        (18.0,  10.2),
        (24.0,   9.6),
        (25.5,   8.3),
        (28.5,   8.3),
        (30.0,   9.1),
        (46.0,   6.4),
        (54.0,   4.8),
        (55.5,   3.9),
        (58.0,   3.9),
        (59.5,   4.3),
        (66.8,   1.7),
        (68.0,   0.7),
        (68.0,  -0.7),
        (66.8,  -1.7),
        (59.0,  -3.6),
        (56.5,  -3.3),
        (54.5,  -3.3),
        (53.0,  -4.1),
        (34.0,  -7.2),
        (22.0,  -8.4),
        (18.0,  -9.2),
        (10.0, -10.8),
        (0.0,  -11.4),
    ]

    bm = bmesh.new()
    rings = []
    for r, dz in profile:
        if r == 0.0:
            rings.append([bm.verts.new((0.0, cy, cz + dz))])
        else:
            ring = []
            for i in range(segs):
                a = 2.0 * math.pi * i / segs
                ring.append(bm.verts.new((r * math.sin(a), cy + r * math.cos(a), cz + dz)))
            rings.append(ring)

    for idx in range(len(rings) - 1):
        r0, r1 = rings[idx], rings[idx + 1]
        if len(r0) == 1:
            c = r0[0]
            for i in range(segs):
                bm.faces.new((c, r1[(i + 1) % segs], r1[i]))
        elif len(r1) == 1:
            c = r1[0]
            for i in range(segs):
                bm.faces.new((r0[i], r0[(i + 1) % segs], c))
        else:
            for i in range(segs):
                ni = (i + 1) % segs
                bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    saucer_obj = create_mesh_obj("AEGIS_Saucer_Hull", bm, col, root, mats["aztec"])
    set_smooth_with_bevel(saucer_obj, bevel_width=0.12, segments=2, angle_limit=35.0)

    # Outer rim clustered cabin windows + subtle dorsal ring viewport arc
    bm_win = bmesh.new()
    r_w = 68.06
    z_top, z_bot = cz + 0.48, cz - 0.48
    top_v, bot_v = [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        x = r_w * math.sin(a)
        y = cy + r_w * math.cos(a)
        top_v.append(bm_win.verts.new((x, y, z_top)))
        bot_v.append(bm_win.verts.new((x, y, z_bot)))
    for i in range(segs):
        ni = (i + 1) % segs
        bm_win.faces.new((top_v[i], top_v[ni], bot_v[ni], bot_v[i]))

    # Subtle dorsal deck viewport arc at r=28.6..29.6
    r_in_w, r_out_w = 28.6, 29.5
    z_w_in, z_w_out = cz + 8.65, cz + 9.05
    in_v, out_v = [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        in_v.append(bm_win.verts.new((r_in_w * math.sin(a), cy + r_in_w * math.cos(a), z_w_in)))
        out_v.append(bm_win.verts.new((r_out_w * math.sin(a), cy + r_out_w * math.cos(a), z_w_out)))
    for i in range(segs):
        ni = (i + 1) % segs
        bm_win.faces.new((in_v[i], in_v[ni], out_v[ni], out_v[i]))

    create_mesh_obj("AEGIS_Saucer_RimWindows", bm_win, col, root, mats["windows"], smooth=False)

    # Radial armor seam ribs (24 clean ribs across dorsal saucer)
    bm_ribs = bmesh.new()
    for k in range(24):
        a = 2.0 * math.pi * k / 24.0
        ca, sa = math.cos(a), math.sin(a)
        w = 0.28
        r_in, r_out = 29.5, 65.5
        z_in, z_out = cz + 9.20, cz + 2.05
        nx, ny = -ca * w, sa * w
        v1 = bm_ribs.verts.new((r_in * sa - nx, cy + r_in * ca - ny, z_in))
        v2 = bm_ribs.verts.new((r_in * sa + nx, cy + r_in * ca + ny, z_in))
        v3 = bm_ribs.verts.new((r_out * sa + nx, cy + r_out * ca + ny, z_out))
        v4 = bm_ribs.verts.new((r_out * sa - nx, cy + r_out * ca - ny, z_out))
        bm_ribs.faces.new((v1, v2, v3, v4))
    ribs_obj = create_mesh_obj("AEGIS_Saucer_RadialRibs", bm_ribs, col, root, mats["gunmetal"], smooth=False)
    sol = ribs_obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.25
    sol.offset = 1.0

    # Upper Bridge Superstructure Tiers & Illuminated Bridge Dome
    bm_br = bmesh.new()
    bmesh.ops.create_cone(bm_br, cap_ends=True, cap_tris=False, segments=48,
                          radius1=13.5, radius2=11.0, depth=2.6,
                          matrix=Matrix.Translation((0, cy - 1.5, cz + 13.0)))
    bmesh.ops.create_cone(bm_br, cap_ends=True, cap_tris=False, segments=48,
                          radius1=7.8, radius2=6.0, depth=2.2,
                          matrix=Matrix.Translation((0, cy - 1.0, cz + 15.1)))
    bmesh.ops.create_cube(bm_br, size=1.0,
                          matrix=Matrix.Translation((0, cy - 16.0, cz + 11.4)) @ Matrix.Diagonal((10.0, 14.0, 2.8, 1.0)))
    br_obj = create_mesh_obj("AEGIS_Bridge_Superstructure", bm_br, col, root, mats["aztec"])
    set_smooth_with_bevel(br_obj, bevel_width=0.18, segments=2)

    bm_dome = bmesh.new()
    bmesh.ops.create_uvsphere(bm_dome, u_segments=32, v_segments=16, radius=3.4,
                              matrix=Matrix.Translation((0, cy - 1.0, cz + 16.0)) @ Matrix.Diagonal((1.0, 1.2, 0.45, 1.0)))
    create_mesh_obj("AEGIS_Bridge_Skylight", bm_dome, col, root, mats["cyan_glow"])

    # Dorsal & Ventral Phaser Emitter Ring Arcs
    for tag, z_rail, arc_deg in [("Dorsal", cz + 5.65, 220), ("Ventral", cz - 4.75, 200)]:
        bm_ph = bmesh.new()
        r_ph = 50.5
        n_seg = 48
        half_a = math.radians(arc_deg / 2.0)
        pts = [Vector((r_ph * math.sin(-half_a + 2.0 * half_a * (i / n_seg)),
                       cy + r_ph * math.cos(-half_a + 2.0 * half_a * (i / n_seg)), z_rail))
               for i in range(n_seg + 1)]
        w_half = 0.55
        prev_l, prev_r = None, None
        for p in pts:
            radial = Vector((p.x, p.y - cy, 0.0)).normalized()
            vl = bm_ph.verts.new(p - radial * w_half)
            vr = bm_ph.verts.new(p + radial * w_half)
            if prev_l is not None:
                bm_ph.faces.new((prev_l, prev_r, vr, vl))
            prev_l, prev_r = vl, vr
        ph_obj = create_mesh_obj(f"AEGIS_PhaserRail_{tag}", bm_ph, col, root, mats["gunmetal"], smooth=False)
        sol_ph = ph_obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol_ph.thickness = 0.35
        sol_ph.offset = 1.0 if tag == "Dorsal" else -1.0

    # Aft Saucer Impulse Exhausts
    bm_imp = bmesh.new()
    for sx in (-12.0, 12.0):
        bmesh.ops.create_cube(bm_imp, size=1.0,
                              matrix=Matrix.Translation((sx, cy - 58.0, cz + 3.4)) @ Matrix.Diagonal((10.5, 2.2, 1.4, 1.0)))
    create_mesh_obj("AEGIS_Saucer_ImpulseVents", bm_imp, col, root, mats["amber_glow"], smooth=False)

    # Running Navigation Lights
    nav_specs = [
        ("NavLight_Port", (-67.6, cy + 2.0, cz + 1.1), mats["red_nav"]),
        ("NavLight_Starboard", (67.6, cy + 2.0, cz + 1.1), mats["green_nav"]),
        ("NavLight_Aft", (0.0, cy - 67.6, cz + 1.1), mats["white_nav"]),
    ]
    for nname, pos, nmat in nav_specs:
        bm_n = bmesh.new()
        bmesh.ops.create_uvsphere(bm_n, u_segments=16, v_segments=10, radius=0.65,
                                  matrix=Matrix.Translation(pos))
        create_mesh_obj("AEGIS_" + nname, bm_n, col, root, nmat)

def build_neck(col, root, mats):
    """Swept Connecting Neck (y=+4..+42, z=-2..+20) + Torpedo Launch Bay."""
    bm = bmesh.new()
    stations = [
        (16.0, -7.0, 5.8, 22.0),
        (20.0,  0.0, 5.2, 20.0),
        (24.0,  7.0, 4.8, 19.0),
        (28.0, 14.0, 4.6, 18.0),
        (32.0, 20.0, 5.2, 18.5),
    ]
    ring_verts = []
    n_pts = 20
    for yc, zc, hw, hl in stations:
        ring = []
        for i in range(n_pts):
            a = 2.0 * math.pi * i / n_pts
            ca, sa = math.cos(a), math.sin(a)
            pinch = 1.0 if ca >= 0 else max(0.35, 1.0 + 0.65 * ca)
            ring.append(bm.verts.new((hw * sa * pinch, yc + hl * ca, zc)))
        ring_verts.append(ring)

    for s in range(len(ring_verts) - 1):
        r0, r1 = ring_verts[s], ring_verts[s + 1]
        for i in range(n_pts):
            ni = (i + 1) % n_pts
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    neck_obj = create_mesh_obj("AEGIS_Connecting_Neck", bm, col, root, mats["aztec"])
    set_smooth_with_bevel(neck_obj, bevel_width=0.12, segments=2)

    # Subtle lit viewport strips on neck flanks
    bm_nw = bmesh.new()
    for sx in (-1.0, 1.0):
        bmesh.ops.create_cube(bm_nw, size=1.0,
                              matrix=Matrix.Translation((sx * 4.9, 25.0, 8.0)) @ Matrix.Diagonal((0.3, 18.0, 0.8, 1.0)))
    create_mesh_obj("AEGIS_Neck_Windows", bm_nw, col, root, mats["windows"], smooth=False)

    # Forward Photonic Torpedo Launch Bay (recessed, subtle amber glow — no orange hull spill)
    bm_torp_housing = bmesh.new()
    bmesh.ops.create_cube(bm_torp_housing, size=1.0,
                          matrix=Matrix.Translation((0, 39.2, 1.5)) @ Matrix.Diagonal((7.6, 4.6, 3.0, 1.0)))
    th_obj = create_mesh_obj("AEGIS_Torpedo_Pod", bm_torp_housing, col, root, mats["gunmetal"])
    set_smooth_with_bevel(th_obj, bevel_width=0.15, segments=2)

    bm_tubes = bmesh.new()
    for tx in (-2.0, 2.0):
        bmesh.ops.create_cone(bm_tubes, cap_ends=True, cap_tris=False, segments=24,
                              radius1=0.72, radius2=0.72, depth=0.8,
                              matrix=Matrix.Translation((tx, 41.4, 1.5)) @ Matrix.Rotation(math.radians(90), 4, 'X'))
    create_mesh_obj("AEGIS_Torpedo_Apertures", bm_tubes, col, root, mats["torpedo_glow"])

def build_engineering_hull(col, root, mats):
    """Secondary Engineering Hull (~138m, y=-72..+66, z=-18) with clean normals + Deflector Dish."""
    zc = -18.0
    segs = 64

    # Smoothly interpolated stations with clean collar transition (no pinched normals)
    stations = [
        (65.0,  11.0, 11.0, 0.0),
        (63.0,  12.4, 12.2, 0.0),
        (58.0,  14.2, 13.8, 0.1),
        (46.0,  16.2, 15.2, 0.2),
        (20.0,  17.0, 15.8, 0.5),
        (-10.0, 15.6, 14.6, 0.8),
        (-36.0, 13.0, 12.2, 1.2),
        (-56.0, 10.2,  9.6, 1.6),
        (-72.0,  7.4,  7.2, 2.2),
    ]

    bm = bmesh.new()
    rings = []
    for y, rx, rz, dz in stations:
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ring.append(bm.verts.new((rx * math.sin(a), y, zc + dz + rz * math.cos(a))))
        rings.append(ring)

    for s in range(len(rings) - 1):
        r0, r1 = rings[s], rings[s + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    # Cap forward & aft cleanly with recessed inner rim so normals never wrap across sharp caps
    r_fwd = rings[0]
    c_fwd = bm.verts.new((0.0, 62.0, zc))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((r_fwd[i], r_fwd[ni], c_fwd))

    r_aft = rings[-1]
    c_aft = bm.verts.new((0.0, -68.0, zc + 2.2))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((r_aft[ni], r_aft[i], c_aft))

    eng_obj = create_mesh_obj("AEGIS_Engineering_Hull", bm, col, root, mats["aztec"])
    # EdgeSplit keeps the forward collar lip & aft shuttlebay lip crisp without dark shading gradients!
    es = eng_obj.modifiers.new("EdgeSplit", 'EDGE_SPLIT')
    es.split_angle = math.radians(38.0)

    # Ventral Belly Keel
    bm_keel = bmesh.new()
    bmesh.ops.create_cube(bm_keel, size=1.0,
                          matrix=Matrix.Translation((0, -2.0, zc - 15.5)) @ Matrix.Diagonal((3.2, 76.0, 3.2, 1.0)))
    keel_obj = create_mesh_obj("AEGIS_Engineering_Keel", bm_keel, col, root, mats["gunmetal"])
    set_smooth_with_bevel(keel_obj, bevel_width=0.15, segments=2)

    # Forward Deflector Dish (y=+64, z=-18): dark gunmetal stepped parabolic dish + electric sapphire core + 16 vanes
    bm_dish = bmesh.new()
    dish_prof = [
        (11.3, 65.3),
        (10.2, 64.0),
        (7.8,  61.8),
        (5.2,  60.2),
        (2.4,  59.2),
        (0.0,  58.8),
    ]
    d_rings = []
    for r, y_pos in dish_prof:
        if r == 0.0:
            d_rings.append([bm_dish.verts.new((0.0, y_pos, zc))])
        else:
            ring = []
            for i in range(segs):
                a = 2.0 * math.pi * i / segs
                ring.append(bm_dish.verts.new((r * math.sin(a), y_pos, zc + r * math.cos(a))))
            d_rings.append(ring)
    for idx in range(len(d_rings) - 1):
        r0, r1 = d_rings[idx], d_rings[idx + 1]
        if len(r1) == 1:
            c = r1[0]
            for i in range(segs):
                bm_dish.faces.new((r0[i], r0[(i + 1) % segs], c))
        else:
            for i in range(segs):
                ni = (i + 1) % segs
                bm_dish.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
    dish_obj = create_mesh_obj("AEGIS_Deflector_Dish", bm_dish, col, root, mats["gunmetal"])
    es_d = dish_obj.modifiers.new("EdgeSplit", 'EDGE_SPLIT')
    es_d.split_angle = math.radians(35.0)

    # Luminous Electric Sapphire-Cyan Deflector Core
    bm_core = bmesh.new()
    bmesh.ops.create_cone(bm_core, cap_ends=True, cap_tris=False, segments=36,
                          radius1=5.4, radius2=1.1, depth=6.2,
                          matrix=Matrix.Translation((0, 62.2, zc)) @ Matrix.Rotation(math.radians(-90), 4, 'X'))
    create_mesh_obj("AEGIS_Deflector_Core", bm_core, col, root, mats["cyan_glow"])

    # 16 Crisp Radial Deflector Vanes
    bm_fins = bmesh.new()
    for k in range(16):
        a = 2.0 * math.pi * k / 16.0
        rot = Matrix.Rotation(a, 4, 'Y')
        m = Matrix.Translation((0, 62.5, zc)) @ rot @ Matrix.Translation((0, 0, 6.8)) @ Matrix.Diagonal((0.32, 3.0, 6.4, 1.0))
        bmesh.ops.create_cube(bm_fins, size=1.0, matrix=m)
    create_mesh_obj("AEGIS_Deflector_Fins", bm_fins, col, root, mats["gunmetal"], smooth=False)

    # Aft Shuttlebay Clamshell Glow
    bm_bay = bmesh.new()
    bmesh.ops.create_cube(bm_bay, size=1.0,
                          matrix=Matrix.Translation((0, -69.5, zc + 2.2)) @ Matrix.Diagonal((8.8, 3.2, 5.2, 1.0)))
    create_mesh_obj("AEGIS_Shuttlebay_Glow", bm_bay, col, root, mats["torpedo_glow"], smooth=False)

def build_pylons_and_nacelles(col, root, mats):
    """Twin Swept Pylons & Elongated Plasma Nacelles (~128m long, x=+-46, y=-162..-34, z=+34)."""
    for side, sx in [("Port", -1.0), ("Starboard", 1.0)]:
        bm_py = bmesh.new()
        py_stations = [
            (sx * 10.0, -32.0, -10.0, 18.0, 2.2),
            (sx * 22.0, -48.0,   4.0, 15.0, 1.8),
            (sx * 35.0, -64.0,  18.0, 13.0, 1.5),
            (sx * 45.0, -76.0,  30.0, 11.5, 1.3),
        ]
        p_rings = []
        n_p = 16
        for px, py, pz, hl, hw in py_stations:
            ring = []
            for i in range(n_p):
                a = 2.0 * math.pi * i / n_p
                ca, sa = math.cos(a), math.sin(a)
                pinch = 1.0 if ca >= 0 else max(0.3, 1.0 + 0.7 * ca)
                ring.append(bm_py.verts.new((px + hw * sa * pinch, py + hl * ca, pz)))
            p_rings.append(ring)
        for s in range(len(p_rings) - 1):
            r0, r1 = p_rings[s], p_rings[s + 1]
            for i in range(n_p):
                ni = (i + 1) % n_p
                bm_py.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
        py_obj = create_mesh_obj(f"AEGIS_Pylon_{side}", bm_py, col, root, mats["aztec"])
        set_smooth_with_bevel(py_obj, bevel_width=0.10, segments=2)

        nx, nz = sx * 46.0, 34.0
        bm_nac = bmesh.new()
        n_segs = 48
        nac_prof = [
            (-36.0, 4.6, 5.2),
            (-42.0, 6.2, 6.8),
            (-60.0, 6.8, 7.4),
            (-108.0, 6.4, 7.0),
            (-145.0, 5.0, 5.5),
            (-160.0, 2.8, 3.2),
            (-163.5, 0.0, 0.0),
        ]
        n_rings = []
        for ny, rx, rz in nac_prof:
            if rx == 0.0:
                n_rings.append([bm_nac.verts.new((nx, ny, nz))])
            else:
                ring = []
                for i in range(n_segs):
                    a = 2.0 * math.pi * i / n_segs
                    ring.append(bm_nac.verts.new((nx + rx * math.sin(a), ny, nz + rz * math.cos(a))))
                n_rings.append(ring)
        for s in range(len(n_rings) - 1):
            r0, r1 = n_rings[s], n_rings[s + 1]
            if len(r1) == 1:
                c = r1[0]
                for i in range(n_segs):
                    bm_nac.faces.new((r0[i], r0[(i + 1) % n_segs], c))
            else:
                for i in range(n_segs):
                    ni = (i + 1) % n_segs
                    bm_nac.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
        nac_obj = create_mesh_obj(f"AEGIS_Nacelle_{side}", bm_nac, col, root, mats["aztec"])
        set_smooth_with_bevel(nac_obj, bevel_width=0.10, segments=2)

        # Rich Glowing Amber-Crimson Plasma Collector Core + Metallic Cage Grille + Glass Dome
        bm_col_core = bmesh.new()
        bmesh.ops.create_uvsphere(bm_col_core, u_segments=28, v_segments=16, radius=4.1,
                                  matrix=Matrix.Translation((nx, -35.8, nz)) @ Matrix.Diagonal((0.92, 1.35, 1.02, 1.0)))
        create_mesh_obj(f"AEGIS_CollectorCore_{side}", bm_col_core, col, root, mats["amber_crimson_glow"])

        # Thin dark metallic cage/ring grille over the collector dome
        bm_cage = bmesh.new()
        for k in range(8):
            a = math.pi * k / 8.0
            m = Matrix.Translation((nx, -35.2, nz)) @ Matrix.Rotation(a, 4, 'Y') @ Matrix.Diagonal((0.28, 12.2, 9.8, 1.0))
            bmesh.ops.create_cone(bm_cage, cap_ends=False, cap_tris=False, segments=24,
                                  radius1=0.5, radius2=0.5, depth=0.32,
                                  matrix=Matrix.Translation((nx, -35.2, nz)) @ Matrix.Rotation(a, 4, 'Y') @ Matrix.Diagonal((9.8, 12.2, 1.0, 1.0)))
        create_mesh_obj(f"AEGIS_CollectorCage_{side}", bm_cage, col, root, mats["gunmetal"], smooth=False)

        bm_col_glass = bmesh.new()
        bmesh.ops.create_uvsphere(bm_col_glass, u_segments=32, v_segments=18, radius=4.95,
                                  matrix=Matrix.Translation((nx, -35.0, nz)) @ Matrix.Diagonal((0.98, 1.42, 1.08, 1.0)))
        create_mesh_obj(f"AEGIS_CollectorGlass_{side}", bm_col_glass, col, root, mats["amber_glass"])

        bm_collar = bmesh.new()
        bmesh.ops.create_cone(bm_collar, cap_ends=False, cap_tris=False, segments=36,
                              radius1=6.4, radius2=5.4, depth=3.5,
                              matrix=Matrix.Translation((nx, -38.5, nz)) @ Matrix.Rotation(math.radians(-90), 4, 'X'))
        create_mesh_obj(f"AEGIS_CollectorCollar_{side}", bm_collar, col, root, mats["gunmetal"])

        # Deep Cobalt-Sapphire Plasma Field Coils recessed inside dark metallic housing ribs
        bm_strip = bmesh.new()
        bmesh.ops.create_cube(bm_strip, size=1.0,
                              matrix=Matrix.Translation((nx + sx * 6.35, -96.0, nz + 0.5)) @ Matrix.Diagonal((0.5, 86.0, 1.9, 1.0)))
        bmesh.ops.create_cube(bm_strip, size=1.0,
                              matrix=Matrix.Translation((nx, -96.0, nz + 6.95)) @ Matrix.Diagonal((1.7, 82.0, 0.5, 1.0)))
        create_mesh_obj(f"AEGIS_PlasmaCoils_{side}", bm_strip, col, root, mats["cobalt_glow"], smooth=False)

        # Dark metallic housing frame & field ribs around the recessed plasma strips
        bm_fribs = bmesh.new()
        # Top & bottom housing rails
        bmesh.ops.create_cube(bm_fribs, size=1.0,
                              matrix=Matrix.Translation((nx + sx * 6.65, -96.0, nz + 1.65)) @ Matrix.Diagonal((0.65, 87.0, 0.45, 1.0)))
        bmesh.ops.create_cube(bm_fribs, size=1.0,
                              matrix=Matrix.Translation((nx + sx * 6.65, -96.0, nz - 0.65)) @ Matrix.Diagonal((0.65, 87.0, 0.45, 1.0)))
        for ry in range(-136, -54, 7):
            bmesh.ops.create_cube(bm_fribs, size=1.0,
                                  matrix=Matrix.Translation((nx + sx * 6.72, float(ry), nz + 0.5)) @ Matrix.Diagonal((0.8, 1.2, 2.5, 1.0)))
            bmesh.ops.create_cube(bm_fribs, size=1.0,
                                  matrix=Matrix.Translation((nx, float(ry), nz + 7.28)) @ Matrix.Diagonal((2.3, 1.2, 0.7, 1.0)))
        create_mesh_obj(f"AEGIS_FieldRibs_{side}", bm_fribs, col, root, mats["gunmetal"], smooth=False)

        # Aft Nacelle Cool Blue Exhaust Glow
        bm_aft = bmesh.new()
        bmesh.ops.create_uvsphere(bm_aft, u_segments=20, v_segments=12, radius=1.9,
                                  matrix=Matrix.Translation((nx, -162.5, nz)) @ Matrix.Diagonal((0.8, 1.4, 0.9, 1.0)))
        create_mesh_obj(f"AEGIS_NacelleAftGlow_{side}", bm_aft, col, root, mats["cobalt_glow"])

def build_aegis():
    clear_scene()
    col = ensure_collection("AEGIS_ROOT")

    root = bpy.data.objects.new("AEGIS_CENTER", None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 10.0
    root["length_m"] = 300.0
    link_obj(root, col)

    mats = {
        "aztec": build_aztec_hull_material(),
        "gunmetal": build_gunmetal_mat(),
        "windows": build_clustered_window_mat(),
        "cyan_glow": build_emission_mat("AEGIS_Sapphire_Cyan", (0.06, 0.55, 1.0), 6.0),
        "cobalt_glow": build_cobalt_coil_mat(),
        "amber_crimson_glow": build_emission_mat("AEGIS_AmberCrimson_Collector", (1.0, 0.28, 0.04), 4.5),
        "amber_glow": build_emission_mat("AEGIS_Impulse_Amber", (1.0, 0.34, 0.05), 4.8),
        "torpedo_glow": build_emission_mat("AEGIS_Torpedo_Bay", (1.0, 0.38, 0.06), 3.8),
        "amber_glass": build_glass_shell_mat(),
        "red_nav": build_emission_mat("AEGIS_Nav_Red", (1.0, 0.06, 0.04), 8.0),
        "green_nav": build_emission_mat("AEGIS_Nav_Green", (0.06, 1.0, 0.22), 8.0),
        "white_nav": build_emission_mat("AEGIS_Nav_White", (1.0, 0.98, 0.92), 8.0),
    }

    build_saucer(col, root, mats)
    build_neck(col, root, mats)
    build_engineering_hull(col, root, mats)
    build_pylons_and_nacelles(col, root, mats)

    out_path = OUTPUT_BLEND
    if "--" in __import__("sys").argv:
        extra = __import__("sys").argv[__import__("sys").argv.index("--") + 1:]
        if "--out" in extra:
            out_path = extra[extra.index("--out") + 1]
    import os
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=out_path, compress=True)
    print("SAVED:", out_path)

if __name__ == "__main__":
    build_aegis()
