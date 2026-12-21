import sys
import os
import bpy

sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")
import _common_render as cu
import procedural_interior_asset_workflow as preset

def main():
    # Reset scene cleanly once
    scene = cu.reset_scene()

    # Setup 9:16 vertical render parameters (1080x1920, 24fps, 48 frames, EEVEE)
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')

    # Build preset geometry, lighting, and materials
    preset.build_preset(scene)

    # Add smooth orbital camera animation
    cu.add_orbit_camera(scene, target=(0, 1.5, 1.2), radius=4.8, height=2.2, lens=45.0, frames=48, start_angle_deg=-25, sweep_deg=45)

    # Render sequence and encode video
    mp4_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\WkjqsfQtZIk\repro_9x16.mp4"
    blend_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\WkjqsfQtZIk\scene.blend"

    os.makedirs(os.path.dirname(mp4_path), exist_ok=True)
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)

    cu.render_scene_video(scene, mp4_path=mp4_path, blend_path=blend_path)

if __name__ == "__main__":
    main()
