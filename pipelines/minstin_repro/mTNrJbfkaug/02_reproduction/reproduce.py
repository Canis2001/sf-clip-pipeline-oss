import sys
import os
import bpy

sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")

import _common_render as cu
import _external_adapters as ea
import interior_mapping_procedural_windows as preset

def main():
    # Reset scene strictly once here
    scene = cu.reset_scene()
    
    # Setup 9:16 vertical video parameters (1080x1920, 24fps, 48 frames, EEVEE)
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')
    
    # Build preset geometry, materials and animations
    preset.build_preset(scene)
    
    # Apply lookdev adapter if needed
    adapters = ea.get_default_adapters()
    adapters["lookdev"].apply_lookdev(scene, threshold=0.85, strength=0.35, exposure=1.1)

    # Render sequence to MP4 and save blend file
    cu.render_scene_video(
        scene,
        mp4_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\mTNrJbfkaug\repro_9x16.mp4",
        blend_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\mTNrJbfkaug\scene.blend"
    )

if __name__ == "__main__":
    main()
