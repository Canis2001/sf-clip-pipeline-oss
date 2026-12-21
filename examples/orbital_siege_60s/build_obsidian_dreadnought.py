import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# ==============================================================================
# OBSIDIAN Heavy Siege Dreadnought (~540m) - Turn 1b Hollywood Lookdev Upgrade
# Right-handed meters: +Z up, +Y bow (forward), +X starboard
# ==============================================================================

OUTPUT_BLEND = "obsidian_dreadnought.blend"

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

def set_bevel_and_normals(obj, bevel_width=0.35, segments=2, angle_limit=30.0):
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
def build_obsidian_armor_mat(name="OBSIDIAN_Charcoal_Armor"):
    """Lifted dark charcoal-gunmetal armor plating so bevels catch crisp cool-blue rim highlights."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (1000, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (700, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-800, 0)

    brick1 = nt.nodes.new("ShaderNodeTexBrick")
    brick1.location = (-480, 220)
    brick1.offset = 0.5
    brick1.inputs["Scale"].default_value = 0.08
    brick1.inputs["Mortar Size"].default_value = 0.015
    brick1.inputs["Mortar Smooth"].default_value = 0.1
    brick1.inputs["Brick Width"].default_value = 2.4
    brick1.inputs["Row Height"].default_value = 1.0
    brick1.inputs["Color1"].default_value = (0.19, 0.21, 0.24, 1.0)  # Lifted charcoal-gunmetal
    brick1.inputs["Color2"].default_value = (0.27, 0.29, 0.33, 1.0)  # Steel-graphite slab
    brick1.inputs["Mortar"].default_value = (0.08, 0.09, 0.11, 1.0)
    nt.links.new(tc.outputs["Object"], brick1.inputs["Vector"])

    brick2 = nt.nodes.new("ShaderNodeTexBrick")
    brick2.location = (-480, -80)
    brick2.offset = 0.25
    brick2.inputs["Scale"].default_value = 0.32
    brick2.inputs["Mortar Size"].default_value = 0.012
    brick2.inputs["Mortar Smooth"].default_value = 0.1
    brick2.inputs["Brick Width"].default_value = 1.6
    brick2.inputs["Row Height"].default_value = 0.8
    brick2.inputs["Color1"].default_value = (0.96, 0.97, 0.99, 1.0)
    brick2.inputs["Color2"].default_value = (0.80, 0.82, 0.86, 1.0)
    brick2.inputs["Mortar"].default_value = (0.40, 0.42, 0.46, 1.0)
    nt.links.new(tc.outputs["Object"], brick2.inputs["Vector"])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = 'RGBA'
    mix_col.blend_type = 'MULTIPLY'
    mix_col.location = (-120, 140)
    mix_col.inputs["Factor"].default_value = 0.40
    nt.links.new(brick1.outputs["Color"], mix_col.inputs["A"])
    nt.links.new(brick2.outputs["Color"], mix_col.inputs["B"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (100, 320)
    ao.samples = 8
    ao.inputs["Distance"].default_value = 4.0
    nt.links.new(mix_col.outputs["Result"], ao.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = 'RGBA'
    mix_ao.blend_type = 'MULTIPLY'
    mix_ao.location = (360, 180)
    mix_ao.inputs["Factor"].default_value = 0.45
    nt.links.new(mix_col.outputs["Result"], mix_ao.inputs["A"])
    nt.links.new(ao.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    map_met = nt.nodes.new("ShaderNodeMapRange")
    map_met.location = (360, -20)
    map_met.inputs["From Min"].default_value = 0.0
    map_met.inputs["From Max"].default_value = 1.0
    map_met.inputs["To Min"].default_value = 0.80
    map_met.inputs["To Max"].default_value = 0.92
    nt.links.new(brick1.outputs["Fac"], map_met.inputs["Value"])
    nt.links.new(map_met.outputs["Result"], bsdf.inputs["Metallic"])

    map_rough = nt.nodes.new("ShaderNodeMapRange")
    map_rough.location = (360, -200)
    map_rough.inputs["From Min"].default_value = 0.0
    map_rough.inputs["From Max"].default_value = 1.0
    map_rough.inputs["To Min"].default_value = 0.22
    map_rough.inputs["To Max"].default_value = 0.44
    nt.links.new(brick2.outputs["Fac"], map_rough.inputs["Value"])
    nt.links.new(map_rough.outputs["Result"], bsdf.inputs["Roughness"])

    add_b = nt.nodes.new("ShaderNodeMath")
    add_b.operation = 'ADD'
    add_b.location = (120, -320)
    nt.links.new(brick1.outputs["Fac"], add_b.inputs[0])
    nt.links.new(brick2.outputs["Fac"], add_b.inputs[1])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (400, -360)
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.25
    nt.links.new(add_b.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat

def build_trim_mat(name="OBSIDIAN_Dark_Alloy"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.12, 0.13, 0.16, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.92
    bsdf.inputs["Roughness"].default_value = 0.26
    return mat

def build_emission_mat(name, color, strength):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.1
    bsdf.inputs["Roughness"].default_value = 0.15
    bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat

def build_crimson_slit_mat(name="OBSIDIAN_Crimson_Slits"):
    """Clustered tiny recessed crimson slit viewports along citadel & lateral armor belts."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (850, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (560, 0)
    bsdf.inputs["Base Color"].default_value = (0.04, 0.02, 0.02, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.8
    bsdf.inputs["Roughness"].default_value = 0.2
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-600, 0)

    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.location = (-320, 120)
    brick.offset = 0.5
    brick.inputs["Scale"].default_value = 0.35
    brick.inputs["Mortar Size"].default_value = 0.24
    brick.inputs["Mortar Smooth"].default_value = 0.02
    brick.inputs["Brick Width"].default_value = 2.2
    brick.inputs["Row Height"].default_value = 0.5
    brick.inputs["Color1"].default_value = (1.0, 0.16, 0.05, 1.0)
    brick.inputs["Color2"].default_value = (1.0, 0.32, 0.08, 1.0)
    brick.inputs["Mortar"].default_value = (0.02, 0.01, 0.01, 1.0)
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.location = (-320, -160)
    vor.inputs["Scale"].default_value = 0.12
    vor.inputs["Randomness"].default_value = 0.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.location = (-100, -160)
    nt.links.new(vor.outputs["Color"], sep.inputs["Color"])

    gt = nt.nodes.new("ShaderNodeMath")
    gt.operation = 'GREATER_THAN'
    gt.location = (90, -160)
    gt.inputs[1].default_value = 0.52
    nt.links.new(sep.outputs["Red"], gt.inputs[0])

    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.location = (90, 0)
    inv.inputs[0].default_value = 1.0
    nt.links.new(brick.outputs["Fac"], inv.inputs[1])

    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    mul.location = (260, -80)
    nt.links.new(inv.outputs["Value"], mul.inputs[0])
    nt.links.new(gt.outputs["Value"], mul.inputs[1])

    str_m = nt.nodes.new("ShaderNodeMath")
    str_m.operation = 'MULTIPLY'
    str_m.location = (400, -80)
    str_m.inputs[1].default_value = 5.0
    nt.links.new(mul.outputs["Value"], str_m.inputs[0])

    nt.links.new(brick.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(str_m.outputs["Value"], bsdf.inputs["Emission Strength"])
    return mat

# ------------------------------------------------------------------------------
# Geometry Builders (540m total length: y=-270..+270)
# ------------------------------------------------------------------------------
def make_wedge_slab(bm, y_aft, y_fwd, x_in_aft, x_out_aft, x_in_fwd, x_out_fwd, z_bot_aft, z_top_aft, z_bot_fwd, z_top_fwd):
    v0 = bm.verts.new((x_in_aft,  y_aft, z_bot_aft))
    v1 = bm.verts.new((x_out_aft, y_aft, z_bot_aft))
    v2 = bm.verts.new((x_out_aft, y_aft, z_top_aft))
    v3 = bm.verts.new((x_in_aft,  y_aft, z_top_aft))

    v4 = bm.verts.new((x_in_fwd,  y_fwd, z_bot_fwd))
    v5 = bm.verts.new((x_out_fwd, y_fwd, z_bot_fwd))
    v6 = bm.verts.new((x_out_fwd, y_fwd, z_top_fwd))
    v7 = bm.verts.new((x_in_fwd,  y_fwd, z_top_fwd))

    bm.faces.new((v0, v3, v2, v1))
    bm.faces.new((v4, v5, v6, v7))
    bm.faces.new((v0, v1, v5, v4))
    bm.faces.new((v3, v7, v6, v2))
    bm.faces.new((v0, v4, v7, v3))
    bm.faces.new((v1, v2, v6, v5))

def build_main_hull_and_mandibles(col, root, mats):
    bm_core = bmesh.new()
    stations = [
        (-265.0, 74.0, 26.0, 0.0),
        (-210.0, 88.0, 32.0, 2.0),
        (-100.0, 96.0, 34.0, 4.0),
        (  20.0, 86.0, 30.0, 3.0),
        ( 120.0, 62.0, 22.0, 1.0),
        ( 148.0, 38.0, 15.0, 0.0),
    ]
    rings = []
    for y, hw, hh, zc in stations:
        pts = [
            ( 0.0,        y, zc + hh),
            ( hw * 0.58,  y, zc + hh * 0.72),
            ( hw,         y, zc + hh * 0.14),
            ( hw,         y, zc - hh * 0.22),
            ( hw * 0.52,  y, zc - hh * 0.78),
            ( 0.0,        y, zc - hh),
            (-hw * 0.52,  y, zc - hh * 0.78),
            (-hw,         y, zc - hh * 0.22),
            (-hw,         y, zc + hh * 0.14),
            (-hw * 0.58,  y, zc + hh * 0.72),
        ]
        rings.append([bm_core.verts.new(p) for p in pts])

    n_p = len(rings[0])
    for s in range(len(rings) - 1):
        r0, r1 = rings[s], rings[s + 1]
        for i in range(n_p):
            ni = (i + 1) % n_p
            bm_core.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
    bm_core.faces.new(list(reversed(rings[0])))
    bm_core.faces.new(rings[-1])

    core_obj = create_mesh_obj("OBSIDIAN_Main_Hull", bm_core, col, root, mats["armor"])
    set_bevel_and_normals(core_obj, bevel_width=0.85, segments=2)

    # Twin-Prow Split Predator Mandibles
    bm_mand = bmesh.new()
    for sx in (-1.0, 1.0):
        x1, x2 = (sx * 16.0, sx * 64.0) if sx > 0 else (sx * 64.0, sx * 16.0)
        x3, x4 = (sx * 10.0, sx * 24.0) if sx > 0 else (sx * 24.0, sx * 10.0)
        make_wedge_slab(bm_mand, 105.0, 270.0, x1, x2, x3, x4, -14.0, 22.0, -4.0, 9.0)

        x5, x6 = (sx * 54.0, sx * 72.0) if sx > 0 else (sx * 72.0, sx * 54.0)
        x7, x8 = (sx * 22.0, sx * 32.0) if sx > 0 else (sx * 32.0, sx * 22.0)
        make_wedge_slab(bm_mand, 90.0, 238.0, x5, x6, x7, x8, -10.0, 14.0, -3.0, 6.0)
    mand_obj = create_mesh_obj("OBSIDIAN_Twin_Mandibles", bm_mand, col, root, mats["armor"])
    set_bevel_and_normals(mand_obj, bevel_width=0.65, segments=2)

    # Central Recessed Heavy Crimson Lance Cavity
    bm_lance = bmesh.new()
    bmesh.ops.create_cone(bm_lance, cap_ends=True, cap_tris=False, segments=24,
                          radius1=8.5, radius2=4.5, depth=18.0,
                          matrix=Matrix.Translation((0, 150.0, 2.0)) @ Matrix.Rotation(math.radians(-90), 4, 'X'))
    create_mesh_obj("OBSIDIAN_Crimson_LanceCore", bm_lance, col, root, mats["crimson_glow"])

    bm_mtrench = bmesh.new()
    for sx in (-1.0, 1.0):
        bmesh.ops.create_cube(bm_mtrench, size=1.0,
                              matrix=Matrix.Translation((sx * 13.5, 195.0, 2.0)) @ Matrix.Diagonal((1.4, 95.0, 3.2, 1.0)))
    create_mesh_obj("OBSIDIAN_Mandible_WeaponTrenches", bm_mtrench, col, root, mats["crimson_glow"], smooth=False)

def build_spine_citadel_sponsons_and_greebles(col, root, mats):
    # 1. Terraced Armored Spine
    bm_spine = bmesh.new()
    tiers = [
        (-220.0, 95.0, 42.0, 28.0, 24.0, 36.0),
        (-200.0, 65.0, 30.0, 18.0, 35.0, 45.0),
        (-180.0, 30.0, 20.0, 11.0, 44.0, 52.0),
    ]
    for y_a, y_f, x_a, x_f, z_b, z_t in tiers:
        make_wedge_slab(bm_spine, y_a, y_f, -x_a, x_a, -x_f, x_f, z_b, z_t, z_b, z_t - 1.5)
    spine_obj = create_mesh_obj("OBSIDIAN_Terraced_Spine", bm_spine, col, root, mats["armor"])
    set_bevel_and_normals(spine_obj, bevel_width=0.55, segments=2)

    # 2. Dorsal Command Citadel + Sensor Fins
    bm_cit = bmesh.new()
    make_wedge_slab(bm_cit, -148.0, -108.0, -14.0, 14.0, -10.0, 10.0, 48.0, 72.0, 48.0, 72.0)
    make_wedge_slab(bm_cit, -158.0, -90.0, -24.0, 24.0, -16.0, 16.0, 70.0, 86.0, 72.0, 84.0)
    for sx in (-1.0, 1.0):
        x1, x2 = (sx * 22.0, sx * 38.0) if sx > 0 else (sx * 38.0, sx * 22.0)
        x3, x4 = (sx * 14.0, sx * 26.0) if sx > 0 else (sx * 26.0, sx * 14.0)
        make_wedge_slab(bm_cit, -152.0, -110.0, x1, x2, x3, x4, 75.0, 81.0, 76.0, 80.0)
    # Dorsal sensor fins atop citadel
    for sx in (-9.0, 0.0, 9.0):
        bmesh.ops.create_cube(bm_cit, size=1.0,
                              matrix=Matrix.Translation((sx, -135.0, 92.0)) @ Matrix.Diagonal((1.4, 24.0, 12.0, 1.0)))
    cit_obj = create_mesh_obj("OBSIDIAN_Command_Citadel", bm_cit, col, root, mats["armor"])
    set_bevel_and_normals(cit_obj, bevel_width=0.45, segments=2)

    # Recessed Razor-Slit Crimson Bridge Windows + Citadel & Belt Slit Viewports
    bm_bw = bmesh.new()
    bmesh.ops.create_cube(bm_bw, size=1.0,
                          matrix=Matrix.Translation((0.0, -89.8, 78.5)) @ Matrix.Diagonal((22.0, 1.6, 1.6, 1.0)))
    create_mesh_obj("OBSIDIAN_Bridge_RazorSlits", bm_bw, col, root, mats["crimson_glow"], smooth=False)

    bm_slits = bmesh.new()
    # Lateral armor belt crimson viewport strips
    for sx in (-1.0, 1.0):
        bmesh.ops.create_cube(bm_slits, size=1.0,
                              matrix=Matrix.Translation((sx * 124.2, -140.0, 8.0)) @ Matrix.Diagonal((0.4, 150.0, 2.2, 1.0)))
        bmesh.ops.create_cube(bm_slits, size=1.0,
                              matrix=Matrix.Translation((sx * 24.2, -124.0, 78.0)) @ Matrix.Diagonal((0.4, 52.0, 1.4, 1.0)))
    create_mesh_obj("OBSIDIAN_Hull_CrimsonSlits", bm_slits, col, root, mats["crimson_slits"], smooth=False)

    # 3. Armored Lateral Sponsons
    bm_sp = bmesh.new()
    for sx in (-1.0, 1.0):
        x1, x2 = (sx * 82.0, sx * 124.0) if sx > 0 else (sx * 124.0, sx * 82.0)
        x3, x4 = (sx * 64.0, sx * 96.0)  if sx > 0 else (sx * 96.0, sx * 64.0)
        make_wedge_slab(bm_sp, -245.0, -35.0, x1, x2, x3, x4, -14.0, 18.0, -10.0, 14.0)
        x5, x6 = (sx * 86.0, sx * 116.0) if sx > 0 else (sx * 116.0, sx * 86.0)
        x7, x8 = (sx * 68.0, sx * 90.0)  if sx > 0 else (sx * 90.0, sx * 68.0)
        make_wedge_slab(bm_sp, -235.0, -55.0, x5, x6, x7, x8, 16.0, 26.0, 13.0, 21.0)
    sp_obj = create_mesh_obj("OBSIDIAN_Lateral_Sponsons", bm_sp, col, root, mats["armor"])
    set_bevel_and_normals(sp_obj, bevel_width=0.60, segments=2)

    bm_ft = bmesh.new()
    for sx in (-1.0, 1.0):
        bmesh.ops.create_cube(bm_ft, size=1.0,
                              matrix=Matrix.Translation((sx * 102.0, -140.0, 4.0)) @ Matrix.Diagonal((2.2, 165.0, 2.4, 1.0)))
    create_mesh_obj("OBSIDIAN_Flank_WeaponTrenches", bm_ft, col, root, mats["crimson_glow"], smooth=False)

    # 4. Scale Greebles: Armored Hull Ribs & Stepped Relief Plates (sells 550m scale!)
    bm_greeb = bmesh.new()
    # Spine transverse armor ribs
    for ry in range(-210, 80, 18):
        bmesh.ops.create_cube(bm_greeb, size=1.0,
                              matrix=Matrix.Translation((0.0, float(ry), 37.5)) @ Matrix.Diagonal((54.0, 3.2, 2.4, 1.0)))
    # Mandible dorsal armor ribs & sensor blisters
    for sx in (-1.0, 1.0):
        for ry in range(125, 245, 22):
            x_mid = sx * (38.0 - (ry - 125.0) * 0.16)
            bmesh.ops.create_cube(bm_greeb, size=1.0,
                                  matrix=Matrix.Translation((x_mid, float(ry), 18.0 - (ry - 125.0) * 0.06)) @ Matrix.Diagonal((16.0, 3.5, 2.2, 1.0)))
        # Sponson transverse armor ribs
        for ry in range(-230, -60, 20):
            bmesh.ops.create_cube(bm_greeb, size=1.0,
                                  matrix=Matrix.Translation((sx * 95.0, float(ry), 23.0)) @ Matrix.Diagonal((26.0, 3.0, 2.2, 1.0)))
    greeb_obj = create_mesh_obj("OBSIDIAN_Armor_Ribs", bm_greeb, col, root, mats["armor"])
    set_bevel_and_normals(greeb_obj, bevel_width=0.25, segments=2)

    # 5. Heavy Siege Turret Batteries (14 beveled dual/triple-barrel turrets)
    bm_tur = bmesh.new()
    turret_locs = [
        (0.0, 82.0, 37.0, 2),
        (0.0, 52.0, 45.0, 3),
        (0.0, 18.0, 53.0, 3),
        (-36.0, 130.0, 22.0, 2),
        ( 36.0, 130.0, 22.0, 2),
        (-28.0, 185.0, 16.0, 2),
        ( 28.0, 185.0, 16.0, 2),
        (-92.0, -75.0, 23.0, 2),
        ( 92.0, -75.0, 23.0, 2),
        (-96.0, -125.0, 25.0, 3),
        ( 96.0, -125.0, 25.0, 3),
        (-102.0, -175.0, 26.0, 3),
        ( 102.0, -175.0, 26.0, 3),
        (0.0, -195.0, 46.0, 2),
    ]
    for tx, ty, tz, n_barrels in turret_locs:
        # Turret base ring + armored gun shield
        bmesh.ops.create_cone(bm_tur, cap_ends=True, cap_tris=False, segments=12,
                              radius1=6.5, radius2=5.8, depth=2.2,
                              matrix=Matrix.Translation((tx, ty, tz - 0.8)))
        bmesh.ops.create_cube(bm_tur, size=1.0,
                              matrix=Matrix.Translation((tx, ty, tz + 1.4)) @ Matrix.Diagonal((8.4, 10.2, 3.6, 1.0)))
        offsets = [-2.2, 0.0, 2.2] if n_barrels == 3 else [-1.8, 1.8]
        for bx in offsets:
            bmesh.ops.create_cone(bm_tur, cap_ends=True, cap_tris=False, segments=10,
                                  radius1=0.7, radius2=0.5, depth=13.5,
                                  matrix=Matrix.Translation((tx + bx, ty + 11.0, tz + 1.5)) @ Matrix.Rotation(math.radians(-90), 4, 'X'))
    tur_obj = create_mesh_obj("OBSIDIAN_Heavy_Turrets", bm_tur, col, root, mats["trim"])
    set_bevel_and_normals(tur_obj, bevel_width=0.22, segments=2)

def build_stern_thrusters(col, root, mats):
    """6 Hollowed Recessed Armored Thruster Bells with concentric turbine ribs & deep plasma cores."""
    bm_hous = bmesh.new()
    bm_ribs = bmesh.new()
    bm_glow = bmesh.new()

    thrusters = [
        (-48.0, -266.0,  6.0, 13.5),
        (-22.0, -268.0, 10.0, 14.5),
        (-35.0, -266.0, -14.0, 11.5),
        ( 48.0, -266.0,  6.0, 13.5),
        ( 22.0, -268.0, 10.0, 14.5),
        ( 35.0, -266.0, -14.0, 11.5),
    ]
    for x, y, z, rad in thrusters:
        # Hollowed thick-walled outer nozzle bell (depth 22m, open aft end!)
        bmesh.ops.create_cone(bm_hous, cap_ends=False, cap_tris=False, segments=32,
                              radius1=rad * 1.16, radius2=rad * 0.90, depth=22.0,
                              matrix=Matrix.Translation((x, y - 5.0, z)) @ Matrix.Rotation(math.radians(90), 4, 'X'))
        # Inner dark-metallic bulkhead cap deep inside the bell (y - 16 -> y + 5)
        bmesh.ops.create_cone(bm_ribs, cap_ends=True, cap_tris=False, segments=24,
                              radius1=rad * 0.88, radius2=rad * 0.88, depth=2.0,
                              matrix=Matrix.Translation((x, y + 4.0, z)) @ Matrix.Rotation(math.radians(90), 4, 'X'))
        # 3 concentric turbine baffle rings recessed inside each thruster bell
        for d_off, r_scale in [(1.5, 0.82), (-3.0, 0.88), (-7.5, 0.94)]:
            bmesh.ops.create_cone(bm_ribs, cap_ends=False, cap_tris=False, segments=24,
                                  radius1=rad * r_scale, radius2=rad * (r_scale - 0.05), depth=2.2,
                                  matrix=Matrix.Translation((x, y + d_off, z)) @ Matrix.Rotation(math.radians(90), 4, 'X'))
        # Glowing white-hot crimson-amber plasma core recessed deep inside the bell!
        bmesh.ops.create_uvsphere(bm_glow, u_segments=20, v_segments=12, radius=rad * 0.56,
                                  matrix=Matrix.Translation((x, y + 1.5, z)) @ Matrix.Diagonal((1.0, 0.7, 1.0, 1.0)))

    hous_obj = create_mesh_obj("OBSIDIAN_Thruster_Bells", bm_hous, col, root, mats["trim"])
    sol = hous_obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 1.8
    sol.offset = -1.0
    set_bevel_and_normals(hous_obj, bevel_width=0.35, segments=2)

    ribs_obj = create_mesh_obj("OBSIDIAN_Thruster_TurbineRibs", bm_ribs, col, root, mats["trim"])
    sol_r = ribs_obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol_r.thickness = 0.75

    create_mesh_obj("OBSIDIAN_Thruster_DeepCores", bm_glow, col, root, mats["thruster_glow"])

def build_obsidian():
    clear_scene()
    col = ensure_collection("OBSIDIAN_ROOT")

    root = bpy.data.objects.new("OBSIDIAN_CENTER", None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 15.0
    root["length_m"] = 540.0
    link_obj(root, col)

    mats = {
        "armor": build_obsidian_armor_mat(),
        "trim": build_trim_mat(),
        "crimson_glow": build_emission_mat("OBSIDIAN_Crimson_Glow", (1.0, 0.12, 0.04), 8.5),
        "thruster_glow": build_emission_mat("OBSIDIAN_Thruster_Plasma", (1.0, 0.36, 0.08), 10.5),
        "crimson_slits": build_crimson_slit_mat(),
    }

    build_main_hull_and_mandibles(col, root, mats)
    build_spine_citadel_sponsons_and_greebles(col, root, mats)
    build_stern_thrusters(col, root, mats)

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
    build_obsidian()
