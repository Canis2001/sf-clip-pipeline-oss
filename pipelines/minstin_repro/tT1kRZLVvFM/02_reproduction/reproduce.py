import sys
sys.path.insert(0, r'C:\Users\Z4-U9\Shared\minstin_shorts_campaign\repo\scripts\blender_presets')

import _common_render as cu
import pre_fractured_mesh_swap_voronoi as preset

def main():
    # シーンのリセット
    scene = cu.reset_scene()
    
    # 9:16 縦動画用レンダリング設定 (1080x1920, 24fps, 48フレーム, EEVEE)
    cu.setup_render_9x16(scene, res_x=1080, res_y=1920, frames=48, fps=24, engine='BLENDER_EEVEE')
    
    # プリセットの構築
    preset.build_preset(scene)
    
    # カメラのオービット設定（美しい構図の維持）
    cu.add_orbit_camera(
        scene,
        target=(0, 0, 1.5),
        radius=5.2,
        height=2.0,
        lens=45.0,
        frames=48,
        start_angle_deg=-25,
        sweep_deg=35
    )

    # レンダリングおよび動画出力
    cu.render_scene_video(
        scene,
        mp4_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\tT1kRZLVvFM\repro_9x16.mp4",
        blend_path=r"C:\Users\Z4-U9\Shared\minstin_shorts_campaign\cache\tT1kRZLVvFM\scene.blend"
    )

if __name__ == '__main__':
    main()
