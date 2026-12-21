import bpy
import math
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # Create a collection for the setup
    col = cu.get_or_create_collection("TilingSetup")

    # 1. Create the 'Source' Plane (The dirty concrete slab with perspective)
    bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 0, 0))
    source_plane = bpy.context.active_object
    source_plane.name = "Source_Slab"
    cu.link_obj(source_plane, col)
    
    # Apply some rotation to simulate a perspective photo source
    source_plane.rotation_euler = (math.radians(15), math.radians(-10), 0)

    # 2. Create Material for Source (Procedural Concrete)
    mat_source = bpy.data.materials.new(name="Mat_Source_Concrete")
    mat_source.use_nodes = True
    nodes = mat_source.node_tree.nodes
    links = mat_source.node_tree.links
    nodes.clear()

    node_output = nodes.new("ShaderNodeOutputMaterial")
    node_bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    node_noise = nodes.new("ShaderNodeTexNoise")
    node_noise.inputs["Scale"].default_value = 20.0
    node_noise.inputs["Detail"].default_value = 15.0
    
    node_ramp = nodes.new("ShaderNodeValToRGB")
    node_ramp.color_ramp.elements[0].color = (0.1, 0.1, 0.1, 1.0)
    node_ramp.color_ramp.elements[1].color = (0.4, 0.4, 0.4, 1.0)

    links.new(node_noise.outputs["Fac"], node_ramp.inputs["Fac"])
    links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])
    node_bsdf.inputs["Roughness"].default_value = 0.7
    links.new(node_bsdf.outputs["BSDF"], node_output.inputs["Surface"])
    
    source_plane.data.materials.append(mat_source)

    # 3. Create the 'Extraction' Plane (The corrected orthographic target)
    bpy.ops.mesh.primitive_plane_add(size=2, location=(4, 0, 0))
    target_plane = bpy.context.active_object
    target_plane.name = "Extracted_Tile"
    cu.link_obj(target_plane, col)

    # 4. Create Material for Target (Simulating the extracted PBR result)
    mat_target = cu.make_triplanar_noise_mat(
        "Mat_Extracted_PBR",
        color_a=(0.8, 0.6, 0.4, 1.0),
        color_b=(0.2, 0.15, 0.1, 1.0),
        scale=12.0
    )
    target_plane.data.materials.append(mat_target)

    # 5. Array Modifier to verify tiling
    mod_array_x = target_plane.modifiers.new(name="Array_X", type='ARRAY')
    mod_array_x.count = 2
    mod_array_y = target_plane.modifiers.new(name="Array_Y", type='ARRAY')
    mod_array_y.relative_offset_displace[0] = 0
    mod_array_y.relative_offset_displace[1] = 1
    mod_array_y.count = 2

    # 6. Animation: Move the camera or objects to show the workflow
    target_plane.keyframe_insert(data_path="location", frame=1)
    target_plane.location.z += 0.5
    target_plane.keyframe_insert(data_path="location", frame=48)

    return [source_plane, target_plane]