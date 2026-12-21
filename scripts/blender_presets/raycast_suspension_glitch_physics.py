import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # Setup background and lights
    cu.set_world_gradient(
        scene,
        bottom_color=(0.02, 0.03, 0.05, 1.0),
        top_color=(0.08, 0.14, 0.24, 1.0),
        strength=0.9
    )
    cu.add_three_point_lights(
        target=(0, 0, 1),
        key_energy=850,
        fill_energy=300,
        rim_energy=600,
        key_color=(1.0, 0.95, 0.9, 1.0),
        fill_color=(0.4, 0.6, 1.0, 1.0),
        rim_color=(0.25, 0.78, 1.0, 1.0),
        scale=1.5
    )

    # Camera setup using allowed helper
    cu.add_orbit_camera(
        scene,
        target=(0, 0, 1),
        radius=5.2,
        height=2.0,
        lens=45.0,
        frames=48,
        start_angle_deg=-30,
        sweep_deg=50
    )

    # Materials
    car_mat = cu.make_pbr_mat(
        "CarBodyMat",
        base_color=(0.05, 0.45, 0.55, 1.0),
        metallic=0.4,
        roughness=0.3
    )
    curb_mat = cu.make_triplanar_noise_mat(
        "CurbMat",
        color_a=(0.3, 0.3, 0.32, 1.0),
        color_b=(0.15, 0.15, 0.17, 1.0),
        scale=4.0,
        metallic=0.1,
        rough_min=0.4,
        rough_max=0.7,
        bump_strength=0.2
    )
    laser_mat = cu.make_pbr_mat(
        "LaserMat",
        base_color=(1.0, 0.8, 0.1, 1.0),
        metallic=0.0,
        roughness=0.1,
        emission=(1.0, 0.7, 0.1, 1.0),
        emission_strength=15.0
    )

    # Road / Ground Plane
    bpy.ops.mesh.primitive_cube_add(size=10.0, location=(0, 0, -0.5))
    road = bpy.context.active_object
    road.scale = (2.0, 4.0, 0.1)
    road.data.materials.append(curb_mat)
    cu.set_smooth_shading(road)

    # Curb (Obstacle)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 1.0, 0.1))
    curb = bpy.context.active_object
    curb.scale = (1.5, 0.4, 0.2)
    curb.data.materials.append(curb_mat)
    cu.set_smooth_shading(curb)

    # Car Body (Cubic)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.5, 0.8))
    car = bpy.context.active_object
    car.scale = (0.8, 1.4, 0.5)
    car.data.materials.append(car_mat)
    cu.set_smooth_shading(car)

    # Animation: forward movement & glitch jump
    # Frames 1 to 48
    # Pre-hit (1-20), Hit & Jump (21-30), Airborne/Float (31-48)
    for f in range(1, 49):
        scene.frame_set(f)
        
        # Compute vertical position with a sudden glitch spike around frame 24
        progress = (f - 1.0) / 47.0
        base_z = 0.8 + progress * 0.4
        if 22 <= f <= 32:
            # Glitch jump upward
            jump_factor = math.sin((f - 22) / 10.0 * math.pi)
            base_z += jump_factor * 1.8
        elif f > 32:
            base_z += 0.8 + (f - 32) * 0.05

        car.location = (0.0, 0.5 - progress * 1.2, base_z)
        car.keyframe_insert(data_path="location", frame=f)

    # Emissive Ray/Laser Indicator (Visualizing Raycast Suspension)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=1.0, location=(0.0, 0.5, 0.4))
    laser = bpy.context.active_object
    laser.data.materials.append(laser_mat)
    cu.set_smooth_shading(laser)

    for f in range(1, 49):
        scene.frame_set(f)
        car_z = car.location.z
        # Ray scales dynamically based on distance to ground/curb
        if 22 <= f <= 28:
            laser.scale = (1.0, 1.0, 0.2) # Shortened ray triggers glitch
        else:
            laser.scale = (1.0, 1.0, max(0.2, car_z * 0.8))
        
        laser.location = (0.0, car.location.y, car_z - 0.3)
        laser.keyframe_insert(data_path="location", frame=f)
        laser.keyframe_insert(data_path="scale", frame=f)

    # Compositor Lookdev Bloom setup
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.4, size=8.0)
    ea.get_default_adapters()["lookdev"].apply_lookdev(scene, threshold=0.85, strength=0.4, exposure=1.1)
