import bpy
import math

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    root = bpy.data.objects.new("RetroFuturisticInteriorRoot", None)
    scene.collection.objects.link(root)

    # Materials
    metal_mat = bpy.data.materials.new("RetroMetalMat")
    metal_mat.use_nodes = True
    nodes = metal_mat.node_tree.nodes
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs["Base Color"].default_value = (0.12, 0.15, 0.2, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.85
    bsdf.inputs["Roughness"].default_value = 0.25

    chrome_mat = bpy.data.materials.new("RetroChromeMat")
    chrome_mat.use_nodes = True
    cnodes = chrome_mat.node_tree.nodes
    cbsdf = next(n for n in cnodes if n.type == 'BSDF_PRINCIPLED')
    cbsdf.inputs["Base Color"].default_value = (0.85, 0.88, 0.92, 1.0)
    cbsdf.inputs["Metallic"].default_value = 1.0
    cbsdf.inputs["Roughness"].default_value = 0.1

    yellow_emit = bpy.data.materials.new("RetroYellowEmit")
    yellow_emit.use_nodes = True
    ynodes = yellow_emit.node_tree.nodes
    ybsdf = next(n for n in ynodes if n.type == 'BSDF_PRINCIPLED')
    ybsdf.inputs["Emission Color"].default_value = (1.0, 0.78, 0.15, 1.0)
    ybsdf.inputs["Emission Strength"].default_value = 12.0

    cyan_emit = bpy.data.materials.new("RetroCyanEmit")
    cyan_emit.use_nodes = True
    cnodes2 = cyan_emit.node_tree.nodes
    cbsdf2 = next(n for n in cnodes2 if n.type == 'BSDF_PRINCIPLED')
    cbsdf2.inputs["Emission Color"].default_value = (0.25, 0.78, 1.0, 1.0)
    cbsdf2.inputs["Emission Strength"].default_value = 8.0

    # Central Cylinder Device
    bpy.ops.mesh.primitive_cylinder_add(radius=1.2, depth=3.0, location=(0, 0, 1.5))
    pillar = bpy.context.active_object
    pillar.parent = root
    bpy.context.view_layer.objects.active = pillar
    bpy.ops.object.shade_smooth()
    pillar.data.materials.append(metal_mat)

    # Control Rings / Details on pillar
    for i in range(4):
        z_pos = 0.6 + i * 0.8
        bpy.ops.mesh.primitive_torus_add(major_radius=1.25, minor_radius=0.06, location=(0, 0, z_pos))
        ring = bpy.context.active_object
        ring.parent = root
        bpy.context.view_layer.objects.active = ring
        bpy.ops.object.shade_smooth()
        ring.data.materials.append(chrome_mat)

    # Central Dashboard Console Box
    bpy.ops.mesh.primitive_cube_add(size=1.8, location=(0, -1.8, 1.0))
    console = bpy.context.active_object
    console.scale = (1.4, 0.6, 0.8)
    bpy.ops.object.transform_apply(scale=True)
    console.parent = root
    bpy.context.view_layer.objects.active = console
    bpy.ops.object.shade_smooth()
    console.data.materials.append(metal_mat)

    # Blinking warning lights / buttons on console
    for i in range(3):
        x_off = -0.8 + i * 0.8
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.15, location=(x_off, -2.1, 1.5))
        btn = bpy.context.active_object
        btn.parent = root
        btn.data.materials.append(yellow_emit)
        
        # Animation: Emission Strength blinking
        btn.animation_data_create()
        btn.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 2.0
        btn.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=1)
        btn.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 20.0
        btn.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=24)
        btn.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 2.0
        btn.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=48)

    # Geometric Slit Wall Background
    for i in range(6):
        angle = i * (math.pi / 3.0)
        x = math.cos(angle) * 3.2
        y = math.sin(angle) * 3.2
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, y, 2.0))
        wall = bpy.context.active_object
        wall.scale = (0.4, 1.8, 3.5)
        wall.rotation_euler[2] = -angle
        bpy.ops.object.transform_apply(scale=True, rotation=True)
        wall.parent = root
        wall.data.materials.append(metal_mat)

        # Slit light strips
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x * 0.95, y * 0.95, 2.0))
        slit = bpy.context.active_object
        slit.scale = (0.1, 0.4, 3.0)
        slit.rotation_euler[2] = -angle
        bpy.ops.object.transform_apply(scale=True, rotation=True)
        slit.parent = root
        slit.data.materials.append(cyan_emit)
