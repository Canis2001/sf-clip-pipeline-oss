import bpy
import math
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # Render & EEVEE setup
    scene.render.engine = 'BLENDER_EEVEE'
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')
    cu.set_world_gradient(scene, bottom_color=(0.12, 0.15, 0.2, 1.0), top_color=(0.35, 0.55, 0.75, 1.0), strength=0.9)
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=8.0)

    # Lighting
    cu.add_three_point_lights(target=(0, 0, 1), key_energy=850, fill_energy=300, rim_energy=600,
                              key_color=(0.9, 0.95, 1.0, 1.0), fill_color=(0.4, 0.6, 0.8, 1.0), rim_color=(1.0, 0.6, 0.3, 1.0), scale=1.5)

    # Camera orbit
    cu.add_orbit_camera(scene, target=(0, 0, 1), radius=5.2, height=2.0, lens=45.0, frames=48, start_angle_deg=-25, sweep_deg=40)

    # Materials
    wall_mat = cu.make_triplanar_noise_mat("WallMat", color_a=(0.25, 0.27, 0.3, 1.0), color_b=(0.45, 0.48, 0.52, 1.0), scale=4.0, metallic=0.1, rough_min=0.4, rough_max=0.8, bump_strength=0.25)
    robot_body_mat = cu.make_pbr_mat("RobotBody", base_color=(0.9, 0.4, 0.1, 1.0), metallic=0.6, roughness=0.3)
    robot_limb_mat = cu.make_pbr_mat("RobotLimb", base_color=(0.2, 0.22, 0.25, 1.0), metallic=0.8, roughness=0.2)
    ground_mat = cu.make_pbr_mat("GroundMat", base_color=(0.8, 0.85, 0.9, 1.0), metallic=0.0, roughness=0.9)

    # 1. Ground Plane
    bpy.ops.mesh.primitive_plane_size = 10.0
    bpy.ops.mesh.primitive_plane_add(size=10.0, location=(0, 0, 0))
    ground = bpy.context.active_object
    ground.name = "SnowGround"
    ground.data.materials.append(ground_mat)
    cu.set_smooth_shading(ground)

    # 2. Wall (penetration barrier)
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 2.5, 1.0))
    wall = bpy.context.active_object
    wall.name = "ObstacleWall"
    wall.scale = (3.0, 0.5, 1.5)
    wall.data.materials.append(wall_mat)
    cu.set_smooth_shading(wall)

    # 3. Original Mechanical Dummy (Robot)
    # Torso
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.8, 0.9))
    torso = bpy.context.active_object
    torso.name = "RobotTorso"
    torso.scale = (0.6, 0.4, 0.9)
    torso.data.materials.append(robot_body_mat)
    cu.set_smooth_shading(torso)

    # Head
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.3, location=(0, 0.8, 1.7))
    head = bpy.context.active_object
    head.name = "RobotHead"
    head.data.materials.append(robot_limb_mat)
    cu.set_smooth_shading(head)

    # Arm (deeply penetrating the wall)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=1.2, location=(0.5, 1.8, 1.0))
    arm = bpy.context.active_object
    arm.name = "PenetratingArm"
    arm.rotation_euler = (math.radians(90), 0, 0)
    arm.data.materials.append(robot_limb_mat)
    cu.set_smooth_shading(arm)

    # Animation: Sudden launch due to penetration resolution
    # Frames 1-24: idle / falling, Frames 25-48: extreme upward glitch velocity
    objects_to_animate = [torso, head, arm]
    for obj in objects_to_animate:
        bpy.context.view_layer.objects.active = obj
        obj.location.z = obj.location.z
        obj.keyframe_insert(data_path="location", frame=1)
        obj.keyframe_insert(data_path="rotation_euler", frame=1)

    # Mid frame: penetration glitch compression
    torso.location.y = 1.0
    torso.keyframe_insert(data_path="location", frame=24)
    arm.location.y = 2.1  # embedded inside wall
    arm.keyframe_insert(data_path="location", frame=24)

    # Launch frame (glitch ejection upward)
    torso.location.z = 4.5
    torso.location.y = 0.0
    torso.rotation_euler = (math.radians(45), math.radians(30), math.radians(90))
    torso.keyframe_insert(data_path="location", frame=48)
    torso.keyframe_insert(data_path="rotation_euler", frame=48)

    head.location.z = 5.3
    head.location.y = -0.2
    head.keyframe_insert(data_path="location", frame=48)

    arm.location.z = 4.8
    arm.location.y = 0.5
    arm.rotation_euler = (math.radians(120), math.radians(45), 0)
    arm.keyframe_insert(data_path="location", frame=48)
    arm.keyframe_insert(data_path="rotation_euler", frame=48)

    return scene
