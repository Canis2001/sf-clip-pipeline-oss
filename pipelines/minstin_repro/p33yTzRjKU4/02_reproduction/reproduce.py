import sys
sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")

import bpy
import _common_render as cu
import _external_adapters as ea
import procedural_arcade_street as preset

def main():
    scene = cu.reset_scene()
    
    # Setup 9:16 vertical render settings (EEVEE)
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')
    
    # World lighting & Background gradient
    cu.set_world_gradient(scene, bottom_color=(0.15, 0.15, 0.18, 1.0), top_color=(0.4, 0.5, 0.65, 1.0), strength=1.2)
    
    # Three point lighting setup
    cu.add_three_point_lights(
        target=(0.0, 12.0, 2.0),
        key_energy=900,
        fill_energy=350,
        rim_energy=650,
        key_color=(1.0, 0.9, 0.8, 1.0),
        fill_color=(0.5, 0.7, 1.0, 1.0),
        rim_color=(1.0, 0.5, 0.2, 1.0),
        scale=1.5
    )
    
    # Build arcade street preset
    preset.build_preset(scene, bay_count=10)
    
    # Setup smooth camera track moving forward down the arcade center axis
    cam_data = bpy.data.cameras.new(name="TrackingCamera")
    cam_data.lens = 32.0
    cam_obj = bpy.data.objects.new(name="TrackingCameraObj", object_data=cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    
    # Keyframe camera dolly-in along Y axis
    cam_obj.location = (0.0, -2.0, 1.7)
    cam_obj.rotation_euler = (math.radians(90), 0.0, 0.0)
    cam_obj.keyframe_insert(data_path="location", frame=1)
    cam_obj.keyframe_insert(data_path="rotation_euler", frame=1)
    
    cam_obj.location = (0.0, 16.0, 1.7)
    cam_obj.rotation_euler = (math.radians(90), 0.0, 0.0)
    cam_obj.keyframe_insert(data_path="location", frame=48)
    cam_obj.keyframe_insert(data_path="rotation_euler", frame=48)
    
    # Setup Bloom / Glow via Compositor
    cu.setup_compositor_bloom(scene, threshold=0.8, strength=0.4, size=8.0)
    
    # Render MP4 video & save blend cache
    cu.render_scene_video(
        scene,
        mp4_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\p33yTzRjKU4\repro_9x16.mp4",
        blend_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\p33yTzRjKU4\scene.blend"
    )

if __name__ == "__main__":
    import math
    main()
