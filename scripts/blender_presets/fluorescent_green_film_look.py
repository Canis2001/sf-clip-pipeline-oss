import bpy
import math

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    import _common_render as cu
    import _external_adapters as ea

    # Clear default objects if any (avoiding factory reset in preset)
    for obj in list(scene.objects):
        bpy.data.objects.remove(obj)

    # Set world gradient for vintage retro moody atmosphere
    cu.set_world_gradient(scene, bottom_color=(0.04, 0.07, 0.05, 1.0), top_color=(0.12, 0.18, 0.14, 1.0), strength=0.8)

    # Create materials
    mat_floor = cu.make_pbr_mat("MatFloor", base_color=(0.18, 0.12, 0.08, 1.0), roughness=0.7, metallic=0.0)
    mat_tatami = cu.make_pbr_mat("MatTatami", base_color=(0.35, 0.42, 0.25, 1.0), roughness=0.6, metallic=0.0)
    mat_wood = cu.make_pbr_mat(
        "MatWood", 
        base_color=(0.25, 0.15, 0.10, 1.0), 
        roughness=0.4, 
        metallic=0.1, 
        emission=(0.1, 0.35, 0.15, 1.0), 
        emission_strength=0.0
    )
    mat_table = cu.make_pbr_mat("MatTable", base_color=(0.15, 0.09, 0.05, 1.0), roughness=0.35)
    mat_cushion = cu.make_pbr_mat("MatCushion", base_color=(0.55, 0.20, 0.15, 1.0), roughness=0.8)
    mat_lamp = cu.make_triplanar_noise_mat("MatLamp", color_a=(0.8, 0.9, 0.8, 1.0), color_b=(0.2, 0.7, 0.3, 1.0), scale=4.0, metallic=0.8, rough_min=0.1, rough_max=0.3, bump_strength=0.1)

    # 1. Floor / Tatami base
    bpy.ops.mesh.primitive_cube_add(size=4.0, location=(0, 0, -0.5))
    floor = bpy.context.active_object
    floor.scale = (1.2, 1.2, 0.2)
    floor.data.materials.append(mat_floor)
    cu.set_smooth_shading(floor)

    bpy.ops.mesh.primitive_cube_add(size=3.0, location=(0, 0, -0.38))
    tatami = bpy.context.active_object
    tatami.scale = (1.0, 1.0, 0.05)
    tatami.data.materials.append(mat_tatami)
    cu.set_smooth_shading(tatami)

    # 2. Wall backdrop with Solidify & Bevel
    bpy.ops.mesh.primitive_cube_add(size=4.0, location=(0, 2.0, 1.5))
    wall = bpy.context.active_object
    wall.scale = (1.5, 0.1, 1.0)
    wall.data.materials.append(mat_wood)
    cu.set_smooth_shading(wall)
    
    bpy.context.view_layer.objects.active = wall
    mod_solid = wall.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.2
    mod_bevel = wall.modifiers.new(name="Bevel", type='BEVEL')
    mod_bevel.width = 0.05
    mod_bevel.segments = 2

    # 3. Retro Low Table
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.2))
    table = bpy.context.active_object
    table.scale = (1.2, 0.8, 0.15)
    table.data.materials.append(mat_table)
    cu.set_smooth_shading(table)

    # Table legs using Array modifier concept via multiple primitives
    for lx, ly in [(-1.0, -0.6), (1.0, -0.6), (-1.0, 0.6), (1.0, 0.6)]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=0.5, location=(lx, ly, -0.05))
        leg = bpy.context.active_object
        leg.data.materials.append(mat_table)
        cu.set_smooth_shading(leg)

    # 4. Cushions (Zabuton)
    for cx, cy in [(-0.6, -0.4), (0.6, -0.4)]:
        bpy.ops.mesh.primitive_cube_add(size=0.6, location=(cx, cy, 0.0))
        cushion = bpy.context.active_object
        cushion.scale = (1.0, 1.0, 0.25)
        cushion.data.materials.append(mat_cushion)
        cu.set_smooth_shading(cushion)

    # 5. Overhead Fluorescent Circular Light (Ceiling Lamp)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.8, depth=0.1, location=(0, 0, 3.2))
    ceiling_lamp = bpy.context.active_object
    ceiling_lamp.data.materials.append(mat_lamp)
    cu.set_smooth_shading(ceiling_lamp)

    # 6. Lighting with animation of color temperature shift (Tungsten to Mercury Green Fluorescent)
    # Add three point lights
    cu.add_three_point_lights(
        target=(0, 0, 0.5),
        key_energy=850,
        fill_energy=300,
        rim_energy=600,
        key_color=(1.0, 0.85, 0.7, 1.0),  # Warm tungsten start
        fill_color=(0.9, 0.95, 1.0, 1.0),
        rim_color=(0.2, 0.9, 0.4, 1.0)
    )

    # Additional specific overhead emission light simulating fluorescent mercury peak
    light_data = bpy.data.lights.new(name="FluorescentMercuryLight", type='AREA')
    light_data.energy = 1200.0
    light_data.color = (0.3, 0.95, 0.45)  # Distinct fluorescent green tint
    light_obj = bpy.data.objects.new(name="FluorescentMercuryLightObj", object_data=light_data)
    light_obj.location = (0, 0, 2.9)
    light_obj.rotation_euler = (0, 0, 0)
    scene.collection.objects.link(light_obj)

    # Keyframe emission and light color transition over 48 frames
    # Frame 1: Warm tungsten look
    light_data.color = (1.0, 0.75, 0.5)
    light_data.energy = 200.0
    light_data.keyframe_insert(data_path="color", frame=1)
    light_data.keyframe_insert(data_path="energy", frame=1)

    # Frame 24: Transition to eerie green fluorescent film look
    light_data.color = (0.2, 0.95, 0.45)
    light_data.energy = 1500.0
    light_data.keyframe_insert(data_path="color", frame=24)
    light_data.keyframe_insert(data_path="energy", frame=24)

    # Frame 48: Hold green film look
    light_data.color = (0.2, 0.98, 0.5)
    light_data.energy = 1600.0
    light_data.keyframe_insert(data_path="color", frame=48)
    light_data.keyframe_insert(data_path="energy", frame=48)

    # 7. Camera Orbit Rig Setup
    cu.add_orbit_camera(
        scene,
        target=(0, 0, 0.6),
        radius=4.8,
        height=1.8,
        lens=45.0,
        frames=48,
        start_angle_deg=-20,
        sweep_deg=40
    )

    # 8. Compositor Bloom / Lookdev setup
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.4, size=8.0)

    return scene
