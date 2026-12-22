import sys
import os

sys.path.insert(0, r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets')

import bpy
import _common_render as cu
import _external_adapters as ea
import fps_weapon_layering_trick as preset

def main():
    # シーンの完全リセット
    scene = cu.reset_scene()
    
    # 9:16縦動画の解像度・フレームレート・エンジンのセットアップ
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')
    
    # プリセットのビルド実行
    preset.build_preset(scene)
    
    # コンポジットブルームの追加
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=6.5)
    
    # 動画およびblendファイルの出力実行
    mp4_output = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\vkgHi-zRetg\repro_9x16.mp4"
    blend_output = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\vkgHi-zRetg\scene.blend"
    
    os.makedirs(os.path.dirname(mp4_output), exist_ok=True)
    os.makedirs(os.path.dirname(blend_output), exist_ok=True)
    
    cu.render_scene_video(scene, mp4_path=mp4_output, blend_path=blend_output)

if __name__ == '__main__':
    main()