import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    adapters = ea.get_default_adapters()
    col = cu.get_or_create_collection("RoughToRefined")

    # 1. Create Rough Base Mesh (Industrial Drone Part Concept)
    # Using procedural mesh adapter to simulate the 'rough' AI input
    rough_mesh = adapters["mesh"].generate_mesh(
        prompt="industrial mechanical core with pipes and bolts",
        location=(0, 0, 1),
        voxel_size=0.15,
        decimate_ratio=0.5,
        seed_scale=1.2
    )
    cu.link_obj(rough_mesh, col)
    rough_mesh.name = "Rough_Base"
    rough_mesh.location = (0, 0, 1)

    # 2. Create Refined Mesh (Simulating AI refinement via Remesh and Decimate)
    refined_mesh = adapters["mesh"].generate_mesh(
        prompt="highly detailed steampunk mechanical heart engine",
        location=(0, 0, 1),
        voxel_size=0.05,
        decimate_ratio=0.8,
        seed_scale=2.5
    )
    cu.link_obj(refined_mesh, col)
    refined_mesh.name = "Refined_AI_Output"
    
    # Apply Modifiers for 'Refinement' look
    bpy.context.view_layer.objects.active = refined_mesh
    
    # Remesh to unify structure
    remesh = refined_mesh.modifiers.new(name="Remesh", type='REMESH')
    remesh.mode = 'VOXEL'
    remesh.voxel_size = 0.04
    
    # Decimate for sharp edges
    decimate = refined_mesh.modifiers.new(name="Decimate", type='DECIMATE')
    decimate.ratio = 0.4
    
    # Weighted Normal for clean shading
    wn = refined_mesh.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
    wn.keep_sharp = True
    
    cu.set_smooth_shading(refined_mesh)

    # 3. Materials
    accent_color = (1.0, 0.4, 0.0, 1.0)
    base_mat = cu.make_triplanar_noise_mat(
        "IndustrialMetal",
        color_a=(0.1, 0.1, 0.1, 1.0),
        color_b=(0.3, 0.3, 0.3, 1.0),
        scale=12.0,
        metallic=0.9,
        rough_min=0.1,
        rough_max=0.4
    )
    refined_mesh.data.materials.append(base_mat)

    # 4. Animation: Turntable and Visibility Toggle
    # Frame 1-24: Rough mesh visible, Frame 25-48: Refined mesh visible
    rough_mesh.hide_render = False
    rough_mesh.hide_viewport = False
    rough_mesh.keyframe_insert(data_path="hide_render", frame=24)
    rough_mesh.keyframe_insert(data_path="hide_viewport", frame=24)
    rough_mesh.hide_render = True
    rough_mesh.hide_viewport = True
    rough_mesh.keyframe_insert(data_path="hide_render", frame=25)
    rough_mesh.hide_viewport = True
    rough_mesh.keyframe_insert(data_path="hide_viewport", frame=25)

    refined_mesh.hide_render = True
    refined_mesh.hide_viewport = True
    refined_mesh.keyframe_insert(data_path="hide_render", frame=24)
    refined_mesh.keyframe_insert(data_path="hide_viewport", frame=24)
    refined_mesh.hide_render = False
    refined_mesh.hide_viewport = False
    refined_mesh.keyframe_insert(data_path="hide_render", frame=25)
    refined_mesh.keyframe_insert(data_path="hide_viewport", frame=25)

    # Constant rotation
    refined_mesh.rotation_mode = 'XYZ'
    rough_mesh.rotation_mode = 'XYZ'
    for obj in [refined_mesh, rough_mesh]:
        obj.rotation_euler[2] = 0
        obj.keyframe_insert(data_path="rotation_euler", index=2, frame=1)
        obj.rotation_euler[2] = math.radians(360)
        obj.keyframe_insert(data_path="rotation_euler", index=2, frame=48)
        # Set linear interpolation for rotation
        for fcurve in obj.animation_data.action.fcurves:
            for kp in fcurve.keyframe_points:
                kp.interpolation = 'LINEAR'

    return refined_mesh