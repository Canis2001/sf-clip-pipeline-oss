import bpy
import math
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # Colors & Materials from palette
    mat_bg_dark = cu.make_pbr_mat("MechDark", base_color=(0.02, 0.03, 0.05, 1.0), metallic=0.8, roughness=0.3)
    mat_steel = cu.make_pbr_mat("MechSteel", base_color=(0.28, 0.34, 0.42, 1.0), metallic=0.9, roughness=0.25)
    mat_accent = cu.make_pbr_mat("MechAccent", base_color=(0.25, 0.78, 1.0, 1.0), metallic=0.5, roughness=0.15, emission=(0.25, 0.78, 1.0, 1.0), emission_strength=3.5)
    mat_gold = cu.make_pbr_mat("MechGold", base_color=(0.85, 0.65, 0.2, 1.0), metallic=0.95, roughness=0.2)

    # World & Lighting
    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.08, 0.14, 0.24, 1.0), strength=1.0)
    cu.add_three_point_lights(target=(0, 0, 1.2), key_energy=900, fill_energy=350, rim_energy=650, key_color=(1.0, 0.95, 0.9, 1.0), fill_color=(0.7, 0.85, 1.0, 1.0), rim_color=(0.25, 0.78, 1.0, 1.0), scale=1.5)

    # Camera setup
    cu.add_orbit_camera(scene, target=(0, 0, 1.2), radius=5.2, height=2.0, lens=45.0, frames=48, start_angle_deg=-30, sweep_deg=45)

    # Central Master Control Cylinder (Piston Tower Core)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.3, depth=2.5, location=(0, 0, 1.2))
    master_core = bpy.context.active_object
    master_core.name = "MasterCore"
    cu.set_smooth_shading(master_core)
    master_core.data.materials.append(mat_steel)

    # Animated Master Control Ring (Driver Source)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.45, minor_radius=0.08, location=(0, 0, 0.5))
    master_ring = bpy.context.active_object
    master_ring.name = "MasterControlRing"
    cu.set_smooth_shading(master_ring)
    master_ring.data.materials.append(mat_accent)

    # Set keyframes for master ring location (vertical reciprocating motion)
    master_ring.location = (0, 0, 0.5)
    master_ring.keyframe_insert(data_path="location", frame=1)
    master_ring.location = (0, 0, 1.8)
    master_ring.keyframe_insert(data_path="location", frame=24)
    master_ring.location = (0, 0, 0.5)
    master_ring.keyframe_insert(data_path="location", frame=48)

    # 4 Linked Mechanical Orbiting Rings/Gears
    num_links = 4
    orbit_dist = 1.2
    for i in range(num_links):
        angle = (2.0 * math.pi * i) / num_links
        lx = math.cos(angle) * orbit_dist
        ly = math.sin(angle) * orbit_dist

        # Outer Ring
        bpy.ops.mesh.primitive_torus_add(major_radius=0.25, minor_radius=0.05, location=(lx, ly, 1.2))
        link_obj = bpy.context.active_object
        link_obj.name = f"LinkRing_{i+1}"
        cu.set_smooth_shading(link_obj)
        link_obj.data.materials.append(mat_gold)

        # Add Driver to rotate linked rings based on MasterControlRing Z location
        fc = link_obj.driver_add("rotation_euler", 2)
        d = fc.driver
        d.type = 'SCRIPTED'
        v = d.variables.new()
        v.name = "z_pos"
        v.type = 'TRANSFORMS'
        v.targets[0].id = master_ring
        v.targets[0].transform_type = 'LOC_Z'
        v.targets[0].transform_space = 'WORLD_SPACE'
        d.expression = f"z_pos * {3.0 + i * 0.5} + {angle}"

        # Connecting Strut Rod
        bpy.ops.mesh.primitive_cylinder_add(radius=0.04, depth=1.4, location=(lx * 0.5, ly * 0.5, 1.2), rotation=(0, math.pi/2, angle))
        strut = bpy.context.active_object
        strut.name = f"LinkStrut_{i+1}"
        cu.set_smooth_shading(strut)
        strut.data.materials.append(mat_bg_dark)

    # Base Plate
    bpy.ops.mesh.primitive_cylinder_add(radius=2.2, depth=0.2, location=(0, 0, -0.1))
    base_plate = bpy.context.active_object
    base_plate.name = "BasePlate"
    cu.set_smooth_shading(base_plate)
    base_plate.data.materials.append(mat_bg_dark)

    # Compositor Bloom Setup
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=6.5)
    return scene
