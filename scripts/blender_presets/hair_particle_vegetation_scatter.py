import bpy
import math
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # 1. World & Camera & Lighting setup
    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.08, 0.14, 0.24, 1.0), strength=0.9)
    cu.add_three_point_lights(target=(0, 0, 0.5), key_energy=850, fill_energy=300, rim_energy=600,
                              key_color=(1.0, 0.95, 0.85, 1.0), fill_color=(0.7, 0.85, 1.0, 1.0), rim_color=(0.25, 0.78, 1.0, 1.0))
    cu.add_orbit_camera(scene, target=(0, 0, 0.5), radius=5.2, height=2.0, lens=45.0, frames=48, start_angle_deg=-30, sweep_deg=50)
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=7.0)

    # 2. Materials
    mat_ground = cu.make_pbr_mat("GroundMat", base_color=(0.05, 0.08, 0.06, 1.0), metallic=0.1, roughness=0.7)
    mat_veg1 = cu.make_pbr_mat("VegMat1", base_color=(0.15, 0.65, 0.35, 1.0), metallic=0.0, roughness=0.4, emission=(0.1, 0.4, 0.2, 1.0), emission_strength=0.5)
    mat_veg2 = cu.make_pbr_mat("VegMat2", base_color=(0.25, 0.85, 0.95, 1.0), metallic=0.2, roughness=0.3, emission=(0.2, 0.6, 0.8, 1.0), emission_strength=1.0)

    # 3. Create Emitter (Ground Plane)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=16, y_subdivisions=16, size=4.0, location=(0, 0, 0))
    emitter = bpy.context.active_object
    emitter.name = "VegetationEmitter"
    cu.set_smooth_shading(emitter)
    if emitter.data.materials:
        emitter.data.materials[0] = mat_ground
    else:
        emitter.data.materials.append(mat_ground)

    # 4. Create Collection for Instances
    inst_col = cu.get_or_create_collection("VegetationInstances")
    
    # Instance Object 1 (Low-poly Stem/Crystal)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=0.6, vertices=6, location=(0, 0, 0))
    obj1 = bpy.context.active_object
    obj1.name = "VegStem_A"
    cu.set_smooth_shading(obj1)
    obj1.data.materials.append(mat_veg1)
    cu.link_obj(obj1, inst_col)
    # Unlink from master scene collection if needed
    if obj1.name in scene.collection.objects:
        scene.collection.objects.unlink(obj1)

    # Instance Object 2
    bpy.ops.mesh.primitive_cone_add(radius1=0.1, depth=0.8, vertices=5, location=(0, 0, 0))
    obj2 = bpy.context.active_object
    obj2.name = "VegStem_B"
    cu.set_smooth_shading(obj2)
    obj2.data.materials.append(mat_veg2)
    cu.link_obj(obj2, inst_col)
    if obj2.name in scene.collection.objects:
        scene.collection.objects.unlink(obj2)

    # 5. Setup Particle System on Emitter
    bpy.context.view_layer.objects.active = emitter
    emitter.modifiers.new(name="ParticleSystem", type='PARTICLE_SYSTEM')
    psys = emitter.particle_systems[0]
    psettings = psys.settings
    
    psettings.type = 'HAIR'
    psettings.count = 350
    psettings.hair_length = 0.5
    psettings.render_type = 'COLLECTION'
    psettings.instance_collection = inst_col
    psettings.use_collection_pick_random = True
    psettings.particle_size = 0.35
    psettings.size_random = 0.5
    
    # Valid rotation mode in Blender 5.x
    psettings.rotation_mode = 'NOR'
    psettings.phase_factor_random = 1.0
    psettings.rotation_factor_random = 0.4

    # 6. Central floating core element for focal point
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.4, subdivisions=2, location=(0, 0, 0.6))
    core_obj = bpy.context.active_object
    core_obj.name = "CoreElement"
    cu.set_smooth_shading(core_obj)
    core_obj.data.materials.append(mat_veg2)
    
    # Simple rotation animation for core
    core_obj.rotation_euler = (0, 0, 0)
    core_obj.keyframe_insert(data_path="rotation_euler", frame=1)
    core_obj.rotation_euler = (0, 0, math.radians(360))
    core_obj.keyframe_insert(data_path="rotation_euler", frame=48)

    return emitter
