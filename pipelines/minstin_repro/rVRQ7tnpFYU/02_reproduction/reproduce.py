import bpy
import sys
import os

# Add script path to sys.path
scripts_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets"
if scripts_path not in sys.path:
    sys.path.insert(0, scripts_path)

import _common_render as cu
import rough_to_refined_ai_workflow as preset

def main():
    # 1. Reset and Setup Scene
    scene = cu.reset_scene()
    
    # 2. Setup Render Settings (9:16, 1080x1920, 48 frames, EEVEE)
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')
    
    # 3. Lighting and World
    cu.set_world_gradient(
        scene, 
        bottom_color=(0.05, 0.05, 0.05, 1.0), 
        top_color=(0.15, 0.15, 0.15, 1.0), 
        strength=0.8
    )
    
    cu.add_three_point_lights(
        target=(0, 0, 1), 
        key_energy=1200, 
        fill_energy=400, 
        rim_energy=800, 
        key_color=(1.0, 0.9, 0.8, 1.0), 
        fill_color=(0.8, 0.9, 1.0, 1.0), 
        rim_color=(1.0, 0.4, 0.0, 1.0)
    )
    
    # 4. Build Preset Content
    preset.build_preset(scene)
    
    # 5. Camera Setup
    cu.add_orbit_camera(
        scene, 
        target=(0, 0, 1), 
        radius=5.2, 
        height=2.0, 
        lens=45.0, 
        frames=48, 
        start_angle_deg=-30, 
        sweep_deg=50
    )
    
    # 6. Compositor Lookdev
    cu.setup_compositor_bloom(scene, threshold=0.8, strength=0.4, size=8.0)
    
    # 7. Render Video
    mp4_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\rVRQ7tnpFYU\repro_9x16.mp4"
    blend_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\rVRQ7tnpFYU\scene.blend"
    
    # Ensure directories exist
    os.makedirs(os.path.dirname(mp4_path), exist_ok=True)
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)
    
    cu.render_scene_video(scene, mp4_path=mp4_path, blend_path=blend_path)

if __name__ == "__main__":
    main()