import bpy
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # 背景グラデーションの設定
    cu.set_world_gradient(
        scene,
        bottom_color=(0.02, 0.03, 0.05, 1.0),
        top_color=(0.08, 0.14, 0.24, 1.0),
        strength=1.2
    )

    # メインのターゲットオブジェクト（キメラ風メカドロイドの中央ボディ）を作成
    bpy.ops.mesh.primitive_ico_sphere_add(radius=1.2, subdivisions=3, location=(0, 0, 1.2))
    core_obj = bpy.context.active_object
    core_obj.name = "MechCore"
    cu.set_smooth_shading(core_obj)

    # ディスプレイスメントモディファイアの追加（AttributeErrorを防ぐため正しいAPIを使用）
    disp_mod = core_obj.modifiers.new(name="DisplaceNoise", type='DISPLACE')
    tex_disp = bpy.data.textures.new(name="DispNoiseTex", type='NOISE')
    tex_disp.noise_scale = 0.5
    tex_disp.noise_depth = 3
    disp_mod.texture = tex_disp
    disp_mod.strength = 0.25

    # マテリアル設定（PBR）
    mat_core = cu.make_pbr_mat(
        name="MechCoreMat",
        base_color=(0.25, 0.78, 1.0, 1.0),
        metallic=0.85,
        roughness=0.2,
        emission_color=(0.0, 0.5, 1.0, 1.0),
        emission_strength=2.5,
        coat_weight=0.5
    )
    core_obj.data.materials.append(mat_core)

    # 周囲のジェネラティブな幾何学石柱群（外殻パーツ）の生成
    for i in range(6):
        angle = i * (3.14159 / 3.0)
        import math
        x = math.cos(angle) * 2.2
        y = math.sin(angle) * 2.2
        bpy.ops.mesh.primitive_cube_add(size=0.8, location=(x, y, 1.0))
        pillar = bpy.context.active_object
        pillar.name = f"TechPillar_{i}"
        cu.set_smooth_shading(pillar)

        # 回転アニメーション（キーフレーム）
        pillar.rotation_euler = (0, 0, angle)
        pillar.keyframe_insert(data_path="rotation_euler", frame=1)
        pillar.rotation_euler = (0.5, 0.5, angle + 3.14159)
        pillar.keyframe_insert(data_path="rotation_euler", frame=48)

        mat_pillar = cu.make_triplanar_noise_mat(
            name=f"PillarMat_{i}",
            color_a=(0.05, 0.08, 0.12, 1.0),
            color_b=(0.15, 0.25, 0.4, 1.0),
            scale=4.0,
            metallic=0.6,
            rough_min=0.3,
            rough_max=0.7,
            bump_strength=0.2
        )
        pillar.data.materials.append(mat_pillar)

    # 三点照明の配置
    cu.add_three_point_lights(
        target=(0, 0, 1.2),
        key_energy=900,
        fill_energy=400,
        rim_energy=700,
        key_color=(1.0, 0.95, 0.9, 1.0),
        fill_color=(0.5, 0.8, 1.0, 1.0),
        rim_color=(0.2, 0.6, 1.0, 1.0),
        scale=2.0
    )

    # オービットカメラの設定
    cu.add_orbit_camera(
        scene,
        target=(0, 0, 1.2),
        radius=5.2,
        height=2.0,
        lens=45.0,
        frames=48,
        start_angle_deg=-30,
        sweep_deg=60
    )

    # ブルーム効果を含むコンポジターの設定
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.4, size=8.0)
