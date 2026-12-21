import bpy
import math
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # ワールドグラデーションの設定
    cu.set_world_gradient(
        scene,
        bottom_color=(0.12, 0.22, 0.35, 1.0),
        top_color=(0.45, 0.68, 0.88, 1.0),
        strength=0.9
    )

    # 3点照明
    cu.add_three_point_lights(
        target=(0.0, 0.0, 1.0),
        key_energy=850,
        fill_energy=300,
        rim_energy=600,
        key_color=(1.0, 0.95, 0.85, 1.0),
        fill_color=(0.7, 0.85, 1.0, 1.0),
        rim_color=(1.0, 0.6, 0.4, 1.0),
        scale=1.5
    )

    # マテリアル作成（cu.make_pbr_matの正しい引数を使用）
    road_mat = cu.make_pbr_mat(
        "RoadMat",
        base_color=(0.15, 0.15, 0.18, 1.0),
        metallic=0.1,
        roughness=0.8,
        emission=(0.0, 0.0, 0.0, 1.0),
        emission_strength=0.0
    )
    building_mat = cu.make_pbr_mat(
        "BuildingMat",
        base_color=(0.25, 0.3, 0.4, 1.0),
        metallic=0.2,
        roughness=0.5,
        emission=(0.1, 0.15, 0.2, 1.0),
        emission_strength=0.2
    )
    car_mat = cu.make_pbr_mat(
        "CarMat",
        base_color=(0.95, 0.32, 0.25, 1.0),
        metallic=0.4,
        roughness=0.3,
        emission=(0.95, 0.32, 0.25, 1.0),
        emission_strength=0.5
    )

    # 道路（グリッド）
    bpy.ops.mesh.primitive_plane_size = 1.0
    bpy.ops.mesh.primitive_plane_add(size=30.0, location=(0.0, 0.0, 0.0))
    road = bpy.context.active_object
    road.name = "RetroRoad"
    if road.data.materials:
        road.data.materials[0] = road_mat
    else:
        road.data.materials.append(road_mat)
    cu.set_smooth_shading(road)

    # ビルの生成（プロシージャルに複数配置）
    building_collection = cu.get_or_create_collection("Buildings")
    for i in range(-3, 4):
        for side in [-1, 1]:
            if i == 0:
                continue
            bx = side * 4.5
            by = i * 4.0
            bh = 3.0 + (abs(i * 7) % 5)
            bpy.ops.mesh.primitive_cube_add(size=2.0, location=(bx, by, bh / 2.0))
            bldg = bpy.context.active_object
            bldg.scale = (1.2, 1.5, bh / 2.0)
            bpy.ops.object.transform_apply(scale=True)
            bldg.name = f"Building_{i}_{side}"
            if bldg.data.materials:
                bldg.data.materials[0] = building_mat
            else:
                bldg.data.materials.append(building_mat)
            cu.set_smooth_shading(bldg)

    # 車両の生成（動的カリング・LOD演出用の被写体）
    car_collection = cu.get_or_create_collection("Cars")
    for c_idx in range(-4, 5):
        cy = c_idx * 3.5
        # カメラの視錐台・距離カリングを想定して一部の車を遠方に、一部を手前に配置
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, cy, 0.4))
        car = bpy.context.active_object
        car.scale = (0.9, 1.8, 0.6)
        bpy.ops.object.transform_apply(scale=True)
        car.name = f"CullingCar_{c_idx}"
        if car.data.materials:
            car.data.materials[0] = car_mat
        else:
            car.data.materials.append(car_mat)
        cu.set_smooth_shading(car)

        # アニメーション: 前方に移動しつつ、特定のフレームでポップイン/アウト（非表示アニメーション）をシミュレート
        car.location.y = cy
        car.keyframe_insert(data_path="location", frame=1)
        car.keyframe_insert(data_path="hide_viewport", frame=1)
        car.keyframe_insert(data_path="hide_render", frame=1)

        car.location.y = cy - 2.0
        car.keyframe_insert(data_path="location", frame=48)

        # 遠くの車はカリング（非表示）にする演出のキーフレーム
        if abs(cy) > 6.0:
            car.hide_viewport = True
            car.hide_render = True
            car.keyframe_insert(data_path="hide_viewport", frame=24)
            car.keyframe_insert(data_path="hide_render", frame=24)

    # カメラの設定（縦動画9:16用、オービットカメラ）
    cu.add_orbit_camera(
        scene,
        target=(0.0, 0.0, 0.8),
        radius=4.5,
        height=1.8,
        lens=45.0,
        frames=48,
        start_angle_deg=-25,
        sweep_deg=35
    )

    # コンポジターブルーム設定
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=6.5)
