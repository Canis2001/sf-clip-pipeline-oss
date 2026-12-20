"""
Numeric quality checks (speckle, subject/bg contrast, framing, Blue-C side thickness)
and our-side-only contact sheet assembly for Yellow-B and Blue-C v3.
Runs on system Python (PIL + numpy, no Blender needed).
"""
import os
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE, "out_v3")
SW, SH = 320, 180


def load_gray_320(path):
    im = Image.open(path).convert("L").resize((SW, SH), Image.Resampling.BOX)
    return np.asarray(im, dtype=np.int32)


def speckle_score(path):
    """Exact formula matching sfcp-fleet/harness/compare.py speckle()."""
    g = load_gray_320(path)
    bright = 0
    specks = 0
    for y in range(3, SH - 3):
        for x in range(3, SW - 3):
            v = int(g[y, x])
            if v > 90:
                bright += 1
                continue
            ring = (
                int(g[y, x - 3]), int(g[y, x + 3]),
                int(g[y - 3, x]), int(g[y + 3, x]),
                int(g[y - 3, x - 3]), int(g[y + 3, x + 3]),
                int(g[y - 3, x + 3]), int(g[y + 3, x - 3]),
            )
            if sum(1 for r in ring if v + 60 < r < 225) >= 7:
                specks += 1
    if bright <= 0.01 * SW * SH:
        return 0.0
    return round(1000.0 * specks / max(bright, 1), 2)


def subject_metrics(render_path, sil_path):
    r_gray = np.asarray(Image.open(render_path).convert("L"), dtype=np.float32)
    s_gray = np.asarray(Image.open(sil_path).convert("L").resize(r_gray.shape[::-1], Image.Resampling.NEAREST), dtype=np.float32)
    subj_mask = s_gray < 128.0
    bg_mask = ~subj_mask
    if subj_mask.sum() == 0:
        return {"coverage": 0.0, "contrast": 0.0}
    ys, xs = np.where(subj_mask)
    h, w = r_gray.shape
    bbox_w = float(xs.max() - xs.min() + 1) / w
    bbox_h = float(ys.max() - ys.min() + 1) / h
    clipped = bool(xs.min() <= 1 or xs.max() >= w - 2 or ys.min() <= 1 or ys.max() >= h - 2)
    subj_mean = float(r_gray[subj_mask].mean())
    subj_p95 = float(np.percentile(r_gray[subj_mask], 95))
    bg_mean = float(r_gray[bg_mask].mean()) if bg_mask.sum() > 0 else 0.0
    contrast = subj_mean / max(bg_mean, 1.0)
    # Effective silhouette aspect (for side profile thickness check)
    pixel_h = float(ys.max() - ys.min() + 1)
    pixel_w = float(xs.max() - xs.min() + 1)
    return {
        "coverage_pct": round(100.0 * float(subj_mask.mean()), 2),
        "bbox_w_frac": round(bbox_w, 3),
        "bbox_h_frac": round(bbox_h, 3),
        "h_over_w_ratio": round(pixel_h / max(pixel_w, 1.0), 3),
        "clipped_edge": clipped,
        "subj_luma_mean": round(subj_mean, 2),
        "subj_luma_p95": round(subj_p95, 2),
        "bg_luma_mean": round(bg_mean, 2),
        "subj_bg_contrast": round(contrast, 2),
    }


def make_grid(rows, cols, tile_size=(640, 360), out_path="", title=""):
    tw, th = tile_size
    pad = 24
    W = len(cols) * tw + 8
    H = len(rows) * th + pad + 8
    canvas = Image.new("RGB", (W, H), (14, 16, 22))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("arial.ttf", 16)
    except Exception:
        font = ImageFont.load_default()
    draw.text((10, 4), title, fill=(225, 232, 245), font=font)
    for r_idx, (r_label, paths) in enumerate(rows):
        for c_idx, p in enumerate(paths):
            if not os.path.exists(p):
                continue
            im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            x = 4 + c_idx * tw
            y = pad + 4 + r_idx * th
            canvas.paste(im, (x, y))
            draw.rectangle([x, y, x + 220, y + 22], fill=(0, 0, 0))
            draw.text((x + 6, y + 3), f"{r_label} / {cols[c_idx]}", fill=(235, 240, 250), font=font)
    canvas.save(out_path, quality=92)
    print(f"SHEET {out_path}")


def main():
    metrics = {"ships": {}}
    cols = ["34front", "rear", "side"]
    variants = ["varA", "varB", "varC"]
    for ship in ("yellow", "blue"):
        s_data = {}
        rows = []
        for var in variants:
            row_paths = []
            for view in cols:
                rp = os.path.join(OUT_DIR, f"{ship}_{var}_{view}.png")
                sp = os.path.join(OUT_DIR, f"{ship}_sil_{view}.png")
                row_paths.append(rp)
                if os.path.exists(rp) and os.path.exists(sp):
                    sm = subject_metrics(rp, sp)
                    sm["speckle_per_1000"] = speckle_score(rp)
                    sm["speckle_pass"] = sm["speckle_per_1000"] <= 8.0
                    s_data[f"{var}_{view}"] = sm
            rows.append((var, row_paths))
        sil_paths = [os.path.join(OUT_DIR, f"{ship}_sil_{v}.png") for v in cols]
        rows.append(("silhouette", sil_paths))
        make_grid(
            rows,
            cols,
            tile_size=(560, 315),
            out_path=os.path.join(OUT_DIR, f"sheet_{ship}_variants.jpg"),
            title=f"{ship.upper()} v3.1 Turnarounds — varA (HeroRim) / varB (CinemaFill) / varC (StudioClarity) / Silhouette",
        )
        metrics["ships"][ship] = s_data

    # Also build pairwise hero comparison sheet (3/4 front + rear + side for varA vs varB vs varC)
    pair_rows = []
    for ship in ("yellow", "blue"):
        for view in ("34front", "side"):
            pair_rows.append((f"{ship}_{view}", [os.path.join(OUT_DIR, f"{ship}_{v}_{view}.png") for v in variants]))
    make_grid(
        pair_rows,
        ["varA (HeroRim)", "varB (CinemaFill)", "varC (StudioClarity)"],
        tile_size=(560, 315),
        out_path=os.path.join(OUT_DIR, "sheet_pairwise_compare.jpg"),
        title="Pairwise Lighting/Lookdev Comparison (Yellow-B & Blue-C v3.1 — NO reference frames)",
    )

    mpath = os.path.join(OUT_DIR, "metrics_v3.json")
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    print(f"METRICS {mpath}")
    for ship, sd in metrics["ships"].items():
        for k, v in sd.items():
            print(f"  {ship} {k}: speckle={v['speckle_per_1000']} ({'PASS' if v['speckle_pass'] else 'FAIL'}) "
                  f"subj_luma={v['subj_luma_mean']} contrast={v['subj_bg_contrast']} "
                  f"h/w={v['h_over_w_ratio']} clipped={v['clipped_edge']}")


if __name__ == "__main__":
    main()
