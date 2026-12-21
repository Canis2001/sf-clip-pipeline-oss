import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    scene.render.engine = 'BLENDER_EEVEE'

    # World gradient and Bloom
    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.08, 0.14, 0.24, 1.0), strength=0.9)
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=6.0)

    # Lights
    cu.add_three_point_lights(target=(0.0, 0.0, 1.0), key_energy=850, fill_energy=300, rim_energy=600,
                              key_color=(1.0, 0.9, 0.8, 1.0), fill_color=(0.4, 0.6, 1.0, 1.0), rim_color=(0.25, 0.78, 1.0, 1.0), scale=1.5)

    # Materials
    mat_terrain = cu.make_triplanar_noise_mat("MatTerrain", color_a=(0.08, 0.35, 0.15, 1.0), color_b=(0.15, 0.22, 0.1, 1.0), scale=4.0, metallic=0.0, rough_min=0.5, rough_max=0.8, bump_strength=0.2)
    mat_pcb = cu.make_pbr_mat("MatPCB", base_color=(0.05, 0.25, 0.12, 1.0), metallic=0.2, roughness=0.3, emission=(0.0, 0.4, 0.2, 1.0), emission_strength=0.5)
    mat_gold = cu.make_pbr_mat("MatGold", base_color=(0.95, 0.75, 0.2, 1.0), metallic=0.95, roughness=0.15)
    mat_chip = cu.make_pbr_mat("MatChip", base_color=(0.02, 0.02, 0.02, 1.0), metallic=0.8, roughness=0.2)
    mat_building = cu.make_pbr_mat(
        "MatBuilding", 
        base_color=(0.65, 0.45, 0.25, 1.0), 
        metallic=0.0, 
        roughness=0.6, 
        emission=(1.0, 0.8, 0.4, 1.0), 
        emission_strength=0.8
    )

    # 1. Terrain / Diorama Island
    bpy.ops.mesh.primitive_cylinder_add(radius=3.5, depth=0.8, location=(0, 0, -0.4))
    terrain = bpy.context.active_object
    terrain.name = "DioramaTerrain"
    cu.set_smooth_shading(terrain)
    if terrain.data.materials:
        terrain.data.materials[0] = mat_terrain
    else:
        terrain.data.materials.append(mat_terrain)

    # 2. Stylized Building / House
    bpy.ops.mesh.primitive_cube_add(size=1.2, location=(0, 0, 0.6))
    building = bpy.context.active_object
    building.name = "DioramaBuilding"
    cu.set_smooth_shading(building)
    if building.data.materials:
        building.data.materials[0] = mat_building
    else:
        building.data.materials.append(mat_building)

    # Roof
    bpy.ops.mesh.primitive_cone_add(radius1=1.0, depth=0.8, location=(0, 0, 1.5))
    roof = bpy.context.active_object
    roof.name = "DioramaRoof"
    cu.set_smooth_shading(roof)
    roof.data.materials.append(mat_gold)

    # 3. Circuit Board (PCB) beneath or beside
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 3.5, 0.2))
    pcb = bpy.context.active_object
    pcb.scale = (1.8, 1.2, 0.1)
    pcb.name = "HardwarePCB"
    cu.set_smooth_shading(pcb)
    pcb.data.materials.append(mat_pcb)

    # 4. IC Chips on PCB
    for i in range(3):
        bpy.ops.mesh.primitive_cube_add(size=0.4, location=(-0.8 + i*0.8, 3.5, 0.3))
        chip = bpy.context.active_object
        chip.scale = (1.2, 0.8, 0.3)
        chip.name = f"IC_Chip_{i}"
        cu.set_smooth_shading(chip)
        chip.data.materials.append(mat_chip)

    # 5. Gold Pins
    for i in range(6):
        bpy.ops.mesh.primitive_cube_add(size=0.2, location=(-1.25 + i*0.5, 4.4, 0.25))
        pin = bpy.context.active_object
        pin.scale = (0.3, 1.0, 0.2)
        pin.name = f"GoldPin_{i}"
        cu.set_smooth_shading(pin)
        pin.data.materials.append(mat_gold)

    # 6. Coin Cell Battery
    bpy.ops.mesh.primitive_cylinder_add(radius=0.4, depth=0.15, location=(0.9, 3.5, 0.3))
    battery = bpy.context.active_object
    battery.name = "CoinBattery"
    cu.set_smooth_shading(battery)
    battery.data.materials.append(mat_gold)

    # Animation: Rotate building / pulse emission / camera orbit
    building.rotation_euler[2] = 0.0
    building.keyframe_insert(data_path="rotation_euler", frame=1)
    building.rotation_euler[2] = math.radians(360.0)
    building.keyframe_insert(data_path="rotation_euler", frame=48)

    # Camera setup
    cu.add_orbit_camera(scene, target=(0, 1.2, 0.6), radius=5.2, height=2.2, lens=45.0, frames=48, start_angle_deg=-25, sweep_deg=45)

    return scene
