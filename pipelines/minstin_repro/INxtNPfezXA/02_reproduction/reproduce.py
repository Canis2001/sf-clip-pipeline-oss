import sys
import os
import bpy

sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")

import _common_render as cu
import _external_adapters as ea
import arch_and_nature_scenography as preset

def main():
    scene = cu.reset_scene()
    
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')
    
    cu.set_world_gradient(scene, bottom_color=(0.05, 0.08, 0.06, 1.0), top_color=(0.15, 0.25, 0.35, 1.0), strength=1.2)
    
    cu.add_three_point_lights(target=(0, 2.0, 2.0), key_energy=900, fill_energy=300, rim_energy=600,
                              key_color=(1.0, 0.9, 0.8, 1.0), fill_color=(0.4, 0.6, 0.8, 1.0), rim_color=(0.8, 0.6, 0.3, 1.0), scale=2.0)
                              
    cu.add_orbit_camera(scene, target=(0, 2.0, 2.0), radius=5.2, height=2.0, lens=45.0, frames=48, start_angle_deg=-30, sweep_deg=50)
    
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=6.5)
    
    preset.build_preset(scene)
    
    adapters = ea.get_default_adapters()
    adapters["lookdev"].apply_lookdev(scene, threshold=0.9, strength=0.3, exposure=1.1)
    
    mp4_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\INxtNPfezXA\repro_9x16.mp4"
    blend_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\INxtNPfezXA\scene.blend"
    
    os.makedirs(os.path.dirname(mp4_path), exist_ok=True)
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)
    
    cu.render_scene_video(scene, mp4_path=mp4_path, blend_path=blend_path)

if __name__ == "__main__":
    main()
