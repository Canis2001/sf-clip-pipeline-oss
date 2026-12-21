import bpy
import math

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    root = bpy.data.objects.new("CoveredArcade_Root", None)
    scene.collection.objects.link(root)

    # Wet tiled arcade floor
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 12.0, 0))
    floor = bpy.context.active_object
    floor.name = "ArcadeFloor"
    floor.scale = (5.2, 28.0, 1.0)
    bpy.context.view_layer.objects.active = floor
    bpy.ops.object.transform_apply(scale=True)
    
    fmat = bpy.data.materials.new("ArcadeTileMat")
    fmat.use_nodes = True
    nt = fmat.node_tree
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.inputs["Scale"].default_value = 6.0
    brick.inputs["Color1"].default_value = (0.14, 0.15, 0.18, 1.0)
    brick.inputs["Color2"].default_value = (0.10, 0.11, 0.14, 1.0)
    nt.links.new(brick.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.16
    floor.data.materials.append(fmat)
    floor.parent = root

    # Arched roof rib repeated via Array
    bay_count = params.get('bay_count', 9)
    bpy.ops.mesh.primitive_torus_add(major_radius=2.65, minor_radius=0.11, location=(0, 2.0, 4.2), rotation=(math.radians(90), 0, 0))
    arch = bpy.context.active_object
    arch.name = "ArcadeArchRib"
    arr = arch.modifiers.new("ArchArray", 'ARRAY')
    arr.count = bay_count
    arr.use_relative_offset = False
    arr.use_constant_offset = True
    arr.constant_offset_displace = (0.0, 3.0, 0.0)
    
    amat = bpy.data.materials.new("SteelArchMat")
    amat.use_nodes = True
    absdf = next(n for n in amat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    absdf.inputs["Base Color"].default_value = (0.12, 0.14, 0.18, 1.0)
    absdf.inputs["Metallic"].default_value = 0.85
    absdf.inputs["Roughness"].default_value = 0.3
    arch.data.materials.append(amat)
    arch.parent = root

    # Side walls + alternating warm/cool glowing sign lightboxes
    wmat = bpy.data.materials.new("StoreFacadeMat")
    wmat.use_nodes = True
    wbs = next(n for n in wmat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    wbs.inputs["Base Color"].default_value = (0.09, 0.10, 0.13, 1.0)
    wbs.inputs["Roughness"].default_value = 0.55

    colors = [
        (1.0, 0.52, 0.18, 1.0),
        (0.18, 0.78, 1.0, 1.0),
        (1.0, 0.25, 0.45, 1.0),
        (0.98, 0.82, 0.35, 1.0)
    ]
    
    for side in (-1, 1):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 2.8, 12.0, 2.2))
        wall = bpy.context.active_object
        wall.scale = (0.5, 28.0, 4.4)
        bpy.context.view_layer.objects.active = wall
        bpy.ops.object.transform_apply(scale=True)
        wall.data.materials.append(wmat)
        wall.parent = root

        for i in range(7):
            col = colors[(i + (0 if side < 0 else 2)) % len(colors)]
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 2.15, 1.5 + i * 3.6, 2.2 + (i % 2) * 0.7))
            sign = bpy.context.active_object
            sign.name = f"StoreSign_{side}_{i}"
            sign.scale = (0.72, 0.16, 0.52)
            bpy.context.view_layer.objects.active = sign
            bpy.ops.object.transform_apply(scale=True)
            
            smat = bpy.data.materials.new(f"SignMat_{side}_{i}")
            smat.use_nodes = True
            sbs = next(n for n in smat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
            sbs.inputs["Base Color"].default_value = col
            sbs.inputs["Emission Color"].default_value = col[:3] + (1.0,)
            sbs.inputs["Emission Strength"].default_value = 3.5
            sign.data.materials.append(smat)
            sign.parent = root
            
            # Add local accent light for neon mood
            light_data = bpy.data.lights.new(name=f"SignLight_{side}_{i}", type='POINT')
            light_data.energy = 120.0
            light_data.color = col[:3]
            light_obj = bpy.data.objects.new(name=f"SignLightObj_{side}_{i}", object_data=light_data)
            light_obj.location = (side * 1.8, 1.5 + i * 3.6, 2.2 + (i % 2) * 0.7)
            scene.collection.objects.link(light_obj)
            light_obj.parent = root

    return root
