import sys
sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")

import bpy
import _common_render as cu
import _external_adapters as ea
import procedural_urban_alley as preset

def main():
    scene = cu.reset_scene()
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')
    
    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.08, 0.14, 0.24, 1.0), strength=0.9)
    cu.setup_compositor_bloom(scene, threshold=0.9, strength=0.3, size=7.0)
    
    cu.add_three_point_lights(
        target=(0, 10, 1.5),
        key_energy=750,
        fill_energy=250,
        rim_energy=520,
        key_color=(0.25, 0.78, 1.0, 1.0),
        fill_color=(1.0, 0.72, 0.18, 1.0),
        rim_color=(1.0, 0.22, 0.35, 1.0),
        scale=1.5
    )
    
    cu.add_orbit_camera(
        scene,
        target=(0, 8.0, 1.5),
        radius=5.2,
        height=2.0,
        lens=45.0,
        frames=48,
        start_angle_deg=-30,
        sweep_deg=50
    )
    
    preset.build_preset(scene)
    
    adapters = ea.get_default_adapters()
    adapters["lookdev"].apply_lookdev(scene, threshold=0.9, strength=0.3, exposure=1.1)
    
    cu.render_scene_video(
        scene,
        mp4_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\oklJRV037Mg\repro_9x16.mp4",
        blend_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\oklJRV037Mg\scene.blend"
    )

if __name__ == "__main__":
    main()
