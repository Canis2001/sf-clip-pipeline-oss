import bpy
import random
import math
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    scene.render.engine = 'BLENDER_EEVEE'
    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.15, 0.25, 0.45, 1.0), strength=1.5)
    cu.setup_compositor_bloom(scene, threshold=0.8, strength=0.5, size=8.0)

    # Bright 3-point lights to avoid dark frames
    cu.add_three_point_lights(
        target=(0, 0, 1.5),
        key_energy=1500,
        fill_energy=800,
        rim_energy=1200,
        key_color=(1.0, 0.95, 0.9),
        fill_color=(0.6, 0.8, 1.0),
        rim_color=(1.0, 0.7, 0.4),
        scale=4.0
    )

    # Additional overhead fill light
    light_data = bpy.data.lights.new(name="ExtraOverhead", type='POINT')
    light_data.energy = 2500
    light_data.color = (0.8, 0.9, 1.0)
    light_obj = bpy.data.objects.new(name="ExtraOverheadLight", object_data=light_data)
    light_obj.location = (0, 0, 8)
    cu.link_obj(light_obj, scene.collection)

    # Materials
    mat_building = cu.make_pbr_mat("MatBuilding", base_color=(0.15, 0.18, 0.22, 1.0), metallic=0.2, roughness=0.6, emission=(0.1, 0.3, 0.5), emission_strength=0.2)
    mat_accent = cu.make_pbr_mat("MatAccent", base_color=(0.25, 0.78, 1.0, 1.0), metallic=0.8, roughness=0.2, emission=(0.25, 0.78, 1.0), emission_strength=2.5)
    mat_ground = cu.make_pbr_mat("MatGround", base_color=(0.05, 0.07, 0.1, 1.0), metallic=0.1, roughness=0.9)

    # Ground plane
    bpy.ops.mesh.primitive_plane_size = 20
    bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, 0))
    ground = bpy.context.active_object
    ground.name = "CityGround"
    ground.data.materials.append(mat_ground)
    cu.set_smooth_shading(ground)

    # Procedural City Blocks
    grid_size = 5
    spacing = 1.6
    random.seed(42)

    building_col = cu.get_or_create_collection("CityBuildings", scene.collection)

    for x in range(-grid_size, grid_size + 1):
        for y in range(-grid_size, grid_size + 1):
            if x == 0 and y == 0:
                continue
            px = x * spacing + random.uniform(-0.2, 0.2)
            py = y * spacing + random.uniform(-0.2, 0.2)
            pz_scale = random.uniform(1.0, 4.5)

            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, py, pz_scale / 2.0))
            cube = bpy.context.active_object
            cube.scale = (random.uniform(0.8, 1.2), random.uniform(0.8, 1.2), pz_scale)
            bpy.ops.object.transform_apply(scale=True)

            cube.data.materials.append(mat_building)

            # Add glowing accent stripe
            if random.random() > 0.4:
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, py, pz_scale + 0.05))
                strip = bpy.context.active_object
                strip.scale = (cube.scale[0] * 1.02, cube.scale[1] * 1.02, 0.1)
                bpy.ops.object.transform_apply(scale=True)
                strip.data.materials.append(mat_accent)
                cu.link_obj(strip, building_col)

            cu.link_obj(cube, building_col)
            cu.set_smooth_shading(cube)

    # Central landmark tower with intricate rings
    for i in range(6):
        z_pos = i * 0.8 + 0.4
        radius_scale = 1.5 - (i * 0.15)
        bpy.ops.mesh.primitive_cylinder_add(radius=radius_scale, depth=0.6, location=(0, 0, z_pos))
        tower_ring = bpy.context.active_object
        tower_ring.data.materials.append(mat_accent if i % 2 == 0 else mat_building)
        cu.link_obj(tower_ring, building_col)
        cu.set_smooth_shading(tower_ring)

        # Keyframe rotation for animation
        tower_ring.rotation_euler[2] = i * 0.2
        tower_ring.keyframe_insert(data_path="rotation_euler", frame=1)
        tower_ring.rotation_euler[2] += math.radians(45)
        tower_ring.keyframe_insert(data_path="rotation_euler", frame=48)

    # Orbit camera setup
    cu.add_orbit_camera(
        scene,
        target=(0, 0, 1.5),
        radius=5.5,
        height=2.2,
        lens=45.0,
        frames=48,
        start_angle_deg=-20,
        sweep_deg=60
    )