import sys
import os

sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")

import _common_render as cu
import _external_adapters as ea
import ragdoll_penetration_glitch_physics as preset

def main():
    scene = cu.reset_scene()
    preset.build_preset(scene)
    
    mp4_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\VFP_luQsYSk\repro_9x16.mp4"
    blend_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\VFP_luQsYSk\scene.blend"
    
    os.makedirs(os.path.dirname(mp4_path), exist_ok=True)
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)
    
    cu.render_scene_video(scene, mp4_path=mp4_path, blend_path=blend_path)

if __name__ == "__main__":
    main()
