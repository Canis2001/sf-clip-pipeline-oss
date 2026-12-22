import bpy
import math
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # Clear default objects if any
    for obj in list(scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    # World setup: 80s City Pop Sky gradient
    cu.set_world_gradient(
        scene,
        bottom_color=(0.18, 0.42, 0.72, 1.0),
        top_color=(0.06, 0.22, 0.55, 1.0),
        strength=1.2
    )

    # Three point lights + sun accent
    cu.add_three_point_lights(
        target=(0, 0, 1.5),
        key_energy=1200,
        fill_energy=400,
        rim_energy=800,
        key_color=(1.0, 0.9, 0.7, 1.0),
        fill_color=(0.4, 0.6, 1.0, 1.0),
        rim_color=(0.9, 0.4, 0.7, 1.0),
        scale=1.5
    )

    # Materials
    asphalt_mat = cu.make_pbr_mat(
        "AsphaltMat",
        base_color=(0.12, 0.12, 0.14, 1.0),
        metallic=0.1,
        roughness=0.7
    )
    white_wall_mat = cu.make_pbr_mat(
        "WhiteWallMat",
        base_color=(0.95, 0.95, 0.93, 1.0),
        metallic=0.0,
        roughness=0.4
    )
    roof_mat = cu.make_pbr_mat(
        "RoofMat",
        base_color=(0.85, 0.32, 0.18, 1.0),
        metallic=0.05,
        roughness=0.5
    )
    palm_trunk_mat = cu.make_pbr_mat(
        "PalmTrunkMat",
        base_color=(0.35, 0.25, 0.18, 1.0),
        roughness=0.8
    )
    palm_leaf_mat = cu.make_pbr_mat(
        "PalmLeafMat",
        base_color=(0.12, 0.52, 0.22, 1.0),
        roughness=0.35
    )
    glass_mat = cu.make_pbr_mat(
        "GlassMat",
        base_color=(0.2, 0.5, 0.8, 1.0),
        roughness=0.1,
        transmission_weight=0.9,
        coat_weight=1.0
    )

    # 1. Curved Road (Procedural Strip via Plane + Array/Curve or simple curved mesh)
    bpy.ops.mesh.primitive_plane_add(size=4.0, location=(0, 0, 0))
    road_obj = bpy.context.active_object
    road_obj.name = "CurvedRoad"
    road_obj.scale = (1.5, 8.0, 1.0)
    cu.set_smooth_shading(road_obj)
    if road_obj.data.materials:
        road_obj.data.materials[0] = asphalt_mat
    else:
        road_obj.data.materials.append(asphalt_mat)

    # 2. Resort Pavilion (Tower Architecture)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.2, depth=4.0, location=(3.5, 2.0, 2.0))
    tower_obj = bpy.context.active_object
    tower_obj.name = "ResortTower"
    cu.set_smooth_shading(tower_obj)
    if tower_obj.data.materials:
        tower_obj.data.materials[0] = white_wall_mat
    else:
        tower_obj.data.materials.append(white_wall_mat)

    # Tower Roof (Cone)
    bpy.ops.mesh.primitive_cone_add(radius1=1.5, depth=1.5, location=(3.5, 2.0, 4.75))
    roof_obj = bpy.context.active_object
    roof_obj.name = "TowerRoof"
    cu.set_smooth_shading(roof_obj)
    if roof_obj.data.materials:
        roof_obj.data.materials[0] = roof_mat
    else:
        roof_obj.data.materials.append(roof_mat)

    # Tower Windows (Cylinder rings / accents)
    bpy.ops.mesh.primitive_cube_add(size=0.8, location=(3.5, 1.3, 2.5))
    win_obj = bpy.context.active_object
    win_obj.name = "TowerWindow"
    win_obj.scale = (0.2, 0.8, 1.2)
    if win_obj.data.materials:
        win_obj.data.materials[0] = glass_mat
    else:
        win_obj.data.materials.append(glass_mat)

    # 3. Palm Trees Generation
    def create_palm_tree(loc):
        # Trunk
        bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=4.5, location=(loc[0], loc[1], loc[2] + 2.25))
        trunk = bpy.context.active_object
        trunk.rotation_euler = (math.radians(5), math.radians(10), 0)
        cu.set_smooth_shading(trunk)
        if trunk.data.materials:
            trunk.data.materials[0] = palm_trunk_mat
        else:
            trunk.data.materials.append(palm_trunk_mat)

        # Fronds (Multiple planes rotated)
        for i in range(6):
            angle = i * (math.pi / 3.0)
            bpy.ops.mesh.primitive_plane_add(size=2.0, location=(loc[0], loc[1], loc[2] + 4.5))
            frond = bpy.context.active_object
            frond.scale = (1.2, 0.3, 1.0)
            frond.rotation_euler = (math.radians(35), 0, angle)
            if frond.data.materials:
                frond.data.materials[0] = palm_leaf_mat
            else:
                frond.data.materials.append(palm_leaf_mat)

    create_palm_tree((-3.0, -1.0, 0.0))
    create_palm_tree((-3.5, 3.0, 0.0))
    create_palm_tree((3.0, -3.0, 0.0))

    # 4. Decorative Arch / Gateway
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(-3.2, 1.5, 1.5))
    arch_obj = bpy.context.active_object
    arch_obj.name = "DecorativeArch"
    arch_obj.scale = (0.4, 1.5, 1.5)
    if arch_obj.data.materials:
        arch_obj.data.materials[0] = white_wall_mat
    else:
        arch_obj.data.materials.append(white_wall_mat)

    # 5. Camera Animation (Vertical 9:16 Orbit)
    cam = cu.add_orbit_camera(
        scene,
        target=(0, 0, 1.5),
        radius=14.0,
        height=3.5,
        lens=50.0,
        frames=48,
        start_angle_deg=-25,
        sweep_deg=35
    )

    # Compositor Bloom setup for 80s glow
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.4, size=8.0)

    return scene
