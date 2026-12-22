import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    cu.set_world_gradient(scene, bottom_color=(0.08, 0.12, 0.08, 1.0), top_color=(0.2, 0.35, 0.25, 1.0), strength=1.0)
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=8.0)
    cu.add_three_point_lights(target=(0, 0, 1), key_energy=850, fill_energy=300, rim_energy=600, key_color=(1.0, 0.98, 0.9), fill_color=(0.7, 0.8, 1.0), rim_color=(0.9, 1.0, 0.9), scale=1.5)
    
    # Ground plane
    bpy.ops.mesh.primitive_plane_size = 12.0
    bpy.ops.mesh.primitive_plane_add(size=12.0, location=(0, 0, 0))
    ground = bpy.context.active_object
    ground.name = "RetroGround"
    mat_ground = cu.make_pbr_mat("RetroGroundMat", base_color=(0.12, 0.2, 0.14, 1.0), roughness=0.7)
    ground.data.materials.append(mat_ground)
    cu.set_smooth_shading(ground)
    
    # Trunk (cylinder)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=2.0, location=(0, 0, 1.0))
    trunk = bpy.context.active_object
    trunk.name = "RetroTrunk"
    mat_trunk = cu.make_pbr_mat("RetroTrunkMat", base_color=(0.35, 0.22, 0.12, 1.0), roughness=0.85)
    trunk.data.materials.append(mat_trunk)
    cu.set_smooth_shading(trunk)
    
    # Billboard Leaf Panels (Crossed planes to simulate retro sprite tree)
    mat_leaf1 = cu.make_pbr_mat("RetroLeafA", base_color=(0.25, 0.75, 0.3, 1.0), roughness=0.4, emission=(0.1, 0.3, 0.1, 1.0), emission_strength=0.2)
    mat_leaf2 = cu.make_pbr_mat("RetroLeafB", base_color=(0.3, 0.85, 0.35, 1.0), roughness=0.4, emission=(0.15, 0.35, 0.15, 1.0), emission_strength=0.2)
    
    bpy.ops.mesh.primitive_plane_add(size=2.2, location=(0, 0, 2.5))
    leaf1 = bpy.context.active_object
    leaf1.name = "BillboardLeaf1"
    leaf1.rotation_euler = (math.radians(90), 0, 0)
    leaf1.data.materials.append(mat_leaf1)
    
    bpy.ops.mesh.primitive_plane_add(size=2.2, location=(0, 0, 2.5))
    leaf2 = bpy.context.active_object
    leaf2.name = "BillboardLeaf2"
    leaf2.rotation_euler = (math.radians(90), 0, math.radians(90))
    leaf2.data.materials.append(mat_leaf2)
    
    # Secondary smaller billboard cluster
    bpy.ops.mesh.primitive_plane_add(size=1.2, location=(0.8, 0.5, 2.0))
    leaf3 = bpy.context.active_object
    leaf3.name = "BillboardLeaf3"
    leaf3.rotation_euler = (math.radians(90), 0, math.radians(45))
    leaf3.data.materials.append(mat_leaf2)
    
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(-0.7, -0.4, 2.2))
    leaf4 = bpy.context.active_object
    leaf4.name = "BillboardLeaf4"
    leaf4.rotation_euler = (math.radians(90), 0, math.radians(-30))
    leaf4.data.materials.append(mat_leaf1)
    
    # Simple rotation animation for billboard effect demonstration
    for obj in [leaf1, leaf2, leaf3, leaf4]:
        obj.keyframe_insert(data_path="rotation_euler", frame=1)
        obj.rotation_euler[2] += math.radians(45)
        obj.keyframe_insert(data_path="rotation_euler", frame=48)
    
    cu.add_orbit_camera(scene, target=(0, 0, 1.5), radius=5.5, height=2.2, lens=45.0, frames=48, start_angle_deg=-25, sweep_deg=45)
    return scene
