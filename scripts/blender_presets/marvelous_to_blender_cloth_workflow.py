import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    # 1. ワールドと背景の設定
    cu.set_world_gradient(
        scene,
        bottom_color=(0.02, 0.03, 0.05, 1.0),
        top_color=(0.08, 0.14, 0.24, 1.0),
        strength=0.9
    )
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=6.0)
    
    # 2. カメラとライト
    cu.add_orbit_camera(
        scene,
        target=(0, 0, 1.2),
        radius=5.2,
        height=2.0,
        lens=45.0,
        frames=48,
        start_angle_deg=-30,
        sweep_deg=50
    )
    cu.add_three_point_lights(
        target=(0, 0, 1.2),
        key_energy=850,
        fill_energy=300,
        rim_energy=600,
        key_color=(1.0, 0.95, 0.9, 1.0),
        fill_color=(0.7, 0.85, 1.0, 1.0),
        rim_color=(0.25, 0.78, 1.0, 1.0),
        scale=1.5
    )
    
    # 3. アバターマネキン（中心の土台となるシンプルなオブジェクト群）
    body_col = cu.get_or_create_collection("MannequinBody")
    
    # 体幹トルソ
    bpy.ops.mesh.primitive_cylinder_add(radius=0.45, depth=1.4, location=(0, 0, 1.2))
    torso = bpy.context.active_object
    torso.name = "Avatar_Torso"
    cu.set_smooth_shading(torso)
    cu.link_obj(torso, body_col)
    mat_torso = cu.make_pbr_mat("Mat_Avatar", base_color=(0.12, 0.14, 0.18, 1.0), metallic=0.7, roughness=0.3)
    torso.data.materials.append(mat_torso)
    
    # 頭部
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.22, location=(0, 0, 2.1))
    head = bpy.context.active_object
    head.name = "Avatar_Head"
    cu.set_smooth_shading(head)
    cu.link_obj(head, body_col)
    head.data.materials.append(mat_torso)
    
    # 4. クロスシミュレーション / ポンチョの生成
    cloth_col = cu.get_or_create_collection(
        "ClothSimulation",
        parent=bpy.context.scene.collection
    )
    
    # 外部アダプターを使用してドレープされたクロスを生成
    adapters = ea.get_default_adapters()
    cloth_obj = adapters["cloth"].create_draped_cloth(
        size=2.2,
        subdivisions=24,
        location=(0, 0, 1.6),
        quality=4
    )
    if cloth_obj:
        cloth_obj.name = "Simulation_Poncho"
        cu.link_obj(cloth_obj, cloth_col)
        cu.set_smooth_shading(cloth_obj)
        
        # クロス用PBRマテリアル（アクセントカラーを活用）
        mat_cloth = cu.make_pbr_mat(
            "Mat_Poncho",
            base_color=(0.25, 0.78, 1.0, 1.0),
            metallic=0.1,
            roughness=0.5,
            subsurface_weight=0.2
        )
        cloth_obj.data.materials.append(mat_cloth)
        
        # クロスアニメーションのキーフレーム（揺れの表現）
        for f in range(1, 49, 12):
            cloth_obj.location.x = 0.05 * math.sin(f * 0.2)
            cloth_obj.location.y = 0.05 * math.cos(f * 0.2)
            cloth_obj.rotation_euler.z = 0.05 * math.sin(f * 0.15)
            cloth_obj.keyframe_insert(data_path="location", frame=f)
            cloth_obj.keyframe_insert(data_path="rotation_euler", frame=f)
    
    # 5. 装飾用プロシージャル柱（背景の演出）
    pillar_col = cu.get_or_create_collection("EnvironmentPillars")
    for i in range(4):
        angle = i * (math.pi / 2)
        px = math.cos(angle) * 2.2
        py = math.sin(angle) * 2.2
        bpy.ops.mesh.primitive_cube_add(size=0.4, location=(px, py, 1.0))
        pillar = bpy.context.active_object
        pillar.name = f"Pillar_{i}"
        pillar.scale = (0.5, 0.5, 3.5)
        cu.set_smooth_shading(pillar)
        cu.link_obj(pillar, pillar_col)
        mat_pillar = cu.make_triplanar_noise_mat(
            f"Mat_Pillar_{i}",
            color_a=(0.04, 0.06, 0.1, 1.0),
            color_b=(0.15, 0.25, 0.4, 1.0),
            scale=4.0,
            metallic=0.5,
            rough_min=0.3,
            rough_max=0.7,
            bump_strength=0.1
        )
        pillar.data.materials.append(mat_pillar)
