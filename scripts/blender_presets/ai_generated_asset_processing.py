import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene
    
    scene.render.engine = 'BLENDER_EEVEE'
    
    # ワールド背景の設定
    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.08, 0.14, 0.24, 1.0), strength=0.9)
    
    # 3点照明
    cu.add_three_point_lights(target=(0, 0, 1.0), key_energy=850, fill_energy=300, rim_energy=600, key_color=(1.0, 0.95, 0.9, 1.0), fill_color=(0.7, 0.85, 1.0, 1.0), rim_color=(0.25, 0.78, 1.0, 1.0), scale=1.5)
    
    # コンポジットブルーム
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=6.0)
    
    # コレクション
    col = cu.get_or_create_collection("AssetShowcase")
    
    # 外部アダプタを使ったアセット生成（モック/プロシージャル）
    adapters = ea.get_default_adapters()
    mesh_adapter = adapters.get("mesh")
    
    # 中央プラットフォーム（円柱）
    bpy.ops.mesh.primitive_cylinder_add(radius=2.5, depth=0.3, location=(0, 0, 0))
    base_plat = bpy.context.active_object
    base_plat.name = "ShowcasePlatform"
    cu.set_smooth_shading(base_plat)
    cu.link_obj(base_plat, col)
    
    mat_plat = cu.make_pbr_mat("PlatformMat", base_color=(0.05, 0.07, 0.1, 1.0), metallic=0.8, roughness=0.25)
    base_plat.data.materials.append(mat_plat)
    
    # プロシージャルプロップの配置（幾何学的なオリジナルアセット群）
    props_data = [
        ("cube", (0.0, 0.0, 0.8), (1.2, 1.2, 1.2), (0.25, 0.78, 1.0, 1.0), 0.1, 0.4),
        ("cylinder", (1.2, 0.8, 0.7), (0.6, 0.6, 1.4), (0.9, 0.3, 0.2, 1.0), 0.6, 0.3),
        ("cone", (-1.1, 1.0, 0.9), (0.8, 0.8, 1.6), (0.2, 0.9, 0.5, 1.0), 0.3, 0.5),
        ("monkey", (-0.9, -1.1, 0.7), (0.8, 0.8, 0.8), (0.9, 0.8, 0.2, 1.0), 0.4, 0.4)
    ]
    
    for p_type, loc, scale, col_rgb, met, rough in props_data:
        bpy.context.view_layer.objects.active = None
        if p_type == "cube":
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        elif p_type == "cylinder":
            bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=1.0, location=loc)
        elif p_type == "cone":
            bpy.ops.mesh.primitive_cone_add(radius1=0.6, depth=1.2, location=loc)
        elif p_type == "monkey":
            bpy.ops.mesh.primitive_monkey_add(size=1.0, location=loc)
            
        obj = bpy.context.active_object
        obj.scale = scale
        cu.set_smooth_shading(obj)
        cu.link_obj(obj, col)
        
        # モディファイアの適用（Decimate風の処理やウェイト法線の追加など安全なもの）
        mod_dec = obj.modifiers.new(name="Decimate", type='DECIMATE')
        mod_dec.ratio = 0.85
        
        mod_norm = obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
        
        mat = cu.make_pbr_mat(f"PropMat_{p_type}", base_color=col_rgb, metallic=met, roughness=rough, emission_strength=0.1 if p_type=='cube' else 0.0, emission=col_rgb if p_type=='cube' else (0,0,0,1))
        obj.data.materials.append(mat)
        
        # 簡易アニメーション（回転）
        obj.rotation_euler = (0, 0, 0)
        obj.keyframe_insert(data_path="rotation_euler", frame=1)
        obj.rotation_euler = (0, 0, math.radians(360))
        obj.keyframe_insert(data_path="rotation_euler", frame=48)
        
    # カメラアニメーション（ターンテーブル）
    cu.add_orbit_camera(scene, target=(0, 0, 1.0), radius=5.2, height=2.0, lens=45.0, frames=48, start_angle_deg=-30, sweep_deg=60)
    
    return scene
