import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    cu.set_world_gradient(
        scene,
        bottom_color=(0.22, 0.28, 0.22, 1.0),
        top_color=(0.55, 0.65, 0.75, 1.0),
        strength=0.9
    )
    
    cu.add_three_point_lights(
        target=(0, 0, 1.5),
        key_energy=850,
        fill_energy=300,
        rim_energy=600,
        key_color=(0.95, 0.85, 0.6, 1.0),
        fill_color=(0.5, 0.6, 0.7, 1.0),
        rim_color=(0.8, 0.9, 1.0, 1.0),
        scale=1.5
    )
    
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.4, size=8.0)
    
    adapters = ea.get_default_adapters()
    adapters["lookdev"].apply_lookdev(scene, threshold=0.85, strength=0.35, exposure=0.1)
    
    col = cu.get_or_create_collection("LiminalCorridor")
    
    mat_wall = cu.make_triplanar_noise_mat(
        "CorridorWallMat",
        color_a=(0.7, 0.68, 0.62, 1.0),
        color_b=(0.45, 0.43, 0.38, 1.0),
        scale=4.0,
        metallic=0.0,
        rough_min=0.4,
        rough_max=0.7,
        bump_strength=0.1
    )
    
    mat_floor = cu.make_triplanar_noise_mat(
        "CorridorFloorMat",
        color_a=(0.3, 0.25, 0.2, 1.0),
        color_b=(0.15, 0.12, 0.1, 1.0),
        scale=8.0,
        metallic=0.1,
        rough_min=0.2,
        rough_max=0.5,
        bump_strength=0.2
    )
    
    mat_door = cu.make_pbr_mat(
        "DoorMat",
        base_color=(0.25, 0.3, 0.35, 1.0),
        metallic=0.2,
        roughness=0.4
    )
    
    mat_light = cu.make_pbr_mat(
        "CeilingLightMat",
        base_color=(1.0, 1.0, 1.0, 1.0),
        emission=(1.0, 0.95, 0.8, 1.0),
        emission_strength=5.0
    )

    bpy.ops.mesh.primitive_cube_size = 2.0
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.name = "CorridorFloor"
    floor.scale = (1.5, 6.0, 0.1)
    cu.set_smooth_shading(floor)
    floor.data.materials.append(mat_floor)
    cu.link_obj(floor, col)
    
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 4.0))
    ceiling = bpy.context.active_object
    ceiling.name = "CorridorCeiling"
    ceiling.scale = (1.5, 6.0, 0.1)
    cu.set_smooth_shading(ceiling)
    ceiling.data.materials.append(mat_wall)
    cu.link_obj(ceiling, col)

    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(-1.5, 0, 2.0))
    wall_l = bpy.context.active_object
    wall_l.name = "CorridorWallL"
    wall_l.scale = (0.1, 6.0, 2.0)
    cu.set_smooth_shading(wall_l)
    wall_l.data.materials.append(mat_wall)
    cu.link_obj(wall_l, col)

    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(1.5, 0, 2.0))
    wall_r = bpy.context.active_object
    wall_r.name = "CorridorWallR"
    wall_r.scale = (0.1, 6.0, 2.0)
    cu.set_smooth_shading(wall_r)
    wall_r.data.materials.append(mat_wall)
    cu.link_obj(wall_r, col)

    for i in range(-3, 4):
        bpy.ops.mesh.primitive_cube_add(size=2.0, location=(1.45, i * 1.8, 1.2))
        door = bpy.context.active_object
        door.name = f"Door_{i}"
        door.scale = (0.05, 0.5, 1.2)
        cu.set_smooth_shading(door)
        door.data.materials.append(mat_door)
        cu.link_obj(door, col)
        
        bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, i * 1.8, 3.9))
        light = bpy.context.active_object
        light.name = f"CeilingLight_{i}"
        light.scale = (0.4, 0.1, 0.05)
        cu.set_smooth_shading(light)
        light.data.materials.append(mat_light)
        cu.link_obj(light, col)

    cam_target = (0, 0, 1.5)
    cu.add_orbit_camera(
        scene,
        target=cam_target,
        radius=4.5,
        height=1.6,
        lens=50.0,
        frames=48,
        start_angle_deg=-90,
        sweep_deg=30
    )
    
    cam = scene.camera
    if cam:
        cam.location = (0, -4.0, 1.6)
        cam.keyframe_insert(data_path="location", frame=1)
        cam.location = (0, -2.0, 1.6)
        cam.keyframe_insert(data_path="location", frame=48)

    return col
