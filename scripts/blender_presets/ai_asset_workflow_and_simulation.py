import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    cu.reset_scene()
    scene.render.engine = 'BLENDER_EEVEE'
    
    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.08, 0.14, 0.24, 1.0), strength=0.9)
    cu.setup_compositor_bloom(scene, threshold=0.8, strength=0.4, size=7.0)
    
    adapters = ea.get_default_adapters()
    mesh_adapter = adapters.get("mesh")
    
    col = cu.get_or_create_collection("SciFi_Workflow_Col")
    
    mat_metal = cu.make_pbr_mat("SciFiMetal", base_color=(0.15, 0.18, 0.22, 1.0), metallic=0.9, roughness=0.25, emission_color=(0.0, 0.5, 1.0), emission_strength=1.5)
    mat_accent = cu.make_pbr_mat("SciFiAccent", base_color=(0.05, 0.7, 1.0, 1.0), metallic=0.7, roughness=0.3, emission_color=(0.2, 0.9, 1.0), emission_strength=3.0)
    mat_core = cu.make_pbr_mat("SciFiCore", base_color=(1.0, 0.3, 0.1, 1.0), metallic=0.5, roughness=0.2, emission_color=(1.0, 0.4, 0.1), emission_strength=5.0)
    
    if mesh_adapter:
        drone_mesh = mesh_adapter.generate_mesh(prompt="sci-fi mechanical drone core hub", location=(0, 0, 1.0), voxel_size=0.08, decimate_ratio=0.5)
        if drone_mesh:
            drone_mesh.data.materials.append(mat_metal)
            cu.set_smooth_shading(drone_mesh)
            cu.link_obj(drone_mesh, col)
    
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.6, subdivisions=2, location=(0, 0, 1.0))
    core_obj = bpy.context.active_object
    core_obj.data.materials.append(mat_core)
    cu.set_smooth_shading(core_obj)
    cu.link_obj(core_obj, col)
    
    for i in range(6):
        angle = i * (math.pi / 3.0)
        x = math.cos(angle) * 1.5
        y = math.sin(angle) * 1.5
        bpy.ops.mesh.primitive_cube_add(size=0.4, location=(x, y, 1.0))
        cube = bpy.context.active_object
        cube.rotation_euler[2] = angle
        cube.data.materials.append(mat_accent)
        cu.set_smooth_shading(cube)
        cu.link_obj(cube, col)
        
        cube.animation_data_create()
        cube.animation_data.action = bpy.data.actions.new(name=f"CubeAnim_{i}")
        fcurve_z = cube.animation_data.action.fcurves.new(data_path="location", index=2)
        fcurve_z.keyframe_points.insert(1, 1.0)
        fcurve_z.keyframe_points.insert(24, 1.5)
        fcurve_z.keyframe_points.insert(48, 1.0)
    
    bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.1, location=(0, 0, 0.2))
    base_pad = bpy.context.active_object
    base_pad.data.materials.append(mat_metal)
    cu.set_smooth_shids = cu.set_smooth_shading(base_pad)
    cu.link_obj(base_pad, col)
    
    cu.add_three_point_lights(target=(0, 0, 1.0), key_energy=900, fill_energy=300, rim_energy=700, key_color=(0.9, 0.95, 1.0), fill_color=(0.2, 0.4, 0.7), rim_color=(0.1, 0.7, 1.0), scale=2.0)
    
    cu.add_orbit_camera(scene, target=(0, 0, 1.0), radius=5.2, height=2.0, lens=45.0, frames=48, start_angle_deg=-30, sweep_deg=50)
    
    return scene
