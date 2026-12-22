import sys
import os

# Ensure preset path is accessible
sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")

import bpy
import _common_render as cu
import _external_adapters as ea
import camera_relative_rain_volume as preset

def main():
    # 1. Reset scene cleanly
    scene = cu.reset_scene()

    # 2. Setup 9:16 vertical render parameters (1080x1920, 24fps, 48 frames, EEVEE)
    cu.setup_render_9x16(
        scene,
        res_x=1080,
        res_y=1920,
        frames=48,
        fps=24,
        engine='BLENDER_EEVEE'
    )

    # 3. Build preset elements
    preset.build_preset(scene)

    # 4. Add orbit camera with smooth sweep
    cu.add_orbit_camera(
        scene,
        target=(0, 0, 1.0),
        radius=5.2,
        height=2.2,
        lens=45.0,
        frames=48,
        start_angle_deg=-25,
        sweep_deg=45
    )

    # 5. Render final video and save blend cache
    mp4_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\uaLss177zDk\repro_9x16.mp4"
    blend_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\uaLss177zDk\scene.blend"
    
    os.makedirs(os.path.dirname(mp4_path), exist_ok=True)
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)

    cu.render_scene_video(scene, mp4_path=mp4_path, blend_path=blend_path)

if __name__ == "__main__":
    main()
