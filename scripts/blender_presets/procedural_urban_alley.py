import bpy
import math

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    root = bpy.data.objects.new("NightAlley_Root", None)
    scene.collection.objects.link(root)

    # Damp asphalt road
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 10.0, 0))
    road = bpy.context.active_object
    bpy.context.view_layer.objects.active = road
    road.scale = (4.2, 24.0, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    rmat = bpy.data.materials.new("DampAsphalt")
    rmat.use_nodes = True
    nt = rmat.node_tree
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 4.5
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.06, 0.06, 0.06, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (0.58, 0.58, 0.58, 1.0)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bs.inputs["Roughness"])
    bs.inputs["Base Color"].default_value = (0.045, 0.048, 0.055, 1.0)
    road.data.materials.append(rmat)
    road.parent = root

    bmat = bpy.data.materials.new("ConcreteFacade")
    bmat.use_nodes = True
    bbs = next(n for n in bmat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bbs.inputs["Base Color"].default_value = (0.11, 0.12, 0.14, 1.0)
    bbs.inputs["Roughness"].default_value = 0.68

    neon_palette = [
        (1.0, 0.22, 0.35, 1.0),
        (0.18, 0.82, 1.0, 1.0),
        (1.0, 0.72, 0.18, 1.0),
        (0.45, 1.0, 0.55, 1.0)
    ]

    for side in (-1, 1):
        for i in range(5):
            h = 5.5 + (i % 3) * 1.4
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 2.55, 2.0 + i * 3.8, h * 0.5))
            bldg = bpy.context.active_object
            bpy.context.view_layer.objects.active = bldg
            bldg.scale = (1.6, 3.5, h)
            bpy.ops.object.transform_apply(scale=True)
            bldg.data.materials.append(bmat)
            bldg.parent = root

            # Vertical lightbox sign
            col = neon_palette[(i + (0 if side < 0 else 1)) % len(neon_palette)]
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 1.55, 2.2 + i * 3.8, 2.8 + (i % 2) * 0.8))
            sign = bpy.context.active_object
            bpy.context.view_layer.objects.active = sign
            sign.scale = (0.45, 0.18, 1.55)
            bpy.ops.object.transform_apply(scale=True)
            smat = bpy.data.materials.new(f"AlleyNeon_{side}_{i}")
            smat.use_nodes = True
            sbs = next(n for n in smat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
            sbs.inputs["Base Color"].default_value = col
            sbs.inputs["Emission Color"].default_value = col
            sbs.inputs["Emission Strength"].default_value = 6.5
            sign.data.materials.append(smat)
            sign.parent = root

            # AC unit prop
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 1.62, 1.2 + i * 3.8, 1.15))
            ac = bpy.context.active_object
            bpy.context.view_layer.objects.active = ac
            ac.scale = (0.7, 0.9, 0.6)
            bpy.ops.object.transform_apply(scale=True)
            ac.parent = root

    return root
