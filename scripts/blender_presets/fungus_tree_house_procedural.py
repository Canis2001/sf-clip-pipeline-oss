import bpy
import math

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    root = bpy.data.objects.new("FungusTreeHouseRoot", None)
    scene.collection.objects.link(root)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=3.8, location=(0, 0, -3.2))
    mound = bpy.context.active_object
    mound.scale = (1.3, 1.3, 0.85)
    bpy.ops.object.shade_smooth()
    mmat = bpy.data.materials.new("MossyGroundMat")
    mmat.use_nodes = True
    mbs = next(n for n in mmat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    mbs.inputs["Base Color"].default_value = (0.05, 0.18, 0.08, 1.0)
    mbs.inputs["Roughness"].default_value = 0.85
    mound.data.materials.append(mmat)
    mound.parent = root

    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.9, depth=2.2, location=(0, 0, 1.1))
    stem = bpy.context.active_object
    stem.name = "TreeHouseStem"
    bpy.ops.object.shade_smooth()
    smat = bpy.data.materials.new("StemMat")
    smat.use_nodes = True
    sbs = next(n for n in smat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    sbs.inputs["Base Color"].default_value = (0.75, 0.65, 0.5, 1.0)
    sbs.inputs["Roughness"].default_value = 0.7
    stem.data.materials.append(smat)
    stem.parent = root

    bpy.ops.mesh.primitive_uv_sphere_add(segments=36, ring_count=20, radius=1.8, location=(0, 0, 2.3))
    cap = bpy.context.active_object
    cap.name = "FungusCap"
    cap.scale = (1.15, 1.15, 0.7)
    bpy.ops.object.transform_apply(scale=True)
    bpy.ops.object.shade_smooth()

    cmat = bpy.data.materials.new("FungusCapMat")
    cmat.use_nodes = True
    nt = cmat.node_tree
    cbs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 4.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.2
    ramp.color_ramp.elements[0].color = (0.95, 0.9, 0.8, 1.0)
    ramp.color_ramp.elements[1].position = 0.28
    ramp.color_ramp.elements[1].color = (0.85, 0.35, 0.15, 1.0)
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], cbs.inputs["Base Color"])
    cbs.inputs["Roughness"].default_value = 0.35
    cap.data.materials.append(cmat)
    cap.parent = root

    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.3, depth=0.2, location=(0.5, -0.8, 1.4), rotation=(math.radians(90), 0, math.radians(-30)))
    win = bpy.context.active_object
    wmat = bpy.data.materials.new("WindowGlowMat")
    wmat.use_nodes = True
    wbs = next(n for n in wmat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    wbs.inputs["Base Color"].default_value = (1.0, 0.7, 0.2, 1.0)
    wbs.inputs["Emission Color"].default_value = (1.0, 0.6, 0.1, 1.0)
    wbs.inputs["Emission Strength"].default_value = 5.0
    win.data.materials.append(wmat)
    win.parent = root

    for i in range(4):
        angle = i * (math.pi / 2)
        x = math.cos(angle) * 0.45
        y = math.sin(angle) * 0.45
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.08, depth=1.5, location=(x, y, -0.2))
        pillar = bpy.context.active_object
        pillar.parent = root

    return root
