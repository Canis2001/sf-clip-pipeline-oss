import sys
import os

# Ensure preset path is accessible
sys.path.insert(0, r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets')

import bpy
import _common_render as cu
import raycast_suspension_glitch_physics as preset

def main():
    # Reset scene once as required
    scene = cu.reset_scene()
    
    # Setup 9:16 vertical video render settings
    cu.setup_render_9x16(
        scene,
        res_x=1080,
        res_y=1920,
        frames=48,
        fps=24,
        engine='BLENDER_EEVEE'
    )
    
    # Build preset content
    preset.build_preset(scene)
    
    # Render and output video
    cu.render_scene_video(
        scene,
        mp4_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\nfqz2lseckk\repro_9x16.mp4",
        blend_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\nfqz2lseckk\scene.blend"
    )

if __name__ == '__main__':
    main()
