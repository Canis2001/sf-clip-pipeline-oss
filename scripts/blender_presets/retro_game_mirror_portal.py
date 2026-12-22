import bpy
import math
import _common_render as cu
import _external_adapters as ea

def build_preset(scene=None, **params):
    if scene is None:
        scene = bpy.context.scene

    # カフェ・レトロゲーム風ポータル鏡面ルームの構築
    mat_floor = cu.make_pbr_mat("RetroFloor", base_color=(0.15, 0.12, 0.1, 1.0), roughness=0.3)
    mat_wall = cu.make_pbr_mat("RetroWall", base_color=(0.25, 0.35, 0.45, 1.0), roughness=0.8)
    mat_mirror_frame = cu.make_pbr_mat("MirrorFrame", base_color=(0.85, 0.65, 0.2, 1.0), metallic=0.9, roughness=0.15)
    mat_robot = cu.make_pbr_mat("RetroRobot", base_color=(0.8, 0.8, 0.85, 1.0), metallic=0.8, roughness=0.25)
    mat_clone = cu.make_pbr_mat("RetroClone", base_color=(0.3, 0.7, 0.9, 1.0), metallic=0.7, roughness=0.3, emission=(0.1, 0.3, 0.5, 1.0), emission_strength=1.5)

    # 1. メインルームの床
    bpy.ops.mesh.primitive_plane_add(size=6.0, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.name = "MainFloor"
    floor.data.materials.append(mat_floor)
    cu.set_smooth_shading(floor)

    # 2. メインルームの壁
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 3.0, 1.0))
    wall1 = bpy.context.active_object
    wall1.scale = (3.0, 0.2, 1.5)
    wall1.data.materials.append(mat_wall)
    cu.set_smooth_shading(wall1)

    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(-3.0, 0, 1.0))
    wall2 = bpy.context.active_object
    wall2.scale = (0.2, 3.0, 1.5)
    wall2.data.materials.append(mat_wall)
    cu.set_smooth_shading(wall2)

    # 3. ポータル鏡面フレーム（中央壁の空洞）
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -3.0, 1.2))
    frame = bpy.context.active_object
    frame.scale = (1.5, 0.1, 1.2)
    frame.data.materials.append(mat_mirror_frame)
    cu.set_smooth_shading(frame)

    # 4. 反転ルーム（Yマイナス側へのポータル先複製空間）
    bpy.ops.mesh.primitive_plane_add(size=6.0, location=(0, -6.0, 0))
    floor_rev = bpy.context.active_object
    floor_rev.name = "MirrorFloor"
    floor_rev.data.materials.append(mat_floor)
    cu.set_smooth_shading(floor_rev)

    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, -9.0, 1.0))
    wall_rev1 = bpy.context.active_object
    wall_rev1.scale = (3.0, 0.2, 1.5)
    wall_rev1.data.materials.append(mat_wall)
    cu.set_smooth_shading(wall_rev1)

    # 5. メインキャラクター（ウェーターロボット）
    adapters = ea.get_default_adapters()
    robot = adapters["mesh"].generate_mesh(prompt="retro robot waiter", location=(0, 0, 0.5), voxel_size=0.08, decimate_ratio=0.5)
    if robot:
        robot.data.materials.append(mat_robot)
        cu.set_smooth_shading(robot)

        # アニメーション付与（左右に移動）
        robot.location = (-1.0, 0.0, 0.5)
        robot.keyframe_insert(data_path="location", frame=1)
        robot.location = (1.0, 0.0, 0.5)
        robot.keyframe_insert(data_path="location", frame=24)
        robot.location = (-1.0, 0.0, 0.5)
        robot.keyframe_insert(data_path="location", frame=48)

    # 6. クローンキャラクター（反転ルーム側、X座標を同期反転）
    clone = adapters["mesh"].generate_mesh(prompt="retro robot waiter clone", location=(0, -6.0, 0.5), voxel_size=0.08, decimate_ratio=0.5)
    if clone:
        clone.data.materials.append(mat_clone)
        cu.set_smooth_shading(clone)

        # アニメーション付与（メインのX反転で同期）
        clone.location = (1.0, -6.0, 0.5)
        clone.keyframe_insert(data_path="location", frame=1)
        clone.location = (-1.0, -6.0, 0.5)
        clone.keyframe_insert(data_path="location", frame=24)
        clone.location = (1.0, -6.0, 0.5)
        clone.keyframe_insert(data_path="location", frame=48)

    # ライティングとカメラ
    cu.set_world_gradient(scene, bottom_color=(0.02, 0.03, 0.05, 1.0), top_color=(0.08, 0.14, 0.24, 1.0), strength=1.2)
    cu.add_three_point_lights(target=(0, -1.5, 1.0), key_energy=900, fill_energy=400, rim_energy=700, key_color=(1.0, 0.9, 0.8, 1.0), fill_color=(0.5, 0.7, 1.0, 1.0), rim_color=(1.0, 0.8, 0.5, 1.0), scale=2.0)

    # カメラ軌道（部屋内部から全体俯瞰ポータル構造へズームアウト）
    cu.add_orbit_camera(scene, target=(0, -3.0, 1.0), radius=6.5, height=3.5, lens=40.0, frames=48, start_angle_deg=-90, sweep_deg=75)
    cu.setup_compositor_bloom(scene, threshold=0.85, strength=0.35, size=6.0)
