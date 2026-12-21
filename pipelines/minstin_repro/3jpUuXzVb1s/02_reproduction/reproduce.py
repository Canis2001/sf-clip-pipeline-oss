import bpy
import sys
import os

# Setup paths
REPO_PATH = r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets'
sys.path.insert(0, REPO_PATH)

import _common_render as cu
import ai_mesh_optimization_bake as preset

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

    # 3. Lighting & World
    cu.set_world_gradient(
        scene, 
        bottom_color=(0.05, 0.05, 0.05, 1.0), 
        top_color=(0.1, 0.1, 0.15, 1.0), 
        strength=1.0
    )
    cu.add_three_point_lights(
        target=(0, 0, 1), 
        key_energy=1200, 
        fill_energy=400, 
        rim_energy=800, 
        key_color=(0.0, 1.0, 0.5, 1.0) # Accent color from JSON
    )

    # 4. Build Content
    root, objs = preset.build_preset(scene)

    # 5. Camera Setup
    cu.add_orbit_camera(
        scene, 
        target=(0, 0, 1), 
        radius=5.2, 
        height=2.0, 
        lens=45.0, 
        frames=48
    )

    # 6. Post-Processing
    cu.setup_compositor_bloom(scene, threshold=0.8, strength=0.4)

    # 7. Render Execution
    mp4_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\3jpUuXzVb1s\repro_9x16.mp4"
    blend_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\3jpUuXzVb1s\scene.blend"
    
    # Ensure directories exist
    os.makedirs(os.path.dirname(mp4_path), exist_ok=True)
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)

    cu.render_scene_video(
        scene, 
        mp4_path=mp4_path, 
        blend_path=blend_path
    )

if __name__ == "__main__":
    main()