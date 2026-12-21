import bpy
import sys
import os

# Setup paths
REPO_PATH = r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets'
sys.path.insert(0, REPO_PATH)

import _common_render as cu
import ai_kitbash_procedural_behemoth as preset

def main():
    # 1. Scene Initialization
    scene = cu.reset_scene()
    
    # 2. Render Settings (9:16 Vertical)
    cu.setup_render_9x16(
        scene, 
        res_x=1080, 
        res_y=1920, 
        frames=48, 
        fps=24, 
        engine='BLENDER_EEVEE'
    )

    # 3. Build Content
    # World Lighting (Atmospheric Fog feel)
    cu.set_world_gradient(
        scene, 
        bottom_color=(0.05, 0.05, 0.07, 1.0), 
        top_color=(0.15, 0.2, 0.25, 1.0), 
        strength=0.5
    )
    
    # Build the Behemoth
    behemoth_core = preset.build_preset(scene)
    
    # 4. Lighting & Camera
    cu.add_three_point_lights(
        target=behemoth_core.location, 
        key_energy=2000, 
        fill_energy=800, 
        rim_energy=1500,
        key_color=(1.0, 0.8, 0.6, 1.0),
        rim_color=(0.4, 0.6, 1.0, 1.0)
    )
    
    # Low-angle tracking shot for 'Gigantism'
    cu.add_orbit_camera(
        scene, 
        target=(0, 0, 2.0), 
        radius=12.0, 
        height=1.2, 
        lens=24.0, 
        frames=48, 
        start_angle_deg=-15, 
        sweep_deg=30
    )

    # 5. Post Processing
    cu.setup_compositor_bloom(scene, threshold=0.8, strength=0.4)

    # 6. Render
    mp4_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\YDQCNDt8JKs\repro_9x16.mp4"
    blend_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\YDQCNDt8JKs\scene.blend"
    
    os.makedirs(os.path.dirname(mp4_path), exist_ok=True)
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)

    cu.render_scene_video(scene, mp4_path=mp4_path, blend_path=blend_path)

if __name__ == "__main__":
    main()