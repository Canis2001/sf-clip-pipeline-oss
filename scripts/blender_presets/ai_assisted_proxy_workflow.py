import bpy
import math
import sys
import os

sys.path.insert(0, r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets')
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    adapters = ea.get_default_adapters()
    col = cu.get_or_create_collection("AI_Proxy_Scene")

    # 1. Create Steampunk Robot Proxy (Main Subject)
    robot_body = adapters["mesh"].generate_mesh(prompt="steampunk robot torso", location=(0, 0, 1.2), seed_scale=1.2)
    cu.link_obj(robot_body, col)
    robot_body.name = "Robot_Proxy"
    
    # Add gear-like details using modifiers
    bpy.context.view_layer.objects.active = robot_body
    mod_dec = robot_body.modifiers.new(name="Decimate", type='DECIMATE')
    mod_dec.ratio = 0.4
    mod_wire = robot_body.modifiers.new(name="Wireframe", type='WIREFRAME')
    mod_wire.thickness = 0.02
    mod_wire.use_replace = False

    # 2. Create Explorer Proxy (Rider)
    explorer = adapters["mesh"].generate_mesh(prompt="humanoid explorer", location=(0, 0, 2.2), seed_scale=0.8)
    cu.link_obj(explorer, col)
    explorer.parent = robot_body
    explorer.name = "Explorer_Proxy"

    # 3. Materials (Color Masking for AI Workflow)
    # Red for Robot, Green for Explorer, Blue for Ground
    mat_robot = cu.make_pbr_mat("Mask_Robot", base_color=(1.0, 0.0, 0.0, 1.0), emission=(1.0, 0.0, 0.0, 1.0), emission_strength=1.0)
    mat_explorer = cu.make_pbr_mat("Mask_Explorer", base_color=(0.0, 1.0, 0.0, 1.0), emission=(0.0, 1.0, 0.0, 1.0), emission_strength=1.0)
    mat_ground = cu.make_pbr_mat("Mask_Ground", base_color=(0.0, 0.0, 1.0, 1.0), emission=(0.0, 0.0, 1.0, 1.0), emission_strength=0.5)

    robot_body.data.materials.append(mat_robot)
    explorer.data.materials.append(mat_explorer)

    # 4. Ground Plane
    bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, 0))
    ground = bpy.context.active_object
    ground.data.materials.append(mat_ground)
    cu.link_obj(ground, col)

    # 5. Animation (Simple Bobbing and Rotation)
    robot_body.location = (0, 0, 1.2)
    robot_body.keyframe_insert(data_path="location", frame=1)
    robot_body.location = (0, 0, 1.5)
    robot_body.keyframe_insert(data_path="location", frame=24)
    robot_body.location = (0, 0, 1.2)
    robot_body.keyframe_insert(data_path="location", frame=48)

    robot_body.rotation_euler = (0, 0, 0)
    robot_body.keyframe_insert(data_path="rotation_euler", frame=1)
    robot_body.rotation_euler = (0, 0, math.radians(15))
    robot_body.keyframe_insert(data_path="rotation_euler", frame=48)

    # 6. Lighting & World
    cu.set_world_gradient(scene, bottom_color=(0.45, 0.35, 0.2, 1.0), top_color=(0.1, 0.5, 0.8, 1.0))
    cu.add_three_point_lights(target=(0, 0, 1.5), key_energy=1000, fill_energy=400, rim_energy=600)

    # 7. Camera
    cu.add_orbit_camera(scene, target=(0, 0, 1.5), radius=6.0, height=2.5, lens=45, frames=48)
    
    # 8. AI Lookdev Simulation
    adapters["lookdev"].apply_lookdev(scene, threshold=0.8, strength=0.4)

    return {"robot": robot_body, "explorer": explorer}