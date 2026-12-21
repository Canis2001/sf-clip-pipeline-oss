import sys, os

preset_dir = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets"
if preset_dir not in sys.path:
    sys.path.insert(0, preset_dir)

import _common_render as cu
import _external_adapters as ea
import lattice_deformation_workflow as preset

def main():
    scene = cu.reset_scene()
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')

    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.08, 0.14, 0.24, 1.0), strength=1.2)
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.4, size=6.0)
    cu.add_three_point_lights(target=(0, 0, 1.35), key_energy=950, fill_energy=400, rim_energy=700, key_color=(1.0, 0.95, 0.9, 1.0), fill_color=(0.7, 0.85, 1.0, 1.0), rim_color=(0.25, 0.78, 1.0, 1.0), scale=2.5)
    cu.add_orbit_camera(scene, target=(0, 0, 1.35), radius=5.2, height=2.0, lens=45.0, frames=48, start_angle_deg=-25, sweep_deg=45)

    preset.build_preset(scene=scene, frames=48, bend_amount=0.85)

    mp4_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\s73bUXjtLOY\repro_9x16.mp4"
    blend_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\s73bUXjtLOY\scene.blend"
    cu.render_scene_video(scene, mp4_path=mp4_path, blend_path=blend_path)

if __name__ == "__main__":
    main()
