import bpy
import sys
import os
sys.path.insert(0, r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets')
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # World & Lighting
    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.08, 0.14, 0.24, 1.0), strength=0.9)
    cu.add_three_point_lights(target=(0, 0, 1), key_energy=850, fill_energy=300, rim_energy=600,
                              key_color=(1.0, 0.9, 0.8, 1.0), fill_color=(0.5, 0.7, 1.0, 1.0), rim_color=(0.9, 0.8, 1.0, 1.0), scale=1.5)
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=6.0)

    # Materials using correct parameter names (emission, emission_strength)
    wall_mat = cu.make_triplanar_noise_mat("WallMat", color_a=(0.15, 0.18, 0.22, 1.0), color_b=(0.25, 0.30, 0.35, 1.0), scale=4.0, metallic=0.1, rough_min=0.4, rough_max=0.8, bump_strength=0.2)
    floor_mat = cu.make_triplanar_noise_mat("FloorMat", color_a=(0.08, 0.06, 0.04, 1.0), color_b=(0.18, 0.14, 0.10, 1.0), scale=8.0, metallic=0.2, rough_min=0.2, rough_max=0.5, bump_strength=0.3)
    prop_mat = cu.make_pbr_mat("RetroPropMat", base_color=(0.25, 0.78, 1.0, 1.0), metallic=0.5, roughness=0.25, emission=(0.1, 0.3, 0.5, 1.0), emission_strength=1.5)
    accent_mat = cu.make_pbr_mat("AccentMat", base_color=(0.9, 0.3, 0.2, 1.0), metallic=0.1, roughness=0.4)

    # Room Floor
    bpy.ops.mesh.primitive_cube_add(size=4.0, location=(0, 0, -0.1))
    floor = bpy.context.active_object
    floor.scale = (1.5, 1.5, 0.05)
    bpy.ops.object.transform_apply(scale=True)
    if floor.data.materials:
        floor.data.materials[0] = floor_mat
    else:
        floor.data.materials.append(floor_mat)
    cu.set_smooth_shading(floor)

    # Room Back Wall
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 3.0, 1.0))
    back_wall = bpy.context.active_object
    back_wall.scale = (3.0, 0.1, 1.5)
    bpy.ops.object.transform_apply(scale=True)
    if back_wall.data.materials:
        back_wall.data.materials[0] = wall_mat
    else:
        back_wall.data.materials.append(wall_mat)
    cu.set_smooth_shading(back_wall)

    # Room Side Wall
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(-3.0, 0, 1.0))
    side_wall = bpy.context.active_object
    side_wall.scale = (0.1, 3.0, 1.5)
    bpy.ops.object.transform_apply(scale=True)
    if side_wall.data.materials:
        side_wall.data.materials[0] = wall_mat
    else:
        side_wall.data.materials.append(wall_mat)
    cu.set_smooth_shading(side_wall)

    # Retro Props / Furniture (Block 1)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-1.5, 1.5, 0.5))
    prop1 = bpy.context.active_object
    prop1.scale = (0.6, 0.8, 0.5)
    bpy.ops.object.transform_apply(scale=True)
    if prop1.data.materials:
        prop1.data.materials[0] = prop_mat
    else:
        prop1.data.materials.append(prop_mat)
    cu.set_smooth_shading(prop1)

    # Retro Props / Furniture (Block 2 - Cylinder display)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.4, depth=1.2, location=(1.2, 1.8, 0.6))
    prop2 = bpy.context.active_object
    if prop2.data.materials:
        prop2.data.materials[0] = accent_mat
    else:
        prop2.data.materials.append(accent_mat)
    cu.set_smooth_shading(prop2)

    # Floating geometric art piece
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.35, location=(0, 1.0, 1.8))
    art_obj = bpy.context.active_object
    if art_obj.data.materials:
        art_obj.data.materials[0] = prop_mat
    else:
        art_obj.data.materials.append(prop_mat)
    cu.set_smooth_shading(art_obj)

    # Simple floating animation on art object
    art_obj.location.z = 1.8
    art_obj.keyframe_insert(data_path="location", frame=1)
    art_obj.location.z = 2.1
    art_obj.keyframe_insert(data_path="location", frame=24)
    art_obj.location.z = 1.8
    art_obj.keyframe_insert(data_path="location", frame=48)

    # Camera setup (Walkthrough Orbit)
    cu.add_orbit_camera(scene, target=(0, 1.0, 1.0), radius=4.5, height=1.6, lens=45.0, frames=48, start_angle_deg=-25, sweep_deg=45)