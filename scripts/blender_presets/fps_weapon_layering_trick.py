import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    scene.render.engine = 'BLENDER_EEVEE'
    
    # カラーパレット
    bg_bottom = (0.02, 0.03, 0.05, 1.0)
    bg_top = (0.08, 0.14, 0.24, 1.0)
    accent_color = (0.25, 0.78, 1.0, 1.0)
    
    # ワールドグラデーションの設定
    cu.set_world_gradient(scene, bottom_color=bg_bottom, top_color=bg_top, strength=0.9)
    
    # ライトの配置
    cu.add_three_point_lights(
        target=(0, 0, 1),
        key_energy=850,
        fill_energy=300,
        rim_energy=600,
        key_color=(1.0, 0.95, 0.9, 1.0),
        fill_color=(0.3, 0.5, 0.8, 1.0),
        rim_color=(0.2, 0.8, 1.0, 1.0),
        scale=1.5
    )
    
    # コレクション作成
    world_col = cu.get_or_create_collection("WorldLayer_Col")
    weapon_col = cu.get_or_create_collection("WeaponLayer_Col")
    
    # マテリアル作成
    wall_mat = cu.make_triplanar_noise_mat(
        "WallMaterial",
        color_a=(0.04, 0.07, 0.12, 1.0),
        color_b=accent_color,
        scale=8.0,
        metallic=0.4,
        rough_min=0.3,
        rough_max=0.7,
        bump_strength=0.2
    )
    
    weapon_mat = cu.make_pbr_mat(
        "WeaponMaterial",
        base_color=(0.15, 0.15, 0.18, 1.0),
        metallic=0.85,
        roughness=0.25,
        emission=accent_color,
        emission_strength=1.5,
        coat_weight=0.5
    )
    
    hand_mat = cu.make_pbr_mat(
        "HandMaterial",
        base_color=(0.8, 0.65, 0.5, 1.0),
        metallic=0.0,
        roughness=0.6,
        subsurface_weight=0.3
    )
    
    # アダプター経由で壁メッシュを生成
    adapters = ea.get_default_adapters()
    if "mesh" in adapters:
        wall_obj = adapters["mesh"].generate_mesh(prompt="Cybernetic futuristic grid wall panel with bevels", location=(0, 3, 1), voxel_size=0.1, decimate_ratio=0.8)
        if wall_obj:
            cu.link_obj(wall_obj, world_col)
            if wall_obj.data and len(wall_obj.data.materials) == 0:
                wall_obj.data.materials.append(wall_mat)
            else:
                wall_obj.material_slots[0].material = wall_mat
            cu.set_smooth_shading(wall_obj)
    else:
        # フォールバック壁面
        bpy.ops.mesh.primitive_cube_add(size=4.0, location=(0, 3, 1))
        wall_obj = bpy.context.active_object
        wall_obj.name = "FallbackWall"
        cu.link_obj(wall_obj, world_col)
        wall_obj.data.materials.append(wall_mat)
        cu.set_smooth_shading(wall_obj)
    
    # 手元の武器・ガジェット（FPSビューモデル）の構築
    bpy.ops.mesh.primitive_cube_add(size=0.6, location=(0.4, 0.8, 0.6))
    weapon_obj = bpy.context.active_object
    weapon_obj.name = "FPS_Weapon"
    weapon_obj.scale = (0.4, 1.5, 0.3)
    cu.link_obj(weapon_obj, weapon_col)
    weapon_obj.data.materials.append(weapon_mat)
    cu.set_smooth_shading(weapon_obj)
    
    # マネキン腕の構築（プロシージャル）
    bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=1.2, location=(0.3, 1.1, 0.3))
    arm_obj = bpy.context.active_object
    arm_obj.name = "FPS_Arm"
    arm_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(0))
    cu.link_obj(arm_obj, weapon_col)
    arm_obj.data.materials.append(hand_mat)
    cu.set_smooth_shading(arm_obj)
    
    # アニメーション設定（壁への接近と手元の揺れ）
    # 武器と腕を同期してアニメーション
    for obj in [weapon_obj, arm_obj]:
        obj.location.y = 1.2
        obj.keyframe_insert(data_path="location", frame=1)
        obj.location.y = 0.4  # 壁に接近して貫通する位置
        obj.keyframe_insert(data_path="location", frame=24)
        obj.location.y = 1.0  # レイヤー分離技術により貫通回避された位置へ復帰
        obj.keyframe_insert(data_path="location", frame=48)
        
        obj.rotation_euler.z = 0.0
        obj.keyframe_insert(data_path="rotation_euler", frame=1)
        obj.rotation_euler.z = math.radians(5.0)
        obj.keyframe_insert(data_path="rotation_euler", frame=24)
        obj.rotation_euler.z = 0.0
        obj.keyframe_insert(data_path="rotation_euler", frame=48)
    
    # カメラアニメーションの追加
    cu.add_orbit_camera(
        scene,
        target=(0, 1.5, 1),
        radius=4.5,
        height=1.8,
        lens=45.0,
        frames=48,
        start_angle_deg=-15,
        sweep_deg=30
    )