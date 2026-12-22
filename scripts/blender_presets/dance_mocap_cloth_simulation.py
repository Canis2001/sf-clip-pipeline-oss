import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    # Setup EEVEE and world
    scene.render.engine = 'BLENDER_EEVEE'
    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.08, 0.14, 0.24, 1.0), strength=1.0)
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=6.5)
    
    # Lighting
    cu.add_three_point_lights(target=(0, 0, 1.2), key_energy=850, fill_energy=300, rim_energy=600,
                              key_color=(0.9, 0.95, 1.0, 1.0), fill_color=(0.3, 0.5, 0.8, 1.0), rim_color=(0.25, 0.78, 1.0, 1.0), scale=1.5)
    
    # Camera
    cu.add_orbit_camera(scene, target=(0, 0, 1.1), radius=4.8, height=1.9, lens=45.0, frames=48, start_angle_deg=-20, sweep_deg=40)
    
    # Materials
    mat_cyber = cu.make_pbr_mat("CyberMat", base_color=(0.08, 0.1, 0.15, 1.0), metallic=0.85, roughness=0.25, emission=(0.25, 0.78, 1.0, 1.0), emission_strength=1.5)
    mat_cloth = cu.make_triplanar_noise_mat("DenimClothMat", color_a=(0.06, 0.12, 0.22, 1.0), color_b=(0.14, 0.25, 0.42, 1.0), scale=12.0, metallic=0.05, rough_min=0.4, rough_max=0.75, bump_strength=0.25)
    mat_floor = cu.make_pbr_mat("FloorMat", base_color=(0.02, 0.02, 0.03, 1.0), metallic=0.9, roughness=0.15)
    
    # Floor stage
    bpy.ops.mesh.primitive_grid_master = getattr(bpy.ops.mesh, 'primitive_grid_add', None)
    if bpy.ops.mesh.primitive_grid_add:
        bpy.ops.mesh.primitive_grid_add(size=8.0, x_subdivisions=16, y_subdivisions=16, location=(0, 0, 0))
    else:
        bpy.ops.mesh.primitive_plane_add(size=8.0, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.name = "DanceFloor"
    floor.data.materials.append(mat_floor)
    cu.set_smooth_shading(floor)
    
    # Central Avatar / Character structure using procedural shapes (cybernetic mannequin)
    col_char = cu.get_or_create_collection("CyberCharacter")
    
    # Torso
    bpy.ops.mesh.primitive_cube_add(size=0.8, location=(0, 0, 1.3))
    torso = bpy.context.active_object
    torso.name = "Torso"
    torso.scale = (0.7, 0.4, 1.1)
    bpy.ops.object.transform_apply(scale=True)
    torso.data.materials.append(mat_cyber)
    cu.set_smooth_shading(torso)
    
    # Head
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.3, location=(0, 0, 2.1))
    head = bpy.context.active_object
    head.name = "Head"
    head.data.materials.append(mat_cyber)
    cu.set_smooth_shading(head)
    
    # Limbs (Arms & Legs with procedural animation keys)
    limbs_data = [
        ("ArmL", (-0.55, 0, 1.5), (0.2, 0.2, 0.9), (15, 0, -30), (0, 0, 0)),
        ("ArmR", (0.55, 0, 1.5), (0.2, 0.2, 0.9), (-15, 0, 30), (0, 0, 0)),
        (
            "LegL",
            (-0.22, 0, 0.65),
            (0.22, 0.22, 0.95),
            (10, 0, 0),
            (-20, 0, 0),
        ),
        (
            "LegR",
            (0.22, 0, 0.65),
            (0.22, 0.22, 0.95),
            (-20, 0, 0),
            (15, 0, 0),
        ),
    ]
    
    for name, loc, sc, rot_start, rot_end in limbs_data:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=1.0, location=loc)
        limb = bpy.context.active_object
        limb.name = name
        limb.scale = sc
        bpy.ops.object.transform_apply(scale=True)
        limb.data.materials.append(mat_cyber)
        cu.set_smooth_shading(limb)
        
        # Simple keyframe animation for dance sway (no fcurves access, pure keyframe_insert)
        limb.rotation_euler = (
            math.radians(rot_start[0]),
            math.radians(rot_start[1]),
            math.radians(rot_start[2]),
        )
        limb.keyframe_insert(data_path="rotation_euler", frame=1)
        
        limb.rotation_euler = (
            math.radians(rot_end[0]),
            math.radians(rot_end[1]),
            math.radians(rot_end[2]),
        )
        limb.keyframe_insert(data_path="rotation_euler", frame=24)
        
        limb.rotation_euler = (
            math.radians(rot_start[0]),
            math.radians(rot_start[1]),
            math.radians(rot_start[2]),
        )
        limb.keyframe_insert(data_path="rotation_euler", frame=48)
    
    # Cloth Simulation Outfit (Using external adapter for draped cloth simulation)
    try:
        adapters = ea.get_default_adapters()
        cloth_obj = adapters["cloth"].create_draped_cloth(size=1.6, subdivisions=24, location=(0, 0, 1.4), quality=4)
        if cloth_obj:
            cloth_obj.name = "SimulatedOutfit"
            cloth_obj.data.materials.append(mat_cloth)
            cu.set_smooth_shading(cloth_obj)
    except Exception as e:
        # Fallback procedural cloak if adapter fails
        bpy.ops.mesh.primitive_plane_add(size=1.8, location=(0, 0, 1.5))
        cloth_obj = bpy.context.active_object
        cloth_obj.name = "FallbackCloth"
        cloth_obj.rotation_euler = (math.radians(90), 0, 0)
        cloth_obj.data.materials.append(mat_cloth)
        cu.set_smooth_shading(cloth_obj)
        
    return scene
