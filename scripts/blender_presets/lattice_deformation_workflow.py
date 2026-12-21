import bpy, math

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    frames = params.get('frames', 48)
    bend_amount = params.get('bend_amount', 0.85)

    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.22, depth=0.38, location=(-1.65, 0, 1.35), rotation=(0, math.radians(90), 0))
    beam = bpy.context.active_object
    beam.name = "ModularBeam"
    bpy.context.view_layer.objects.active = beam
    bpy.ops.object.transform_apply(rotation=True)

    bev = beam.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.025
    bev.segments = 2

    arr = beam.modifiers.new("SegmentArray", 'ARRAY')
    arr.count = 9
    arr.relative_offset_displace = (1.12, 0.0, 0.0)

    mat = bpy.data.materials.new("LatticeBeamMat")
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs["Base Color"].default_value = (0.25, 0.78, 1.0, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.72
    bsdf.inputs["Roughness"].default_value = 0.25
    beam.data.materials.append(mat)

    lat_data = bpy.data.lattices.new("BendLatticeData")
    lat_data.points_u = 5
    lat_data.points_v = 2
    lat_data.points_w = 2
    lat_data.interpolation_type_u = 'KEY_BSPLINE'
    lat_obj = bpy.data.objects.new("BendLattice", lat_data)
    lat_obj.location = (0.0, 0.0, 1.35)
    lat_obj.scale = (3.8, 0.8, 0.8)
    scene.collection.objects.link(lat_obj)

    lat_obj.shape_key_add(name="Basis", from_mix=False)
    sk_bend = lat_obj.shape_key_add(name="ArchBend", from_mix=False)
    for pt in sk_bend.data:
        u_coord = pt.co.x
        pt.co.z += bend_amount * (1.0 - (u_coord * 2.0) ** 2)
        pt.co.y += 0.45 * u_coord

    sk_bend.value = 0.0
    sk_bend.keyframe_insert("value", frame=1)
    sk_bend.value = 1.0
    sk_bend.keyframe_insert("value", frame=frames // 2)
    sk_bend.value = 0.0
    sk_bend.keyframe_insert("value", frame=frames)

    lmod = beam.modifiers.new("LatticeBend", 'LATTICE')
    lmod.object = lat_obj

    bpy.ops.mesh.primitive_plane_add(size=12.0, location=(0, 0, -0.5))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    floor_mat = bpy.data.materials.new("FloorMat")
    floor_mat.use_nodes = True
    f_bsdf = next(n for n in floor_mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    f_bsdf.inputs["Base Color"].default_value = (0.02, 0.03, 0.05, 1.0)
    f_bsdf.inputs["Roughness"].default_value = 0.15
    f_bsdf.inputs["Metallic"].default_value = 0.1
    floor.data.materials.append(floor_mat)

    return beam, lat_obj
