import sys

PRESETS_DIR = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets"
if PRESETS_DIR not in sys.path:
    sys.path.insert(0, PRESETS_DIR)

import _common_render as cu
import _external_adapters as ea
import fps_headshot_mechanics_breakdown as preset


def main():
    scene = cu.reset_scene()
    cu.setup_render_9x16(
        scene,
        res_x=1080,
        res_y=1920,
        frames=48,
        fps=24,
        engine="BLENDER_EEVEE",
    )
    preset.build_preset(scene)
    adapters = ea.get_default_adapters()
    adapters["lookdev"].apply_lookdev(scene, threshold=0.85, strength=0.35, exposure=0.1)
    cu.render_scene_video(
        scene,
        mp4_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\oq7_Dc-bEeY\repro_9x16.mp4",
        blend_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\oq7_Dc-bEeY\scene.blend",
    )


if __name__ == "__main__":
    main()
