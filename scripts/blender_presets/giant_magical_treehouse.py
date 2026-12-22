import bpy
import math
sys_path = __import__('sys')
if r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets' not in sys_path.path:
    sys_path.path.insert(0, r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets')
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.08, 0.14, 0.24, 1.0), strength=0.9)
    cu.add_three_point_lights(target=(0, 0, 1), key_energy=850, fill_energy=300, rim_energy=650,
                               key_color=(1.0, 0.9, 0.7, 1.0), fill_color=(0.2, 0.5, 1.0, 1.0), rim_color=(0.25, 0.78, 1.0, 1.0), scale=1.5)
    cu.add_orbit_camera(scene, target=(0, 0, 1.2), radius=5.2, height=2.0, lens=45.0, frames=48, start_angle_deg=-30, sweep_deg=50)
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=7.0)

    adapters = ea.get_default_adapters()
    if "mesh" in adapters:
        try:
            tree_trunk = adapters["mesh"].generate_mesh(prompt="giant magical tree trunk with magical architecture", location=(0, 0, 1.0), voxel_size=0.08, decimate_ratio=0.5)
        except Exception:
            tree_trunk = None
    else:
        tree_trunk = None

    if tree_trunk is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=1.2, depth=4.0, location=(0, 0, 1.5))
        tree_trunk = bpy.context.active_object

    cu.set_smooth_shading(tree_trunk)
    mat_wood = cu.make_triplanar_noise_mat("MagicalWood", color_a=(0.05, 0.03, 0.02, 1.0), color_b=(0.15, 0.1, 0.06, 1.0), scale=4.0, metallic=0.05, rough_min=0.4, rough_max=0.7, bump_strength=0.3)
    if tree_trunk.data.materials:
        tree_trunk.data.materials[0] = mat_wood
    else:
        tree_trunk.data.materials.append(mat_wood)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.7, depth=2.5, location=(0, 0, 2.5))
    tower = bpy.context.active_object
    cu.set_smooth_shading(tower)
    mat_stone = cu.make_pbr_mat("MagicalStone", base_color=(0.12, 0.15, 0.22, 1.0), metallic=0.2, roughness=0.35, emission=(0.25, 0.78, 1.0, 1.0), emission_strength=1.5)
    if tower.data.materials:
        tower.data.materials[0] = mat_stone
    else:
        tower.data.materials.append(mat_stone)

    bpy.ops.mesh.primitive_cone_add(radius1=0.9, depth=1.2, location=(0, 0, 4.1))
    roof = bpy.context.active_object
    cu.set_smooth_shading(roof)
    mat_roof = cu.make_pbr_mat("RoofMat", base_color=(0.04, 0.08, 0.15, 1.0), metallic=0.6, roughness=0.25)
    if roof.data.materials:
        roof.data.materials[0] = mat_roof
    else:
        roof.data.materials.append(mat_roof)

    for i in range(4):
        angle = i * (math.pi / 2)
        bx = math.cos(angle) * 1.1
        by = math.sin(angle) * 1.1
        bz = 0.5 + i * 0.6
        bpy.ops.mesh.primitive_cube_add(size=0.3, location=(bx, by, bz))
        branch = bpy.context.active_object
        branch.rotation_euler = (0, 0, angle)
        branch.scale = (1.5, 0.3, 0.2)
        cu.set_smooth_shading(branch)
        if branch.data.materials:
            branch.data.materials[0] = mat_wood
        else:
            branch.data.materials.append(mat_wood)

    for frame in range(1, 49):
        factor = 1.0 + 0.02 * math.sin(frame * 0.2)
        tower.scale = (factor, factor, 1.0)
        tower.keyframe_insert(data_path="scale", frame=frame)

    return scene
