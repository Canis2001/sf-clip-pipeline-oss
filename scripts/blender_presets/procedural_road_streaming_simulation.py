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
    cu.setup_compositor_bloom(scene, threshold=0.8, strength=0.4, size=6.0)
    cu.add_three_point_lights(
        target=(0, 0, 1),
        key_energy=900,
        fill_energy=350,
        rim_energy=700,
        key_color=(1.0, 0.7, 0.4, 1.0),
        fill_color=(0.2, 0.5, 1.0, 1.0),
        rim_color=(0.25, 0.78, 1.0, 1.0),
        scale=1.5
    )
    
    road_mat = cu.make_pbr_mat(
        "RoadMat",
        base_color=(0.05, 0.05, 0.06, 1.0),
        metallic=0.1,
        roughness=0.8
    )
    
    building_mat = cu.make_triplanar_noise_mat(
        "BuildingMat",
        color_a=(0.08, 0.08, 0.12, 1.0),
        color_b=(0.18, 0.22, 0.3, 1.0),
        scale=4.0,
        metallic=0.4,
        rough_min=0.3,
        rough_max=0.7,
        bump_strength=0.2
    )
    
    glow_mat = cu.make_pbr_mat(
        "GlowMat",
        base_color=(0.0, 0.0, 0.0, 1.0),
        metallic=0.0,
        roughness=0.2,
        emission=(0.25, 0.78, 1.0, 1.0),
        emission_strength=15.0
    )
    
    car_mat = cu.make_pbr_mat(
        "CarMat",
        base_color=(1.0, 0.2, 0.15, 1.0),
        metallic=0.8,
        roughness=0.25,
        coat_weight=0.5
    )
    
    bpy.ops.mesh.primitive_plane_add(size=12.0, location=(0, 0, 0))
    road = bpy.context.active_object
    road.name = "ProceduralRoad"
    road.data.materials.append(road_mat)
    cu.set_smooth_shading(road)
    
    for i in range(-5, 6):
        y_pos = i * 2.0
        bpy.ops.mesh.primitive_cube_add(size=1.2, location=(-2.5, y_pos, 0.6))
        b1 = bpy.context.active_object
        b1.name = f"Building_L_{i}"
        b1.scale = (0.8, 0.8, 1.5 + abs(i)*0.2)
        b1.data.materials.append(building_mat)
        cu.set_smooth_shading(b1)
        
        bpy.ops.mesh.primitive_cube_add(size=1.2, location=(2.5, y_pos, 0.6))
        b2 = bpy.context.active_object
        b2.name = f"Building_R_{i}"
        b2.scale = (0.8, 0.8, 1.2 + (i%3)*0.4)
        b2.data.materials.append(building_mat)
        cu.set_smooth_shading(b2)
        
        if abs(i) % 2 == 0:
            bpy.ops.mesh.primitive_cylinder_add(radius=0.05, depth=2.5, location=(-1.6, y_pos, 1.2))
            pole = bpy.context.active_object
            pole.name = f"LightPole_{i}"
            pole.data.materials.append(glow_mat)
            cu.set_smooth_shading(pole)
            
    adapters = ea.get_default_adapters()
    mesh_adapter = adapters.get("mesh")
    if mesh_adapter:
        extra_obj = mesh_adapter.generate_mesh(
            prompt="futuristic industrial tower",
            location=(0.0, 8.0, 2.0),
            voxel_size=0.1,
            decimate_ratio=0.5
        )
        if extra_obj:
            extra_obj.data.materials.append(building_mat)
            cu.set_smooth_shading(extra_obj)
            
    bpy.ops.mesh.primitive_cube_add(size=0.8, location=(0, -4, 0.4))
    car = bpy.context.active_object
    car.name = "PlayerCar"
    car.scale = (0.8, 1.4, 0.4)
    car.data.materials.append(car_mat)
    cu.set_smooth_shading(car)
    
    car.location = (0, -4, 0.4)
    car.keyframe_insert(data_path="location", frame=1)
    car.rotation_euler = (0, 0, 0)
    car.keyframe_insert(data_path="rotation_euler", frame=1)
    
    car.location = (0, 4, 0.4)
    car.keyframe_insert(data_path="location", frame=48)
    car.rotation_euler = (0, 0, math.radians(15))
    car.keyframe_insert(data_path="rotation_euler", frame=48)
    
    cu.add_orbit_camera(
        scene,
        target=(0, 0, 1),
        radius=5.2,
        height=2.0,
        lens=45.0,
        frames=48,
        start_angle_deg=-20,
        sweep_deg=45
    )
    
    return scene
