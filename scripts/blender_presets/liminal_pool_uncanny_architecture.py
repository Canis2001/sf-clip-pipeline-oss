import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    cu.set_world_gradient(
        scene,
        bottom_color=(0.45, 0.55, 0.52, 1.0),
        top_color=(0.22, 0.48, 0.85, 1.0),
        strength=1.2
    )
    
    cu.add_three_point_lights(
        target=(0.0, 0.0, 1.0),
        key_energy=900,
        fill_energy=400,
        rim_energy=600,
        key_color=(1.0, 0.98, 0.9, 1.0),
        fill_color=(0.7, 0.85, 1.0, 1.0),
        rim_color=(0.9, 1.0, 0.95, 1.0),
        scale=2.0
    );
    
    # Floor (Pool bottom / Hall floor)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, -0.5))
    floor = bpy.context.active_object
    floor.scale = (12.0, 12.0, 1.0)
    cu.set_smooth_shading(floor)
    mat_floor = cu.make_pbr_mat("FloorTileMat", base_color=(0.08, 0.52, 0.48, 1.0), metallic=0.1, roughness=0.2)
    floor.data.materials.append(mat_floor)
    
    # Pool walls
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 1.0))
    pool_wall = bpy.context.active_object
    pool_wall.scale = (10.0, 10.0, 3.0)
    cu.set_smooth_shading(pool_wall)
    mat_wall = cu.make_pbr_mat("WallTileMat", base_color=(0.85, 0.9, 0.88, 1.0), metallic=0.05, roughness=0.35)
    pool_wall.data.materials.append(mat_wall)
    
    # Uncanny pillars
    for i in range(4):
        angle = i * (math.pi / 2.0)
        px = math.cos(angle) * 4.0
        py = math.sin(angle) * 4.0
        bpy.ops.mesh.primitive_cylinder_add(radius=0.4, depth=6.0, location=(px, py, 3.0))
        pillar = bpy.context.active_object
        cu.set_smooth_shading(pillar)
        pillar.data.materials.append(mat_wall)
        
    # Uncanny floating door / staircase blocks
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 5.0, 2.5))
    door = bpy.context.active_object
    door.scale = (1.2, 0.3, 2.5)
    cu.set_smooth_shading(door)
    mat_door = cu.make_pbr_mat("DoorMat", base_color=(0.2, 0.3, 0.35, 1.0), metallic=0.2, roughness=0.4)
    door.data.materials.append(mat_door)
    
    # Water surface in pool
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=32, y_subdivisions=32, size=9.8, location=(0, 0, 0.8))
    water = bpy.context.active_object
    cu.set_smooth_shading(water)
    mat_water = cu.make_pbr_mat("WaterMat", base_color=(0.1, 0.6, 0.7, 1.0), metallic=0.0, roughness=0.05, transmission_weight=0.9)
    water.data.materials.append(mat_water);
    
    # Animate water surface slightly via location z offset / keyframes
    water.location.z = 0.8
    water.keyframe_insert(data_path="location", frame=1)
    water.location.z = 0.85
    water.keyframe_insert(data_path="location", frame=24)
    water.location.z = 0.8
    water.keyframe_insert(data_path="location", frame=48)
    
    cu.add_orbit_camera(
        scene,
        target=(0, 0, 1.0),
        radius=7.5,
        height=2.6,
        lens=35.0,
        frames=48,
        start_angle_deg=-20,
        sweep_deg=40
    )
    
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=6.5)
