"""Stage 1: Headless Blender blockout generator and viewport renderer.

Upgraded for Colab-unified execution:
  - Adds starship presets (`starship_bridge`, `starship_turret`, `starship_nacelle`)
  - Uses OPTIX -> CUDA -> CPU auto-detection (`configure_cycles_device`) + OIDN denoising
  - Zero third-party deps in `--dry-run` (pure-stdlib PNG fallback)
"""

from __future__ import annotations

import argparse
import json
import math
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
    parser = argparse.ArgumentParser(description="Stage 1: Blender blockout generator")
    parser.add_argument("--in-blender", action="store_true", help="Internal flag when invoked by Blender.")
    parser.add_argument("--spec", type=str, required=True, help="Path to job Spec JSON.")
    parser.add_argument("--out-dir", type=str, required=True, help="Output directory for Stage 1 artifacts.")
    parser.add_argument("--blender-bin", type=str, default=None, help="Explicit Blender executable path.")
    parser.add_argument("--dry-run", action="store_true", help="Generate fallback preview without Blender.")
    return parser.parse_args(argv)


def _run_inside_blender(spec_path: Path, out_dir: Path) -> None:
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore

    from step1_ai3d.common import configure_cycles_device

    with spec_path.open("r", encoding="utf-8") as f:
        spec = json.load(f)

    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()

    preset_cfg = spec["blockoutPreset"]
    preset_name = preset_cfg["presetName"]
    input_blend = preset_cfg.get("inputBlendPath")

    if input_blend and Path(input_blend).is_file():
        bpy.ops.wm.open_mainfile(filepath=str(Path(input_blend).resolve()))
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)

    scene = bpy.context.scene
    col = scene.collection

    def make_clay_material(name: str = "Blockout_Clay", color=(0.68, 0.70, 0.73, 1.0), roughness: float = 0.62):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = color
            bsdf.inputs["Metallic"].default_value = 0.08
            bsdf.inputs["Roughness"].default_value = roughness
        return mat

    clay_main = make_clay_material("Blockout_Clay_Main", (0.66, 0.69, 0.73, 1.0), 0.58)
    clay_dark = make_clay_material("Blockout_Clay_Dark", (0.34, 0.37, 0.42, 1.0), 0.50)

    def add_prim(ptype: str, name: str, loc, rot_deg=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0), mat=None, params=None):
        params = params or {}
        rot = tuple(math.radians(a) for a in rot_deg)
        if ptype == "cube":
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
        elif ptype == "cylinder":
            verts = int(params.get("vertices", 32))
            bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=0.5, depth=1.0, location=loc, rotation=rot)
        elif ptype == "uv_sphere":
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.5, location=loc, rotation=rot)
        elif ptype == "cone":
            bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.5, radius2=0.2, depth=1.0, location=loc, rotation=rot)
        elif ptype == "torus":
            bpy.ops.mesh.primitive_torus_add(
                major_segments=32,
                minor_segments=12,
                major_radius=float(params.get("major_radius", 0.5)),
                minor_radius=float(params.get("minor_radius", 0.12)),
                location=loc,
                rotation=rot,
            )
        else:
            raise ValueError(f"Unsupported primitive type: {ptype}")

        obj = bpy.context.active_object
        obj.name = name
        obj.scale = scale
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if ptype in ("cube", "cylinder"):
            bev = obj.modifiers.new(name="BlockoutBevel", type="BEVEL")
            bev.width = 0.018
            bev.segments = 2
            bpy.ops.object.modifier_apply(modifier=bev.name)
        if mat is not None:
            if len(obj.data.materials) == 0:
                obj.data.materials.append(mat)
            else:
                obj.data.materials[0] = mat
        return obj

    if not input_blend:
        if preset_name == "mecha_joint":
            add_prim("cube", "Base_Mount", (0.0, 0.0, 0.12), (0, 0, 0), (1.15, 0.72, 0.24), clay_dark)
            add_prim("cube", "Lower_Arm_Housing", (0.0, 0.0, 0.56), (0, -10, 0), (0.62, 0.58, 0.72), clay_main)
            add_prim("cube", "Lower_Armor_Front", (0.28, 0.0, 0.52), (0, -10, 0), (0.18, 0.66, 0.60), clay_main)
            add_prim("cylinder", "Main_Hinge_Drum", (0.0, 0.0, 0.98), (90, 0, 0), (0.86, 0.86, 0.82), clay_dark, {"vertices": 36})
            add_prim("cylinder", "Hinge_Cap_PosY", (0.0, 0.45, 0.98), (90, 0, 0), (0.58, 0.58, 0.14), clay_main, {"vertices": 24})
            add_prim("cylinder", "Hinge_Cap_NegY", (0.0, -0.45, 0.98), (90, 0, 0), (0.58, 0.58, 0.14), clay_main, {"vertices": 24})
            add_prim("cube", "Upper_Arm_Housing", (-0.18, 0.0, 1.48), (0, 22, 0), (0.60, 0.56, 0.78), clay_main)
            add_prim("cube", "Upper_Shoulder_Plate", (-0.42, 0.0, 1.56), (0, 22, 0), (0.22, 0.74, 0.66), clay_main)
            add_prim("cylinder", "Piston_Outer_L", (0.34, 0.34, 1.02), (0, 16, 0), (0.16, 0.16, 0.58), clay_dark, {"vertices": 20})
            add_prim("cylinder", "Piston_Rod_L", (0.24, 0.34, 1.38), (0, 16, 0), (0.08, 0.08, 0.48), clay_main, {"vertices": 16})
            add_prim("cylinder", "Piston_Outer_R", (0.34, -0.34, 1.02), (0, 16, 0), (0.16, 0.16, 0.58), clay_dark, {"vertices": 20})
            add_prim("cylinder", "Piston_Rod_R", (0.24, -0.34, 1.38), (0, 16, 0), (0.08, 0.08, 0.48), clay_main, {"vertices": 16})
            add_prim("cylinder", "Top_Socket_Collar", (-0.34, 0.0, 1.88), (0, 22, 0), (0.48, 0.48, 0.18), clay_dark, {"vertices": 28})
        elif preset_name == "starship_turret":
            add_prim("cylinder", "Barbette_Base", (0.0, 0.0, 0.16), (0, 0, 0), (1.35, 1.35, 0.32), clay_dark, {"vertices": 36})
            add_prim("torus", "Rotation_Ring", (0.0, 0.0, 0.30), (0, 0, 0), (1.28, 1.28, 0.35), clay_dark)
            add_prim("cube", "Turret_Core", (0.0, -0.06, 0.58), (0, 0, 0), (1.06, 1.22, 0.48), clay_main)
            add_prim("cube", "Turret_Mantlet", (0.0, 0.52, 0.56), (-14, 0, 0), (0.86, 0.34, 0.38), clay_dark)
            add_prim("cube", "Side_Cheek_L", (-0.58, -0.04, 0.54), (0, 16, 0), (0.26, 0.96, 0.36), clay_main)
            add_prim("cube", "Side_Cheek_R", (0.58, -0.04, 0.54), (0, -16, 0), (0.26, 0.96, 0.36), clay_main)
            add_prim("cylinder", "Barrel_L", (-0.24, 1.12, 0.62), (82, 0, 0), (0.16, 0.16, 1.28), clay_dark, {"vertices": 20})
            add_prim("cylinder", "Barrel_R", (0.24, 1.12, 0.62), (82, 0, 0), (0.16, 0.16, 1.28), clay_dark, {"vertices": 20})
            add_prim("cylinder", "Muzzle_L", (-0.24, 1.72, 0.70), (82, 0, 0), (0.22, 0.22, 0.20), clay_main, {"vertices": 20})
            add_prim("cylinder", "Muzzle_R", (0.24, 1.72, 0.70), (82, 0, 0), (0.22, 0.22, 0.20), clay_main, {"vertices": 20})
            add_prim("cube", "Sensor_Pod", (0.0, -0.32, 0.90), (0, 0, 0), (0.44, 0.42, 0.22), clay_dark)
        elif preset_name == "starship_bridge":
            add_prim("cylinder", "Deck_Plinth", (0.0, 0.0, 0.14), (0, 0, 0), (1.85, 1.60, 0.28), clay_dark, {"vertices": 40})
            add_prim("cube", "Bridge_Tier1", (0.0, -0.08, 0.46), (0, 0, 0), (1.42, 1.16, 0.38), clay_main)
            add_prim("cube", "Bridge_Tier2", (0.0, -0.14, 0.78), (0, 0, 0), (1.02, 0.88, 0.30), clay_main)
            add_prim("cube", "Viewport_Visor", (0.0, 0.40, 0.78), (0, 0, 0), (0.86, 0.18, 0.16), clay_dark)
            add_prim("cube", "Mast_Base", (0.0, -0.26, 1.08), (0, 0, 0), (0.34, 0.32, 0.42), clay_dark)
            add_prim("cube", "Sensor_Array_Arm", (0.0, -0.26, 1.32), (0, 0, 0), (1.12, 0.18, 0.12), clay_main)
            add_prim("cylinder", "Comm_Spire", (0.0, -0.26, 1.62), (0, 0, 0), (0.08, 0.08, 0.56), clay_dark, {"vertices": 16})
        elif preset_name == "starship_nacelle":
            add_prim("cylinder", "Nacelle_Core", (0.0, 0.0, 0.48), (90, 0, 0), (0.56, 0.56, 2.20), clay_main, {"vertices": 32})
            add_prim("uv_sphere", "Collector_Dome", (0.0, 1.14, 0.48), (0, 0, 0), (0.52, 0.44, 0.52), clay_dark)
            add_prim("cone", "Aft_Taper", (0.0, -1.28, 0.48), (-90, 0, 0), (0.54, 0.54, 0.56), clay_dark)
            add_prim("cube", "Coil_Hood_L", (-0.30, -0.10, 0.52), (0, 0, 0), (0.14, 1.72, 0.28), clay_dark)
            add_prim("cube", "Coil_Hood_R", (0.30, -0.10, 0.52), (0, 0, 0), (0.14, 1.72, 0.28), clay_dark)
            add_prim("cube", "Pylon_Stub", (0.0, -0.18, 0.14), (0, 0, 0), (0.20, 0.84, 0.36), clay_main)
        elif preset_name == "arch_pillar":
            add_prim("cube", "Plinth_Base", (0.0, 0.0, 0.15), (0, 0, 0), (1.2, 1.2, 0.30), clay_dark)
            add_prim("cube", "Plinth_Step", (0.0, 0.0, 0.38), (0, 0, 0), (0.95, 0.95, 0.16), clay_main)
            add_prim("cylinder", "Column_Shaft", (0.0, 0.0, 1.16), (0, 0, 0), (0.62, 0.62, 1.40), clay_main, {"vertices": 24})
            add_prim("torus", "Shaft_Ring_Low", (0.0, 0.0, 0.52), (0, 0, 0), (0.66, 0.66, 0.45), clay_dark)
            add_prim("torus", "Shaft_Ring_High", (0.0, 0.0, 1.82), (0, 0, 0), (0.66, 0.66, 0.45), clay_dark)
            add_prim("cube", "Capital_Block", (0.0, 0.0, 1.98), (0, 0, 0), (1.05, 1.05, 0.24), clay_main)
            add_prim("cube", "Cornice_Top", (0.0, 0.0, 2.16), (0, 0, 0), (1.28, 1.28, 0.14), clay_dark)
        elif preset_name == "prop_crate":
            add_prim("cube", "Crate_Body", (0.0, 0.0, 0.50), (0, 0, 0), (1.40, 0.95, 0.92), clay_main)
            for sx in (-0.64, 0.64):
                for sy in (-0.42, 0.42):
                    add_prim("cube", f"Bumper_{sx:.1f}_{sy:.1f}", (sx, sy, 0.50), (0, 0, 0), (0.20, 0.20, 1.00), clay_dark)
            add_prim("cube", "Lid_Cap", (0.0, 0.0, 1.00), (0, 0, 0), (1.46, 1.00, 0.14), clay_dark)
            add_prim("cube", "Latch_Front", (0.0, -0.50, 0.72), (0, 0, 0), (0.38, 0.08, 0.22), clay_dark)

        for idx, prim in enumerate(preset_cfg.get("primitives", [])):
            add_prim(
                prim["type"],
                prim.get("name", f"CustomPrim_{idx:02d}"),
                tuple(prim["location"]),
                tuple(prim.get("rotationDeg", [0.0, 0.0, 0.0])),
                tuple(prim["scale"]),
                clay_main,
                prim.get("params", {}),
            )

    mesh_objs = [o for o in scene.objects if o.type == "MESH"]
    if not mesh_objs:
        raise RuntimeError("Blockout produced no mesh objects.")

    bpy.context.view_layer.update()
    min_v = Vector((float("inf"), float("inf"), float("inf")))
    max_v = Vector((float("-inf"), float("-inf"), float("-inf")))
    total_verts = 0
    total_polys = 0
    for obj in mesh_objs:
        total_verts += len(obj.data.vertices)
        total_polys += len(obj.data.polygons)
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            min_v.x = min(min_v.x, wc.x)
            min_v.y = min(min_v.y, wc.y)
            min_v.z = min(min_v.z, wc.z)
            max_v.x = max(max_v.x, wc.x)
            max_v.y = max(max_v.y, wc.y)
            max_v.z = max(max_v.z, wc.z)

    center = (min_v + max_v) * 0.5
    dims = max_v - min_v
    radius = max(dims.x, dims.y, dims.z, 0.4) * 0.5

    blend_path = out_dir / "01_blockout.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path.resolve()))

    world = bpy.data.worlds.new("BlockoutStudioWorld")
    scene.world = world
    world.use_nodes = True
    bg_node = world.node_tree.nodes.get("Background")
    if bg_node is not None:
        bg_node.inputs[0].default_value = (0.86, 0.88, 0.91, 1.0)
        bg_node.inputs[1].default_value = 0.85

    def add_area_light(name: str, loc, target, energy: float, size: float, color=(1.0, 1.0, 1.0)):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        col.objects.link(lobj)
        lobj.location = loc
        direction = target - lobj.location
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lobj

    add_area_light("KeyLight", center + Vector((radius * 2.8, -radius * 2.6, radius * 2.8)), center, 180.0 * radius, radius * 2.5, (1.0, 0.97, 0.93))
    add_area_light("FillLight", center + Vector((-radius * 2.6, -radius * 1.8, radius * 1.4)), center, 75.0 * radius, radius * 3.0, (0.88, 0.93, 1.0))
    add_area_light("RimLight", center + Vector((-radius * 1.2, radius * 2.8, radius * 2.2)), center, 120.0 * radius, radius * 2.0, (0.95, 0.97, 1.0))

    res_w, res_h = int(spec.get("resolution", [1024, 1024])[0]), int(spec.get("resolution", [1024, 1024])[1])
    active_device = configure_cycles_device(scene, spec.get("renderDevice", "AUTO"))
    scene.cycles.samples = min(int(spec.get("renderSamples", 24)), 32)
    scene.cycles.max_bounces = 4
    scene.render.resolution_x = res_w
    scene.render.resolution_y = res_h
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False
    vt_items = [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
    scene.view_settings.view_transform = "AgX" if "AgX" in vt_items else "Filmic"

    cam_data = bpy.data.cameras.new(name="BlockoutCamera")
    cam_obj = bpy.data.objects.new(name="BlockoutCamera", object_data=cam_data)
    col.objects.link(cam_obj)
    scene.camera = cam_obj

    def aim_camera(angle_name: str):
        dist = radius * 3.9
        if angle_name == "front_ortho":
            cam_data.type = "ORTHO"
            cam_data.ortho_scale = radius * 2.65
            loc = center + Vector((0.0, -dist, 0.0))
        elif angle_name == "side_ortho":
            cam_data.type = "ORTHO"
            cam_data.ortho_scale = radius * 2.65
            loc = center + Vector((dist, 0.0, 0.0))
        elif angle_name == "top_ortho":
            cam_data.type = "ORTHO"
            cam_data.ortho_scale = radius * 2.65
            loc = center + Vector((0.0, -0.01, dist))
        else:
            cam_data.type = "PERSP"
            cam_data.lens = 50.0
            loc = center + Vector((dist * 0.72, -dist * 0.78, dist * 0.42))
        cam_obj.location = loc
        cam_obj.rotation_euler = (center - loc).to_track_quat("-Z", "Y").to_euler()

    angles = list(spec.get("cameraAngles", ["three_quarter"]))
    rendered_images: list[str] = []
    primary_png = out_dir / "01_blockout.png"
    for idx, angle in enumerate(angles):
        aim_camera(angle)
        target_path = primary_png if idx == 0 else out_dir / f"01_blockout_{angle}.png"
        scene.render.filepath = str(target_path.resolve())
        bpy.ops.render.render(write_still=True)
        rendered_images.append(str(target_path))

    meta = {
        "stage": "01_blender_blockout",
        "mode": "blender_headless",
        "blenderVersion": bpy.app.version_string,
        "renderDevice": active_device,
        "presetName": preset_name,
        "objectCount": len(mesh_objs),
        "vertices": total_verts,
        "polygons": total_polys,
        "boundingBoxMin": [round(min_v.x, 4), round(min_v.y, 4), round(min_v.z, 4)],
        "boundingBoxMax": [round(max_v.x, 4), round(max_v.y, 4), round(max_v.z, 4)],
        "dimensions": [round(dims.x, 4), round(dims.y, 4), round(dims.z, 4)],
        "blendPath": str(blend_path),
        "primaryImage": str(primary_png),
        "renderedImages": rendered_images,
        "cameraAngles": angles,
        "resolution": [res_w, res_h],
        "elapsedSec": round(time.perf_counter() - t0, 3),
    }
    with (out_dir / "01_blockout_meta.json").open("w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


def _run_dry_run_fallback(spec: dict, out_dir: Path, reason: str) -> dict:
    from step1_ai3d.common import resolve_resolution, write_json, write_solid_png

    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)
    res_w, res_h = resolve_resolution(spec)
    angles = list(spec.get("cameraAngles", ["three_quarter"]))
    primary_png = out_dir / "01_blockout.png"
    rendered: list[str] = []
    for idx, angle in enumerate(angles):
        dst = primary_png if idx == 0 else out_dir / f"01_blockout_{angle}.png"
        write_solid_png(dst, min(res_w, 256), min(res_h, 256), (176, 184, 196))
        rendered.append(str(dst))

    meta = {
        "stage": "01_blender_blockout",
        "mode": "dry_run_fallback",
        "reason": reason,
        "presetName": spec["blockoutPreset"]["presetName"],
        "renderDevice": "NONE",
        "objectCount": 0,
        "vertices": 0,
        "polygons": 0,
        "blendPath": None,
        "primaryImage": str(primary_png),
        "renderedImages": rendered,
        "cameraAngles": angles,
        "resolution": [res_w, res_h],
        "elapsedSec": round(time.perf_counter() - t0, 3),
    }
    write_json(out_dir / "01_blockout_meta.json", meta)
    return meta


def run_stage1(spec_path: Path, out_dir: Path, blender_bin: Path | None = None, dry_run: bool = False) -> dict:
    from step1_ai3d.common import find_blender_executable, load_and_validate_spec, read_json, run_blender_script

    spec = load_and_validate_spec(spec_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    if dry_run:
        return _run_dry_run_fallback(spec, out_dir, "dry-run requested")
    exe = blender_bin or find_blender_executable()
    if exe is None:
        raise FileNotFoundError("Blender executable not found. Run on Colab GPU or pass --dry-run.")
    res = run_blender_script(
        exe,
        Path(__file__).resolve(),
        ["--in-blender", "--spec", str(spec_path.resolve()), "--out-dir", str(out_dir.resolve())],
        timeout_sec=300,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Stage 1 Blender failed (rc={res.returncode}):\n{res.stderr[-1000:]}\n{res.stdout[-500:]}")
    return read_json(out_dir / "01_blockout_meta.json")


def main() -> int:
    args = _parse_args(sys.argv)
    if args.in_blender:
        _run_inside_blender(Path(args.spec), Path(args.out_dir))
        return 0
    meta = run_stage1(Path(args.spec), Path(args.out_dir), Path(args.blender_bin) if args.blender_bin else None, args.dry_run)
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
