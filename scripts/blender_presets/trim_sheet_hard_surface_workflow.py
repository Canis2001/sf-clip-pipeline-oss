import bpy
import math
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
        
    mat_base = cu.make_pbr_mat(
        name="TrimSheet_PBR",
        base_color=(0.14, 0.16, 0.20, 1.0),
        metallic=0.82,
        roughness=0.28,
        coat_weight=0.2
    )
    
    nt = mat_base.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 14.0
    noise.inputs["Detail"].default_value = 4.0
    
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.45
    
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    
    root_col = cu.get_or_create_collection("TrimSheetShowcase", parent=scene.collection)
    
    bpy.ops.mesh.primitive_cube_add(size=1.6, location=(0, 0, 1.2))
    core = bpy.context.active_object
    core.name = "IndustrialCore"
    cu.set_smooth_shading(core)
    core.data.materials.append(mat_base)
    cu.link_obj(core, root_col)
    
    for i in range(4):
        angle = i * (math.pi / 2)
        x = math.cos(angle) * 1.5
        y = math.sin(angle) * 1.5
        bpy.ops.mesh.primitive_cylinder_add(radius=0.35, depth=2.2, location=(x, y, 1.2))
        pillar = bpy.context.active_object
        pillar.name = f"SupportPillar_{i}"
        cu.set_smooth_shading(pillar)
        pillar.data.materials.append(mat_base)
        cu.link_obj(pillar, root_col)
        
    cu.set_world_gradient(scene, bottom_color=(0.05, 0.05, 0.05, 1.0), top_color=(0.12, 0.14, 0.18, 1.0), strength=1.1)
    cu.add_three_point_lights(target=(0, 0, 1.2), key_energy=950, fill_energy=400, rim_energy=700, key_color=(1.0, 0.9, 0.8, 1.0), fill_color=(0.6, 0.8, 1.0, 1.0), rim_color=(1.0, 0.5, 0.2, 1.0), scale=1.5)
    cu.add_orbit_camera(scene, target=(0, 0, 1.2), radius=5.2, height=2.0, lens=45.0, frames=48, start_angle_deg=-30, sweep_deg=50)
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=6.5)
    return core
