import bpy
import math
import sys
import os

# Import common helpers
sys.path.insert(0, r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets')
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # 1. Create Root Container
    root = bpy.data.objects.new("AI_Optimization_Root", None)
    scene.collection.objects.link(root)

    # 2. Generate High-Poly Base using Adapter (Simulating AI Output)
    adapters = ea.get_default_adapters()
    mesh_gen = adapters["mesh"]
    
    # Create 3 stages of the workflow: High-Poly, Remeshed, and Optimized
    stages = [
        ("01_AI_HighPoly", (-1.5, 0, 1.0), (0.1, 0.8, 1.0, 1.0), 0.05), # Cyan
        ("02_Remeshed", (0.0, 0, 1.0), (1.0, 0.8, 0.1, 1.0), 0.08),    # Gold
        ("03_GameReady", (1.5, 0, 1.0), (0.0, 1.0, 0.5, 1.0), 0.12)     # Accent Green
    ]

    objs = []
    for i, (name, loc, color, v_size) in enumerate(stages):
        # Generate complex geometry
        bpy.ops.mesh.primitive_monkey_add(size=0.8, location=loc)
        obj = bpy.context.active_object
        obj.name = name
        obj.parent = root
        
        # Add procedural complexity (High-poly look)
        subd = obj.modifiers.new("Subdiv", 'SUBSURF')
        subd.levels = 2
        
        displace = obj.modifiers.new("Detail", 'DISPLACE')
        tex = bpy.data.textures.new(f"Noise_{name}", 'STUCCI')
        tex.noise_scale = 0.2
        displace.texture = tex
        displace.strength = 0.15

        # Apply Optimization logic based on stage
        if i >= 1: # Remeshed and GameReady
            remesh = obj.modifiers.new("Voxel", 'REMESH')
            remesh.mode = 'VOXEL'
            remesh.voxel_size = v_size
        
        if i == 2: # GameReady Decimation
            dec = obj.modifiers.new("Decimate", 'DECIMATE')
            dec.decimate_type = 'COLLAPSE'
            dec.ratio = 0.15
            tri = obj.modifiers.new("Triangulate", 'TRIANGULATE')

        # Material Setup
        mat = cu.make_pbr_mat(f"Mat_{name}", base_color=color, metallic=0.7, roughness=0.2)
        # Add Emission for 'AI' feel
        nodes = mat.node_tree.nodes
        bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
        bsdf.inputs["Emission Color"].default_value = color
        bsdf.inputs["Emission Strength"].default_value = 0.5
        
        obj.data.materials.append(mat)
        cu.set_smooth_shading(obj)
        objs.append(obj)

    # 3. Animation: Simple Rotation
    root.rotation_euler[2] = 0
    root.keyframe_insert(data_path="rotation_euler", frame=1, index=2)
    root.rotation_euler[2] = math.radians(360)
    root.keyframe_insert(data_path="rotation_euler", frame=48, index=2)

    return root, objs