import bpy
import _common_render as cu
import math

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # Clear default lights/cubes if any exist cleanly
    for obj in list(scene.objects):
        if obj.name in ["Cube", "Light"]:
            bpy.data.objects.remove(obj)

    # Setup EEVEE and World Gradient
    scene.render.engine = 'BLENDER_EEVEE'
    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.85, 0.88, 0.92, 1.0), strength=0.9)
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=6.0)

    # Lighting
    cu.add_three_point_lights(target=(0, 0, 1.5), key_energy=850, fill_energy=300, rim_energy=600, 
                              key_color=(1.0, 0.95, 0.9, 1.0), fill_color=(0.7, 0.8, 1.0, 1.0), rim_color=(0.9, 0.4, 0.2, 1.0), scale=2.0)

    # Camera setup
    cu.add_orbit_camera(scene, target=(0, 0, 1.5), radius=5.2, height=2.0, lens=45.0, frames=48, start_angle_deg=-25, sweep_deg=40)

    # Create Main Building Façade (Abstract Architecture)
    bpy.ops.mesh.primitive_cube_add(size=3.5, location=(0, 0, 1.8))
    building = bpy.context.active_object
    building.name = "InteriorMappingFacade"
    building.scale = (1.2, 0.3, 1.8)
    cu.set_smooth_shading(building)

    # Materials
    wall_mat = cu.make_pbr_mat("FacadeWall", base_color=(0.92, 0.93, 0.95, 1.0), metallic=0.1, roughness=0.6)
    frame_mat = cu.make_pbr_mat("WindowFrame", base_color=(0.9, 0.25, 0.2, 1.0), metallic=0.2, roughness=0.3)
    
    # Assign wall material
    if building.data.materials:
        building.data.materials[0] = wall_mat
    else:
        building.data.materials.append(wall_mat)

    # Create procedural windows (Multiple abstract boxes simulating rooms with interior mapping look)
    window_collection = cu.get_or_create_collection("InteriorWindows")
    
    # Grid of miniature recessed window chambers
    rows = 4
    cols = 3
    for r in range(rows):
        for c in range(cols):
            x_pos = (c - 1) * 0.9
            z_pos = 0.8 + r * 0.8
            
            # Recessed room cube
            bpy.ops.mesh.primitive_cube_add(size=0.7, location=(x_pos, -0.15, z_pos))
            win_obj = bpy.context.active_object
            win_obj.name = f"RoomCell_{r}_{c}"
            win_obj.scale = (0.38, 0.15, 0.38)
            cu.set_smooth_shading(win_obj)
            
            # Unique emission variation per room
            emit_strength = 2.0 if (r + c) % 2 == 0 else 5.0
            r_col = 0.9 if r % 2 == 0 else 0.2
            g_col = 0.4 if c % 2 == 0 else 0.8
            b_col = 0.3
            
            room_mat = cu.make_pbr_mat(f"RoomMat_{r}_{c}", 
                                       base_color=(r_col*0.5, g_col*0.5, 0.6, 1.0),
                                       metallic=0.0, roughness=0.5,
                                       emission=(r_col, g_col, b_col, 1.0),
                                       emission_strength=emit_strength)
            
            if win_obj.data.materials:
                win_obj.data.materials[0] = room_mat
            else:
                win_obj.data.materials.append(room_mat)
                
            # Link to collection
            cu.link_obj(win_obj, window_collection)

            # Animation keyframes for subtle pulsing interior lights
            win_obj.rotation_euler = (0, 0, 0)
            win_obj.keyframe_insert(data_path="rotation_euler", frame=1)
            win_obj.rotation_euler = (0, 0, math.radians(5 * ((r+c)%2 - 0.5)))
            win_obj.keyframe_insert(data_path="rotation_euler", frame=24)
            win_obj.rotation_euler = (0, 0, 0)
            win_obj.keyframe_insert(data_path="rotation_euler", frame=48)

    # Add decorative foreground geometric elements for visual depth
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.3, location=(-1.2, -1.5, 0.8))
    sphere = bpy.context.active_object
    sphere.name = "ForegroundArt"
    sphere_mat = cu.make_pbr_mat("ArtMat", base_color=(0.9, 0.25, 0.2, 1.0), metallic=0.5, roughness=0.2, coat_weight=0.8)
    if sphere.data.materials:
        sphere.data.materials[0] = sphere_mat
    else:
        sphere.data.materials.append(sphere_mat)
    cu.set_smooth_shading(sphere)
    
    # Float animation for foreground element
    sphere.location.z = 0.8
    sphere.keyframe_insert(data_path="location", frame=1)
    sphere.location.z = 1.1
    sphere.keyframe_insert(data_path="location", frame=24)
    sphere.location.z = 0.8
    sphere.keyframe_insert(data_path="location", frame=48)

    return scene
