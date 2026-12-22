import bpy
import bmesh
import math
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # Fog & Background World setup
    cu.set_world_gradient(scene, bottom_color=(0.6, 0.7, 0.8, 1.0), top_color=(0.3, 0.5, 0.7, 1.0), strength=0.9)
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=8.0)
    cu.add_three_point_lights(target=(0, 0, 1), key_energy=850, fill_energy=300, rim_energy=600,
                              key_color=(1.0, 0.95, 0.9, 1.0), fill_color=(0.7, 0.8, 1.0, 1.0), rim_color=(0.9, 0.95, 1.0, 1.0))

    # Low-poly Ground Terrain
    bpy.ops.mesh.primitive_grid_offset = {'location': (0, 0, 0)}
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=12, y_subdivisions=12, size=18.0)
    ground = bpy.context.active_object
    ground.name = "RetroTerrain"
    bpy.context.view_layer.objects.active = ground
    cu.set_smooth_shading(ground)

    # Displace modifier using procedural Texture instead of invalid attributes
    disp_mod = ground.modifiers.new(name="TerrainDisp", type='DISPLACE')
    disp_mod.strength = 1.8
    tex_disp = bpy.data.textures.new(name="DispTex", type='CLOUDS')
    tex_disp.noise_scale = 0.5
    disp_mod.texture = tex_disp

    dec_mod = ground.modifiers.new(name="RetroDecimate", type='DECIMATE')
    dec_mod.ratio = 0.6

    mat_ground = cu.make_triplanar_noise_mat("TerrainMat", color_a=(0.2, 0.4, 0.2, 1.0), color_b=(0.35, 0.5, 0.3, 1.0), scale=4.0, metallic=0.0, rough_min=0.5, rough_max=0.9, bump_strength=0.2)
    ground.data.materials.append(mat_ground)

    # Retro Pillars / Obstacles representing low-poly rocks and trees
    for i in range(-4, 5):
        if i == 0:
            continue
        x_pos = i * 2.2
        y_pos = abs(i) * 1.5 + 2.0
        bpy.ops.mesh.primitive_cone_add(radius1=0.8, depth=2.5, location=(x_pos, y_pos, 1.0))
        obj = bpy.context.active_object
        obj.name = f"RetroPillar_{i}"
        bpy.context.view_layer.objects.active = obj
        cu.set_smooth_shading(obj)
        
        dec = obj.modifiers.new(name="Dec", type='DECIMATE')
        dec.ratio = 0.4
        
        mat_pillar = cu.make_pbr_mat(f"PillarMat_{i}", base_color=(0.5, 0.3, 0.2, 1.0), metallic=0.1, roughness=0.6)
        obj.data.materials.append(mat_pillar)

    # Orbit Camera setup
    cu.add_orbit_camera(scene, target=(0, 2, 1), radius=6.5, height=2.2, lens=45.0, frames=48, start_angle_deg=-20, sweep_deg=40)