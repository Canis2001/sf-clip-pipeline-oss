import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # ワールドグラデーション設定
    cu.set_world_gradient(
        scene,
        bottom_color=(0.02, 0.03, 0.05, 1.0),
        top_color=(0.08, 0.14, 0.24, 1.0),
        strength=1.2
    )

    # 3点ライティング ＋ 追加ライト
    cu.add_three_point_lights(
        target=(0, 0, 1),
        key_energy=900,
        fill_energy=350,
        rim_energy=700,
        key_color=(0.9, 0.95, 1.0, 1.0),
        fill_color=(0.2, 0.4, 0.7, 1.0),
        rim_color=(0.25, 0.78, 1.0, 1.0),
        scale=2.0
    )

    # オービットカメラのセットアップ
    cu.add_orbit_camera(
        scene,
        target=(0, 0, 1),
        radius=5.2,
        height=2.0,
        lens=45.0,
        frames=48,
        start_angle_deg=-30,
        sweep_deg=50
    )

    # マテリアルの作成
    mat_bird = cu.make_pbr_mat(
        name="BirdMaterial",
        base_color=(0.25, 0.78, 1.0, 1.0),
        metallic=0.4,
        roughness=0.3,
        emission=(0.1, 0.3, 0.5, 1.0),
        emission_strength=1.5,
        coat_weight=0.5
    )

    mat_ground = cu.make_pbr_mat(
        name="GroundMaterial",
        base_color=(0.04, 0.06, 0.1, 1.0),
        metallic=0.1,
        roughness=0.8
    )

    # 地面（プレーン）の作成
    bpy.ops.mesh.primitive_plane_add(size=12.0, location=(0, 0, -2.0))
    ground_obj = bpy.context.active_object
    ground_obj.name = "EnvironmentGround"
    ground_obj.data.materials.append(mat_ground)
    cu.set_smooth_shading(ground_obj)

    # 外部アダプターを使用して外部メッシュの代わりに高品質なプロシージャルバード（ローポリのスマートな形状）を生成
    adapters = ea.get_default_adapters()
    bird_mesh_adapter = adapters.get("mesh")
    
    if bird_mesh_adapter and hasattr(bird_mesh_adapter, "generate_mesh"):
        bird_obj = bird_mesh_adapter.generate_mesh(
            prompt="stylish low-poly abstract geometric bird proxy",
            location=(0, 0, 0),
            voxel_size=0.1,
            decimate_ratio=0.5,
            seed_scale=1.0
        )
    else:
        # フォールバックとして正八面体/コーンを組み合わせたスタイリッシュな鳥モトオブジェクトを作成
        bpy.ops.mesh.primitive_cone_add(radius1=0.3, depth=1.2, location=(0, 0, 0))
        bird_obj = bpy.context.active_object
        bird_obj.rotation_euler = (0, math.radians(90), 0)
        bird_obj.name = "ProceduralBird"

    bird_obj.data.materials.append(mat_bird)
    cu.set_smooth_shading(bird_obj)

    # エミューター（鳥の群れを発生させる非表示のソースオブジェクト）
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.5, location=(0, 0, 1.0))
    emitter_obj = bpy.context.active_object
    emitter_obj.name = "FlockEmitter"
    emitter_obj.display_type = 'WIRE'

    # パーティクルシステムの追加（Blender 5.3安全なAPI）
    bpy.context.view_layer.objects.active = emitter_obj
    bpy.ops.object.particle_system_add()
    psettings = emitter_obj.particle_systems[0].settings
    psettings.name = "FlockSettings"
    psettings.count = 45
    psettings.frame_start = 1
    psettings.frame_end = 48
    psettings.lifetime = 48
    psettings.render_type = 'COLLECTION'
    
    # コレクションを作成して鳥を入れる
    col = cu.get_or_create_collection("FlockCollection")
    if bird_obj.name not in col.objects:
        # シーンコレクションから移動して専用コレクションに登録
        for c in bird_obj.users_collection:
            c.objects.unlink(bird_obj)
        col.objects.link(bird_obj)
    
    psettings.instance_collection = col
    psettings.use_rotations = True
    psettings.particle_size = 0.6
    psettings.size_random = 0.3

    # タービュレンス（風・うねり）フォールバック：Force Field設定の代わりに空のオブジェクトに波及効果を設定するか、エミューター自体の簡単なアニメーションで動かす
    emitter_obj.location = (0, 0, 1.0)
    emitter_obj.keyframe_insert(data_path="location", frame=1)
    emitter_obj.location = (0.5, 0.5, 1.5)
    emitter_obj.keyframe_insert(data_path="location", frame=24)
    emitter_obj.location = (-0.5, -0.5, 0.8)
    emitter_obj.keyframe_insert(data_path="location", frame=48)

    # コンポジットブルームエフェクトの適用
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=8.0)

    return scene
