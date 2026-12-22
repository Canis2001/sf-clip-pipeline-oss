import sys
import os

sys.path.insert(0, r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets')

import _common_render as cu
import _external_adapters as ea
import hair_particle_vegetation_scatter as preset

def main():
    scene = cu.reset_scene()
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')
    
    # Build preset geometry, materials, animations
    preset.build_preset(scene)
    
    mp4_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\Xa7gLPx-00w\repro_9x16.mp4"
    blend_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\Xa7gLPx-00w\scene.blend"
    
    os.makedirs(os.path.dirname(mp4_path), exist_ok=True)
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)
    
    cu.render_scene_video(scene, mp4_path=mp4_path, blend_path=blend_path)

if __name__ == "__main__":
    main()
