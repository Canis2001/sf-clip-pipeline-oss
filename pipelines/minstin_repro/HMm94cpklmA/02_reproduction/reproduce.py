import sys
import os

sys.path.insert(0, r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets')

import _common_render as cu
import _external_adapters as ea
import ai_video_generation_comparison as preset

def main():
    scene = cu.reset_scene()
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')
    preset.build_preset(scene)
    
    mp4_output = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\HMm94cpklmA\repro_9x16.mp4"
    blend_output = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\HMm94cpklmA\scene.blend"
    
    os.makedirs(os.path.dirname(mp4_output), exist_ok=True)
    os.makedirs(os.path.dirname(blend_output), exist_ok=True)
    
    cu.render_scene_video(scene, mp4_path=mp4_output, blend_path=blend_output)

if __name__ == '__main__':
    main()
