import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    # カラーパレットの定義
    bg_bottom = (0.02, 0.03, 0.05, 1.0)
    bg_top = (0.08, 0.14, 0.24, 1.0)
    accent_color = (0.25, 0.78, 1.0, 1.0)
    metal_color = (0.15, 0.18, 0.22, 1.0)
    
    # ワールドグラデーションの設定
    cu.set_world_gradient(scene, bottom_color=bg_bottom, top_color=bg_top, strength=1.2)
    
    # コンポジターのブルーム設定（Blender 5.3対応）
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.4, size=8.0)
    
    # 3点スタジオライティング＋補助ライト
    cu.add_three_point_lights(
        target=(0, 0, 1.0),
        key_energy=900,
        fill_energy=350,
        rim_energy=700,
        key_color=(0.9, 0.95, 1.0, 1.0),
        fill_color=(0.2, 0.4, 0.8, 1.0),
        rim_color=(0.25, 0.78, 1.0, 1.0),
        scale=1.5
    )
    
    # オービットカメラの設定
    cu.add_orbit_camera(
        scene,
        target=(0, 0, 1.0),
        radius=5.2,
        height=2.0,
        lens=45.0,
        frames=48,
        start_angle_deg=-30,
        sweep_deg=60
    )
    
    # 外部アダプタ（mesh生成）の活用
    adapters = ea.get_default_adapters()
    
    # ステージフロアの作成
    bpy.ops.mesh.primitive_grid_size = 1.0
    bpy.ops.mesh.primitive_plane_add(size=12.0, location=(0, 0, 0))
    floor_obj = bpy.context.active_object
    floor_obj.name = "Cyber_Stage_Floor"
    cu.set_smooth_shading(floor_obj)
    floor_mat = cu.make_triplanar_noise_mat(
        name="FloorMat",
        color_a=(0.01, 0.01, 0.02, 1.0),
        color_b=(0.05, 0.08, 0.15, 1.0),
        scale=4.0,
        metallic=0.8,
        rough_min=0.15,
        rough_max=0.4,
        bump_strength=0.3
    )
    floor_obj.data.materials.append(floor_mat)
    
    # アバター（オリジナルサイバーパンク・ロボットキャラクター）の構築
    # 1. ボディ（中心の幾何学柱）
    bpy.ops.mesh.primitive_cylinder_add(radius=0.4, depth=1.6, location=(0, 0, 1.0))
    body_obj = bpy.context.active_object
    body_obj.name = "Cyber_Avatar_Body"
    cu.set_smooth_shading(body_obj)
    body_mat = cu.make_pbr_mat(
        name="BodyMat",
        base_color=metal_color,
        metallic=0.9,
        roughness=0.25,
        emission=accent_color[:3],
        emission_strength=1.5,
        coat_weight=0.5
    )
    body_obj.data.materials.append(body_mat)
    
    # 2. ヘッド（幾何学ヘルメット・ICOスフィア）
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.35, location=(0, 0, 2.0))
    head_obj = bpy.context.active_object
    head_obj.name = "Cyber_Avatar_Head"
    cu.set_smooth_shading(head_obj)
    head_mat = cu.make_pbr_mat(
        name="HeadMat",
        base_color=(0.05, 0.05, 0.08, 1.0),
        metallic=0.95,
        roughness=0.15,
        emission=accent_color[:3],
        emission_strength=3.0,
        transmission_weight=0.2
    )
    head_obj.data.materials.append(head_mat)
    
    # 3. 周囲のモジュール式リング（回転アニメーション付き）
    bpy.ops.mesh.primitive_torus_add(major_radius=0.9, minor_radius=0.06, location=(0, 0, 1.2))
    ring_obj = bpy.context.active_object
    ring_obj.name = "Cyber_Avatar_Ring"
    cu.set_smooth_shading(ring_obj)
    ring_mat = cu.make_pbr_mat(
        name="RingMat",
        base_color=accent_color,
        metallic=1.0,
        roughness=0.1,
        emission=accent_color[:3],
        emission_strength=4.0
    )
    ring_obj.data.materials.append(ring_mat)
    
    # アニメーション設定（Blender 5.x Slotted Actions対応：素の keyframe_insert のみ使用）
    for f in range(1, 49, 12):
        scene.frame_set(f)
        progress = (f - 1) / 47.0
        
        # ボディの回転・上下動アニメーション
        body_obj.location.z = 1.0 + math.sin(progress * math.pi * 2) * 0.1
        body_obj.rotation_euler.z = progress * math.pi * 2
        body_obj.keyframe_insert(data_path="location", frame=f)
        body_obj.keyframe_insert(data_path="rotation_euler", frame=f)
        
        # リングのダイナミック回転
        ring_obj.rotation_euler.x = progress * math.pi * 1.5
        ring_obj.rotation_euler.z = -progress * math.pi * 2
        ring_obj.keyframe_insert(data_path="rotation_euler", frame=f)
        
        # ヘッドの小刻みなリズム揺れ
        head_obj.location.z = 2.0 + math.cos(progress * math.pi * 4) * 0.05
        head_obj.rotation_euler.y = math.sin(progress * math.pi * 2) * 0.2
        head_obj.keyframe_insert(data_path="location", frame=f)
        head_obj.keyframe_insert(data_path="rotation_euler", frame=f)
        
    scene.frame_set(1)
    return scene
