import bpy
import math
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # ワールドグラデーションとコンポジターの設定
    cu.set_world_gradient(
        scene,
        bottom_color=(0.08, 0.12, 0.18, 1.0),
        top_color=(0.25, 0.55, 0.85, 1.0),
        strength=1.0
    )
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=6.0)

    # ライトの配置
    cu.add_three_point_lights(
        target=(0, 0, 1),
        key_energy=900,
        fill_energy=350,
        rim_energy=600,
        key_color=(1.0, 0.95, 0.85, 1.0),
        fill_color=(0.7, 0.8, 1.0, 1.0),
        rim_color=(0.9, 0.6, 0.4, 1.0),
        scale=1.5
    )

    # カメラのセットアップ
    cam = cu.add_orbit_camera(
        scene,
        target=(0, 0, 0.5),
        radius=6.0,
        height=2.5,
        lens=45.0,
        frames=48,
        start_angle_deg=-25,
        sweep_deg=40
    )

    # マテリアル作成
    mat_ground = cu.make_triplanar_noise_mat(
        "GroundMat",
        color_a=(0.2, 0.5, 0.25, 1.0),
        color_b=(0.15, 0.4, 0.2, 1.0),
        scale=8.0,
        metallic=0.0,
        rough_min=0.4,
        rough_max=0.7,
        bump_strength=0.15
    )
    mat_house = cu.make_pbr_mat(
        "HouseMat",
        base_color=(0.85, 0.3, 0.2, 1.0),
        metallic=0.0,
        roughness=0.35,
        emission=(0.9, 0.5, 0.2, 1.0),
        emission_strength=0.5
    )
    mat_roof = cu.make_pbr_mat(
        "RoofMat",
        base_color=(0.2, 0.3, 0.5, 1.0),
        metallic=0.1,
        roughness=0.4
    )
    mat_tree = cu.make_pbr_mat(
        "TreeMat",
        base_color=(0.1, 0.4, 0.2, 1.0),
        metallic=0.0,
        roughness=0.5
    )
    mat_trunk = cu.make_pbr_mat(
        "TrunkMat",
        base_color=(0.35, 0.2, 0.1, 1.0),
        metallic=0.0,
        roughness=0.8
    )

    # 1. 地形の生成（bpy.data.meshes を直接使用して演算子エラーを回避）
    mesh_data = bpy.data.meshes.new("CurvedGroundMesh")
    bm = bpy.types.Mesh.new_from_object(bpy.data.objects.new("tmp", mesh_data)) if hasattr(bpy.types.Mesh, 'new_from_object') else None
    
    # 代わりに bmesh やプリミティブデータの生成
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=20, y_segments=20, size=10.0)
    bm.to_mesh(mesh_data)
    bm.free()

    ground_obj = bpy.data.objects.new("CurvedGround", mesh_data)
    scene.collection.objects.link(ground_obj)
    cu.set_smooth_shading(ground_obj)

    # シンプル変形の代わりにモディファイアでベンドを追加
    mod_bend = ground_obj.modifiers.new(name="SimpleBend", type='SIMPLE_DEFORM')
    mod_bend.deform_method = 'BEND'
    mod_bend.angle = math.radians(45.0)
    mod_bend.deform_axis = 'Y'

    # モディファイアアニメーション
    ground_obj.location = (0, 0, 0)
    ground_obj.keyframe_insert(data_path="location", frame=1)
    
    # 地面のマテリアル割り当て
    if ground_obj.data.materials:
        ground_obj.data.materials[0] = mat_ground
    else:
        ground_obj.data.materials.append(mat_ground)

    # 2. 家の配置（中央のメインハウス）
    bpy.ops.mesh.primitive_cube_add(size=1.2, location=(0, 0, 0.6))
    house_obj = bpy.context.active_object
    house_obj.name = "ProceduralHouse"
    cu.set_smooth_shading(house_obj)
    if house_obj.data.materials:
        house_obj.data.materials[0] = mat_house
    else:
        house_obj.data.materials.append(mat_house)

    # 屋根の配置
    bpy.ops.mesh.primitive_cone_add(radius1=1.0, depth=0.8, location=(0, 0, 1.5))
    roof_obj = bpy.context.active_object
    roof_obj.name = "ProceduralRoof"
    cu.set_smooth_shading(roof_obj)
    if roof_obj.data.materials:
        roof_obj.data.materials[0] = mat_roof
    else:
        roof_obj.data.materials.append(mat_roof)

    # 3. 複数の木を周囲に配置
    tree_positions = [
        (-3.0, -2.5, 0.0),
        (3.5, -2.0, 0.0),
        (-2.5, 3.0, 0.0),
        (3.0, 2.8, 0.0),
        (0.0, -4.0, 0.0)
    ]

    for i, pos in enumerate(tree_positions):
        # 幹
        bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=0.8, location=(pos[0], pos[1], 0.4))
        trunk = bpy.context.active_object
        cu.set_smooth_shading(trunk)
        if trunk.data.materials:
            trunk.data.materials[0] = mat_trunk
        else:
            trunk.data.materials.append(mat_trunk)

        # 葉
        bpy.ops.mesh.primitive_cone_add(radius1=0.7, depth=1.2, location=(pos[0], pos[1], 1.2))
        leaves = bpy.context.active_object
        cu.set_smooth_shading(leaves)
        if leaves.data.materials:
            leaves.data.materials[0] = mat_tree
        else:
            leaves.data.materials.append(mat_tree)

    # 4. 装飾用の小さなキューブ（フェンスや石に見立てたオブジェクト）を並べる
    for i in range(8):
        angle = i * (math.pi * 2 / 8)
        px = math.cos(angle) * 4.2
        py = math.sin(angle) * 4.2
        bpy.ops.mesh.primitive_cube_add(size=0.4, location=(px, py, 0.2))
        stone = bpy.context.active_object
        cu.set_smooth_shading(stone)
        if stone.data.materials:
            stone.data.materials[0] = mat_house
        else:
            stone.data.materials.append(mat_house)

    return scene
