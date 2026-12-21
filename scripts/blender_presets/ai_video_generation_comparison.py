import bpy
import math
sys_path_added = False
try:
    import _common_render as cu
    import _external_adapters as ea
except ImportError:
    import sys
    import os
    sys.path.append(os.path.dirname(__file__))
    import _common_render as cu
    import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    # Setup lighting & world
    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.08, 0.14, 0.24, 1.0), strength=1.2)
    cu.add_three_point_lights(target=(0, 0, 1.0), key_energy=900, fill_energy=300, rim_energy=600,
                              key_color=(1.0, 0.95, 0.9, 1.0), fill_color=(0.4, 0.6, 1.0, 1.0), rim_color=(0.2, 0.8, 1.0, 1.0), scale=2.0)

    # Camera setup
    cam_obj = cu.add_orbit_camera(scene, target=(0, 0, 1.0), radius=5.2, height=2.0, lens=45.0, frames=48, start_angle_deg=-30, sweep_deg=50)
    
    # Materials
    mat_floor = cu.make_pbr_mat("FloorMat", base_color=(0.05, 0.05, 0.07, 1.0), metallic=0.2, roughness=0.3)
    mat_wall = cu.make_pbr_mat("WallMat", base_color=(0.1, 0.12, 0.16, 1.0), metallic=0.1, roughness=0.7)
    mat_mannequin = cu.make_pbr_mat("MannequinMat", base_color=(0.25, 0.78, 1.0, 1.0), metallic=0.8, roughness=0.2, emission=(0.1, 0.3, 0.5, 1.0), emission_strength=1.5)
    mat_panel = cu.make_pbr_mat(
        "PanelMat",
        base_color=(0.15, 0.2, 0.3, 1.0),
        metallic=0.5,
        roughness=0.4,
        emission=(0.2, 0.8, 1.0, 1.0),
        emission_strength=2.0,
        coat_weight=0.5,
        transmission_weight=0.0,
        subsurface_weight=0.1
    )

    # Procedural Corridor (Floor & Walls)
    bpy.ops.mesh.primitive_plane_size = 10
    bpy.ops.mesh.primitive_plane_add(size=10, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.name = "Corridor_Floor"
    floor.data.materials.append(mat_floor)
    cu.set_smooth_shading(floor)

    # Walls using Array or duplication
    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 3, 1))
    wall_l = bpy.context.active_object
    wall_l.name = "Wall_Left"
    wall_l.scale = (0.2, 6.0, 2.0)
    bpy.ops.object.transform_apply(scale=True)
    wall_l.data.materials.append(mat_wall)
    cu.set_smooth_shading(wall_l)

    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, -3, 1))
    wall_r = bpy.context.active_object
    wall_r.name = "Wall_Right"
    wall_r.scale = (0.2, 6.0, 2.0)
    bpy.ops.object.transform_apply(scale=True)
    wall_r.data.materials.append(mat_wall)
    cu.set_smooth_shading(wall_r)

    # Mannequin Character (Abstract representation)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.3, location=(0, 0, 1.8))
    head = bpy.context.active_object
    head.name = "Mannequin_Head"
    head.data.materials.append(mat_mannequin)
    cu.set_smooth_shading(head)

    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.0))
    torso = bpy.context.active_object
    torso.name = "Mannequin_Torso"
    torso.scale = (0.4, 0.25, 0.7)
    bpy.ops.object.transform_apply(scale=True)
    torso.data.materials.append(mat_mannequin)
    cu.set_smooth_shading(torso)

    # Limbs
    bpy.ops.mesh.primitive_cylinder_add(radius=0.1, depth=0.8, location=(-0.25, 0, 0.3))
    leg1 = bpy.context.active_object
    leg1.name = "Mannequin_LegL"
    leg1.data.materials.append(mat_mannequin)
    cu.set_smooth_shading(leg1)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.1, depth=0.8, location=(0.25, 0, 0.3))
    leg2 = bpy.context.active_object
    leg2.name = "Mannequin_LegR"
    leg2.data.materials.append(mat_mannequin)
    cu.set_smooth_shading(leg2)

    # Comparison Floating Panels (AI comparison layout)
    for i, x_pos in enumerate([-1.5, 1.5]):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x_pos, 2.0, 1.2))
        panel = bpy.context.active_object
        panel.name = f"Comparison_Panel_{i}"
        panel.scale = (1.2, 0.05, 1.8)
        bpy.ops.object.transform_apply(scale=True)
        panel.data.materials.append(mat_panel)
        cu.set_smooth_shading(panel)
        
        # Simple floating animation
        panel.location.z = 1.2
        panel.keyframe_insert(data_path="location", frame=1)
        panel.location.z = 1.4
        panel.keyframe_insert(data_path="location", frame=24)
        panel.location.z = 1.2
        panel.keyframe_insert(data_path="location", frame=48)

    # Mannequin animation (surreal walk/pose oscillation)
    for obj in [head, torso, leg1, leg2]:
        obj.rotation_euler[2] = 0.0
        obj.keyframe_insert(data_path="rotation_euler", frame=1)
        obj.rotation_euler[2] = math.radians(15.0)
        obj.keyframe_insert(data_path="rotation_euler", frame=24)
        obj.rotation_euler[2] = 0.0
        obj.keyframe_insert(data_path="rotation_euler", frame=48)

    # Setup Compositor Lookdev / Bloom
    cu.setup_compositor_bloom(scene, threshold=0.8, strength=0.4, size=8.0)
    return scene
