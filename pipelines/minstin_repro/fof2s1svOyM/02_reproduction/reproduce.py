import sys
import os

sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")

import bpy
import _common_render as cu
import nautical_restaurant_interior as preset

def main():
    scene = cu.reset_scene()
    
    cu.setup_render_9x16(
        scene,
        res_x=1080,
        res_y=1920,
        frames=48,
        fps=24,
        engine='BLENDER_EEVEE'
    )
    
    cu.set_world_gradient(
        scene,
        bottom_color=(0.02, 0.03, 0.05, 1.0),
        top_color=(0.08, 0.14, 0.24, 1.0),
        strength=1.0
    )
    
    cu.add_three_point_lights(
        target=(0, 0, 1.2),
        key_energy=850,
        fill_energy=300,
        rim_energy=600,
        key_color=(0.3, 0.8, 1.0, 1.0),
        fill_color=(0.1, 0.3, 0.5, 1.0),
        rim_color=(0.8, 0.95, 1.0, 1.0),
        scale=2.0
    )
    
    cu.add_orbit_camera(
        scene,
        target=(0, 0, 1.2),
        radius=5.2,
        height=2.0,
        lens=45.0,
        frames=48,
        start_angle_deg=-30,
        sweep_deg=45
    )
    
    preset.build_preset(scene)
    
    cu.setup_compositor_bloom(
        scene,
        threshold=0.85,
        strength=0.4,
        size=6.0
    )
    
    mp4_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\fof2s1svOyM\repro_9x16.mp4"
    blend_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\fof2s1svOyM\scene.blend"
    
    os.makedirs(os.path.dirname(mp4_path), exist_ok=True)
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)
    
    cu.render_scene_video(
        scene,
        mp4_path=mp4_path,
        blend_path=blend_path
    )

if __name__ == "__main__":
    main()
