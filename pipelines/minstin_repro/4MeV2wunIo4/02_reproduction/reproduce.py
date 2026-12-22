import sys
import os
import bpy

# プリセットディレクトリへのパス追加
sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")

import _common_render as cu
import ai_mocap_dance_pipeline as preset

def main():
    # シーンのクリーンリセット（reproduce.pyの先頭で1回のみ呼び出し）
    scene = cu.reset_scene()
    
    # 9:16縦動画解像度・フレームレート設定 (1080x1920, 24fps, 48フレーム, BLENDER_EEVEE)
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
    
    # レンダリング＆ビデオ出力の実行
    cu.render_scene_video(
        scene,
        mp4_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\4MeV2wunIo4\repro_9x16.mp4",
        blend_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\4MeV2wunIo4\scene.blend"
    )

if __name__ == "__main__":
    main()
