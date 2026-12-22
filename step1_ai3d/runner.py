"""Unified CLI runner for the Colab-ready AI3D pipeline (`step1_ai3d`).

Usage:
  python -m step1_ai3d.runner --spec step1_ai3d/sample_starship_turret.json --provider mock --dry-run
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _SCRIPT_DIR.parents[0]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from step1_ai3d import stage1_blockout, stage2_detail, stage3_mesh, stage4_clean, stage5_rig_lookdev
from step1_ai3d.common import (
    REPO_ROOT,
    find_blender_executable,
    get_blender_version,
    load_and_validate_spec,
    load_env_file,
    write_json,
)


def build_video_spec_bridge(spec: dict, out_dir: Path, manifest: dict) -> dict:
    vb = spec.get("videoBridge", {})
    fps = int(vb.get("fps", 24))
    dur = float(vb.get("sceneDurationSec", 2.5))
    frames = int(round(fps * dur))
    res = spec.get("resolution", [1024, 1024])
    before = manifest["meshStats"].get("beforeRemesh", {})
    after = manifest["meshStats"].get("afterRemesh", {})

    def _rel(p: str | None) -> str | None:
        if not p:
            return None
        try:
            return str(Path(p).resolve().relative_to(REPO_ROOT.resolve())).replace("\\", "/")
        except ValueError:
            return str(Path(p).resolve()).replace("\\", "/")

    scenes = [
        {"id": "stage1_blockout", "order": 1, "label": "Stage 1: Blender Blockout",
         "image": _rel(manifest["outputs"].get("blockoutImage")), "durationSec": dur, "durationInFrames": frames},
        {"id": "stage2_detail_concept", "order": 2, "label": "Stage 2: Gemini Detail",
         "image": _rel(manifest["outputs"].get("detailConceptImage")), "durationSec": dur, "durationInFrames": frames},
        {"id": "stage3_mesh_wireframe", "order": 3, "label": "Stage 3: Wireframe Topology",
         "caption": f"{before.get('polygons', 0)} -> {after.get('polygons', 0)} polys",
         "image": _rel(manifest["outputs"].get("wireframeImage")), "durationSec": dur, "durationInFrames": frames},
        {"id": "stage4_final_render", "order": 4, "label": "Stage 4: Final Render",
         "caption": f"textureMode={manifest.get('textureMode', 'preserve_pbr')}",
         "image": _rel(manifest["outputs"].get("finalRenderImage")), "durationSec": dur, "durationInFrames": frames},
    ]
    return {
        "schemaVersion": "1.1.0",
        "jobId": spec["jobId"],
        "title": vb.get("title", f"AI3D — {spec['jobId']}"),
        "fps": fps,
        "width": int(res[0]),
        "height": int(res[1]),
        "totalDurationSec": round(dur * len(scenes), 3),
        "totalFrames": frames * len(scenes),
        "provider3d": manifest["provider3d"],
        "scenes": scenes,
        "extraAssets": {
            "cleanGlb": _rel(manifest["outputs"].get("cleanGlb")),
            "cleanBlend": _rel(manifest["outputs"].get("cleanBlend")),
        },
        "manifestPath": _rel(str(out_dir / "ai3d_manifest.json")),
    }


def run_pipeline(
    spec_path: Path,
    provider_override: str | None = None,
    stage: str = "all",
    texture_mode: str | None = None,
    out_root: Path | None = None,
    blender_bin_arg: str | None = None,
    auto_crop: bool = False,
    candidates: int | None = None,
    turntable_frames: int | None = None,
    dry_run: bool = False,
    force_gemini_live: bool = False,
) -> dict:
    load_env_file(REPO_ROOT)
    spec = load_and_validate_spec(spec_path)
    job_id = spec["jobId"]
    provider = (provider_override or spec["provider3d"]).strip().lower()
    tmode = str(texture_mode or (spec.get("remesh") or {}).get("textureMode", "preserve_pbr")).strip().lower()

    out_dir = (out_root or (REPO_ROOT / "out" / "ai3d")) / job_id
    out_dir.mkdir(parents=True, exist_ok=True)

    blender_bin = None if dry_run else find_blender_executable(blender_bin_arg)
    blender_ver = get_blender_version(blender_bin) if blender_bin else None

    t0 = time.perf_counter()
    s1 = s2 = s3 = s4 = s5 = {}

    if stage in ("all", "blockout"):
        s1 = stage1_blockout.run_stage1(spec_path, out_dir, blender_bin=blender_bin, dry_run=dry_run)
    if stage in ("all", "detail"):
        in_img = Path(s1["primaryImage"]) if s1 else (out_dir / "01_blockout.png")
        use_mock = (provider == "mock" or dry_run) and not force_gemini_live
        s2 = stage2_detail.run_stage2(in_img, spec_path, out_dir, candidates=candidates, auto_crop=auto_crop, mock=use_mock)
    if stage in ("all", "mesh"):
        in_img = Path(s2["primaryImage"]) if s2 else (out_dir / "02_detail_concept.png")
        b_blend = Path(s1["blendPath"]) if s1.get("blendPath") else None
        s3 = stage3_mesh.run_stage3(in_img, spec_path, out_dir, provider_name=provider, blockout_blend=b_blend, blender_bin=blender_bin)
    if stage in ("all", "clean"):
        in_glb = Path(s3["outputGlb"]) if s3 else (out_dir / "03_generated_raw.glb")
        s4 = stage4_clean.run_stage4(in_glb, spec_path, out_dir, blender_bin=blender_bin, texture_mode=tmode, turntable_frames=turntable_frames, dry_run=dry_run)
    if stage == "rig_lookdev":
        in_glb = Path(s4["cleanGlb"]) if s4.get("cleanGlb") else (out_dir / "04_clean_model.glb")
        s5 = stage5_rig_lookdev.run_stage5(
            out_dir=out_dir / "rig_lookdev",
            in_glb=in_glb if in_glb.is_file() else None,
            blender_bin=blender_bin,
            procedural_demo=not in_glb.is_file(),
            dry_run=dry_run,
        )

    manifest = {
        "schemaVersion": "1.1.0",
        "jobId": job_id,
        "stage": stage,
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "specPath": str(spec_path.resolve()),
        "provider3d": provider,
        "textureMode": tmode,
        "dryRun": dry_run,
        "blenderVersion": blender_ver,
        "totalElapsedSec": round(time.perf_counter() - t0, 3),
        "stageTimingsSec": {
            "stage1_blockout": s1.get("elapsedSec"),
            "stage2_detail": s2.get("elapsedSec"),
            "stage3_image_to_3d": s3.get("elapsedSec"),
            "stage4_clean": s4.get("elapsedSec"),
        },
        "meshStats": {
            "blockout": {"vertices": s1.get("vertices", 0), "polygons": s1.get("polygons", 0)},
            "beforeRemesh": s4.get("beforeRemesh", {}),
            "afterRemesh": s4.get("afterRemesh", {}),
        },
        "outputs": {
            "blockoutBlend": s1.get("blendPath"),
            "blockoutImage": s1.get("primaryImage"),
            "detailConceptImage": s2.get("primaryImage"),
            "rawModelGlb": s3.get("outputGlb"),
            "cleanGlb": s4.get("cleanGlb"),
            "cleanBlend": s4.get("cleanBlend"),
            "wireframeImage": s4.get("wireframeImage"),
            "finalRenderImage": s4.get("finalRenderImage"),
            "croppedParts": s2.get("croppedParts", []),
        },
        "stages": {"stage1": s1, "stage2": s2, "stage3": s3, "stage4": s4, "stage5": s5},
    }
    write_json(out_dir / "ai3d_manifest.json", manifest)
    if stage == "all":
        write_json(out_dir / "video_spec_bridge.json", build_video_spec_bridge(spec, out_dir, manifest))
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Colab-ready AI3D Pipeline Runner")
    parser.add_argument("--spec", type=str, required=True)
    parser.add_argument("--provider", type=str, default=None)
    parser.add_argument("--stage", type=str, default="all", choices=["all", "blockout", "detail", "mesh", "clean", "rig_lookdev"])
    parser.add_argument("--texture-mode", type=str, default=None, choices=["preserve_pbr", "remesh_bake", "clay_gunmetal"])
    parser.add_argument("--out-root", type=str, default=None)
    parser.add_argument("--blender-bin", type=str, default=None)
    parser.add_argument("--auto-crop", action="store_true")
    parser.add_argument("--candidates", type=int, default=None)
    parser.add_argument("--turntable-frames", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force-gemini-live", action="store_true")
    args = parser.parse_args()
    manifest = run_pipeline(
        spec_path=Path(args.spec),
        provider_override=args.provider,
        stage=args.stage,
        texture_mode=args.texture_mode,
        out_root=Path(args.out_root) if args.out_root else None,
        blender_bin_arg=args.blender_bin,
        auto_crop=args.auto_crop,
        candidates=args.candidates,
        turntable_frames=args.turntable_frames,
        dry_run=args.dry_run,
        force_gemini_live=args.force_gemini_live,
    )
    print(json.dumps({"jobId": manifest["jobId"], "stage": manifest["stage"], "provider3d": manifest["provider3d"],
                      "textureMode": manifest["textureMode"], "outputs": manifest["outputs"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
