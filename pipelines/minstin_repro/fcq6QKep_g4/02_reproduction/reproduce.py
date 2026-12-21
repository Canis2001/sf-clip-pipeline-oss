import sys
import os

# Add preset directory to path
sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")

import _common_render as cu
import _external_adapters as ea
import cloth_sim_cable_physics as preset

def main():
    # Reset scene cleanly
    scene = cu.reset_scene()
    
    # Setup 9:16 vertical video parameters for EEVEE
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')
    
    # Build the preset content
    preset.build_preset(scene)
    
    # Render out final video and save blend cache
    mp4_out = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\fcq6QKep_g4\repro_9x16.mp4"
    blend_out = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\fcq6QKep_g4\scene.blend"
    
    os.makedirs(os.path.dirname(mp4_out), exist_ok=True)
    os.makedirs(os.path.dirname(blend_out), exist_ok=True)
    
    cu.render_scene_video(scene, mp4_path=mp4_out, blend_path=blend_out)

if __name__ == "__main__":
    main()
