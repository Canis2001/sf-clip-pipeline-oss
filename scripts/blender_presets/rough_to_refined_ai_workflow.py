import bpy
import math
import sys
import os

# Ensure common scripts are accessible if needed
sys.path.insert(0, r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets')
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    """
    Generates a 'Retro-Future Exploration Drone' using a Rough-to-Refined workflow.
    Combines primitive blocking with procedural detailing and Voxel Remeshing.
    """
    if scene is None:
        scene = bpy.context.scene

    # 1. Root Object
    root = bpy.data.objects.new("Drone_Root", None)
    cu.link_obj(root)

    # 2. Materials
    # Rusty Metal with Triplanar Noise
    metal_mat = cu.make_triplanar_noise_mat(
        "Drone_Chassis_Mat",
        color_a=(0.15, 0.12, 0.1, 1.0),
        color_b=(0.4, 0.35, 0.3, 1.0),
        scale=12.0,
        metallic=0.9,
        rough_min=0.3,
        rough_max=0.7,
        bump_strength=0.25
    )
    
    # Glowing Accent
    accent_color = (1.0, 0.4, 0.0, 1.0)
    glow_mat = cu.make_pbr_mat(
        "Drone_Glow_Mat",
        base_color=accent_color,
        emission=accent_color,
        emission_strength=8.0
    )

    # 3. Rough Geometry (The 'AI Guide' Silhouette)
    # Main Body Sphere
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, location=(0, 0, 1.5))
    body = bpy.context.active_object
    body.name = "Drone_Body"
    body.parent = root
    
    # Side Cylinders (Thrusters)
    for side in [-1, 1]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.3, depth=0.8, location=(side * 1.2, 0, 1.5))
        thruster = bpy.context.active_object
        thruster.rotation_euler[1] = math.radians(90)
        thruster.parent = root
        thruster.data.materials.append(metal_mat)

    # 4. Refinement: Procedural Detailing via Adapters
    adapters = ea.get_default_adapters()
    # Generate high-detail mechanical greebles using procedural mesh adapter
    greeble_obj = adapters["mesh"].generate_mesh(
        prompt="mechanical wires and panels",
        location=(0, 0, 1.5),
        voxel_size=0.05,
        decimate_ratio=0.4,
        seed_scale=2.5
    )
    greeble_obj.name = "Drone_Detailing"
    greeble_obj.parent = root
    greeble_obj.scale = (1.1, 1.1, 1.1)

    # 5. Voxel Remesh to unify the 'Rough' and 'Refined' parts
    bpy.context.view_layer.objects.active = body
    mod_remesh = body.modifiers.new("UnifyRemesh", 'REMESH')
    mod_remesh.mode = 'VOXEL'
    mod_remesh.voxel_size = 0.04
    mod_remesh.use_smooth_shade = True

    # Add Bevel for edge highlights
    mod_bevel = body.modifiers.new("EdgeBevel", 'BEVEL')
    mod_bevel.width = 0.01
    mod_bevel.segments = 2

    body.data.materials.append(metal_mat)

    # 6. Eye/Lens (The Focal Point)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.25, location=(0, -0.9, 1.6))
    lens = bpy.context.active_object
    lens.name = "Drone_Eye"
    lens.parent = root
    lens.data.materials.append(glow_mat)

    # 7. Animation: Z-Axis Rotation
    root.rotation_euler[2] = 0
    root.keyframe_insert(data_path="rotation_euler", frame=1, index=2)
    root.rotation_euler[2] = math.radians(360)
    root.keyframe_insert(data_path="rotation_euler", frame=48, index=2)

    return root