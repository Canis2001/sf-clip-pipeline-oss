import bpy
import math
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    cu.set_world_gradient(
        scene,
        bottom_color=(0.02, 0.03, 0.05, 1.0),
        top_color=(0.08, 0.14, 0.24, 1.0),
        strength=0.9
    )

    cu.add_three_point_lights(
        target=(0.0, 0.0, 1.0),
        key_energy=850.0,
        fill_energy=300.0,
        rim_energy=600.0,
        key_color=(0.7, 0.85, 1.0, 1.0),
        fill_color=(0.2, 0.3, 0.5, 1.0),
        rim_color=(0.9, 0.6, 0.3, 1.0),
        scale=2.0
    )

    floor_mat = cu.make_triplanar_noise_mat(
        name="FloorMat",
        color_a=(0.08, 0.09, 0.12, 1.0),
        color_b=(0.15, 0.17, 0.22, 1.0),
        scale=4.0,
        metallic=0.2,
        rough_min=0.3,
        rough_max=0.7,
        bump_strength=0.2
    )

    wall_mat = cu.make_pbr_mat(
        name="WallMat",
        base_color=(0.12, 0.14, 0.18, 1.0),
        metallic=0.05,
        roughness=0.8
    )

    mannequin_mat = cu.make_pbr_mat(
        name="MannequinMat",
        base_color=(0.85, 0.85, 0.85, 1.0),
        metallic=0.1,
        roughness=0.4,
        emission_strength=1.5
    )
    # Fix emission color via shader node if needed, or rely on base color
    nodes = mannequin_mat.node_tree.nodes
    principled = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    principled.inputs['Emission Color'].default_value = (0.2, 0.6, 1.0, 1.0)

    light_mat = cu.make_pbr_mat(
        name="CeilingLightMat",
        base_color=(1.0, 1.0, 1.0, 1.0),
        metallic=0.0,
        roughness=0.1,
        emission_strength=8.0
    )
    nodes_l = light_mat.node_tree.nodes
    p_l = next(n for n in nodes_l if n.type == 'BSDF_PRINCIPLED')
    p_l.inputs['Emission Color'].default_value = (0.8, 0.9, 1.0, 1.0)

    bpy.ops.mesh.primitive_cube_type = 'CUBE'
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, -0.5))
    floor = bpy.context.active_object
    floor.name = "CorridorFloor"
    floor.scale = (4.0, 16.0, 0.2)
    if floor.data.materials:
        floor.data.materials[0] = floor_mat
    else:
        floor.data.materials.append(floor_mat)
    cu.set_smooth_shading(floor)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-2.0, 0.0, 2.0))
    wall_l = bpy.context.active_object
    wall_l.name = "WallLeft"
    wall_l.scale = (0.2, 16.0, 5.0)
    if wall_l.data.materials:
        wall_l.data.materials[0] = wall_mat
    else:
        wall_l.data.materials.append(wall_mat)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(2.0, 0.0, 2.0))
    wall_r = bpy.context.active_object
    wall_r.name = "WallRight"
    wall_r.scale = (0.2, 16.0, 5.0)
    if wall_r.data.materials:
        wall_r.data.materials[0] = wall_mat
    else:
        wall_r.data.materials.append(wall_mat)

    for i in range(-3, 4):
        y_pos = i * 4.0
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, y_pos, 4.3))
        c_light = bpy.context.active_object
        c_light.name = f"CeilingLight_{i}"
        c_light.scale = (1.5, 0.4, 0.1)
        if c_light.data.materials:
            c_light.data.materials[0] = light_mat
        else:
            c_light.data.materials.append(light_mat)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -2.0, 0.9))
    mannequin = bpy.context.active_object
    mannequin.name = "GameMannequin"
    mannequin.scale = (0.4, 0.3, 1.2)
    if mannequin.data.materials:
        mannequin.data.materials[0] = mannequin_mat
    else:
        mannequin.data.materials.append(mannequin_mat)

    mannequin.location = (0.0, -4.0, 0.6)
    mannequin.keyframe_insert(data_path="location", frame=1)
    mannequin.keyframe_insert(data_path="rotation_euler", frame=1)

    mannequin.location = (0.0, 2.0, 0.6)
    mannequin.rotation_euler = (0.0, 0.0, 0.0)
    mannequin.keyframe_insert(data_path="location", frame=24)
    mannequin.keyframe_insert(data_path="rotation_euler", frame=24)

    mannequin.location = (0.5, 5.0, 0.1)
    mannequin.rotation_euler = (0.0, 1.57, 0.0)
    mannequin.keyframe_insert(data_path="location", frame=48)
    mannequin.keyframe_insert(data_path="rotation_euler", frame=48)

    cu.add_orbit_camera(
        scene,
        target=(0.0, 0.0, 1.0),
        radius=4.5,
        height=1.5,
        lens=45.0,
        frames=48,
        start_angle_deg=-20,
        sweep_deg=40
    )