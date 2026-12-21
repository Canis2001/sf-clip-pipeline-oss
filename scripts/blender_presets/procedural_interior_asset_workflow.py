import bpy
import math
import sys
import os

sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # World gradient for retro interior mood
    cu.set_world_gradient(scene, bottom_color=(0.05, 0.05, 0.08, 1.0), top_color=(0.15, 0.20, 0.30, 1.0), strength=1.0)

    # Three point lights + warm accent
    cu.add_three_point_lights(target=(0, 0, 1), key_energy=850, fill_energy=300, rim_energy=600, key_color=(1.0, 0.85, 0.7, 1.0), fill_color=(0.6, 0.7, 0.9, 1.0), rim_color=(0.9, 0.6, 0.3, 1.0), scale=1.5)

    # Room collection
    room_col = cu.get_or_create_collection("RetroInterior")

    # Materials
    floor_mat = cu.make_triplanar_noise_mat("FloorMat", color_a=(0.18, 0.12, 0.08, 1.0), color_b=(0.28, 0.20, 0.12, 1.0), scale=4.0, metallic=0.1, rough_min=0.3, rough_max=0.7, bump_strength=0.2)
    wall_mat = cu.make_pbr_mat("WallMat", base_color=(0.85, 0.82, 0.75, 1.0), metallic=0.0, roughness=0.8)
    desk_mat = cu.make_pbr_mat("DeskMat", base_color=(0.25, 0.15, 0.08, 1.0), metallic=0.0, roughness=0.4)
    screen_mat = cu.make_pbr_mat("ScreenMat", base_color=(0.02, 0.02, 0.02, 1.0), metallic=0.8, roughness=0.1, emission=(0.1, 0.6, 0.9, 1.0), emission_strength=4.0)
    accent_mat = cu.make_pbr_mat("AccentMat", base_color=(0.9, 0.4, 0.2, 1.0), metallic=0.2, roughness=0.3)

    # 1. Floor
    bpy.ops.mesh.primitive_plane_add(size=8.0, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.name = "RoomFloor"
    cu.link_obj(floor, room_col)
    floor.data.materials.append(floor_mat)
    cu.set_smooth_shading(floor)

    # 2. Back Wall
    bpy.ops.mesh.primitive_cube_add(size=8.0, location=(0, 4.0, 4.0))
    wall = bpy.context.active_object
    wall.name = "BackWall"
    wall.scale = (1.0, 0.1, 1.0)
    cu.link_obj(wall, room_col)
    wall.data.materials.append(wall_mat)

    # 3. Desk
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 1.5, 1.0))
    desk = bpy.context.active_object
    desk.name = "Desk"
    desk.scale = (2.2, 1.0, 0.1)
    cu.link_obj(desk, room_col)
    desk.data.materials.append(desk_mat)

    # 4. Computer Monitor (Retro Box)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 1.5, 1.8))
    monitor = bpy.context.active_object
    monitor.name = "Monitor"
    monitor.scale = (0.8, 0.7, 0.7)
    cu.link_obj(monitor, room_col)
    monitor.data.materials.append(accent_mat)

    # Monitor Screen inset
    bpy.ops.mesh.primitive_plane_add(size=0.6, location=(0, 1.14, 1.8))
    screen = bpy.context.active_object
    screen.name = "Screen"
    screen.rotation_euler = (math.radians(90), 0, 0)
    cu.link_obj(screen, room_col)
    screen.data.materials.append(screen_mat)

    # 5. Shelves and Books (Procedural row via loop)
    for i in range(5):
        x_pos = -1.8 + i * 0.9
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x_pos, 3.6, 2.5))
        shelf = bpy.context.active_object
        shelf.name = f"Shelf_{i}"
        shelf.scale = (0.8, 0.4, 0.08)
        cu.link_obj(shelf, room_col)
        shelf.data.materials.append(desk_mat)

        # Stacked books on shelves
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x_pos - 0.2, 3.6, 2.75))
        book = bpy.context.active_object
        book.name = f"Book_{i}"
        book.scale = (0.25, 0.35, 0.2)
        book.rotation_euler = (0, 0, math.radians(i * 15))
        cu.link_obj(book, room_col)
        book.data.materials.append(accent_mat)

    # 6. Center Fan / Rotating Object with Animation
    bpy.ops.mesh.primitive_cylinder_add(radius=0.4, depth=1.2, location=(1.5, 0.5, 0.6))
    fan = bpy.context.active_object
    fan.name = "RetroFan"
    cu.link_obj(fan, room_col)
    fan.data.materials.append(accent_mat)
    cu.set_smooth_shading(fan)

    # Fan blade animation (simple keyframe insertion without fcurves access)
    fan.rotation_euler = (0, 0, 0)
    fan.keyframe_insert(data_path="rotation_euler", frame=1)
    fan.rotation_euler = (0, 0, math.radians(360.0))
    fan.keyframe_insert(data_path="rotation_euler", frame=48)

    # Compositor Bloom setup
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=8.0)

    return scene
