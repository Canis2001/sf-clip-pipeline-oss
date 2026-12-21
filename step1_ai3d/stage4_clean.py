"""Stage 4: Headless Blender normalization, PBR-preserving cleanup/bake & comparison renders.

Fixes the legacy PBR overwrite bug by supporting 3 explicit `remesh.textureMode` options:
  - preserve_pbr  (default): normalize scale/ground + optional UV-safe Decimate; keeps original PBR materials/UVs
  - remesh_bake            : remesh + Smart UV + Cycles DIFFUSE Color bake from high-res source duplicate
  - clay_gunmetal          : assign satin gunmetal clay material for silhouette review

Uses OPTIX -> CUDA -> CPU auto-detection (`configure_cycles_device`) + OIDN denoising.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import time
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _SCRIPT_DIR.parents[0]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def _parse_args(argv: list[str]) -> argparse.Namespace:
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    parser = argparse.ArgumentParser(description="Stage 4: Blender PBR-preserving cleanup, bake & renders")
    parser.add_argument("--in-blender", action="store_true")
    parser.add_argument("--input-model", type=str, required=True)
    parser.add_argument("--spec", type=str, required=True)
    parser.add_argument("--out-dir", type=str, required=True)
    parser.add_argument("--blender-bin", type=str, default=None)
    parser.add_argument("--texture-mode", type=str, default=None)
    parser.add_argument("--turntable-frames", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def _assign_gunmetal(asset) -> None:
    import bpy  # type: ignore

    mat = bpy.data.materials.new(name="AI3D_Clean_Gunmetal")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (0.28, 0.31, 0.35, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.72
        bsdf.inputs["Roughness"].default_value = 0.36
    asset.data.materials.clear()
    asset.data.materials.append(mat)


def _bake_diffuse_from_source(scene, source_obj, target_obj, bake_res: int, out_dir: Path) -> bool:
    import bpy  # type: ignore

    if not any(m is not None for m in source_obj.data.materials):
        return False

    bpy.ops.object.select_all(action="DESELECT")
    target_obj.select_set(True)
    bpy.context.view_layer.objects.active = target_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")

    img = bpy.data.images.new(name="AI3D_BakedAlbedo", width=bake_res, height=bake_res, alpha=False)
    mat = bpy.data.materials.new(name="AI3D_RemeshBaked_PBR")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = img
    nt.nodes.active = tex_node
    if bsdf is not None:
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.45
        bsdf.inputs["Roughness"].default_value = 0.42
    target_obj.data.materials.clear()
    target_obj.data.materials.append(mat)

    prev_samples = scene.cycles.samples
    scene.cycles.samples = 16
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = 0.05
    scene.render.bake.use_pass_direct = False
    scene.render.bake.use_pass_indirect = False
    scene.render.bake.use_pass_color = True
    bpy.ops.object.select_all(action="DESELECT")
    source_obj.select_set(True)
    target_obj.select_set(True)
    bpy.context.view_layer.objects.active = target_obj
    bpy.ops.object.bake(type="DIFFUSE")
    scene.cycles.samples = prev_samples

    bake_path = out_dir / "04_baked_albedo.png"
    img.filepath_raw = str(bake_path.resolve())
    img.file_format = "PNG"
    img.save()
    return True


def _run_inside_blender(input_model: Path, spec_path: Path, out_dir: Path, texture_override: str | None, turntable_override: int | None) -> None:
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore

    from step1_ai3d.common import configure_cycles_device

    with spec_path.open("r", encoding="utf-8") as f:
        spec = json.load(f)

    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    col = scene.collection

    ext = input_model.suffix.lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(input_model.resolve()))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(input_model.resolve()))
    else:
        raise ValueError(f"Unsupported 3D format '{ext}'. Expected .glb, .gltf, or .obj.")

    mesh_objs = [o for o in scene.objects if o.type == "MESH"]
    if not mesh_objs:
        raise RuntimeError(f"No mesh objects found in {input_model}.")

    bpy.ops.object.select_all(action="DESELECT")
    for obj in mesh_objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(mesh_objs) > 1:
        bpy.ops.object.join()

    asset = bpy.context.active_object
    asset.name = "AI3D_Asset"

    def mesh_stats(obj) -> dict:
        m = obj.data
        m.calc_loop_triangles()
        d = obj.dimensions
        return {
            "vertices": len(m.vertices),
            "polygons": len(m.polygons),
            "triangles": len(m.loop_triangles),
            "dimensions": [round(d.x, 4), round(d.y, 4), round(d.z, 4)],
            "materials": len(m.materials),
        }

    before_stats = mesh_stats(asset)

    remesh_cfg = spec.get("remesh", {})
    remesh_mode = str(remesh_cfg.get("mode", "VOXEL")).upper()
    texture_mode = str(texture_override or remesh_cfg.get("textureMode", "preserve_pbr")).strip().lower()
    decimate_ratio = float(remesh_cfg.get("decimateRatio", 1.0))
    bake_res = int(remesh_cfg.get("bakeResolution", 1024))
    voxel_size = float(spec.get("remeshVoxelSize", 0.035))
    adaptivity = float(remesh_cfg.get("adaptivity", 0.0))
    target_size = float(remesh_cfg.get("targetSize", 2.0))
    quad_target_faces = int(remesh_cfg.get("quadTargetFaces", 8000))
    turntable_frames = int(turntable_override if turntable_override is not None else remesh_cfg.get("turntableFrames", 0))

    # Normalize scale and ground bottom Z to 0
    bpy.context.view_layer.update()
    corners = [asset.matrix_world @ Vector(c) for c in asset.bound_box]
    min_v = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    max_v = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
    norm_scale = target_size / max(max_v.x - min_v.x, max_v.y - min_v.y, max_v.z - min_v.z, 1e-6)
    asset.scale = (norm_scale, norm_scale, norm_scale)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    bpy.context.view_layer.update()
    corners = [asset.matrix_world @ Vector(c) for c in asset.bound_box]
    min_v = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    max_v = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
    asset.location = (-((min_v.x + max_v.x) * 0.5), -((min_v.y + max_v.y) * 0.5), -min_v.z)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    active_device = configure_cycles_device(scene, spec.get("renderDevice", "AUTO"))
    applied_mode = "PRESERVE_ORIGINAL"
    baked_pbr = False

    if texture_mode == "preserve_pbr":
        if 0.05 <= decimate_ratio < 0.999:
            dmod = asset.modifiers.new(name="UVSafeDecimate", type="DECIMATE")
            dmod.ratio = decimate_ratio
            bpy.ops.object.modifier_apply(modifier=dmod.name)
            applied_mode = f"DECIMATE_{decimate_ratio:.2f}"
        if len(asset.data.materials) == 0:
            _assign_gunmetal(asset)
    else:
        source_dup = None
        if texture_mode == "remesh_bake" and len(asset.data.materials) > 0:
            source_dup = asset.copy()
            source_dup.data = asset.data.copy()
            source_dup.name = "AI3D_HighResSource"
            col.objects.link(source_dup)

        bpy.ops.object.select_all(action="DESELECT")
        asset.select_set(True)
        bpy.context.view_layer.objects.active = asset
        if remesh_mode == "QUAD":
            try:
                bpy.ops.object.quadriflow_remesh(target_faces=quad_target_faces, use_preserve_sharp=True)
                applied_mode = "QUAD"
            except Exception:
                applied_mode = "VOXEL_FALLBACK"
        if applied_mode != "QUAD":
            mod = asset.modifiers.new(name="VoxelRemesh", type="REMESH")
            mod.mode = "VOXEL"
            mod.voxel_size = max(0.005, voxel_size)
            mod.adaptivity = adaptivity
            mod.use_smooth_shade = True
            bpy.ops.object.modifier_apply(modifier=mod.name)
            applied_mode = "VOXEL" if applied_mode != "VOXEL_FALLBACK" else "VOXEL_FALLBACK"

        if texture_mode == "remesh_bake" and source_dup is not None:
            try:
                baked_pbr = _bake_diffuse_from_source(scene, source_dup, asset, bake_res, out_dir)
            except Exception:
                baked_pbr = False
            bpy.data.objects.remove(source_dup, do_unlink=True)
            if not baked_pbr:
                _assign_gunmetal(asset)
        else:
            _assign_gunmetal(asset)

    try:
        bpy.ops.object.shade_smooth_by_angle()
    except Exception:
        bpy.ops.object.shade_smooth()

    after_stats = mesh_stats(asset)

    clean_glb = out_dir / "04_clean_model.glb"
    bpy.ops.object.select_all(action="DESELECT")
    asset.select_set(True)
    bpy.context.view_layer.objects.active = asset
    bpy.ops.export_scene.gltf(filepath=str(clean_glb.resolve()), export_format="GLB", use_selection=True, export_apply=True)

    clean_blend = out_dir / "04_clean_model.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(clean_blend.resolve()))

    # Studio preview renders
    bpy.context.view_layer.update()
    corners = [asset.matrix_world @ Vector(c) for c in asset.bound_box]
    min_v = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    max_v = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
    center = (min_v + max_v) * 0.5
    dims = max_v - min_v
    radius = max(dims.x, dims.y, dims.z, 0.4) * 0.5

    world = bpy.data.worlds.new("FinalStudioWorld")
    scene.world = world
    world.use_nodes = True
    bg_node = world.node_tree.nodes.get("Background")
    if bg_node is not None:
        bg_node.inputs[0].default_value = (0.14, 0.16, 0.20, 1.0)
        bg_node.inputs[1].default_value = 0.75

    def add_area_light(name: str, loc, target, energy: float, size: float, color=(1.0, 1.0, 1.0)):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        col.objects.link(lobj)
        lobj.location = loc
        lobj.rotation_euler = (target - loc).to_track_quat("-Z", "Y").to_euler()

    add_area_light("KeyLight", center + Vector((radius * 2.8, -radius * 2.5, radius * 2.9)), center, 165.0 * radius, radius * 2.2, (1.0, 0.96, 0.90))
    add_area_light("FillLight", center + Vector((-radius * 2.7, -radius * 1.9, radius * 1.4)), center, 62.0 * radius, radius * 3.0, (0.78, 0.88, 1.0))
    add_area_light("RimLight", center + Vector((-radius * 1.0, radius * 2.8, radius * 2.4)), center, 130.0 * radius, radius * 1.8, (0.86, 0.94, 1.0))

    res_w, res_h = int(spec.get("resolution", [1024, 1024])[0]), int(spec.get("resolution", [1024, 1024])[1])
    scene.cycles.samples = int(spec.get("renderSamples", 24))
    scene.cycles.max_bounces = 4
    scene.render.resolution_x = res_w
    scene.render.resolution_y = res_h
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    vt_items = [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
    scene.view_settings.view_transform = "AgX" if "AgX" in vt_items else "Filmic"

    cam_data = bpy.data.cameras.new(name="FinalCamera")
    cam_obj = bpy.data.objects.new(name="FinalCamera", object_data=cam_data)
    col.objects.link(cam_obj)
    scene.camera = cam_obj

    def aim(angle_name: str):
        dist = radius * 3.8
        if angle_name == "front_ortho":
            cam_data.type = "ORTHO"
            cam_data.ortho_scale = radius * 2.6
            loc = center + Vector((0.0, -dist, 0.0))
        elif angle_name == "side_ortho":
            cam_data.type = "ORTHO"
            cam_data.ortho_scale = radius * 2.6
            loc = center + Vector((dist, 0.0, 0.0))
        elif angle_name == "top_ortho":
            cam_data.type = "ORTHO"
            cam_data.ortho_scale = radius * 2.6
            loc = center + Vector((0.0, -0.01, dist))
        else:
            cam_data.type = "PERSP"
            cam_data.lens = 50.0
            loc = center + Vector((dist * 0.72, -dist * 0.78, dist * 0.42))
        cam_obj.location = loc
        cam_obj.rotation_euler = (center - loc).to_track_quat("-Z", "Y").to_euler()

    final_png = out_dir / "04_final_render.png"
    rendered_angles: list[str] = []
    for idx, angle in enumerate(list(spec.get("cameraAngles", ["three_quarter"]))):
        aim(angle)
        target_path = final_png if idx == 0 else out_dir / f"04_final_render_{angle}.png"
        scene.render.filepath = str(target_path.resolve())
        bpy.ops.render.render(write_still=True)
        rendered_angles.append(str(target_path))

    # Wireframe diagnostic render
    wire_png = out_dir / "03_mesh_wireframe.png"
    orig_mats = list(asset.data.materials)
    wmat = bpy.data.materials.new("WireDiagMat")
    wmat.use_nodes = True
    wnt = wmat.node_tree
    wnt.nodes.clear()
    out_n = wnt.nodes.new("ShaderNodeOutputMaterial")
    mix_n = wnt.nodes.new("ShaderNodeMixShader")
    wf_n = wnt.nodes.new("ShaderNodeWireframe")
    wf_n.inputs["Size"].default_value = 0.008
    bsdf_b = wnt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf_b.inputs["Base Color"].default_value = (0.14, 0.16, 0.20, 1.0)
    em_w = wnt.nodes.new("ShaderNodeEmission")
    em_w.inputs["Color"].default_value = (0.28, 0.90, 1.0, 1.0)
    em_w.inputs["Strength"].default_value = 1.6
    wnt.links.new(wf_n.outputs["Fac"], mix_n.inputs["Fac"])
    wnt.links.new(bsdf_b.outputs["BSDF"], mix_n.inputs[1])
    wnt.links.new(em_w.outputs["Emission"], mix_n.inputs[2])
    wnt.links.new(mix_n.outputs["Shader"], out_n.inputs["Surface"])
    asset.data.materials.clear()
    asset.data.materials.append(wmat)
    aim("three_quarter")
    scene.render.filepath = str(wire_png.resolve())
    bpy.ops.render.render(write_still=True)
    asset.data.materials.clear()
    for m in orig_mats:
        asset.data.materials.append(m)

    turntable_list: list[str] = []
    if turntable_frames > 0:
        tt_dir = out_dir / "turntable"
        tt_dir.mkdir(parents=True, exist_ok=True)
        cam_data.type = "PERSP"
        cam_data.lens = 50.0
        dist = radius * 3.8
        for i in range(turntable_frames):
            ang = 2.0 * math.pi * (i / turntable_frames)
            loc = center + Vector((math.sin(ang) * dist, -math.cos(ang) * dist, dist * 0.34))
            cam_obj.location = loc
            cam_obj.rotation_euler = (center - loc).to_track_quat("-Z", "Y").to_euler()
            fp = tt_dir / f"frame_{i + 1:04d}.png"
            scene.render.filepath = str(fp.resolve())
            bpy.ops.render.render(write_still=True)
            turntable_list.append(str(fp))

    meta = {
        "stage": "04_blender_clean",
        "mode": "blender_headless",
        "renderDevice": active_device,
        "textureMode": texture_mode,
        "remeshMode": applied_mode,
        "bakedPbr": baked_pbr,
        "beforeRemesh": before_stats,
        "afterRemesh": after_stats,
        "cleanGlb": str(clean_glb),
        "cleanBlend": str(clean_blend),
        "wireframeImage": str(wire_png),
        "finalRenderImage": str(final_png),
        "renderedAngles": rendered_angles,
        "turntableFrames": turntable_list,
        "elapsedSec": round(time.perf_counter() - t0, 3),
    }
    with (out_dir / "04_remesh_meta.json").open("w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


def _run_dry_run_fallback(input_model: Path, spec: dict, out_dir: Path, texture_mode: str) -> dict:
    from step1_ai3d.common import write_json, write_solid_png

    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)
    clean_glb = out_dir / "04_clean_model.glb"
    shutil.copy2(input_model, clean_glb)
    wire_png = out_dir / "03_mesh_wireframe.png"
    final_png = out_dir / "04_final_render.png"
    write_solid_png(wire_png, 256, 256, (30, 56, 78))
    write_solid_png(final_png, 256, 256, (92, 102, 118))
    meta = {
        "stage": "04_blender_clean",
        "mode": "dry_run_fallback",
        "renderDevice": "NONE",
        "textureMode": texture_mode,
        "remeshMode": "DRY_RUN",
        "bakedPbr": False,
        "beforeRemesh": {"vertices": 8, "polygons": 6, "triangles": 12, "materials": 0},
        "afterRemesh": {"vertices": 8, "polygons": 6, "triangles": 12, "materials": 0},
        "cleanGlb": str(clean_glb),
        "cleanBlend": None,
        "wireframeImage": str(wire_png),
        "finalRenderImage": str(final_png),
        "renderedAngles": [str(final_png)],
        "turntableFrames": [],
        "elapsedSec": round(time.perf_counter() - t0, 3),
    }
    write_json(out_dir / "04_remesh_meta.json", meta)
    return meta


def run_stage4(
    input_model: Path,
    spec_path: Path,
    out_dir: Path,
    blender_bin: Path | None = None,
    texture_mode: str | None = None,
    turntable_frames: int | None = None,
    dry_run: bool = False,
) -> dict:
    from step1_ai3d.common import find_blender_executable, load_and_validate_spec, read_json, run_blender_script

    if not input_model.is_file():
        raise FileNotFoundError(f"Stage 4 input model not found: {input_model}")
    spec = load_and_validate_spec(spec_path)
    tmode = str(texture_mode or (spec.get("remesh") or {}).get("textureMode", "preserve_pbr")).strip().lower()
    if dry_run:
        return _run_dry_run_fallback(input_model, spec, out_dir, tmode)
    exe = blender_bin or find_blender_executable()
    if exe is None:
        raise FileNotFoundError("Blender executable not found. Run on Colab GPU or pass --dry-run.")
    sargs = [
        "--in-blender",
        "--input-model", str(input_model.resolve()),
        "--spec", str(spec_path.resolve()),
        "--out-dir", str(out_dir.resolve()),
        "--texture-mode", tmode,
    ]
    if turntable_frames is not None:
        sargs.extend(["--turntable-frames", str(int(turntable_frames))])
    res = run_blender_script(exe, Path(__file__).resolve(), sargs, timeout_sec=600)
    if res.returncode != 0:
        raise RuntimeError(f"Stage 4 Blender failed (rc={res.returncode}):\n{res.stderr[-1000:]}\n{res.stdout[-500:]}")
    return read_json(out_dir / "04_remesh_meta.json")


def main() -> int:
    args = _parse_args(sys.argv)
    if args.in_blender:
        _run_inside_blender(Path(args.input_model), Path(args.spec), Path(args.out_dir), args.texture_mode, args.turntable_frames)
        return 0
    meta = run_stage4(
        Path(args.input_model),
        Path(args.spec),
        Path(args.out_dir),
        Path(args.blender_bin) if args.blender_bin else None,
        args.texture_mode,
        args.turntable_frames,
        args.dry_run,
    )
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
