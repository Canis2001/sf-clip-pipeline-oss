#!/usr/bin/env python3
"""Generate real high-density GLB 3D assets on Google Colab GPU via Hunyuan3D-2.

Runs EXCLUSIVELY on Colab CUDA GPU (never locally).
Reads concept PNGs from --in-dir and writes GLBs to --out-dir:
  - lobster.glb
  - traveler.glb
  - satchel.glb
Also saves hy3d_meta.json recording vertex/face counts, elapsed times, and texture status.
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import sys
import time
from pathlib import Path


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Hunyuan3D-2 batch GLB generator for Colab GPU")
    p.add_argument("--in-dir", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--shape-model", default=os.environ.get("SFCP_HY3D_SHAPE_MODEL", "tencent/Hunyuan3D-2mini"))
    p.add_argument("--paint-model", default=os.environ.get("SFCP_HY3D_PAINT_MODEL", "tencent/Hunyuan3D-2"))
    p.add_argument("--skip-paint", action="store_true")
    p.add_argument("--steps", type=int, default=30)
    return p.parse_args()


def _remove_bg_to_rgba(src: Path, dst: Path) -> Path:
    from PIL import Image
    import numpy as np

    im = Image.open(src).convert("RGBA")
    arr = np.asarray(im, dtype=np.uint8).copy()
    # Simple seamless light-studio background flood/key fallback when rembg isn't present
    try:
        from rembg import remove  # type: ignore

        out_im = remove(im)
        out_im.save(dst)
        return dst
    except Exception:
        rgb = arr[:, :, :3].astype(np.float32)
        bg = rgb[0:10, 0:10].mean(axis=(0, 1))
        dist = np.linalg.norm(rgb - bg[None, None, :], axis=2)
        arr[:, :, 3] = np.where(dist < 22.0, 0, 255).astype(np.uint8)
        Image.fromarray(arr, mode="RGBA").save(dst)
        return dst


def main() -> int:
    if os.environ.get("SFCP_NO_LOCAL_COMPUTE", "").strip().lower() in ("1", "true", "yes", "on"):
        raise RuntimeError("Refusing to run Hunyuan3D locally (SFCP_NO_LOCAL_COMPUTE=1).")

    import torch  # type: ignore

    if not torch.cuda.is_available():
        raise RuntimeError("Hunyuan3D requires a CUDA GPU (Google Colab T4/L4/A100).")

    args = parse_args()
    in_dir = Path(args.in_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rgba_dir = out_dir / "_rgba"
    rgba_dir.mkdir(parents=True, exist_ok=True)

    gpu_name = torch.cuda.get_device_name(0)
    vram_gb = round(torch.cuda.get_device_properties(0).total_memory / (1024 ** 3), 2)
    print(f"HY3D_START gpu={gpu_name} vram_gb={vram_gb} shape={args.shape_model}", flush=True)

    assets = [
        ("lobster", in_dir / "hero_lobster_mount.png", out_dir / "lobster.glb"),
        ("traveler", in_dir / "hero_desert_traveler.png", out_dir / "traveler.glb"),
        ("satchel", in_dir / "prop_leather_satchel.png", out_dir / "satchel.glb"),
    ]
    for name, src, _ in assets:
        if not src.is_file():
            raise FileNotFoundError(f"Missing concept image for {name}: {src}")

    from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline  # type: ignore

    pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
        args.shape_model,
        subfolder="hunyuan3d-dit-v2-mini",
        torch_dtype=torch.float16,
    )
    moved = pipe.to("cuda")
    if moved is not None:
        pipe = moved

    meta: dict = {
        "gpu": gpu_name,
        "vram_gb": vram_gb,
        "shape_model": args.shape_model,
        "paint_model": None if args.skip_paint else args.paint_model,
        "assets": {},
    }

    raw_meshes = {}
    rgba_paths = {}
    for name, src, dst in assets:
        if dst.is_file() and dst.stat().st_size > 100_000:
            print(f"HY3D_SKIP {name} (already exists: {dst.stat().st_size} B)", flush=True)
            continue
        t0 = time.time()
        rgba_p = _remove_bg_to_rgba(src, rgba_dir / f"{name}_rgba.png")
        rgba_paths[name] = rgba_p
        print(f"HY3D_SHAPE_START {name} steps={args.steps}", flush=True)
        mesh = pipe(
            image=str(rgba_p),
            num_inference_steps=args.steps,
            octree_resolution=320 if vram_gb >= 18 else 256,
            generator=torch.manual_seed(42),
        )[0]
        dt = round(time.time() - t0, 2)
        verts = int(len(getattr(mesh, "vertices", [])))
        faces = int(len(getattr(mesh, "faces", [])))
        print(f"HY3D_SHAPE_OK {name} verts={verts} faces={faces} dt={dt}s", flush=True)
        mesh.export(str(dst))
        raw_meshes[name] = (mesh, dst)
        meta["assets"][name] = {
            "glb": str(dst),
            "bytes": dst.stat().st_size,
            "vertices": verts,
            "faces": faces,
            "shape_sec": dt,
            "textured": False,
        }

    del pipe
    gc.collect()
    torch.cuda.empty_cache()

    if not args.skip_paint and vram_gb >= 20 and raw_meshes:
        try:
            from hy3dgen.texgen import Hunyuan3DPaintPipeline  # type: ignore

            paint = Hunyuan3DPaintPipeline.from_pretrained(args.paint_model)
            for name, (mesh, dst) in raw_meshes.items():
                t0 = time.time()
                print(f"HY3D_PAINT_START {name}", flush=True)
                painted = paint(mesh, image=str(rgba_paths[name]))
                painted.export(str(dst))
                dt = round(time.time() - t0, 2)
                meta["assets"][name]["textured"] = True
                meta["assets"][name]["paint_sec"] = dt
                meta["assets"][name]["bytes"] = dst.stat().st_size
                print(f"HY3D_PAINT_OK {name} dt={dt}s bytes={dst.stat().st_size}", flush=True)
            del paint
            gc.collect()
            torch.cuda.empty_cache()
        except Exception as e:
            print(f"HY3D_PAINT_FALLBACK_PROCEDURAL reason={e}", flush=True)
    elif not args.skip_paint:
        print(f"HY3D_PAINT_SKIPPED vram_gb={vram_gb} (<20GB T4 uses crisp Blender PBR shaders)", flush=True)

    meta_path = out_dir / "hy3d_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("HY3D_ALL_DONE", json.dumps(meta), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
