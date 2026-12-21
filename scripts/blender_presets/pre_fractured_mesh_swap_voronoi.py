import bpy
import math
import _common_render as cu

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # 背景とワールド設定
    cu.set_world_gradient(
        scene,
        bottom_color=(0.02, 0.03, 0.05, 1.0),
        top_color=(0.08, 0.14, 0.24, 1.0),
        strength=1.2
    )

    # ブルーム設定
    cu.setup_compositor_bloom(scene, threshold=0.8, strength=0.4, size=8.0)

    # 3点照明の追加
    cu.add_three_point_lights(
        target=(0, 0, 1.5),
        key_energy=900,
        fill_energy=350,
        rim_energy=700,
        key_color=(0.9, 0.95, 1.0, 1.0),
        fill_color=(0.2, 0.4, 0.7, 1.0),
        rim_color=(0.25, 0.78, 1.0, 1.0),
        scale=1.5
    )

    # 床（ステージ）の作成
    bpy.ops.mesh.primitive_plane_size = 10.0
    bpy.ops.mesh.primitive_plane_add(size=10.0, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.name = "Stage_Floor"
    cu.set_smooth_shading(floor)
    floor_mat = cu.make_pbr_mat(
        "FloorMat",
        base_color=(0.05, 0.07, 0.1, 1.0),
        metallic=0.8,
        roughness=0.25
    )
    floor.data.materials.append(floor_mat)

    # 一体型ウォール（前段：フレーム 1〜23）
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 1.5))
    wall_solid = bpy.context.active_object
    wall_solid.name = "Wall_Solid"
    wall_solid.scale = (0.3, 1.5, 1.5)
    cu.set_smooth_shading(wall_solid)
    wall_mat = cu.make_pbr_mat(
        "WallSolidMat",
        base_color=(0.25, 0.78, 1.0, 1.0),
        metallic=0.2,
        roughness=0.4,
        emission=(0.1, 0.3, 0.5, 1.0),
        emission_strength=1.5
    )
    wall_solid.data.materials.append(wall_mat)

    # 一体型ウォールの可視性アニメーション（フレーム1で表示、フレーム24で非表示）
    wall_solid.hide_render = False
    wall_solid.hide_viewport = False
    wall_solid.keyframe_insert(data_path="hide_render", frame=1)
    wall_solid.keyframe_insert(data_path="hide_viewport", frame=1)
    
    wall_solid.hide_render = True
    wall_solid.hide_viewport = True
    wall_solid.keyframe_insert(data_path="hide_render", frame=24)
    wall_solid.keyframe_insert(data_path="hide_viewport", frame=24)

    # 破片群（ボロノイ風グリッド分割：後段：フレーム 24〜48）
    debris_collection = cu.get_or_create_collection("DebrisCollection")
    cols = 3
    rows = 3
    depths = 2
    
    debris_mat = cu.make_pbr_mat(
        "DebrisMat",
        base_color=(1.0, 0.4, 0.1, 1.0),
        metallic=0.5,
        roughness=0.3,
        emission=(0.8, 0.2, 0.05, 1.0),
        emission_strength=2.0
    )

    for x in range(cols):
        for y in range(rows):
            for z in range(depths):
                dx = (x - (cols-1)/2.0) * 0.22
                dy = (y - (rows-1)/2.0) * 0.22
                dz = 1.0 + (z - (depths-1)/2.0) * 0.75
                
                bpy.ops.mesh.primitive_cube_add(size=0.2, location=(0, 0, 1.5))
                db = bpy.context.active_object
                db.name = f"Debris_{x}_{y}_{z}"
                db.scale = (0.2, 0.8, 0.7)
                cu.set_smooth_shading(db)
                db.data.materials.append(debris_mat)
                
                # フレーム23までは非表示
                db.hide_render = True
                db.hide_viewport = True
                db.keyframe_insert(data_path="hide_render", frame=1)
                db.keyframe_insert(data_path="hide_viewport", frame=1)
                
                # フレーム24で出現
                db.hide_render = False
                db.hide_viewport = False
                db.keyframe_insert(data_path="hide_render", frame=24)
                db.keyframe_insert(data_path="hide_viewport", frame=24)
                
                # 爆発的な飛び散りアニメーション
                # 初期位置（フレーム24）
                db.location = (0, 0, 1.5)
                db.keyframe_insert(data_path="location", frame=24)
                
                # 最終位置（フレーム48）：外側へ放射状に飛散
                target_x = dx * 4.5
                target_y = dy * 4.5 - 2.0
                target_z = dz + (z + 1) * 1.2
                db.location = (target_x, target_y, target_z)
                db.keyframe_insert(data_path="location", frame=48)

                # 回転アニメーション
                db.rotation_euler = (0, 0, 0)
                db.keyframe_insert(data_path="rotation_euler", frame=24)
                db.rotation_euler = (x * 3.14, y * 2.0, z * 4.0)
                db.keyframe_insert(data_path="rotation_euler", frame=48)

    return scene
