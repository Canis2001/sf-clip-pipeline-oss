import bpy
import math

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    root = bpy.data.objects.new("NauticalRestaurantRoot", None)
    scene.collection.objects.link(root)
    
    # Seabed floor with sand & caustic pattern
    bpy.ops.mesh.primitive_plane_add(size=20.0, location=(0, 0, 0))
    sand = bpy.context.active_object
    sand.name = "SeabedFloor"
    bpy.context.view_layer.objects.active = sand
    
    smat = bpy.data.materials.new("SandMat")
    smat.use_nodes = True
    nt = smat.node_tree
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    bs.inputs["Base Color"].default_value = (0.05, 0.12, 0.18, 1.0)
    bs.inputs["Roughness"].default_value = 0.8
    sand.data.materials.append(smat)
    sand.parent = root
    
    # Main ship hull / counter structure
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=2.2, depth=3.5, location=(0, 0, 1.2), rotation=(0, math.radians(90), 0))
    hull = bpy.context.active_object
    hull.name = "ShipHullCounter"
    bpy.context.view_layer.objects.active = hull
    
    # Modifiers: Solidify & Bevel
    mod_sol = hull.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.1
    mod_bev = hull.modifiers.new(name="Bevel", type='BEVEL')
    mod_bev.width = 0.05
    mod_bev.segments = 2
    
    hmat = bpy.data.materials.new("WeatheredWood")
    hmat.use_nodes = True
    hnt = hmat.node_tree
    hbs = next(n for n in hnt.nodes if n.type == 'BSDF_PRINCIPLED')
    hbs.inputs["Base Color"].default_value = (0.15, 0.1, 0.07, 1.0)
    hbs.inputs["Roughness"].default_value = 0.65
    hull.data.materials.append(hmat)
    hull.parent = root
    
    # Porthole windows with glowing warm light
    pmat = bpy.data.materials.new(
    "PortholeGlow")
    pmat.use_nodes = True
    pnt = pmat.node_tree
    pbs = next(n for n in pnt.nodes if n.type == 'BSDF_PRINCIPLED')
    pbs.inputs["Base Color"].default_value = (1.0, 0.85, 0.5, 1.0)
    pbs.inputs["Emission Color"].default_value = (1.0, 0.75, 0.4, 1.0)
    pbs.inputs["Emission Strength"].default_value = 6.0
    
    for i, offset_x in enumerate([-1.2, 0.0, 1.2]):
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.45, depth=0.2, location=(offset_x, -1.8, 1.5), rotation=(math.radians(90), 0, 0))
        win = bpy.context.active_object
        win.name = f"Porthole_{i}"
        win.data.materials.append(pmat)
        win.parent = root
        
        # Keyframe subtle rotation / pulsation
        win.rotation_euler[0] = math.radians(90)
        win.keyframe_insert(data_path="rotation_euler", frame=1)
        win.rotation_euler[0] = math.radians(95)
        win.keyframe_insert(data_path="rotation_euler", frame=24)
        win.rotation_euler[0] = math.radians(90)
        win.keyframe_insert(data_path="rotation_euler", frame=48)
        
    # Hanging menu board / props
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.5, 3.2))
    board = bpy.context.active_object
    board.name = "MenuBoard"
    board.scale = (1.8, 0.1, 0.8)
    bpy.context.view_layer.objects.active = board
    bmat = bpy.data.materials.new("MenuMat")
    bmat.use_nodes = True
    bnt = bmat.node_tree
    bbs = next(n for n in bnt.nodes if n.type == 'BSDF_PRINCIPLED')
    bbs.inputs["Base Color"].default_value = (0.2, 0.3, 0.25, 1.0)
    bbs.inputs["Roughness"].default_value = 0.4
    board.data.materials.append(bmat)
    board.parent = root
    
    board.location[2] = 3.2
    board.keyframe_insert(data_path="location", frame=1)
    board.location[2] = 3.3
    board.keyframe_insert(data_path="location", frame=24)
    board.location[2] = 3.2
    board.keyframe_insert(data_path="location", frame=48)
    
    return root
