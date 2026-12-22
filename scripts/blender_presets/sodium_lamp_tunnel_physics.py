import bpy
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    cu.set_world_gradient(scene, bottom_color=(0.05, 0.03, 0.01, 1.0), top_color=(0.15, 0.08, 0.02, 1.0), strength=0.8)
    cu.setup_compositor_bloom(scene, threshold=0.8, strength=0.4, size=6.0)

    # Tunnel Arch creation using a simple curved profile or scaled cube array
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 0))
    tunnel_obj = bpy.context.active_object
    tunnel_obj.name = "TunnelSegment"
    tunnel_obj.scale = (3.0, 2.0, 3.0)
    cu.set_smooth_shading(tunnel_obj)

    # Modifiers
    bpy.context.view_layer.objects.active = tunnel_obj
    mod_array = tunnel_obj.modifiers.new(name="TunnelArray", type='ARRAY')
    mod_array.count = 16
    mod_array.relative_offset_displace = (0.0, 2.0, 0.0)

    mat_tunnel = cu.make_pbr_mat("TunnelMat", base_color=(0.12, 0.12, 0.12, 1.0), metallic=0.2, roughness=0.7)
    tunnel_obj.data.materials.append(mat_tunnel)

    # Vehicle object moving through the tunnel
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -10, -1.0))
    car_obj = bpy.context.active_object
    car_obj.name = "TestVehicle"
    car_obj.scale = (1.2, 2.5, 0.8)
    cu.set_smooth_shading(car_obj)

    mat_car = cu.make_pbr_mat("CarMat", base_color=(0.9, 0.1, 0.05, 1.0), metallic=0.1, roughness=0.3, emission=(1.0, 0.55, 0.0, 1.0), emission_strength=1.5)
    car_obj.data.materials.append(mat_car)

    # Animate car position
    car_obj.location = (0, -15, -1.0)
    car_obj.keyframe_insert(data_path="location", frame=1)
    car_obj.location = (0, 15, -1.0)
    car_obj.keyframe_insert(data_path="location", frame=48)

    # Sodium lamps along the ceiling
    for i in range(-6, 7):
        bpy.ops.object.light_add(type='POINT', location=(0, i * 4.0, 2.5))
        light = bpy.context.active_object
        light.data.color = (1.0, 0.53, 0.05)
        light.data.energy = 800.0

    cu.add_three_point_lights(target=(0, 0, 0), key_energy=600, fill_energy=200, rim_energy=400, key_color=(1.0, 0.6, 0.2, 1.0), fill_color=(0.2, 0.3, 0.5, 1.0), rim_color=(1.0, 0.8, 0.5, 1.0))
    cu.add_orbit_camera(scene, target=(0, 0, 0), radius=7.0, height=1.5, lens=50.0, frames=48, start_angle_deg=-20, sweep_deg=40)

    return tunnel_obj
