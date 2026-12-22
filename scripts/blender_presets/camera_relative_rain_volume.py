import bpy
import math
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # Clear default collection or use active
    col = cu.get_or_create_collection("RainVolumePreset")

    # Materials
    floor_mat = cu.make_pbr_mat("FloorMat", base_color=(0.04, 0.08, 0.15, 1.0), metallic=0.2, roughness=0.5)
    robot_mat = cu.make_pbr_mat("RobotMat", base_color=(0.1, 0.25, 0.4, 1.0), metallic=0.6, roughness=0.3, emission=(0.25, 0.78, 1.0, 1.0), emission_strength=1.5)
    rain_mat = cu.make_pbr_mat("RainMat", base_color=(0.5, 0.85, 1.0, 1.0), metallic=0.0, roughness=0.1, emission=(0.4, 0.9, 1.0, 1.0), emission_strength=4.0)

    # 1. Floor Platform
    bpy.ops.mesh.primitive_grid_add(size=12.0, x_subdivisions=24, y_subdivisions=24, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.name = "TechFloor"
    cu.set_smooth_shading(floor)
    if floor.data.materials:
        floor.data.materials[0] = floor_mat
    else:
        floor.data.materials.append(floor_mat)
    cu.link_obj(floor, col)

    # 2. Central Original Subject (Procedural Robot/Sculpture)
    bpy.ops.mesh.primitive_cube_add(size=1.2, location=(0, 0, 0.8))
    body = bpy.context.active_object
    body.name = "SubjectBody"
    cu.set_smooth_shading(body)
    if body.data.materials:
        body.data.materials[0] = robot_mat
    else:
        body.data.materials.append(robot_mat)
    cu.link_obj(body, col)

    # Add head to subject
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.6, location=(0, 0, 1.8))
    head = bpy.context.active_object
    head.name = "SubjectHead"
    cu.set_smooth_shading(head)
    if head.data.materials:
        head.data.materials[0] = robot_mat
    else:
        head.data.materials.append(robot_mat)
    cu.link_obj(head, col)

    # 3. Rain Volume Particles (Grid / Streaks simulation using icispheres or thin cylinders)
    import random
    random.seed(42)
    rain_col = cu.get_or_create_collection("RainParticles", parent=col)
    
    # Create a subtle particle bounding box container visually
    bpy.ops.mesh.primitive_cube_add(size=6.0, location=(0, 0, 3.0))
    box = bpy.context.active_object
    box.name = "RainBoundingBox"
    box.display_type = 'WIRE'
    # Make transparent/wireframe visually in Eevee
    cu.link_obj(box, rain_col)

    # Generate rain streaks
    for i in range(80):
        rx = random.uniform(-2.5, 2.5)
        ry = random.uniform(-2.5, 2.5)
        rz = random.uniform(0.5, 5.5)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.015, depth=0.8, location=(rx, ry, rz))
        streak = bpy.context.active_object
        streak.name = f"RainStreak_{i}"
        cu.set_smooth_shading(streak)
        if streak.data.materials:
            streak.data.materials[0] = rain_mat
        else:
            streak.data.materials.append(rain_mat)
        
        # Animate vertical loop offset
        streak.location.z = rz
        streak.keyframe_insert(data_path="location", frame=1)
        
        # Fall down animation
        streak.location.z = rz - 3.0
        streak.keyframe_insert(data_path="location", frame=48)
        
        cu.link_obj(streak, rain_col)

    # 4. Lighting Setup
    cu.add_three_point_lights(
        target=(0, 0, 1.0),
        key_energy=900,
        fill_energy=350,
        rim_energy=700,
        key_color=(0.8, 0.9, 1.0, 1.0),
        fill_color=(0.1, 0.3, 0.6, 1.0),
        rim_color=(0.25, 0.78, 1.0, 1.0),
        scale=2.0
    )

    # World gradient background
    cu.set_world_gradient(
        scene,
        bottom_color=(0.02, 0.03, 0.05, 1.0),
        top_color=(0.08, 0.14, 0.24, 1.0),
        strength=1.2
    )

    # Compositor bloom / lookdev
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.4, size=8.0)

    return col
