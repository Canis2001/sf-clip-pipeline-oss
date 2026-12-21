import sys
import os

# パス設定
sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")

import bpy
import _common_render as cu
import slime_soft_body_simulation as preset

def main():
    # シーンのリセットはここで1回だけ呼ぶ
    scene = cu.reset_scene()

    # 9:16縦動画用レンダリング設定
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')

    # プリセットの構築
    preset.build_preset(scene)

    # 出力パスの定義
    mp4_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\PTb6kZVbrCs\repro_9x16.mp4"
    blend_path = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\PTb6kZVbrCs\scene.blend"

    os.makedirs(os.path.dirname(mp4_path), exist_ok=True)
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)

    # レンダリング実行
    cu.render_scene_video(scene, mp4_path=mp4_path, blend_path=blend_path)

if __name__ == '__main__':
    main()
