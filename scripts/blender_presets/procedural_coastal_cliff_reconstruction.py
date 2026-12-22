import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    cu.set_world_gradient(
        scene,
        bottom_color=(0.02, 0.03, 0.05, 1.0),
        top_color=(0.08, 0.14, 0.24, 1.0),
        strength=1.2
    )
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.4, size=6.0)
    
    cu.add_three_point_lights(
        target=(0, 0, 1),
        key_energy=900,
        fill_energy=350,
        rim_energy=650,
        key_color=(1.0, 0.9, 0.8, 1.0),
        fill_color=(0.5, 0.7, 1.0, 1.0),
        rim_color=(0.8, 0.95, 1.0, 1.0),
        scale=1.5
    )
    
    adapters = ea.get_default_adapters()
    cliff_mesh = adapters["mesh"].generate_mesh(
        prompt="coastal cliff mountain rock geometry",
        location=(0.0, 0.0, 0.0),
        voxel_size=0.08,
        decimate_ratio=0.7,
        scale=2.5
    )
    if cliff_mesh:
        cu.set_smooth_shading(cliff_mesh)
        mat_cliff = cu.make_triplanar_noise_mat(
            "CliffMaterial",
            color_a=(0.12, 0.14, 0.18, 1.0),
            color_b=(0.35, 0.32, 0.28, 1.0),
            scale=4.0,
            metallic=0.1,
            rough_min=0.4,
            rough_max=0.9,
            bump_strength=0.3
        )
        if cliff_mesh.data.materials:
            cliff_mesh.data.materials[0] = mat_cliff
        else:
            cliff_mesh.data.materials.append(mat_cliff)
            
    bpy.ops.mesh.primitive_plane_add(size=20.0, location=(0, 0, 0.2))
    water_obj = bpy.context.active_object
    water_obj.name = "OceanWater"
    cu.set_smooth_shading(water_obj)
    
    mat_water = cu.make_pbr_mat(
        "WaterMaterial",
        base_color=(0.05, 0.25, 0.35, 1.0),
        metallic=0.1,
        roughness=0.1,
        transmission_weight=0.9,
        coat_weight=0.5
    );
    if water_obj.data.materials:
        water_obj.data.materials[0] = mat_water
    else:
        water_obj.data.materials.append(mat_water)
        
    for i in range(12):
        angle = i * (math.pi / 6.0)
        x = math.cos(angle) * 1.8
        y = math.sin(angle) * 1.8
        bpy.ops.mesh.primitive_cube_add(size=0.3, location=(x, y, 0.4 + i * 0.05))
        box = bpy.context.active_object
        box.scale = (0.8, 1.2, 0.6)
        cu.set_smooth_shading(box)
        mat_box = cu.make_pbr_mat(
            f"BuildingMat_{i}",
            base_color=(0.85, 0.82, 0.75, 1.0),
            metallic=0.0,
            roughness=0.7
        )
        if box.data.materials:
            box.data.materials[0] = mat_box
        else:
            box.data.materials.append(mat_box)
            
    cu.add_orbit_camera(
        scene,
        target=(0, 0, 1.0),
        radius=5.2,
        height=2.0,
        lens=45.0,
        frames=48,
        start_angle_deg=-30,
        sweep_deg=50
    )
    return scene
