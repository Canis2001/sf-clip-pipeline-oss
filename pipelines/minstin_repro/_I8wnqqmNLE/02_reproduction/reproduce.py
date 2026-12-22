import sys
import os

sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")

import _common_render as cu
import procedural_coastal_cliff_reconstruction as preset

def main():
    scene = cu.reset_scene()
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')
    preset.build_preset(scene)
    cu.render_scene_video(
        scene,
        mp4_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\_I8wnqqmNLE\repro_9x16.mp4",
        blend_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\_I8wnqqmNLE\scene.blend"
    )

if __name__ == "__main__":
    main()
