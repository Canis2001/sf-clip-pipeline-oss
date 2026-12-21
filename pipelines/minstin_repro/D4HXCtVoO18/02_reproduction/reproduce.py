import sys
sys.path.insert(0, r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets')

import bpy
import _common_render as cu
import procedural_lod_occlusion_culling as preset

def main():
    # シーンのリセット
    scene = cu.reset_scene()

    # 9:16レンダー設定 (1080x1920, 24fps, 48フレーム, EEVEE)
    cu.setup_render_9x16(
        scene,
        res_x=1080,
        res_y=1920,
        frames=48,
        fps=24,
        engine='BLENDER_EEVEE'
    )

    # プリセットのビルドを実行
    preset.build_preset(scene)

    # レンダリングおよび動画出力
    cu.render_scene_video(
        scene,
        mp4_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\D4HXCtVoO18\repro_9x16.mp4",
        blend_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\D4HXCtVoO18\scene.blend"
    )

if __name__ == '__main__':
    main()
