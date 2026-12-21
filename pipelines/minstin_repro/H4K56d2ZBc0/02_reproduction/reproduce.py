import bpy
import sys
import os

# Add script path for imports
repo_path = r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets'
if repo_path not in sys.path:
    sys.path.insert(0, repo_path)

import _common_render as cu
import ortho_tiling_texture_extraction as preset

def main():
    # 1. Reset and Setup Scene
    scene = cu.reset_scene()
    
    # 2. Setup Render Settings (9:16, 48 frames, EEVEE)
    cu.setup_render_9x16(
        scene, 
        res_x=1080, 
        res_y=1920, 
        frames=48, 
        fps=24, 
        engine='BLENDER_EEVEE'
    )

    # 3. Lighting and World
    cu.set_world_gradient(
        scene, 
        bottom_color=(0.1, 0.1, 0.1, 1.0), 
        top_color=(0.3, 0.3, 0.3, 1.0), 
        strength=1.0
    )
    cu.add_three_point_lights(
        target=(2, 0, 0), 
        key_energy=1500, 
        fill_energy=800, 
        rim_energy=1000
    )

    # 4. Build the Preset
    preset.build_preset(scene)

    # 5. Camera Setup (Orbiting the workflow)
    cu.add_orbit_camera(
        scene, 
        target=(2, 0, 0), 
        radius=8.0, 
        height=4.0, 
        lens=35.0, 
        frames=48, 
        start_angle_deg=-20, 
        sweep_deg=40
    )

    # 6. Compositing
    cu.setup_compositor_bloom(scene, threshold=0.8, strength=0.2)

    # 7. Render
    mp4_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\H4K56d2ZBc0\repro_9x16.mp4"
    blend_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\H4K56d2ZBc0\scene.blend"
    
    # Ensure directories exist
    os.makedirs(os.path.dirname(mp4_path), exist_ok=True)
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)

    cu.render_scene_video(scene, mp4_path=mp4_path, blend_path=blend_path)

if __name__ == "__main__":
    main()