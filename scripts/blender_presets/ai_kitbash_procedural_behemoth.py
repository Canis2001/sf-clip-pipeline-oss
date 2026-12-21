import bpy
import math
import random
import sys
import os

# Ensure common render is available for helper functions
sys.path.insert(0, r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets')
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    adapters = ea.get_default_adapters()
    main_col = cu.get_or_create_collection("Behemoth_Assembly", scene.collection)

    # 1. Generate Procedural Base Parts (AI Kitbash Simulation)
    parts = []
    for i in range(8):
        loc = (random.uniform(-0.5, 0.5), random.uniform(-0.5, 0.5), i * 0.8)
        # Use adapter to generate mechanical-like mesh
        obj = adapters["mesh"].generate_mesh(prompt="mechanical junk part", location=loc, voxel_size=0.08)
        obj.name = f"Behemoth_Part_{i}"
        obj.scale = (1.2 - (i*0.1), 1.2 - (i*0.1), 0.8)
        parts.append(obj)
        if obj.name not in main_col.objects:
            cu.link_obj(obj, main_col)

    # 2. Create Central 'Core' with Wireframe and Displacement
    bpy.ops.mesh.primitive_cube_add(size=1.5, location=(0, 0, 2.5))
    core = bpy.context.active_object
    core.name = "Behemoth_Core"
    cu.link_obj(core, main_col)
    
    wire = core.modifiers.new("MechWire", 'WIREFRAME')
    wire.thickness = 0.04
    
    disp_tex = bpy.data.textures.new("CoreNoise", type='CLOUDS')
    disp_tex.noise_scale = 0.5
    disp = core.modifiers.new("CoreDisp", 'DISPLACE')
    disp.texture = disp_tex
    disp.strength = 0.3

    # 3. Procedural Cables (Bezier Curves)
    for i in range(5):
        curve_data = bpy.data.curves.new(name=f"Cable_{i}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.bevel_depth = 0.02
        curve_obj = bpy.data.objects.new(f"Cable_{i}", curve_data)
        cu.link_obj(curve_obj, main_col)
        
        spline = curve_data.splines.new('BEZIER')
        spline.bezier_points.add(2)
        p0, p1, p2 = spline.bezier_points
        p0.co = (random.uniform(-1, 1), random.uniform(-1, 1), 0)
        p1.co = (random.uniform(-2, 2), random.uniform(-2, 2), 2.5)
        p2.co = (0, 0, 5)
        for p in spline.bezier_points:
            p.handle_left_type = 'AUTO'
            p.handle_right_type = 'AUTO'

    # 4. Materials
    rust_mat = cu.make_triplanar_noise_mat(
        "JunkMetal", 
        color_a=(0.2, 0.1, 0.05, 1.0), 
        color_b=(0.1, 0.1, 0.12, 1.0), 
        scale=12.0
    )
    glow_mat = cu.make_pbr_mat("CoreGlow", base_color=(0.1, 0.05, 0.0, 1.0), emission=(0.8, 0.4, 0.1, 1.0), emission_strength=5.0)

    for p in parts:
        p.data.materials.append(rust_mat)
    core.data.materials.append(glow_mat)

    # 5. Animation (Slow Gait/Breathing)
    core.keyframe_insert(data_path="location", frame=1)
    core.location.z += 0.2
    core.keyframe_insert(data_path="location", frame=24)
    core.location.z -= 0.2
    core.keyframe_insert(data_path="location", frame=48)

    # 6. Boids-like Drones (Simple Particles)
    bpy.ops.mesh.primitive_cone_add(radius1=0.1, depth=0.2, location=(0,0,6))
    drone = bpy.context.active_object
    drone.name = "Drone_Instance"
    drone.data.materials.append(glow_mat)
    
    psys_emitter = core # Use core as emitter
    psys = psys_emitter.modifiers.new("Drones", 'PARTICLE_SYSTEM')
    cfg = psys.particle_system.settings
    cfg.count = 20
    cfg.frame_start = 1
    cfg.frame_end = 1
    cfg.lifetime = 100
    cfg.render_type = 'OBJECT'
    cfg.instance_object = drone
    cfg.particle_size = 0.5
    cfg.physics_type = 'BOIDS'

    return core