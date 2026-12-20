"""
Procedural Geometry Nodes & PBR lookdev library for SF fleet hero ships (Blender 5.3).
Pipeline (following procedural node-generator discipline):
  1. Hull silhouette base meshes & stepped armor terraces (primary mass)
  2. Curve/rail-driven GN modules: armor belts, emission strips, window rows (secondary form)
  3. Socket-aware GN surface greebles & detailed cowled engine clusters (tertiary scale)
  4. Triplanar panel PBR + Shader Bevel edge highlights + AO crevice grime + AgX/Glare
"""
import math
import bpy
import bmesh
from mathutils import Vector, Matrix


# ---------------------------------------------------------------------------
# Color & material helpers
# ---------------------------------------------------------------------------
def srgb_to_linear(rgb_255):
    def _c(v):
        x = v / 255.0
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return (_c(rgb_255[0]), _c(rgb_255[1]), _c(rgb_255[2]))


def _new_mat(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m


def make_hull_material(name, base_lin, panel_scale=2.2, rough=0.40, metal=0.35, coat=0.18, bevel_r=0.14):
    """Regular hull-aligned triplanar panel plating with Shader Bevel edge highlights and AO crevice dirt.
    Avoids high-frequency dark noise so speckle score stays well below 8/1000."""
    m = _new_mat(name)
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    N.clear()

    out = N.new("ShaderNodeOutputMaterial")
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    L.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping")
    L.new(tc.outputs["Object"], mp.inputs["Vector"])

    sx = N.new("ShaderNodeSeparateXYZ")
    L.new(mp.outputs["Vector"], sx.inputs[0])
    nrm_s = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Normal"], nrm_s.inputs[0])

    # Slightly darker & slightly lighter alternate panel colors (clean, no dark dots)
    c1 = (*base_lin, 1.0)
    c2 = (base_lin[0] * 0.84, base_lin[1] * 0.86, base_lin[2] * 0.89, 1.0)
    mortar = (base_lin[0] * 0.30, base_lin[1] * 0.30, base_lin[2] * 0.32, 1.0)

    def _brick(a, b):
        cb = N.new("ShaderNodeCombineXYZ")
        L.new(sx.outputs[a], cb.inputs[0])
        L.new(sx.outputs[b], cb.inputs[1])
        br = N.new("ShaderNodeTexBrick")
        br.offset = 0.5
        br.squash = 1.0
        br.inputs["Scale"].default_value = 0.35 / max(panel_scale * 0.25, 0.15)
        br.inputs["Mortar Size"].default_value = 0.012
        br.inputs["Mortar Smooth"].default_value = 0.18
        br.inputs["Brick Width"].default_value = 1.8 * panel_scale * 0.45
        br.inputs["Row Height"].default_value = 0.9 * panel_scale * 0.45
        br.inputs["Color1"].default_value = c1
        br.inputs["Color2"].default_value = c2
        br.inputs["Mortar"].default_value = mortar
        L.new(cb.outputs[0], br.inputs["Vector"])
        return br

    bz, bx, by = _brick("X", "Y"), _brick("Y", "Z"), _brick("X", "Z")

    def _weight(ch):
        ab = N.new("ShaderNodeMath")
        ab.operation = 'ABSOLUTE'
        L.new(nrm_s.outputs[ch], ab.inputs[0])
        pw = N.new("ShaderNodeMath")
        pw.operation = 'POWER'
        pw.inputs[1].default_value = 6.0
        L.new(ab.outputs[0], pw.inputs[0])
        return pw

    wx, wy, wz = _weight("X"), _weight("Y"), _weight("Z")

    def _blend_pair(c_a, b_node, w_b, w_a_out, sock):
        tot = N.new("ShaderNodeMath")
        tot.operation = 'ADD'
        L.new(w_a_out, tot.inputs[0])
        L.new(w_b.outputs[0], tot.inputs[1])
        div = N.new("ShaderNodeMath")
        div.operation = 'DIVIDE'
        div.inputs[1].default_value = 1.0
        L.new(w_b.outputs[0], div.inputs[0])
        L.new(tot.outputs[0], div.inputs[1])
        mx = N.new("ShaderNodeMix")
        mx.data_type = 'RGBA'
        L.new(div.outputs[0], mx.inputs["Factor"])
        L.new(c_a, mx.inputs[6])
        L.new(b_node.outputs[sock], mx.inputs[7])
        return mx, tot

    cm1, ct1 = _blend_pair(bz.outputs["Color"], bx, wx, wz.outputs[0], "Color")
    cm2, _ = _blend_pair(cm1.outputs[2], by, wy, ct1.outputs[0], "Color")
    fm1, ft1 = _blend_pair(bz.outputs["Fac"], bx, wx, wz.outputs[0], "Fac")
    fm2, _ = _blend_pair(fm1.outputs[2], by, wy, ft1.outputs[0], "Fac")

    # Gentle large-scale panel tonal weathering (smooth low-freq noise, zero speckle)
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.08
    nz.inputs["Detail"].default_value = 3.0
    nz.inputs["Roughness"].default_value = 0.45
    L.new(mp.outputs["Vector"], nz.inputs["Vector"])

    nz_map = N.new("ShaderNodeMapRange")
    nz_map.inputs["From Min"].default_value = 0.25
    nz_map.inputs["From Max"].default_value = 0.75
    nz_map.inputs["To Min"].default_value = 0.86
    nz_map.inputs["To Max"].default_value = 1.08
    L.new(nz.outputs["Fac"], nz_map.inputs["Value"])

    weath_mul = N.new("ShaderNodeMix")
    weath_mul.data_type = 'RGBA'
    weath_mul.blend_type = 'MULTIPLY'
    weath_mul.inputs["Factor"].default_value = 0.65
    L.new(cm2.outputs[2], weath_mul.inputs[6])
    L.new(nz_map.outputs["Result"], weath_mul.inputs[7])

    # Crevice AO darkening (subtle so armor belts & terraces read crisply)
    ao = N.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 4.5
    L.new(weath_mul.outputs[2], ao.inputs["Color"])

    ao_rng = N.new("ShaderNodeMapRange")
    ao_rng.inputs["From Min"].default_value = 0.15
    ao_rng.inputs["From Max"].default_value = 1.0
    ao_rng.inputs["To Min"].default_value = 0.55
    ao_rng.inputs["To Max"].default_value = 1.0
    L.new(ao.outputs["AO"], ao_rng.inputs["Value"])

    ao_mix = N.new("ShaderNodeMix")
    ao_mix.data_type = 'RGBA'
    ao_mix.blend_type = 'MULTIPLY'
    ao_mix.inputs["Factor"].default_value = 0.68
    L.new(weath_mul.outputs[2], ao_mix.inputs[6])
    L.new(ao_rng.outputs["Result"], ao_mix.inputs[7])

    # Subtle metallic edge highlight via Geometry Pointiness / Bevel normal delta
    bev = N.new("ShaderNodeBevel")
    bev.samples = 4
    bev.inputs["Radius"].default_value = bevel_r

    geom = N.new("ShaderNodeNewGeometry")
    dot_e = N.new("ShaderNodeVectorMath")
    dot_e.operation = 'DOT_PRODUCT'
    L.new(geom.outputs["Normal"], dot_e.inputs[0])
    L.new(bev.outputs["Normal"], dot_e.inputs[1])

    edge_rng = N.new("ShaderNodeMapRange")
    edge_rng.inputs["From Min"].default_value = 0.90
    edge_rng.inputs["From Max"].default_value = 0.995
    edge_rng.inputs["To Min"].default_value = 1.0
    edge_rng.inputs["To Max"].default_value = 0.0
    edge_rng.clamp = True
    L.new(dot_e.outputs["Value"], edge_rng.inputs["Value"])

    edge_col = (
        min(base_lin[0] * 1.45 + 0.08, 1.0),
        min(base_lin[1] * 1.45 + 0.08, 1.0),
        min(base_lin[2] * 1.45 + 0.08, 1.0),
        1.0,
    )
    edge_mix = N.new("ShaderNodeMix")
    edge_mix.data_type = 'RGBA'
    L.new(edge_rng.outputs["Result"], edge_mix.inputs["Factor"])
    L.new(ao_mix.outputs[2], edge_mix.inputs[6])
    edge_mix.inputs[7].default_value = edge_col
    L.new(edge_mix.outputs[2], bsdf.inputs["Base Color"])

    # Metallic rises slightly on worn bevel edges
    met_rng = N.new("ShaderNodeMapRange")
    met_rng.inputs["To Min"].default_value = metal
    met_rng.inputs["To Max"].default_value = min(metal + 0.45, 0.95)
    L.new(edge_rng.outputs["Result"], met_rng.inputs["Value"])
    L.new(met_rng.outputs["Result"], bsdf.inputs["Metallic"])

    # Roughness variation from low-freq noise (smooth satin painted armor)
    rr = N.new("ShaderNodeMapRange")
    rr.inputs["From Min"].default_value = 0.25
    rr.inputs["From Max"].default_value = 0.75
    rr.inputs["To Min"].default_value = max(rough - 0.14, 0.16)
    rr.inputs["To Max"].default_value = min(rough + 0.14, 0.72)
    L.new(nz.outputs["Fac"], rr.inputs["Value"])
    L.new(rr.outputs["Result"], bsdf.inputs["Roughness"])

    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.30

    # Panel bump layered over Shader Bevel normal (smooth shallow seam, zero noisy pitting)
    bump = N.new("ShaderNodeBump")
    bump.invert = True
    bump.inputs["Strength"].default_value = 0.45
    bump.inputs["Distance"].default_value = 0.04
    L.new(fm2.outputs[2], bump.inputs["Height"])
    L.new(bev.outputs["Normal"], bump.inputs["Normal"])
    L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_plain_mat(name, col, metal=0.85, rough=0.35, emit=None, strength=0.0):
    m = _new_mat(name)
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is None:
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (*col, 1.0)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    if emit is not None:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
    return m


def make_engine_core_mat(name, inner_col, outer_col, strength=9.0):
    """Radial-gradient engine plasma material so nozzles show rich core-to-rim falloff instead of flat white discs."""
    m = _new_mat(name)
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    N.clear()
    out = N.new("ShaderNodeOutputMaterial")
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    L.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (*outer_col, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.2

    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (0.0, 0.0, 0.0)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])

    grad = N.new("ShaderNodeTexGradient")
    grad.gradient_type = 'SPHERICAL'
    # Assume local XY radial on normalized cylinder/disc scaled in object space? Better: Layer Weight Facing!
    lw = N.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45

    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*outer_col, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (*inner_col, 1.0)
    inv = N.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    L.new(lw.outputs["Facing"], inv.inputs[1])
    L.new(inv.outputs["Value"], ramp.inputs["Fac"])

    L.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])

    str_rng = N.new("ShaderNodeMapRange")
    str_rng.inputs["From Min"].default_value = 0.0
    str_rng.inputs["From Max"].default_value = 1.0
    str_rng.inputs["To Min"].default_value = strength * 0.45
    str_rng.inputs["To Max"].default_value = strength * 1.15
    L.new(inv.outputs["Value"], str_rng.inputs["Value"])
    L.new(str_rng.outputs["Result"], bsdf.inputs["Emission Strength"])
    return m


# ---------------------------------------------------------------------------
# Basic mesh builders
# ---------------------------------------------------------------------------
def link_obj(obj, col=None):
    target = col if col is not None else bpy.context.scene.collection
    if obj.name not in target.objects:
        target.objects.link(obj)
    return obj


def poly_hull(name, pts, mat_top, mat_bot=None, bevel=0.35, segments=2, z_thresh=-0.35, col=None):
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    link_obj(obj, col)
    obj.data.materials.append(mat_top)
    if mat_bot is not None:
        obj.data.materials.append(mat_bot)
        for p in me.polygons:
            p.material_index = 0 if p.normal.z > z_thresh else 1
    for p in me.polygons:
        p.use_smooth = False
    if bevel > 0:
        md = obj.modifiers.new("Bevel", 'BEVEL')
        md.width = bevel
        md.segments = segments
        md.limit_method = 'ANGLE'
        md.angle_limit = math.radians(24)
        md.harden_normals = False
    return obj


def add_box(name, loc, dims, mat, bevel=0.06, rot=(0, 0, 0), col=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=dims, verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    if bevel > 0:
        md = obj.modifiers.new("Bevel", 'BEVEL')
        md.width = bevel
        md.segments = 2
        md.limit_method = 'ANGLE'
    link_obj(obj, col)
    return obj


def add_cyl(name, loc, r1, depth, mat, r2=None, verts=32, rot=(0, 0, 0), bevel=0.04, col=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=verts,
        radius1=r1,
        radius2=r1 if r2 is None else r2,
        depth=depth,
    )
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    if bevel > 0:
        md = obj.modifiers.new("Bevel", 'BEVEL')
        md.width = bevel
        md.segments = 2
        md.limit_method = 'ANGLE'
    link_obj(obj, col)
    return obj


def make_curve_rail(name, points, col=None):
    """Create a polyline curve object used to drive parameterized GN modules."""
    cdata = bpy.data.curves.new(name, 'CURVE')
    cdata.dimensions = '3D'
    spline = cdata.splines.new('POLY')
    spline.points.add(len(points) - 1)
    for i, pt in enumerate(points):
        spline.points[i].co = (pt[0], pt[1], pt[2], 1.0)
    obj = bpy.data.objects.new(name, cdata)
    link_obj(obj, col)
    return obj


def join_curves_to_object(name, polylines, col=None):
    """Combine multiple 3D polylines into one curve object so a single GN modifier builds all strips/belts."""
    cdata = bpy.data.curves.new(name, 'CURVE')
    cdata.dimensions = '3D'
    for pts in polylines:
        sp = cdata.splines.new('POLY')
        sp.points.add(len(pts) - 1)
        for i, pt in enumerate(pts):
            sp.points[i].co = (pt[0], pt[1], pt[2], 1.0)
    obj = bpy.data.objects.new(name, cdata)
    link_obj(obj, col)
    return obj


# ---------------------------------------------------------------------------
# Geometry Nodes Module 1: Rail Emission Strips
# ---------------------------------------------------------------------------
def build_gn_emission_strip_group(name="GN_EmissionStrip"):
    ng = bpy.data.node_groups.get(name)
    if ng is not None:
        return ng
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    w = ng.interface.new_socket("Width", in_out='INPUT', socket_type='NodeSocketFloat'); w.default_value = 0.35
    h = ng.interface.new_socket("Height", in_out='INPUT', socket_type='NodeSocketFloat'); h.default_value = 0.25
    mat = ng.interface.new_socket("Material", in_out='INPUT', socket_type='NodeSocketMaterial')
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')

    N, L = ng.nodes, ng.links
    gi = N.new("NodeGroupInput")
    go = N.new("NodeGroupOutput")
    prof = N.new("GeometryNodeCurvePrimitiveQuadrilateral")
    prof.mode = 'RECTANGLE'
    L.new(gi.outputs["Width"], prof.inputs["Width"])
    L.new(gi.outputs["Height"], prof.inputs["Height"])

    c2m = N.new("GeometryNodeCurveToMesh")
    c2m.inputs["Fill Caps"].default_value = True
    L.new(gi.outputs["Geometry"], c2m.inputs["Curve"])
    L.new(prof.outputs["Curve"], c2m.inputs["Profile Curve"])

    sm = N.new("GeometryNodeSetMaterial")
    L.new(c2m.outputs["Mesh"], sm.inputs["Geometry"])
    L.new(gi.outputs["Material"], sm.inputs["Material"])
    L.new(sm.outputs["Geometry"], go.inputs["Geometry"])
    return ng


def apply_gn_emission_strips(name, polylines, material, width=0.40, height=0.26, col=None):
    obj = join_curves_to_object(name, polylines, col)
    ng = build_gn_emission_strip_group()
    md = obj.modifiers.new("GN_Strip", 'NODES')
    md.node_group = ng
    _set_gn_inputs(md, {"Width": width, "Height": height, "Material": material})
    return obj


# ---------------------------------------------------------------------------
# Geometry Nodes Module 2: Curve-Driven Armor Belt Plates & Ribs
# ---------------------------------------------------------------------------
def build_gn_armor_belt_group(name="GN_ArmorBelt"):
    ng = bpy.data.node_groups.get(name)
    if ng is not None:
        return ng
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    sp = ng.interface.new_socket("PlateSpacing", in_out='INPUT', socket_type='NodeSocketFloat'); sp.default_value = 4.6
    plen = ng.interface.new_socket("PlateLength", in_out='INPUT', socket_type='NodeSocketFloat'); plen.default_value = 4.0
    pthk = ng.interface.new_socket("PlateThickness", in_out='INPUT', socket_type='NodeSocketFloat'); pthk.default_value = 0.85
    pht = ng.interface.new_socket("PlateHeight", in_out='INPUT', socket_type='NodeSocketFloat'); pht.default_value = 2.4
    mat_plate = ng.interface.new_socket("PlateMat", in_out='INPUT', socket_type='NodeSocketMaterial')
    mat_rib = ng.interface.new_socket("RibMat", in_out='INPUT', socket_type='NodeSocketMaterial')
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')

    N, L = ng.nodes, ng.links
    gi = N.new("NodeGroupInput")
    go = N.new("NodeGroupOutput")

    # Resample curve evenly by spacing
    res = N.new("GeometryNodeResampleCurve")
    res.inputs["Mode"].default_value = 'Length'
    L.new(gi.outputs["Geometry"], res.inputs["Curve"])
    L.new(gi.outputs["PlateSpacing"], res.inputs["Length"])

    # Orient points along curve tangent (Y = forward along rail), then force Z strictly upright
    tan = N.new("GeometryNodeInputTangent")
    al_y = N.new("FunctionNodeAlignRotationToVector")
    al_y.axis = 'Y'
    L.new(tan.outputs["Tangent"], al_y.inputs["Vector"])
    al = N.new("FunctionNodeAlignRotationToVector")
    al.axis = 'Z'
    al.pivot_axis = 'Y'
    al.inputs["Vector"].default_value = (0.0, 0.0, 1.0)
    L.new(al_y.outputs["Rotation"], al.inputs["Rotation"])

    # Armor plate instance (stretched cube aligned along tangent)
    sz_p = N.new("ShaderNodeCombineXYZ")
    L.new(gi.outputs["PlateThickness"], sz_p.inputs["X"])
    L.new(gi.outputs["PlateLength"], sz_p.inputs["Y"])
    L.new(gi.outputs["PlateHeight"], sz_p.inputs["Z"])

    cube_p = N.new("GeometryNodeMeshCube")
    L.new(sz_p.outputs["Vector"], cube_p.inputs["Size"])
    sm_p = N.new("GeometryNodeSetMaterial")
    L.new(cube_p.outputs["Mesh"], sm_p.inputs["Geometry"])
    L.new(gi.outputs["PlateMat"], sm_p.inputs["Material"])

    inst_p = N.new("GeometryNodeInstanceOnPoints")
    L.new(res.outputs["Curve"], inst_p.inputs["Points"])
    L.new(sm_p.outputs["Geometry"], inst_p.inputs["Instance"])
    L.new(al.outputs["Rotation"], inst_p.inputs["Rotation"])

    # Recessed armor stiffener rib: matched thickness & wider face to avoid 1px black speckle dots
    mul_thk = N.new("ShaderNodeMath"); mul_thk.operation = 'MULTIPLY'; mul_thk.inputs[1].default_value = 1.06
    L.new(gi.outputs["PlateThickness"], mul_thk.inputs[0])
    mul_ht = N.new("ShaderNodeMath"); mul_ht.operation = 'MULTIPLY'; mul_ht.inputs[1].default_value = 1.08
    L.new(gi.outputs["PlateHeight"], mul_ht.inputs[0])

    # Slimmer rib sits flush between overlapping beveled plates
    sz_r = N.new("ShaderNodeCombineXYZ")
    L.new(mul_thk.outputs["Value"], sz_r.inputs["X"])
    sz_r.inputs["Y"].default_value = 0.85
    L.new(mul_ht.outputs["Value"], sz_r.inputs["Z"])

    cube_r = N.new("GeometryNodeMeshCube")
    L.new(sz_r.outputs["Vector"], cube_r.inputs["Size"])
    sm_r = N.new("GeometryNodeSetMaterial")
    L.new(cube_r.outputs["Mesh"], sm_r.inputs["Geometry"])
    L.new(gi.outputs["RibMat"], sm_r.inputs["Material"])

    inst_r = N.new("GeometryNodeInstanceOnPoints")
    L.new(res.outputs["Curve"], inst_r.inputs["Points"])
    L.new(sm_r.outputs["Geometry"], inst_r.inputs["Instance"])
    L.new(al.outputs["Rotation"], inst_r.inputs["Rotation"])

    # Offset rib slightly along curve by shifting index? Better: alternate half-height or use both joined
    join = N.new("GeometryNodeJoinGeometry")
    L.new(inst_p.outputs["Instances"], join.inputs["Geometry"])
    L.new(inst_r.outputs["Instances"], join.inputs["Geometry"])

    real = N.new("GeometryNodeRealizeInstances")
    L.new(join.outputs["Geometry"], real.inputs["Geometry"])
    L.new(real.outputs["Geometry"], go.inputs["Geometry"])
    return ng


def apply_gn_armor_belt(name, polylines, mat_plate, mat_rib, spacing=4.6, length=3.9, thickness=0.9, height=2.5, col=None):
    obj = join_curves_to_object(name, polylines, col)
    ng = build_gn_armor_belt_group()
    md = obj.modifiers.new("GN_Belt", 'NODES')
    md.node_group = ng
    _set_gn_inputs(md, {
        "PlateSpacing": spacing,
        "PlateLength": length,
        "PlateThickness": thickness,
        "PlateHeight": height,
        "PlateMat": mat_plate,
        "RibMat": mat_rib,
    })
    bv = obj.modifiers.new("Bevel", 'BEVEL')
    bv.width = 0.08
    bv.segments = 1
    bv.limit_method = 'ANGLE'
    return obj


# ---------------------------------------------------------------------------
# Geometry Nodes Module 3: Regular Illuminated Window Rows (Curve-driven)
# ---------------------------------------------------------------------------
def build_gn_window_row_group(name="GN_WindowRow"):
    ng = bpy.data.node_groups.get(name)
    if ng is not None:
        return ng
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    sp = ng.interface.new_socket("Spacing", in_out='INPUT', socket_type='NodeSocketFloat'); sp.default_value = 1.65
    ww = ng.interface.new_socket("PaneWidth", in_out='INPUT', socket_type='NodeSocketFloat'); ww.default_value = 0.85
    wh = ng.interface.new_socket("PaneHeight", in_out='INPUT', socket_type='NodeSocketFloat'); wh.default_value = 0.45
    wd = ng.interface.new_socket("PaneDepth", in_out='INPUT', socket_type='NodeSocketFloat'); wd.default_value = 0.35
    prob = ng.interface.new_socket("LitProbability", in_out='INPUT', socket_type='NodeSocketFloat'); prob.default_value = 0.72
    seed = ng.interface.new_socket("Seed", in_out='INPUT', socket_type='NodeSocketInt'); seed.default_value = 7
    mat_lit = ng.interface.new_socket("LitMat", in_out='INPUT', socket_type='NodeSocketMaterial')
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')

    N, L = ng.nodes, ng.links
    gi = N.new("NodeGroupInput")
    go = N.new("NodeGroupOutput")

    res = N.new("GeometryNodeResampleCurve")
    res.inputs["Mode"].default_value = 'Length'
    L.new(gi.outputs["Geometry"], res.inputs["Curve"])
    L.new(gi.outputs["Spacing"], res.inputs["Length"])

    tan = N.new("GeometryNodeInputTangent")
    al_y = N.new("FunctionNodeAlignRotationToVector")
    al_y.axis = 'Y'
    L.new(tan.outputs["Tangent"], al_y.inputs["Vector"])
    al = N.new("FunctionNodeAlignRotationToVector")
    al.axis = 'Z'
    al.pivot_axis = 'Y'
    al.inputs["Vector"].default_value = (0.0, 0.0, 1.0)
    L.new(al_y.outputs["Rotation"], al.inputs["Rotation"])

    rb = N.new("FunctionNodeRandomValue")
    rb.data_type = 'BOOLEAN'
    L.new(gi.outputs["LitProbability"], rb.inputs["Probability"])
    L.new(gi.outputs["Seed"], rb.inputs["Seed"])

    sz = N.new("ShaderNodeCombineXYZ")
    L.new(gi.outputs["PaneDepth"], sz.inputs["X"])
    L.new(gi.outputs["PaneWidth"], sz.inputs["Y"])
    L.new(gi.outputs["PaneHeight"], sz.inputs["Z"])

    cube = N.new("GeometryNodeMeshCube")
    L.new(sz.outputs["Vector"], cube.inputs["Size"])
    sm = N.new("GeometryNodeSetMaterial")
    L.new(cube.outputs["Mesh"], sm.inputs["Geometry"])
    L.new(gi.outputs["LitMat"], sm.inputs["Material"])

    inst = N.new("GeometryNodeInstanceOnPoints")
    L.new(res.outputs["Curve"], inst.inputs["Points"])
    L.new(rb.outputs["Value"], inst.inputs["Selection"])
    L.new(sm.outputs["Geometry"], inst.inputs["Instance"])
    L.new(al.outputs["Rotation"], inst.inputs["Rotation"])

    real = N.new("GeometryNodeRealizeInstances")
    L.new(inst.outputs["Instances"], real.inputs["Geometry"])
    L.new(real.outputs["Geometry"], go.inputs["Geometry"])
    return ng


def apply_gn_window_rows(name, polylines, mat_lit, spacing=1.6, width=0.82, height=0.42, depth=0.38, prob=0.74, seed=7, col=None):
    obj = join_curves_to_object(name, polylines, col)
    ng = build_gn_window_row_group()
    md = obj.modifiers.new("GN_Windows", 'NODES')
    md.node_group = ng
    _set_gn_inputs(md, {
        "Spacing": spacing,
        "PaneWidth": width,
        "PaneHeight": height,
        "PaneDepth": depth,
        "LitProbability": prob,
        "Seed": seed,
        "LitMat": mat_lit,
    })
    return obj


# ---------------------------------------------------------------------------
# Geometry Nodes Module 4: Socket-Safe Multi-Scale Surface Greebles
# ---------------------------------------------------------------------------
def build_gn_greebles_group(name="GN_HullGreebles_v3"):
    ng = bpy.data.node_groups.get(name)
    if ng is not None:
        return ng
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    den = ng.interface.new_socket("Density", in_out='INPUT', socket_type='NodeSocketFloat'); den.default_value = 0.045
    sd = ng.interface.new_socket("Seed", in_out='INPUT', socket_type='NodeSocketInt'); sd.default_value = 11
    h_min = ng.interface.new_socket("MinHeight", in_out='INPUT', socket_type='NodeSocketFloat'); h_min.default_value = 0.40
    h_max = ng.interface.new_socket("MaxHeight", in_out='INPUT', socket_type='NodeSocketFloat'); h_max.default_value = 1.45
    mat_top = ng.interface.new_socket("HullMat", in_out='INPUT', socket_type='NodeSocketMaterial')
    mat_dark = ng.interface.new_socket("DarkMat", in_out='INPUT', socket_type='NodeSocketMaterial')
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')

    N, L = ng.nodes, ng.links
    gi = N.new("NodeGroupInput")
    go = N.new("NodeGroupOutput")

    # Select flatter upward-facing deck faces only (normal.z > 0.72)
    nrm = N.new("GeometryNodeInputNormal")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(nrm.outputs["Normal"], sep.inputs[0])
    cmp = N.new("FunctionNodeCompare")
    cmp.data_type = 'FLOAT'
    cmp.operation = 'GREATER_THAN'
    cmp.inputs[1].default_value = 0.72
    L.new(sep.outputs["Z"], cmp.inputs[0])

    dist = N.new("GeometryNodeDistributePointsOnFaces")
    dist.distribute_method = 'POISSON'
    dist.inputs["Distance Min"].default_value = 6.2
    L.new(gi.outputs["Geometry"], dist.inputs["Mesh"])
    L.new(cmp.outputs["Result"], dist.inputs["Selection"])
    L.new(gi.outputs["Density"], dist.inputs["Density Max"])
    L.new(gi.outputs["Seed"], dist.inputs["Seed"])

    # Two-tier instance geometry: bottom-origin unit cube (sits flush ON surface, zero half-sinking!)
    def _make_base_cube(mat_sock, sz=(1.0, 1.0, 1.0)):
        c = N.new("GeometryNodeMeshCube")
        c.inputs["Size"].default_value = sz
        sp = N.new("GeometryNodeSetPosition")
        sp.inputs["Offset"].default_value = (0.0, 0.0, sz[2] * 0.45)  # slight embed so zero floating
        L.new(c.outputs["Mesh"], sp.inputs["Geometry"])
        sm = N.new("GeometryNodeSetMaterial")
        L.new(sp.outputs["Geometry"], sm.inputs["Geometry"])
        L.new(mat_sock, sm.inputs["Material"])
        return sm

    # Variant A: armored hatch block (base + small top cap)
    base_a = _make_base_cube(gi.outputs["HullMat"], (1.0, 1.0, 1.0))
    cap_a_c = N.new("GeometryNodeMeshCube"); cap_a_c.inputs["Size"].default_value = (0.68, 0.62, 0.35)
    cap_a_p = N.new("GeometryNodeSetPosition"); cap_a_p.inputs["Offset"].default_value = (0.0, 0.0, 1.05)
    L.new(cap_a_c.outputs["Mesh"], cap_a_p.inputs["Geometry"])
    cap_a_m = N.new("GeometryNodeSetMaterial")
    L.new(cap_a_p.outputs["Geometry"], cap_a_m.inputs["Geometry"])
    L.new(gi.outputs["DarkMat"], cap_a_m.inputs["Material"])
    join_a = N.new("GeometryNodeJoinGeometry")
    L.new(base_a.outputs["Geometry"], join_a.inputs["Geometry"])
    L.new(cap_a_m.outputs["Geometry"], join_a.inputs["Geometry"])

    # Low-profile aerospace hatch scale aligned to surface normal (avoids chunky clutter)
    rv_xy = N.new("FunctionNodeRandomValue"); rv_xy.data_type = 'FLOAT_VECTOR'
    rv_xy.inputs["Min"].default_value = (1.5, 2.0, 0.22)
    rv_xy.inputs["Max"].default_value = (3.8, 5.4, 0.68)
    L.new(gi.outputs["Seed"], rv_xy.inputs["Seed"])

    al = N.new("FunctionNodeAlignRotationToVector")
    al.axis = 'Z'
    L.new(dist.outputs["Normal"], al.inputs["Vector"])

    inst = N.new("GeometryNodeInstanceOnPoints")
    L.new(dist.outputs["Points"], inst.inputs["Points"])
    L.new(join_a.outputs["Geometry"], inst.inputs["Instance"])
    L.new(al.outputs["Rotation"], inst.inputs["Rotation"])
    L.new(rv_xy.outputs["Value"], inst.inputs["Scale"])

    real = N.new("GeometryNodeRealizeInstances")
    L.new(inst.outputs["Instances"], real.inputs["Geometry"])
    L.new(real.outputs["Geometry"], go.inputs["Geometry"])
    return ng


def apply_gn_greebles_filtered(name, hull_objs, avoid_sockets, mat_hull, mat_dark, density=0.055, seed=11, col=None):
    """Builds a merged proxy mesh from hull_objs, strips faces inside turret/bridge exclusion radii,
    and attaches the GN_HullGreebles_v3 modifier."""
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    for o in hull_objs:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        me.transform(o.matrix_world)
        bm.from_mesh(me)
        ev.to_mesh_clear()

    # Delete faces too close to any turret socket or bridge visor
    to_del = []
    for f in bm.faces:
        c = f.calc_center_median()
        if f.normal.z < 0.72:
            to_del.append(f)
            continue
        for ax, ay, az, ar in avoid_sockets:
            if math.hypot(c.x - ax, c.y - ay) < ar and (az is None or abs(c.z - az) < 8.5):
                to_del.append(f)
                break
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context='FACES')

    me = bpy.data.meshes.new(name + "_proxy")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    link_obj(obj, col)

    ng = build_gn_greebles_group()
    md = obj.modifiers.new("GN_Greebles", 'NODES')
    md.node_group = ng
    _set_gn_inputs(md, {
        "Density": density,
        "Seed": seed,
        "HullMat": mat_hull,
        "DarkMat": mat_dark,
    })
    bv = obj.modifiers.new("Bevel", 'BEVEL')
    bv.width = 0.05
    bv.segments = 1
    bv.limit_method = 'ANGLE'
    return obj


# ---------------------------------------------------------------------------
# Engine Cluster Builder (Detailed Cowled Thruster + Inner Vanes + Two-Tone Glow)
# ---------------------------------------------------------------------------
def build_engine_cluster(prefix, loc, radius, length, mat_shroud, mat_metal, mat_glow, mat_accent=None, fins=8, col=None):
    """Builds a sculpted heavy cowled starship engine facing -Y exhaust."""
    x, y, z = loc
    objs = []
    # Outer armored cowl (tapered ring + lip)
    objs.append(add_cyl(f"{prefix}_cowl", (x, y - length * 0.45, z), radius * 1.08, length, mat_shroud,
                        r2=radius * 0.90, verts=36, rot=(math.pi / 2, 0, 0), bevel=0.10, col=col))
    # Metallic exhaust lip collars
    for j, (t, scale_r, d_frac) in enumerate(((0.16, 1.13, 0.14), (0.50, 1.05, 0.10), (0.86, 0.96, 0.14))):
        objs.append(add_cyl(f"{prefix}_ring{j}", (x, y - length * t, z), radius * scale_r, length * d_frac,
                            mat_metal, verts=36, rot=(math.pi / 2, 0, 0), bevel=0.04, col=col))
    # Longitudinal external cooling ribs
    for k in range(fins):
        ang = (k / fins) * math.tau
        rx = x + math.cos(ang) * radius * 1.02
        rz = z + math.sin(ang) * radius * 1.02
        objs.append(add_box(f"{prefix}_fin{k}", (rx, y - length * 0.46, rz),
                            (radius * 0.12, length * 0.88, radius * 0.18), mat_shroud,
                            bevel=0.03, rot=(0, -ang, 0), col=col))
    # Inner recessed dark throat
    objs.append(add_cyl(f"{prefix}_throat", (x, y - length * 0.72, z), radius * 0.78, length * 0.42,
                        mat_shroud, r2=radius * 0.62, verts=32, rot=(math.pi / 2, 0, 0), bevel=0.02, col=col))
    # Inner radial stator vanes
    for k in range(6):
        ang = (k / 6) * math.pi
        objs.append(add_box(f"{prefix}_vane{k}", (x, y - length * 0.84, z),
                            (radius * 1.48, length * 0.08, radius * 0.09), mat_metal,
                            bevel=0.01, rot=(0, ang, 0), col=col))
    # Controlled plasma glow disc recessed slightly inside the shroud lip
    objs.append(add_cyl(f"{prefix}_glow", (x, y - length * 0.79, z), radius * 0.72, 0.35,
                        mat_glow, verts=32, rot=(math.pi / 2, 0, 0), bevel=0.0, col=col))
    # Optional bright inner core cone
    if mat_accent is not None:
        objs.append(add_cyl(f"{prefix}_core", (x, y - length * 0.86, z), radius * 0.36, length * 0.22,
                            mat_accent, r2=radius * 0.12, verts=24, rot=(-math.pi / 2, 0, 0), bevel=0.0, col=col))
    return objs


def _set_gn_inputs(mod, mapping):
    """Set Geometry Nodes modifier inputs by socket display name (Blender 5.3 native + 4.x fallback)."""
    ng = mod.node_group
    props_in = getattr(getattr(mod, "properties", None), "inputs", None)
    for item in ng.interface.items_tree:
        if item.item_type == 'SOCKET' and item.in_out == 'INPUT' and item.name in mapping:
            val = mapping[item.name]
            try:
                if props_in is not None and hasattr(props_in, item.identifier):
                    getattr(props_in, item.identifier).value = val
                else:
                    mod[item.identifier] = val
            except Exception as e:
                print(f"GN_INPUT_WARN {mod.name}.{item.name}: {e}")


# ---------------------------------------------------------------------------
# Lighting, World & AgX Compositor Presets
# ---------------------------------------------------------------------------
def setup_lighting_preset(scene, preset="variant_a_hero_rim", ship="yellow"):
    """Clears old preview lights and configures hard sun key + cool planet rim + AgX + gentle Glare."""
    for o in list(bpy.data.objects):
        if o.type == 'LIGHT' and o.name in ("key", "rim", "under", "sun", "planet_fill"):
            bpy.data.objects.remove(o, do_unlink=True)

    if scene.world is None:
        scene.world = bpy.data.worlds.new("SpaceWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.008, 0.011, 0.022, 1.0)
        bg.inputs["Strength"].default_value = 0.65

    def _sun(name, energy, color, rot_deg, angle_deg=0.6):
        ld = bpy.data.lights.new(name, 'SUN')
        ld.energy = energy
        ld.color = color
        ld.angle = math.radians(angle_deg)
        o = bpy.data.objects.new(name, ld)
        o.rotation_euler = tuple(math.radians(v) for v in rot_deg)
        scene.collection.objects.link(o)
        return o

    if preset == "variant_a_hero_rim":
        # Strong hard warm sun key + crisp cool blue planet rim + readable cool fill
        _sun("key", 3.9, (1.0, 0.94, 0.84), (56, 0, -56), angle_deg=0.7)
        _sun("rim", 2.5, (0.48, 0.74, 1.0), (-62, 0, 146), angle_deg=2.2)
        _sun("under", 1.45, (0.42, 0.64, 0.96), (-128, 0, -25), angle_deg=5.5)
        glare_strength = 0.06
        streak_strength = 0.03
    elif preset == "variant_b_dramatic_backlit":
        # Cinema hero lighting: balanced warm key + strong cool blue planet fill & rim (best flank readability)
        _sun("key", 5.0, (1.0, 0.93, 0.82), (62, 0, 152), angle_deg=0.65)
        _sun("rim", 2.8, (0.50, 0.78, 1.0), (50, 0, -44), angle_deg=2.8)
        _sun("under", 1.65, (0.42, 0.68, 1.0), (-122, 0, -22), angle_deg=7.0)
        glare_strength = 0.07
        streak_strength = 0.04
    elif preset == "variant_c_studio_clarity":
        # High-readability lookdev turnaround (reveals silhouette, terraces, flanks, armor belts clearly)
        _sun("key", 3.8, (1.0, 0.96, 0.90), (48, 0, -64), angle_deg=0.9)
        _sun("rim", 2.8, (0.58, 0.82, 1.0), (-56, 0, 130), angle_deg=2.5)
        _sun("under", 1.75, (0.54, 0.72, 0.96), (-124, 0, -30), angle_deg=6.0)
        glare_strength = 0.05
        streak_strength = 0.02
    elif preset == "silhouette":
        # Pure black cutout silhouette check against bright neutral sky
        if bg:
            bg.inputs["Color"].default_value = (0.92, 0.94, 0.96, 1.0)
            bg.inputs["Strength"].default_value = 1.0
        glare_strength = 0.0
        streak_strength = 0.0
    else:
        raise ValueError(f"Unknown preset: {preset}")

    # AgX color management
    if preset == "silhouette":
        scene.view_settings.view_transform = 'Standard'
        scene.view_settings.look = 'None'
        scene.view_settings.exposure = 0.0
        scene.compositing_node_group = None
    else:
        scene.view_settings.view_transform = 'AgX'
        for lk in ('AgX - Punchy', 'AgX - High Contrast', 'Punchy'):
            try:
                scene.view_settings.look = lk
                break
            except Exception:
                pass
        scene.view_settings.exposure = 0.25 if ship == "blue" else 0.05
        _setup_compositor(scene, glare_strength, streak_strength)


def _setup_compositor(scene, fog_strength=0.14, streak_strength=0.09):
    ng = bpy.data.node_groups.get("SF_Comp")
    if ng is not None:
        bpy.data.node_groups.remove(ng)
    ng = bpy.data.node_groups.new("SF_Comp", 'CompositorNodeTree')
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    N, L = ng.nodes, ng.links
    rl = N.new("CompositorNodeRLayers")

    g1 = N.new("CompositorNodeGlare")
    g2 = N.new("CompositorNodeGlare")
    for g, ty, th, sz, st in (
        (g1, 'FOG_GLOW', 7.5, 0.55, fog_strength),
        (g2, 'STREAKS', 18.0, 0.45, streak_strength),
    ):
        try:
            g.glare_type = ty
        except Exception:
            if "Type" in g.inputs:
                try:
                    g.inputs["Type"].default_value = ty
                except Exception:
                    pass
        for k, v in (("Threshold", th), ("Size", sz), ("Strength", st)):
            if k in g.inputs:
                try:
                    g.inputs[k].default_value = v
                except Exception:
                    pass

    cb = N.new("CompositorNodeColorBalance")
    try:
        cb.correction_method = 'LIFT_GAMMA_GAIN'
        cb.lift = (0.985, 0.992, 1.015)
        cb.gamma = (1.0, 1.0, 1.01)
        cb.gain = (1.04, 1.02, 1.01)
    except Exception:
        pass

    out = N.new("NodeGroupOutput")
    L.new(rl.outputs["Image"], g1.inputs["Image"])
    L.new(g1.outputs["Image"], g2.inputs["Image"])
    L.new(g2.outputs["Image"], cb.inputs["Image"])
    L.new(cb.outputs["Image"], out.inputs["Image"])
    scene.compositing_node_group = ng


def configure_cycles_gpu(scene, samples=48, res=(1280, 720), transparent=False):
    """Configures Cycles strictly on GPU (raises RuntimeError instead of silent CPU fallback)."""
    r = scene.render
    r.engine = 'CYCLES'
    r.resolution_x, r.resolution_y = res
    r.resolution_percentage = 100
    r.film_transparent = transparent
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGBA' if transparent else 'RGB'

    sc = scene.cycles
    sc.device = 'GPU'
    sc.samples = samples
    sc.use_adaptive_sampling = True
    sc.adaptive_threshold = 0.03
    sc.use_denoising = True
    try:
        sc.denoiser = 'OPENIMAGEDENOISE'
        sc.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    except Exception:
        pass
    sc.max_bounces = 8
    sc.diffuse_bounces = 4
    sc.glossy_bounces = 4
    sc.transmission_bounces = 4
    sc.transparent_max_bounces = 4

    prefs = bpy.context.preferences.addons["cycles"].preferences
    gpu_found = False
    for dev_type in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dev_type
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == dev_type]
            if devs:
                for d in prefs.devices:
                    d.use = (d.type == dev_type)
                gpu_found = True
                print(f"CYCLES_GPU_READY type={dev_type} devices={[d.name for d in devs]}")
                break
        except Exception:
            continue
    if not gpu_found:
        raise RuntimeError("No OPTIX/CUDA GPU found for Cycles! Refusing silent CPU fallback.")
