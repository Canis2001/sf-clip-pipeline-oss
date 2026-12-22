import bpy
import math

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    # Clear default collection objects if any
    for obj in list(scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
        
    # Materials
    mat_road = bpy.data.materials.new(name="MatRoad")
    mat_road.use_nodes = True
    bsdf_road = mat_road.node_tree.nodes.get("Principled BSDF")
    if bsdf_road:
        bsdf_road.inputs["Base Color"].default_value = (0.05, 0.05, 0.06, 1.0)
        bsdf_road.inputs["Roughness"].default_value = 0.8
        
    mat_building = bpy.data.materials.new(name="MatBuilding")
    mat_building.use_nodes = True
    bsdf_bldg = mat_building.node_tree.nodes.get("Principled BSDF")
    if bsdf_bldg:
        bsdf_bldg.inputs["Base Color"].default_value = (0.1, 0.12, 0.18, 1.0)
        bsdf_bldg.inputs["Roughness"].default_value = 0.5
        bsdf_bldg.inputs["Metallic"].default_value = 0.2
        
    mat_car = bpy.data.materials.new(name="MatCar")
    mat_car.use_nodes = True
    bsdf_car = mat_car.node_tree.nodes.get("Principled BSDF")
    if bsdf_car:
        bsdf_car.inputs["Base Color"].default_value = (0.25, 0.78, 1.0, 1.0)
        bsdf_car.inputs["Roughness"].default_value = 0.3
        bsdf_car.inputs["Metallic"].default_value = 0.7
        
    mat_headlight = bpy.data.materials.new(name="MatHeadlight")
    mat_headlight.use_nodes = True
    nodes = mat_headlight.node_tree.nodes
    links = mat_headlight.node_tree.links
    nodes.clear()
    output = nodes.new(type='ShaderNodeOutputMaterial')
    emission = nodes.new(type='ShaderNodeEmission')
    emission.inputs["Color"].default_value = (1.0, 0.9, 0.7, 1.0)
    emission.inputs["Strength"].default_value = 15.0
    links.new(emission.outputs["Emission"], output.inputs["Surface"])

    # Ground / Road Grid
    bpy.ops.mesh.primitive_plane_add(size=20.0, location=(0, 0, 0))
    road = bpy.context.active_object
    road.name = "RoadGrid"
    road.data.materials.append(mat_road)
    
    # Buildings
    for x in [-4, 4]:
        for y in [-4, 4]:
            bpy.ops.mesh.primitive_cube_add(size=2.0, location=(x * 1.5, y * 1.5, 1.0))
            bldg = bpy.context.active_object
            bldg.scale = (1.0, 1.0, 3.0 + (x+y)%3)
            bldg.data.materials.append(mat_building)
            
    # Vehicle Pool (Clones representing memory pool repetition)
    cars = []
    for i in range(5):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-6.0 + i * 2.5, -1.0, 0.4))
        car = bpy.context.active_object
        car.name = f"PoolCar_{i}"
        car.scale = (1.2, 0.6, 0.4)
        car.data.materials.append(mat_car)
        cars.append(car)
        
    # Animation: Visibility and Position toggle simulating memory pooling
    for i, car in enumerate(cars):
        # Animate location to slide in
        car.location.x = -8.0 + (i * 2.2)
        car.keyframe_insert(data_path="location", frame=1)
        
        car.location.x = -2.0 + (i * 1.8)
        car.keyframe_insert(data_path="location", frame=24)
        
        car.location.x = 2.0 + (i * 1.8)
        car.keyframe_insert(data_path="location", frame=48)
        
        # Visibility animation
        if i > 2:
            car.hide_render = True
            car.keyframe_insert(data_path="hide_render", frame=1)
            car.hide_render = False
            car.keyframe_insert(data_path="hide_render", frame=25)

    return scene
