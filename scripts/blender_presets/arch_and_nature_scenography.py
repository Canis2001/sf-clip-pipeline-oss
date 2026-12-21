import bpy
import math

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    root = bpy.data.objects.new("ArchAndNatureRoot", None)
    scene.collection.objects.link(root)

    # Procedural PBR Material: Weathered Stone & Moss
    pmat = bpy.data.materials.new("ArchNatureStone")
    pmat.use_nodes = True
    nt = pmat.node_tree
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 4.0
    noise.inputs["Detail"].default_value = 10.0
    
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.08, 0.14, 0.08, 1.0) # Moss
    ramp.color_ramp.elements[1].position = 0.65
    ramp.color_ramp.elements[1].color = (0.35, 0.33, 0.30, 1.0) # Aged Stone

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.04

    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    bs.inputs["Roughness"].default_value = 0.75

    # Ground Plane (Nature environment)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, 0))
    ground = bpy.context.active_object
    ground.scale = (20.0, 20.0, 1.0)
    bpy.context.view_layer.objects.active = ground
    bpy.ops.object.transform_apply(scale=True)
    ground.data.materials.append(pmat)
    ground.parent = root

    # Main Structure: Ancient Stone Archway
    bpy.ops.mesh.primitive_torus_add(major_radius=2.0, minor_radius=0.4, location=(0, 0, 2.0), rotation=(math.radians(90), 0, 0))
    arch = bpy.context.active_object
    arch.name = "StoneArch"
    arr = arch.modifiers.new("ArchArray", 'ARRAY')
    arr.count = 8
    arr.use_relative_offset = False
    arr.use_constant_offset = True
    arr.constant_offset_displace = (0.0, 1.5, 0.0)
    arch.data.materials.append(pmat)
    arch.parent = root

    # Central Monument / Tower pillar
    bpy.ops.mesh.primitive_cylinder_add(radius=0.8, depth=4.5, location=(0, 4.0, 2.25))
    tower = bpy.context.active_object
    tower.name = "CentralMonument"
    tower.data.materials.append(pmat)
    tower.parent = root

    # Scatter decorative pillars (Solidify/Array motif simulated via multiple placements)
    for i in range(4):
        angle = i * (math.pi / 2)
        px = math.cos(angle) * 3.5
        py = math.sin(angle) * 3.5 + 2.0
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, py, 1.5))
        pillar = bpy.context.active_object
        pillar.scale = (0.5, 0.5, 3.0)
        bpy.context.view_layer.objects.active = pillar
        bpy.ops.object.transform_apply(scale=True)
        pillar.data.materials.append(pmat)
        pillar.parent = root

    # Animated floating stone elements
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.5, location=(0, 2.0, 4.5))
    stone = bpy.context.active_object
    stone.name = "FloatingRiftStone"
    stone.data.materials.append(pmat)
    stone.parent = root
    stone.keyframe_insert(data_path="location", frame=1)
    stone.location = (0, 2.0, 5.2)
    stone.rotation_euler = (0, math.radians(180), math.radians(90))
    stone.keyframe_insert(data_path="location", frame=48)
    stone.keyframe_insert(data_path="rotation_euler", frame=48)

    return root
