import bpy
import sys
import os

# Define paths
REPO_PATH = r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets'
OUTPUT_MP4 = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\SU6unEC7mSw\repro_9x16.mp4"
OUTPUT_BLEND = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\SU6unEC7mSw\scene.blend"

# Import custom modules
sys.path.insert(0, REPO_PATH)
import _common_render as cu
import ai_assisted_proxy_workflow as preset

def main():
    # 1. Reset and Setup Scene
    scene = cu.reset_scene()
    
    # 2. Setup Render Settings (9:16, 48 frames, 24fps, EEVEE)
    cu.setup_render_9x16(
        scene, 
        res_x=1080, 
        res_y=1920, 
        frames=48, 
        fps=24, 
        engine='BLENDER_EEVEE'
    )

    # 3. Build the Preset (AI Proxy Workflow)
    preset.build_preset(scene)

    # 4. Setup Compositor (Bloom/Glow for AI effect simulation)
    cu.setup_compositor_bloom(scene, threshold=0.8, strength=0.5, size=10.0)

    # 5. Render Video
    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)
    os.makedirs(os.path.dirname(OUTPUT_BLEND), exist_ok=True)
    
    cu.render_scene_video(
        scene, 
        mp4_path=OUTPUT_MP4, 
        blend_path=OUTPUT_BLEND
    )

if __name__ == "__main__":
    main()