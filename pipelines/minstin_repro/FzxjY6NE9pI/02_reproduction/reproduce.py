import sys
import os
import bpy

# Add paths to search for presets and common render modules
sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")
sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\pipelines\minstin_repro\FzxjY6NE9pI\02_reproduction")

import _common_render as cu
import _external_adapters as ea
import fluorescent_green_film_look as preset

def main():
    # 1. Reset scene safely exactly once
    scene = cu.reset_scene()

    # 2. Setup 9:16 vertical render parameters (1080x1920, 24fps, 48 frames, EEVEE)
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')

    # 3. Build preset content
    preset.build_preset(scene)

    # 4. Render final video and export blend file
    mp4_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\FzxjY6NE9pI\repro_9x16.mp4"
    blend_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\FzxjY6NE9pI\scene.blend"
    
    # Ensure directories exist
    os.makedirs(os.path.dirname(mp4_path), exist_ok=True)
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)

    cu.render_scene_video(scene, mp4_path=mp4_path, blend_path=blend_path)

if __name__ == "__main__":
    main()
