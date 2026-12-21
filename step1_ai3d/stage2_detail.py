"""Stage 2: Gemini (Nano Banana) high-detail concept generation & part cropping.

Key-hygiene:
  - Reads GEMINI_API_KEY via `harness.keys.get("gemini")` first, then environment.
  - Never writes API keys to manifests or logs.
  - Zero hard third-party dependencies for `--mock` (stdlib PNG fallback if PIL/numpy absent).
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Sequence

_SCRIPT_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _SCRIPT_DIR.parents[0]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def _resolve_gemini_key() -> str:
    try:
        from harness import keys

        v = keys.get("gemini")
        if v:
            return str(v).strip()
    except Exception:
        pass
    return os.environ.get("GEMINI_API_KEY", "").strip()


def _parse_crop_arg(raw: str) -> tuple[int, int, int, int]:
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) != 4:
        raise ValueError(f"Invalid --crop format '{raw}'. Expected x,y,w,h (integers).")
    x, y, w, h = (int(p) for p in parts)
    if w <= 0 or h <= 0:
        raise ValueError(f"Invalid --crop dimensions '{raw}'. Width and height must be positive.")
    return x, y, w, h


def _clamp_box(x: int, y: int, w: int, h: int, img_w: int, img_h: int) -> tuple[int, int, int, int]:
    x0 = max(0, min(x, img_w - 1))
    y0 = max(0, min(y, img_h - 1))
    x1 = max(x0 + 1, min(x + w, img_w))
    y1 = max(y0 + 1, min(y + h, img_h))
    return x0, y0, x1 - x0, y1 - y0


def crop_regions(
    image_path: Path,
    out_dir: Path,
    manual_crops: Sequence[tuple[int, int, int, int]] = (),
    auto_crop: bool = False,
) -> list[dict]:
    try:
        import numpy as np  # type: ignore
        from PIL import Image  # type: ignore
    except ImportError:
        if not auto_crop and not manual_crops:
            return []
        part_path = out_dir / "02_part_01.png"
        shutil.copy2(image_path, part_path)
        return [{"index": 1, "source": "copy_fallback", "bbox": None, "path": str(part_path)}]

    img = Image.open(image_path).convert("RGBA")
    img_w, img_h = img.size
    boxes: list[tuple[str, tuple[int, int, int, int]]] = []
    for box in manual_crops:
        boxes.append(("manual", _clamp_box(box[0], box[1], box[2], box[3], img_w, img_h)))
    if auto_crop:
        arr = np.asarray(img.convert("RGB"), dtype=np.float32)
        pad = max(4, min(img_w, img_h) // 40)
        corners = np.concatenate(
            [
                arr[:pad, :pad].reshape(-1, 3),
                arr[:pad, -pad:].reshape(-1, 3),
                arr[-pad:, :pad].reshape(-1, 3),
                arr[-pad:, -pad:].reshape(-1, 3),
            ],
            axis=0,
        )
        bg = np.median(corners, axis=0)
        dist = np.linalg.norm(arr - bg[None, None, :], axis=2)
        ys, xs = np.where(dist > 18.0)
        if xs.size > 0 and ys.size > 0:
            margin = max(12, min(img_w, img_h) // 50)
            bx0, by0 = max(0, int(xs.min()) - margin), max(0, int(ys.min()) - margin)
            bx1, by1 = min(img_w, int(xs.max()) + margin), min(img_h, int(ys.max()) + margin)
            bw, bh = bx1 - bx0, by1 - by0
            boxes.append(("auto_full_bbox", (bx0, by0, bw, bh)))
            mid_y = by0 + bh // 2
            overlap = max(16, bh // 12)
            boxes.append(("auto_upper_part", _clamp_box(bx0, by0, bw, min(bh, (mid_y + overlap) - by0), img_w, img_h)))
            boxes.append(("auto_lower_part", _clamp_box(bx0, max(by0, mid_y - overlap), bw, by1 - max(by0, mid_y - overlap), img_w, img_h)))
        else:
            boxes.append(("auto_fallback_full", (0, 0, img_w, img_h)))

    results: list[dict] = []
    for idx, (source, (x, y, w, h)) in enumerate(boxes, start=1):
        part_path = out_dir / f"02_part_{idx:02d}.png"
        img.crop((x, y, x + w, y + h)).save(part_path)
        results.append({"index": idx, "source": source, "bbox": [x, y, w, h], "path": str(part_path)})
    return results


def _generate_mock_detail(input_image: Path, out_dir: Path, candidates: int) -> list[str]:
    saved: list[str] = []
    try:
        import numpy as np  # type: ignore
        from PIL import Image, ImageDraw, ImageEnhance, ImageFilter  # type: ignore

        base = Image.open(input_image).convert("RGB")
        for c_idx in range(1, candidates + 1):
            enhanced = ImageEnhance.Contrast(base).enhance(1.35 + 0.08 * (c_idx - 1))
            edges = base.convert("L").filter(ImageFilter.FIND_EDGES)
            edge_arr = np.asarray(edges, dtype=np.float32) / 255.0
            arr = np.asarray(enhanced, dtype=np.float32)
            tint = np.array([0.86, 0.90, 0.95], dtype=np.float32) if c_idx % 2 == 1 else np.array([0.92, 0.88, 0.84], dtype=np.float32)
            seam = np.clip((edge_arr - 0.14) * 3.0, 0.0, 1.0)
            shaded = arr * tint[None, None, :] * (1.0 - 0.50 * seam[:, :, None])
            out_img = Image.fromarray(np.clip(shaded, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
            draw = ImageDraw.Draw(out_img)
            draw.rectangle([12, 12, 310, 44], fill=(22, 28, 36, 200))
            draw.text((22, 22), f"MOCK DETAIL CONCEPT (cand {c_idx})", fill=(245, 196, 84, 255))
            out_path = out_dir / ("02_detail_concept.png" if c_idx == 1 else f"02_detail_concept_cand{c_idx}.png")
            out_img.save(out_path)
            saved.append(str(out_path))
        return saved
    except ImportError:
        for c_idx in range(1, candidates + 1):
            out_path = out_dir / ("02_detail_concept.png" if c_idx == 1 else f"02_detail_concept_cand{c_idx}.png")
            shutil.copy2(input_image, out_path)
            saved.append(str(out_path))
        return saved


def _extract_images_from_interaction(interaction) -> list[bytes]:
    images: list[bytes] = []
    out_img = getattr(interaction, "output_image", None)
    if out_img is not None and getattr(out_img, "data", None):
        raw = out_img.data
        images.append(base64.b64decode(raw) if isinstance(raw, str) else bytes(raw))
    if not images:
        for step in getattr(interaction, "steps", None) or []:
            contents = getattr(step, "content", None) or getattr(step, "outputs", None) or []
            if not isinstance(contents, list):
                contents = [contents]
            for item in contents:
                if getattr(item, "type", None) == "image" and getattr(item, "data", None):
                    data = item.data
                    images.append(base64.b64decode(data) if isinstance(data, str) else bytes(data))
    return images


def _generate_gemini_detail(input_image: Path, spec: dict, out_dir: Path, candidates: int) -> tuple[list[str], str]:
    api_key = _resolve_gemini_key()
    if not api_key:
        raise EnvironmentError(
            "GEMINI_API_KEY is not configured. Set it via `python -m harness key set gemini`, env var, "
            "or run Stage 2 with --mock."
        )
    from google import genai  # type: ignore

    gemini_cfg = spec.get("gemini", {})
    model = (
        gemini_cfg.get("model")
        or os.environ.get("SFCP_GEMINI_IMAGE_MODEL", "").strip()
        or os.environ.get("GEMINI_IMAGE_MODEL", "").strip()
        or "gemini-2.5-flash-image"
    )
    prompt_detail = spec["promptDetail"]
    full_prompt = (
        "Using the attached 3D blockout silhouette render strictly as structural geometry and camera reference, "
        "generate a high-detail hard-surface concept design image. Keep exact silhouette, proportions, and angle. "
        f"Detail instructions: {prompt_detail}"
    )
    b64_img = base64.b64encode(input_image.read_bytes()).decode("utf-8")
    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta", "timeout": 300_000})

    saved: list[str] = []
    for c_idx in range(1, candidates + 1):
        interaction = client.interactions.create(
            model=model,
            input=[
                {"type": "image", "mime_type": "image/png", "data": b64_img},
                {"type": "text", "text": full_prompt},
            ],
            response_modalities=["text", "image"],
            generation_config={"thinking_level": gemini_cfg.get("thinkingLevel", "medium")},
            response_format={
                "type": "image",
                "mime_type": "image/png",
                "aspect_ratio": gemini_cfg.get("aspectRatio", "1:1"),
                "image_size": gemini_cfg.get("imageSize", "2K"),
            },
        )
        img_blobs = _extract_images_from_interaction(interaction)
        if not img_blobs:
            raise RuntimeError(f"Gemini model '{model}' returned no image output for candidate {c_idx}.")
        out_path = out_dir / ("02_detail_concept.png" if c_idx == 1 else f"02_detail_concept_cand{c_idx}.png")
        out_path.write_bytes(img_blobs[0])
        saved.append(str(out_path))
    return saved, model


def run_stage2(
    input_image: Path,
    spec_path: Path,
    out_dir: Path,
    candidates: int | None = None,
    manual_crops: Sequence[tuple[int, int, int, int]] = (),
    auto_crop: bool = False,
    mock: bool = False,
) -> dict:
    from step1_ai3d.common import load_and_validate_spec, write_json

    if not input_image.is_file():
        raise FileNotFoundError(f"Stage 2 input image not found: {input_image}")
    spec = load_and_validate_spec(spec_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    gemini_cfg = spec.get("gemini", {})
    num_candidates = max(1, min(int(candidates if candidates is not None else gemini_cfg.get("candidates", 1)), 4))
    cfg_crops = [tuple(int(v) for v in c) for c in gemini_cfg.get("crops", [])]
    all_crops = list(cfg_crops) + list(manual_crops)
    do_auto_crop = bool(auto_crop or gemini_cfg.get("autoCrop", False))

    t0 = time.perf_counter()
    if mock:
        saved = _generate_mock_detail(input_image, out_dir, num_candidates)
        mode, model_used = "mock", "mock-procedural-detail"
    else:
        saved, model_used = _generate_gemini_detail(input_image, spec, out_dir, num_candidates)
        mode = "gemini_nano_banana"

    primary_concept = Path(saved[0])
    parts = crop_regions(primary_concept, out_dir, manual_crops=all_crops, auto_crop=do_auto_crop)
    meta = {
        "stage": "02_gemini_detail",
        "mode": mode,
        "model": model_used,
        "inputImage": str(input_image),
        "primaryImage": str(primary_concept),
        "candidates": saved,
        "croppedParts": parts,
        "elapsedSec": round(time.perf_counter() - t0, 3),
    }
    write_json(out_dir / "02_detail_meta.json", meta)
    return meta


def main() -> int:
    from step1_ai3d.common import load_env_file

    load_env_file()
    parser = argparse.ArgumentParser(description="Stage 2: Gemini detail generator & part cropper")
    parser.add_argument("--input", type=str, required=True)
    parser.add_argument("--spec", type=str, required=True)
    parser.add_argument("--out-dir", type=str, required=True)
    parser.add_argument("--candidates", type=int, default=None)
    parser.add_argument("--crop", action="append", default=[])
    parser.add_argument("--auto-crop", action="store_true")
    parser.add_argument("--mock", action="store_true")
    args = parser.parse_args()
    meta = run_stage2(
        Path(args.input),
        Path(args.spec),
        Path(args.out_dir),
        candidates=args.candidates,
        manual_crops=[_parse_crop_arg(c) for c in args.crop],
        auto_crop=args.auto_crop,
        mock=args.mock,
    )
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
