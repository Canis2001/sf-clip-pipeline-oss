import math
import bpy
import _common_render as cu


def _make_xray_holo_mat(name, color=(0.25, 0.78, 1.0, 1.0)):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new('ShaderNodeOutputMaterial')
    out.location = (500, 0)

    mix_shader = nodes.new('ShaderNodeMixShader')
    mix_shader.location = (280, 0)

    transp = nodes.new('ShaderNodeBsdfTransparent')
    transp.location = (40, 100)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (40, -100)
    bsdf.inputs['Base Color'].default_value = color
    bsdf.inputs['Roughness'].default_value = 0.2
    bsdf.inputs['Metallic'].default_value = 0.1
    bsdf.inputs['Emission Color'].default_value = color
    bsdf.inputs['Emission Strength'].default_value = 2.2

    lw = nodes.new('ShaderNodeLayerWeight')
    lw.location = (-180, 180)
    lw.inputs['Blend'].default_value = 0.35

    links.new(lw.outputs['Facing'], mix_shader.inputs['Fac'])
    links.new(transp.outputs['BSDF'], mix_shader.inputs[1])
    links.new(bsdf.outputs['BSDF'], mix_shader.inputs[2])
    links.new(mix_shader.outputs['Shader'], out.inputs['Surface'])

    mat.blend_method = 'BLEND'
    return mat


def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    col = cu.get_or_create_collection('FPS_Headshot_Breakdown')

    cu.set_world_gradient(
        scene,
        bottom_color=(0.02, 0.03, 0.05, 1.0),
        top_color=(0.08, 0.14, 0.24, 1.0),
        strength=1.1,
    )
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=7.0)

    cu.add_three_point_lights(
        target=(0.0, 0.0, 1.2),
        key_energy=850.0,
        fill_energy=320.0,
        rim_energy=580.0,
        key_color=(0.95, 0.98, 1.0),
        fill_color=(0.45, 0.72, 1.0),
        rim_color=(0.25, 0.78, 1.0),
        scale=1.1,
    )

    frames = int(params.get('frames', 48))
    cu.add_orbit_camera(
        scene,
        target=(0.0, 0.0, 1.2),
        radius=float(params.get('orbit_radius', 5.2)),
        height=float(params.get('orbit_height', 2.0)),
        lens=float(params.get('lens_mm', 45.0)),
        frames=frames,
        start_angle_deg=-35.0,
        sweep_deg=70.0,
    )

    floor_mat = cu.make_triplanar_noise_mat(
        'TechFloorMat',
        color_a=(0.04, 0.06, 0.09, 1.0),
        color_b=(0.09, 0.13, 0.19, 1.0),
        scale=4.0,
        metallic=0.25,
        rough_min=0.35,
        rough_max=0.65,
        bump_strength=0.08,
    )
    wall_mat = cu.make_triplanar_noise_mat(
        'ConcreteWallMat',
        color_a=(0.22, 0.24, 0.27, 1.0),
        color_b=(0.34, 0.37, 0.41, 1.0),
        scale=7.5,
        metallic=0.05,
        rough_min=0.55,
        rough_max=0.85,
        bump_strength=0.25,
    )
    holo_mat = _make_xray_holo_mat('MannequinHoloMat', color=(0.25, 0.78, 1.0, 1.0))
    eye_beam_mat = cu.make_pbr_mat(
        'EyeBeamMat',
        base_color=(0.25, 0.85, 1.0, 1.0),
        roughness=0.1,
        emission=(0.25, 0.85, 1.0, 1.0),
        emission_strength=6.0,
    )
    muzzle_beam_mat = cu.make_pbr_mat(
        'MuzzleBeamMat',
        base_color=(1.0, 0.22, 0.18, 1.0),
        roughness=0.1,
        emission=(1.0, 0.22, 0.18, 1.0),
        emission_strength=4.5,
    )
    target_mat = cu.make_pbr_mat(
        'TargetMat',
        base_color=(0.85, 0.88, 0.92, 1.0),
        metallic=0.2,
        roughness=0.35,
    )
    target_core_mat = cu.make_pbr_mat(
        'TargetCoreMat',
        base_color=(1.0, 0.35, 0.15, 1.0),
        roughness=0.2,
        emission=(1.0, 0.35, 0.15, 1.0),
        emission_strength=3.5,
    )

    bpy.ops.mesh.primitive_plane_add(size=14.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = 'Tech_Floor'
    cu.link_obj(floor, col)
    floor.data.materials.append(floor_mat)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.6, 0.0, 0.72))
    wall = bpy.context.active_object
    wall.name = 'Cover_Wall'
    wall.scale = (0.35, 0.9, 1.44)
    bpy.context.view_layer.objects.active = wall
    bev = wall.modifiers.new(name='Bevel', type='BEVEL')
    bev.width = 0.03
    bev.segments = 3
    arr = wall.modifiers.new(name='Array', type='ARRAY')
    arr.count = 3
    arr.relative_offset_displace = (0.0, 1.02, 0.0)
    wall.location = (-0.6, -0.92, 0.72)
    cu.link_obj(wall, col)
    cu.set_smooth_shading(wall)
    wall.data.materials.append(wall_mat)

    mannequin_parts = [
        ('Mannequin_Torso', 'CUBE', (-1.45, 0.0, 0.95), (0.38, 0.52, 0.72)),
        ('Mannequin_Legs', 'CUBE', (-1.45, 0.0, 0.32), (0.32, 0.44, 0.64)),
        ('Mannequin_Head', 'UV_SPHERE', (-1.45, 0.0, 1.56), (0.20, 0.20, 0.24)),
        ('Mannequin_Weapon', 'CYLINDER', (-1.05, 0.18, 1.15), (0.05, 0.05, 0.42)),
    ]
    for name, ptype, loc, scl in mannequin_parts:
        if ptype == 'CUBE':
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        elif ptype == 'UV_SPHERE':
            bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=1.0, location=loc)
        else:
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=1.0, depth=1.0, location=loc, rotation=(0.0, math.radians(90.0), 0.0))
        part = bpy.context.active_object
        part.name = name
        part.scale = scl
        cu.link_obj(part, col)
        cu.set_smooth_shading(part)
        part.data.materials.append(holo_mat)

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=16,
        radius=0.022,
        depth=3.4,
        location=(0.25, 0.0, 1.62),
        rotation=(0.0, math.radians(90.0), 0.0),
    )
    eye_beam = bpy.context.active_object
    eye_beam.name = 'Eye_Laser_Beam'
    cu.link_obj(eye_beam, col)
    cu.set_smooth_shading(eye_beam)
    eye_beam.data.materials.append(eye_beam_mat)

    eye_beam.scale = (1.0, 1.0, 0.05)
    eye_beam.keyframe_insert(data_path='scale', frame=1)
    eye_beam.scale = (1.0, 1.0, 1.0)
    eye_beam.keyframe_insert(data_path='scale', frame=12)
    eye_beam.scale = (1.35, 1.35, 1.0)
    eye_beam.keyframe_insert(data_path='scale', frame=24)
    eye_beam.scale = (1.0, 1.0, 1.0)
    eye_beam.keyframe_insert(data_path='scale', frame=36)
    eye_beam.scale = (1.0, 1.0, 0.05)
    eye_beam.keyframe_insert(data_path='scale', frame=48)

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=12,
        radius=0.018,
        depth=0.45,
        location=(-0.82, 0.18, 1.15),
        rotation=(0.0, math.radians(90.0), 0.0),
    )
    muzzle_beam = bpy.context.active_object
    muzzle_beam.name = 'Muzzle_Blocked_Beam'
    cu.link_obj(muzzle_beam, col)
    cu.set_smooth_shading(muzzle_beam)
    muzzle_beam.data.materials.append(muzzle_beam_mat)

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32,
        radius=0.48,
        depth=0.08,
        location=(1.95, 0.0, 1.62),
        rotation=(0.0, math.radians(90.0), 0.0),
    )
    target_board = bpy.context.active_object
    target_board.name = 'Target_Board'
    cu.link_obj(target_board, col)
    cu.set_smooth_shading(target_board)
    target_board.data.materials.append(target_mat)

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=24,
        radius=0.16,
        depth=0.10,
        location=(1.93, 0.0, 1.62),
        rotation=(0.0, math.radians(90.0), 0.0),
    )
    target_core = bpy.context.active_object
    target_core.name = 'Target_Bullseye'
    cu.link_obj(target_core, col)
    cu.set_smooth_shading(target_core)
    target_core.data.materials.append(target_core_mat)

    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.35,
        minor_radius=0.015,
        location=(-1.45, 0.0, 1.62),
        rotation=(0.0, math.radians(90.0), 0.0),
    )
    callout_ring = bpy.context.active_object
    callout_ring.name = 'Eye_Callout_Ring'
    cu.link_obj(callout_ring, col)
    cu.set_smooth_shading(callout_ring)
    callout_ring.data.materials.append(eye_beam_mat)

    callout_ring.rotation_euler = (0.0, math.radians(90.0), 0.0)
    callout_ring.keyframe_insert(data_path='rotation_euler', frame=1)
    callout_ring.rotation_euler = (math.radians(360.0), math.radians(90.0), 0.0)
    callout_ring.keyframe_insert(data_path='rotation_euler', frame=frames)

    return scene
