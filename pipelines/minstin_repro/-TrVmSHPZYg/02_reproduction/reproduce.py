import sys
import os

# プリセットパスの追加
sys.path.insert(0, r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets")

import _common_render as cu
import _external_adapters as ea
import marvelous_to_blender_cloth_workflow as preset

def main():
    # 1. シーンのリセット
    scene = cu.reset_scene()
    
    # 2. 9:16縦動画用レンダー設定 (EEVEE)
    cu.setup_render_9x16(
        scene,
        res_x=1080,
        res_y=1920,
        frames=48,
        fps=24,
        engine='BLENDER_EEVEE'
    )
    
    # 3. プリセットによる3Dシーン構築
    preset.build_preset(scene)
    
    # 4. 動画レンダリング実行
    mp4_out = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\-TrVmSHPZYg\repro_9x16.mp4"
    blend_out = r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\-TrVmSHPZYg\scene.blend"
    
    os.makedirs(os.path.dirname(mp4_out), exist_ok=True)
    os.makedirs(os.path.dirname(blend_out), exist_ok=True)
    
    cu.render_scene_video(scene, mp4_path=mp4_out, blend_path=blend_out)

if __name__ == "__main__":
    main()
