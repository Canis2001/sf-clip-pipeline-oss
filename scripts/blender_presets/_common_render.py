"""Shared Blender 5.3 headless rendering utilities for Minstin shorts reproduction."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Iterable, Sequence

import bpy
from mathutils import Vector

DEFAULT_RES_X = 1080
DEFAULT_RES_Y = 1920
DEFAULT_FPS = 24
DEFAULT_FRAMES = 48


def _rgba(color: Sequence[float], alpha: float = 1.0) -> tuple[float, float, float, float]:
    vals = [float(x) for x in color]
    if len(vals) >= 4:
        return (vals[0], vals[1], vals[2], vals[3])
    if len(vals) == 3:
        return (vals[0], vals[1], vals[2], alpha)
    if len(vals) == 1:
        return (vals[0], vals[0], vals[0], alpha)
    return (0.5, 0.5, 0.5, alpha)


def _rgb(color: Sequence[float]) -> tuple[float, float, float]:
    vals = [float(x) for x in color]
    if len(vals) >= 3:
        return (vals[0], vals[1], vals[2])
    if len(vals) == 1:
        return (vals[0], vals[0], vals[0])
    return (1.0, 1.0, 1.0)


def reset_scene() -> bpy.types.Scene:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    return scene


def get_or_create_collection(name: str, parent: bpy.types.Collection | None = None) -> bpy.types.Collection:
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        target_parent = parent or bpy.context.scene.collection
        target_parent.children.link(col)
    return col


def link_obj(obj: bpy.types.Object, col: bpy.types.Collection | None = None) -> bpy.types.Object:
    target = col or bpy.context.scene.collection
    if obj.name not in target.objects:
        target.objects.link(obj)
    for c in list(obj.users_collection):
        if c != target:
            c.objects.unlink(obj)
    return obj


def set_world_gradient(
    scene: bpy.types.Scene,
    bottom_color: Sequence[float] = (0.015, 0.02, 0.032, 1.0),
    top_color: Sequence[float] = (0.06, 0.1, 0.18, 1.0),
    strength: float = 0.9,
) -> bpy.types.World:
    world = bpy.data.worlds.new("MinstinWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = _rgba(bottom_color)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = _rgba(top_color)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    tex = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tex.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    return world


def setup_compositor_bloom(
    scene: bpy.types.Scene,
    threshold: float = 0.9,
    strength: float = 0.3,
    size: float = 7.0,
) -> None:
    """Blender 5.x compositor bloom using scene.compositing_node_group."""
    try:
        scene.use_nodes = True
        ng = getattr(scene, "compositing_node_group", None)
        if ng is None:
            ng = bpy.data.node_groups.new("MinstinCompositor", "CompositorNodeTree")
            scene.compositing_node_group = ng
        ng.nodes.clear()
        rl = ng.nodes.new("CompositorNodeRLayers")
        glare = ng.nodes.new("CompositorNodeGlare")
        out = ng.nodes.new("NodeGroupOutput")
        if not any(s.name == "Image" and s.in_out == "INPUT" for s in ng.interface.items_tree):
            ng.interface.new_socket("Image", in_out="INPUT", socket_type="NodeSocketColor")
        if not any(s.name == "Image" and s.in_out == "OUTPUT" for s in ng.interface.items_tree):
            ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        if "Type" in glare.inputs:
            glare.inputs["Type"].default_value = "Bloom"
        if "Quality" in glare.inputs:
            glare.inputs["Quality"].default_value = "Medium"
        if "Threshold" in glare.inputs:
            glare.inputs["Threshold"].default_value = threshold
        if "Strength" in glare.inputs:
            glare.inputs["Strength"].default_value = strength
        if "Size" in glare.inputs:
            glare.inputs["Size"].default_value = size
        ng.links.new(rl.outputs["Image"], glare.inputs["Image"])
        ng.links.new(glare.outputs["Image"], out.inputs[0])
    except Exception as exc:
        print("COMPOSITOR_WARN:", repr(exc))


def add_three_point_lights(
    target: Sequence[float] = (0.0, 0.0, 1.0),
    key_energy: float = 750.0,
    fill_energy: float = 250.0,
    rim_energy: float = 520.0,
    key_color: Sequence[float] = (1.0, 0.95, 0.88),
    fill_color: Sequence[float] = (0.78, 0.88, 1.0),
    rim_color: Sequence[float] = (0.72, 0.88, 1.0),
    scale: float = 1.0,
) -> tuple[list[bpy.types.Object], bpy.types.Object]:
    target_empty = bpy.data.objects.new("LightTarget", None)
    target_empty.location = tuple(target)
    bpy.context.scene.collection.objects.link(target_empty)
    configs = [
        ("KeyLight", (3.5 * scale, -3.5 * scale, 4.5 * scale), key_energy, key_color, 2.5 * scale),
        ("FillLight", (-4.0 * scale, -2.5 * scale, 2.5 * scale), fill_energy, fill_color, 4.0 * scale),
        ("RimLight", (0.5 * scale, 4.5 * scale, 3.8 * scale), rim_energy, rim_color, 2.2 * scale),
    ]
    lights: list[bpy.types.Object] = []
    for name, loc, energy, color, size in configs:
        ldata = bpy.data.lights.new(name, type="AREA")
        ldata.energy = energy
        ldata.color = _rgb(color)
        ldata.size = size
        lobj = bpy.data.objects.new(name, ldata)
        lobj.location = loc
        bpy.context.scene.collection.objects.link(lobj)
        c = lobj.constraints.new("TRACK_TO")
        c.target = target_empty
        c.track_axis = "TRACK_NEGATIVE_Z"
        c.up_axis = "UP_Y"
        lights.append(lobj)
    return lights, target_empty


def add_orbit_camera(
    scene: bpy.types.Scene,
    target: Sequence[float] = (0.0, 0.0, 1.0),
    radius: float = 5.0,
    height: float = 2.0,
    lens: float = 45.0,
    frames: int = DEFAULT_FRAMES,
    start_angle_deg: float = -30.0,
    sweep_deg: float = 50.0,
) -> tuple[bpy.types.Object, bpy.types.Object]:
    pivot = bpy.data.objects.new("CamPivot", None)
    pivot.location = tuple(target)
    scene.collection.objects.link(pivot)

    cam_data = bpy.data.cameras.new("MainCamera")
    cam_data.lens = lens
    cam_data.clip_start = 0.05
    cam_data.clip_end = 500.0
    cam_data.dof.use_dof = False
    cam_obj = bpy.data.objects.new("MainCamera", cam_data)
    cam_obj.parent = pivot
    cam_obj.location = (0.0, -radius, height - target[2])
    scene.collection.objects.link(cam_obj)

    c = cam_obj.constraints.new("TRACK_TO")
    c.target = pivot
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"

    pivot.rotation_euler = (0.0, 0.0, math.radians(start_angle_deg))
    pivot.keyframe_insert(data_path="rotation_euler", frame=1)
    pivot.rotation_euler = (0.0, 0.0, math.radians(start_angle_deg + sweep_deg))
    pivot.keyframe_insert(data_path="rotation_euler", frame=frames)

    scene.camera = cam_obj
    return cam_obj, pivot


def make_pbr_mat(
    name: str,
    base_color: Sequence[float] = (0.6, 0.6, 0.6, 1.0),
    metallic: float = 0.0,
    roughness: float = 0.45,
    emission: Sequence[float] | None = None,
    emission_strength: float = 0.0,
    coat_weight: float = 0.0,
    transmission_weight: float = 0.0,
    subsurface_weight: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = _rgba(base_color)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs and coat_weight:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
    if "Transmission Weight" in bsdf.inputs and transmission_weight:
        bsdf.inputs["Transmission Weight"].default_value = transmission_weight
    if "Subsurface Weight" in bsdf.inputs and subsurface_weight:
        bsdf.inputs["Subsurface Weight"].default_value = subsurface_weight
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = _rgba(emission)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def make_triplanar_noise_mat(
    name: str,
    color_a: Sequence[float] = (0.22, 0.28, 0.36, 1.0),
    color_b: Sequence[float] = (0.58, 0.66, 0.78, 1.0),
    scale: float = 6.0,
    metallic: float = 0.35,
    rough_min: float = 0.2,
    rough_max: float = 0.62,
    bump_strength: float = 0.18,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic

    texcoord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.55

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = _rgba(color_a)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = _rgba(color_b)

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = rough_min
    mr.inputs["To Max"].default_value = rough_max

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.03

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.35
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.65

    nt.links.new(texcoord.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["A"])
    nt.links.new(ao.outputs["Color"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def set_smooth_shading(obj: bpy.types.Object) -> None:
    if obj.type != "MESH" or not obj.data.polygons:
        return
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    obj.data.update()


def setup_render_9x16(
    scene: bpy.types.Scene,
    res_x: int = DEFAULT_RES_X,
    res_y: int = DEFAULT_RES_Y,
    frames: int = DEFAULT_FRAMES,
    fps: int = DEFAULT_FPS,
    engine: str = "BLENDER_EEVEE",
) -> None:
    try:
        scene.render.engine = engine
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = int(res_x)
    scene.render.resolution_y = int(res_y)
    scene.render.resolution_percentage = 100
    scene.frame_start = 1
    scene.frame_end = int(frames)
    scene.render.fps = int(fps)
    if engine == "BLENDER_EEVEE" and hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 16
    available_vt = [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
    scene.view_settings.view_transform = "AgX" if "AgX" in available_vt else "Standard"
    scene.view_settings.exposure = 0.0


def render_scene_video(
    scene: bpy.types.Scene,
    mp4_path: str | Path,
    blend_path: str | Path | None = None,
    keyframe_dir: str | Path | None = None,
    keyframe_ratios: Iterable[float] = (0.2, 0.4, 0.6, 0.8),
) -> dict:
    mp4_p = Path(mp4_path)
    mp4_p.parent.mkdir(parents=True, exist_ok=True)

    if blend_path:
        bp = Path(blend_path)
        bp.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(bp))

    saved_keyframes: list[str] = []
    if keyframe_dir:
        kd = Path(keyframe_dir)
        kd.mkdir(parents=True, exist_ok=True)
        scene.render.image_settings.media_type = "IMAGE"
        scene.render.image_settings.file_format = "PNG"
        f_span = max(1, scene.frame_end - scene.frame_start)
        for idx, ratio in enumerate(keyframe_ratios, start=1):
            frame_num = scene.frame_start + int(round(f_span * ratio))
            frame_num = max(scene.frame_start, min(scene.frame_end, frame_num))
            scene.frame_set(frame_num)
            out_png = kd / f"repro_{idx:02d}.png"
            scene.render.filepath = str(out_png)
            bpy.ops.render.render(write_still=True)
            saved_keyframes.append(str(out_png))

    scene.render.image_settings.media_type = "VIDEO"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.filepath = str(mp4_p)
    bpy.ops.render.render(animation=True)

    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    stats = {
        "mp4_path": str(mp4_p),
        "mp4_bytes": mp4_p.stat().st_size if mp4_p.exists() else 0,
        "blend_path": str(blend_path) if blend_path else None,
        "keyframes": saved_keyframes,
        "blender_version": bpy.app.version_string,
        "render_engine": scene.render.engine,
        "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        "frames": [scene.frame_start, scene.frame_end],
        "fps": scene.render.fps,
        "object_count": len(bpy.data.objects),
        "mesh_count": len(meshes),
        "total_polygons": sum(len(o.data.polygons) for o in meshes),
        "material_count": len(bpy.data.materials),
        "modifier_count": sum(len(o.modifiers) for o in meshes),
    }
    print("RENDER_STATS_JSON:" + json.dumps(stats, ensure_ascii=False))
    return stats
