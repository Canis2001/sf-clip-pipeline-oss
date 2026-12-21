import bpy
import sys
import os

# Define paths
SCRIPTS_DIR = r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets'
OUTPUT_MP4 = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\rVRQ7tnpFYU\repro_9x16.mp4"
OUTPUT_BLEND = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\rVRQ7tnpFYU\scene.blend"

# Import custom modules
sys.path.insert(0, SCRIPTS_DIR)
import _common_render as cu
import rough_to_refined_ai_workflow as preset

def main():
    # 1. Reset and Setup Scene
    scene = cu.reset_scene()
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')

    # 2. Lighting and World
    cu.set_world_gradient(
        scene, 
        bottom_color=(0.1, 0.1, 0.1, 1.0), 
        top_color=(0.2, 0.2, 0.2, 1.0), 
        strength=0.8
    )
    cu.add_three_point_lights(
        target=(0, 0, 1.5), 
        key_energy=1200, 
        fill_energy=400, 
        rim_energy=800,
        key_color=(1.0, 0.9, 0.8, 1.0),
        rim_color=(0.8, 0.9, 1.0, 1.0)
    )

    # 3. Build Subject
    drone_root = preset.build_preset(scene)

    # 4. Camera Setup
    cu.add_orbit_camera(
        scene, 
        target=(0, 0, 1.5), 
        radius=5.2, 
        height=2.0, 
        lens=45.0, 
        frames=48, 
        start_angle_deg=-30, 
        sweep_deg=50
    )

    # 5. Post-Processing
    cu.setup_compositor_bloom(scene, threshold=0.8, strength=0.4, size=8.0)

    # 6. Render
    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)
    os.makedirs(os.path.dirname(OUTPUT_BLEND), exist_ok=True)
    
    cu.render_scene_video(
        scene, 
        mp4_path=OUTPUT_MP4, 
        blend_path=OUTPUT_BLEND
    )

if __name__ == "__main__":
    main()