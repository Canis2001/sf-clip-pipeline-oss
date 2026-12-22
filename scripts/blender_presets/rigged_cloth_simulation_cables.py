import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    cu.set_world_gradient(
        scene,
        bottom_color=(0.02, 0.03, 0.05, 1.0),
        top_color=(0.08, 0.14, 0.24, 1.0),
        strength=1.2
    )
    cu.add_three_point_lights(
        target=(0, 0, 1.0),
        key_energy=900,
        fill_energy=350,
        rim_energy=700,
        key_color=(0.9, 0.95, 1.0, 1.0),
        fill_color=(0.3, 0.5, 0.8, 1.0),
        rim_color=(0.25, 0.78, 1.0, 1.0),
        scale=1.5
    )
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=8.0)

    mat_metal = cu.make_pbr_mat(
        "MechMetal",
        base_color=(0.12, 0.15, 0.2, 1.0),
        metallic=0.9,
        roughness=0.25,
        coat_weight=0.5
    )
    mat_accent = cu.make_pbr_mat(
        "MechAccent",
        base_color=(0.25, 0.78, 1.0, 1.0),
        metallic=0.5,
        roughness=0.3,
        emission=(0.25, 0.78, 1.0, 1.0),
        emission_strength=2.0
    )
    mat_cable = cu.make_pbr_mat(
        "CableMat",
        base_color=(0.05, 0.05, 0.07, 1.0),
        metallic=0.1,
        roughness=0.6,
        subsurface_weight=0.1
    )

    # Mechanical Base Arm
    bpy.ops.mesh.primitive_cylinder_add(radius=0.35, depth=2.5, location=(0, 0, 1.25))
    base_obj = bpy.context.active_object
    base_obj.name = "MechBase"
    base_obj.data.materials.append(mat_metal)
    cu.set_smooth_shading(base_obj)

    # Joint Hub
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, location=(0, 0, 2.5))
    joint_obj = bpy.context.active_object
    joint_obj.name = "MechJoint"
    joint_obj.data.materials.append(mat_accent)
    cu.set_smooth_shading(joint_obj)

    # Rotating Upper Arm
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 3.8))
    upper_obj = bpy.context.active_object
    upper_obj.name = "MechUpper"
    upper_obj.scale = (0.3, 0.8, 1.8)
    bpy.ops.object.transform_apply(scale=True)
    upper_obj.data.materials.append(mat_metal)
    cu.set_smooth_shading(upper_obj)

    # Animated Arm Rotation
    upper_obj.rotation_mode = 'XYZ'
    for f in range(1, 49):
        angle = math.sin((f / 48.0) * math.pi * 2.0) * 0.4
        upper_obj.rotation_euler[0] = angle
        upper_obj.keyframe_insert(data_path="rotation_euler", frame=f)

    # Procedural Cables (Cloth / Simulation representation)
    for i in range(4):
        angle_offset = (i / 4.0) * math.math.pi * 2.0 if hasattr(math, 'math') else (i / 4.0) * math.pi * 2.0
        cx = math.cos(angle_offset) * 0.4
        cy = math.sin(angle_offset) * 0.4 + 0.3
        
        bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=3.2, location=(cx, cy, 2.2))
        cable = bpy.context.active_object
        cable.name = f"Cable_{i}"
        cable.data.materials.append(mat_cable)
        cu.set_smooth_shading(cable)

        # Add cloth modifier to simulate wire flexibility
        cloth_mod = cable.modifiers.new(name="Cloth", type='CLOTH')
        cloth_mod.settings.tension_stiffness = 15.0
        cloth_mod.settings.compression_stiffness = 15.0
        cloth_mod.settings.bending_stiffness = 0.8

    cu.add_orbit_camera(
        scene,
        target=(0, 0, 2.0),
        radius=5.2,
        height=2.0,
        lens=45.0,
        frames=48,
        start_angle_deg=-30,
        sweep_deg=50
    )
