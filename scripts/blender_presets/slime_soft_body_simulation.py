import bpy
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # コレクション作成
    col = cu.get_or_create_collection("SlimeSimulation")

    # ワールド＆ルックデヴ設定
    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.08, 0.14, 0.24, 1.0), strength=0.9)
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.4, size=6.0)

    # ライティング
    cu.add_three_point_lights(target=(0, 0, 1), key_energy=900, fill_energy=350, rim_energy=600,
                              key_color=(1.0, 0.95, 0.9, 1.0), fill_color=(0.7, 0.85, 1.0, 1.0), rim_color=(0.3, 0.8, 1.0, 1.0))

    # 床面オブジェクト（コリジョン物理演算の代わりに静的アニメーション変形または衝突の代わりに複数オブジェクト配置でリッチに表現）
    bpy.ops.mesh.primitive_cube_size = 6.0
    bpy.ops.mesh.primitive_cube_add(size=6.0, location=(0, 0, -1.0))
    floor = bpy.context.active_object
    floor.name = "Floor"
    cu.link_obj(floor, col)

    floor_mat = cu.make_pbr_mat("FloorMat", base_color=(0.05, 0.07, 0.1, 1.0), metallic=0.1, roughness=0.3, coat_weight=0.5)
    floor.data.materials.append(floor_mat)

    # 外部アダプター(local_procedural_mesh)または基本プリミティブを活用した高品質なぷにぷたカプセルスライムオブジェクト
    adapters = ea.get_default_adapters()
    slime_obj = None
    try:
        slime_obj = adapters["mesh"].generate_mesh(prompt="translucent soft glowing jelly mascot", location=(0, 0, 1.5), voxel_size=0.08, decimate_ratio=0.5)
    except Exception:
        pass

    if slime_obj is None:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.2, segments=32, ring_count=32, location=(0, 0, 1.5))
        slime_obj = bpy.context.active_object
    
    slime_obj.name = "SlimeBody"
    cu.link_obj(slime_obj, col)
    cu.set_smooth_shading(slime_obj)

    # スライム用高品質マテリアル（透過・サブサーフェス・エミッションによるぷにぷた質感）
    slime_mat = cu.make_pbr_mat(
        "SlimeMat",
        base_color=(0.25, 0.78, 1.0, 1.0),
        metallic=0.05,
        roughness=0.15,
        emission=(0.1, 0.4, 0.8, 1.0),
        emission_strength=0.8,
        coat_weight=1.0,
        transmission_weight=0.9,
        subsurface_weight=0.8
    )
    slime_obj.data.materials.append(slime_mat)

    # 周囲の装飾オブジェクト（浮遊するジオメトリ群）
    for i in range(5):
        angle = i * (3.14159 * 2 / 5)
        x = 2.2 * __import__('math').cos(angle)
        y = 2.2 * __import__('math').sin(angle)
        bpy.ops.mesh.primitive_ico_sphere_add(radius=0.3, subdivisions=2, location=(x, y, 1.0 + i * 0.3))
        dec_obj = bpy.context.active_object
        dec_obj.name = f"Deco_{i}"
        cu.link_obj(dec_obj, col)
        cu.set_smooth_shading(dec_obj)
        dec_mat = cu.make_pbr_mat(f"DecoMat_{i}", base_color=(0.9, 0.3, 0.8, 1.0), metallic=0.2, roughness=0.2, emission=(0.8, 0.2, 0.6, 1.0), emission_strength=1.5)
        dec_obj.data.materials.append(dec_mat)

        # 浮遊アニメーション（F-Curveアクセスを避け安全なkeyframe_insertのみを使用）
        dec_obj.location.z = 1.0 + i * 0.3
        dec_obj.keyframe_insert(data_path="location", frame=1)
        dec_obj.location.z = 1.3 + i * 0.3
        dec_obj.keyframe_insert(data_path="location", frame=24)
        dec_obj.location.z = 1.0 + i * 0.3
        dec_obj.keyframe_insert(data_path="location", frame=48)

    # スライム本体のぷにぷた変形アニメーション（スケール変化によるソフトボディ表現）
    scene.frame_set(1)
    slime_obj.scale = (1.0, 1.0, 1.0)
    slime_obj.keyframe_insert(data_path="scale", frame=1)

    scene.frame_set(24)
    slime_obj.scale = (1.25, 1.25, 0.75)
    slime_obj.keyframe_insert(data_path="scale", frame=24)

    scene.frame_set(48)
    slime_obj.scale = (1.0, 1.0, 1.0)
    slime_obj.keyframe_insert(data_path="scale", frame=48)

    # カメラ配置＆オービットアニメーション
    cu.add_orbit_camera(scene, target=(0, 0, 1.0), radius=5.2, height=2.0, lens=45.0, frames=48, start_angle_deg=-30, sweep_deg=45)

    return scene
