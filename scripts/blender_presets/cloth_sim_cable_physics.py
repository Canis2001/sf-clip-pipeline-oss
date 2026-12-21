import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    # Ensure world is valid for cu.set_world_gradient
    if scene.world is None:
        world = bpy.data.worlds.new("World")
        scene.world = world
    else:
        world = scene.world
    
    # Setup background and lighting
    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.08, 0.14, 0.24, 1.0), strength=0.9)
    cu.add_three_point_lights(target=(0, 0, 1), key_energy=850, fill_energy=300, rim_energy=600, key_color=(0.9, 0.95, 1.0, 1.0), fill_color=(0.4, 0.6, 0.9, 1.0), rim_color=(0.25, 0.78, 1.0, 1.0))
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=8.0)

    # Create materials
    mat_wire = cu.make_pbr_mat("WireMat", base_color=(0.1, 0.7, 1.0, 1.0), metallic=0.8, roughness=0.2, emission=(0.1, 0.5, 0.9, 1.0), emission_strength=1.5)
    mat_pillar = cu.make_pbr_mat("PillarMat", base_color=(0.05, 0.07, 0.1, 1.0), metallic=0.5, roughness=0.4)
    mat_accent = cu.make_pbr_mat("AccentMat", base_color=(1.0, 0.3, 0.1, 1.0), metallic=0.2, roughness=0.3, emission=(1.0, 0.2, 0.0, 1.0), emission_strength=2.0)

    # Create central pillars holding the cyber cables
    bpy.ops.mesh.primitive_cylinder_adjustment = False
    bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=4.0, location=(-1.5, 0, 1.0))
    pillar1 = bpy.context.active_object
    pillar1.data.materials.append(mat_pillar)
    cu.set_smooth_shading(pillar1)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=4.0, location=(1.5, 0, 1.0))
    pillar2 = bpy.context.active_object
    pillar2.data.materials.append(mat_pillar)
    cu.set_smooth_shading(pillar2)

    # Create a suspended grid/cable mesh simulating cloth physics behavior
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=12, y_subdivisions=12, size=3.0, location=(0, 0, 1.5))
    cable_mesh = bpy.context.active_object
    cable_mesh.rotation_euler = (math.radians(90), 0, 0)
    cable_mesh.data.materials.append(mat_wire)
    cu.set_smooth_shading(cable_mesh)

    # Create vertex group for pinning edges
    vg = cable_mesh.vertex_groups.new(name="pin")
    verts_to_pin = []
    for v in cable_mesh.data.vertices:
        if abs(v.co.x) > 1.2 or abs(v.co.z) > 1.2:
            verts_to_pin.append(v.index)
    if verts_to_pin:
        vg.add(verts_to_pin, 1.0, 'REPLACE')

    # Apply cloth modifier safely via context active
    bpy.context.view_layer.objects.active = cable_mesh
    cloth_mod = cable_mesh.modifiers.new(name="Cloth", type='CLOTH')
    cloth_mod.settings.vertex_group_mass = "pin"
    cloth_mod.settings.tension_stiffness = 15
    cloth_mod.settings.compression_stiffness = 15

    # Add secondary decorative glowing rings
    for i in range(3):
        z_pos = 0.5 + i * 0.8
        bpy.ops.mesh.primitive_torus_add(major_radius=0.8 + i*0.2, minor_radius=0.04, location=(0, 0, z_pos))
        ring = bpy.context.active_object
        ring.data.materials.append(mat_accent)
        cu.set_smooth_shading(ring)
        
        # Animate ring scale/rotation
        ring.rotation_euler = (0, 0, 0)
        ring.keyframe_insert(data_path="rotation_euler", frame=1)
        ring.rotation_euler = (0, 0, math.radians(360))
        ring.keyframe_insert(data_path="rotation_euler", frame=48)

    # Setup Camera Orbit
    cu.add_orbit_camera(scene, target=(0, 0, 1.0), radius=5.2, height=2.0, lens=45.0, frames=48, start_angle_deg=-25, sweep_deg=40)
    return scene
