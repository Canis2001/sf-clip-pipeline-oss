import bpy
import math
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # 背景とワールド設定
    cu.set_world_gradient(
        scene,
        bottom_color=(0.05, 0.05, 0.07, 1.0),
        top_color=(0.15, 0.18, 0.22, 1.0),
        strength=0.9
    )

    # コンポジットブルーム設定
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.4, size=6.0)

    # 三点照明＋ホラー用アクセントライト
    cu.add_three_point_lights(
        target=(0.0, 0.0, 1.0),
        key_energy=850,
        fill_energy=300,
        rim_energy=600,
        key_color=(0.9, 0.9, 1.0, 1.0),
        fill_color=(0.2, 0.3, 0.4, 1.0),
        rim_color=(0.8, 0.3, 0.2, 1.0),
        scale=1.2
    )

    # マテリアル作成 (修正済み引数を使用)
    concrete_mat = cu.make_triplanar_noise_mat(
        "ConcreteMat",
        color_a=(0.12, 0.12, 0.14, 1.0),
        color_b=(0.22, 0.22, 0.25, 1.0),
        scale=5.0,
        metallic=0.1,
        rough_min=0.4,
        rough_max=0.8,
        bump_strength=0.3
    )

    char_mat = cu.make_pbr_mat(
        "CharacterMat",
        base_color=(0.18, 0.2, 0.22, 1.0),
        metallic=0.2,
        roughness=0.5,
        emission=(0.8, 0.3, 0.2, 1.0),
        emission_strength=2.0,
        coat_weight=0.1
    )

    debris_mat = cu.make_pbr_mat(
        "DebrisMat",
        base_color=(0.08, 0.08, 0.09, 1.0),
        metallic=0.4,
        roughness=0.6
    )

    # 1. 廊下の床
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0.0, 0.0, -0.5))
    floor = bpy.context.active_object
    floor.scale = (3.0, 8.0, 0.2)
    cu.set_smooth_shading(floor)
    if floor.data.materials:
        floor.data.materials[0] = concrete_mat
    else:
        floor.data.materials.append(concrete_mat)

    # 2. 廊下の左壁
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(-2.8, 0.0, 2.0))
    wall_left = bpy.context.active_object
    wall_left.scale = (0.2, 8.0, 3.0)
    cu.set_smooth_shading(wall_left)
    wall_left.data.materials.append(concrete_mat)

    # 3. 廊下の右壁
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(2.8, 0.0, 2.0))
    wall_right = bpy.context.active_object
    wall_right.scale = (0.2, 8.0, 3.0)
    cu.set_smooth_shading(wall_right)
    wall_right.data.materials.append(concrete_mat)

    # 4. キャラクター本体（胴体）
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.5, 0.8))
    char_body = bpy.context.active_object
    char_body.scale = (0.5, 0.3, 1.0)
    cu.set_smooth_shading(char_body)
    char_body.data.materials.append(char_mat)

    # 5. キャラクター頭部
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.35, location=(0.0, 0.5, 1.6))
    char_head = bpy.context.active_object
    cu.set_smooth_shading(char_head)
    char_head.data.materials.append(char_mat)

    # 6〜10. 散らばる瓦礫（デブリ）群の配置とアニメーション
    import random
    random.seed(42)
    for i in range(5):
        gx = random.uniform(-1.8, 1.8)
        gy = random.uniform(-3.0, 3.0)
        gz = random.uniform(-0.3, 0.2)
        bpy.ops.mesh.primitive_cube_add(size=0.4, location=(gx, gy, gz))
        debris = bpy.context.active_object
        debris.scale = (random.uniform(0.5, 1.5), random.uniform(0.5, 1.5), random.uniform(0.3, 0.8))
        cu.set_smooth_shading(debris)
        debris.data.materials.append(debris_mat)

        # 瓦礫の揺れアニメーション
        debris.rotation_euler = (random.uniform(0, 1), random.uniform(0, 1), random.uniform(0, 1))
        debris.keyframe_insert(data_path="rotation_euler", frame=1)
        debris.rotation_euler[2] += math.radians(45)
        debris.keyframe_insert(data_path="rotation_euler", frame=48)

    # キャラクターの微細な浮遊・移動アニメーション
    char_body.keyframe_insert(data_path="location", frame=1)
    char_body.location.z += 0.15
    char_body.keyframe_insert(data_path="location", frame=24)
    char_body.location.z -= 0.15
    char_body.keyframe_insert(data_path="location", frame=48)

    char_head.keyframe_insert(data_path="location", frame=1)
    char_head.location.z += 0.15
    char_head.keyframe_insert(data_path="location", frame=24)
    char_head.location.z -= 0.15
    char_head.keyframe_insert(data_path="location", frame=48)

    # カメラの設定とオービットアニメーション
    cu.add_orbit_camera(
        scene,
        target=(0.0, 0.0, 1.0),
        radius=5.2,
        height=2.0,
        lens=45.0,
        frames=48,
        start_angle_deg=-20,
        sweep_deg=35
    )