import sys
sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")

import bpy
import _common_render as cu
import ai_enhanced_detail_workflow as preset

def main():
    # シーンのリセットと初期化（必ずmainの最初で1回だけ呼ぶ）
    scene = cu.reset_scene()

    # 9:16縦動画レンダー設定の適用
    cu.setup_render_9x16(
        scene,
        res_x=1080,
        res_y=1920,
        frames=48,
        fps=24,
        engine='BLENDER_EEVEE'
    )

    # プリセットのビルド（シーンを渡してオブジェクト等を構築）
    preset.build_preset(scene)

    # シーンのレンダリングおよび動画出力
    cu.render_scene_video(
        scene,
        mp4_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\xnghRBriDfQ\repro_9x16.mp4",
        blend_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\xnghRBriDfQ\scene.blend"
    )

if __name__ == "__main":
    main()
