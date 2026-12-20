"""4-candidate hero-shot generator for blind A/B pairwise comparison (@verifier).

Runs ONLY when PC GPU slot is acquired (1 Blender process at a time).
Generates 4 lighting/composition/lookdev candidates for `c12` (flagship overhead)
and `c8` (sweeping horizontal cyan nebula + survivor formation) at low res / 64 samples.

Produces OUR-SIDE-ONLY 2x2 contact sheets (NO reference frames!):
  work/candidates/<cut>_grid.jpg
Plus copies clean preview PNG/JPG to optional --ui-dir for Swarm UI Screenshot line.
"""
import argparse
import copy
import json
import os
import shutil
import subprocess
import sys
import time
import cv2
import numpy as np

NO = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
DEFAULT_ROOT = os.environ.get("FLEET_ROOT", "D:/ai_tmp/fleet_fable")


def build_candidates_c12(base_cut):
    """4 distinct c12 candidates testing flagship orientation, lighting key:fill, and planet mood."""
    cands = {}

    # A: v08 baseline (3/4 prow-right sweep, grazing sun 4.8, cool rim 1.15, moody olive planet)
    a = copy.deepcopy(base_cut)
    cands["A"] = ("prow_right_key48", a)

    # B: Low sweeping dreadnought closer to camera + warmer strong key + darker crescent planet
    b = copy.deepcopy(base_cut)
    b["sun"] = [0.92, 0.18, 0.30]
    b["sun_power"] = 5.8
    b["rim"] = [-0.88, 0.22, -0.42]
    b["rim_power"] = 1.45
    b["planet"]["light"] = [0.78, 0.30, 0.20]
    b["planet"]["ambient"] = 0.015
    b["planet"]["gain"] = 0.55
    b["planet"]["limb_gain"] = 0.55
    for s in b["ships"]:
        if s["name"] == "flag":
            s["keys"] = [
                [0.0, 0.45, 0.29, 0.16, 0.28, 0.12, 0.95, -6],
                [1.2, 0.43, 0.33, 0.31, 0.32, 0.10, 0.94, -8],
                [2.0, 0.44, 0.35, 0.44, 0.36, 0.08, 0.93, -10],
                [2.6, 0.47, 0.34, 0.64, 0.40, 0.06, 0.91, -12],
                [3.0, 0.50, 0.30, 0.80, 0.44, 0.05, 0.89, -13],
                [3.3, 0.53, 0.26, 0.96, 0.48, 0.04, 0.87, -14],
                [3.6, 0.56, 0.21, 1.18, 0.52, 0.03, 0.85, -15],
                [3.9, 0.60, 0.14, 1.50, 0.56, 0.02, 0.83, -16],
            ]
    cands["B"] = ("menace_prow_crescent", b)

    # C: Backlit dramatic silhouette (sun from right-behind planet edge) + strong cool blue rim
    c = copy.deepcopy(base_cut)
    c["sun"] = [0.65, 0.32, -0.68]
    c["sun_power"] = 5.2
    c["rim"] = [-0.75, 0.25, 0.60]
    c["rim_power"] = 1.6
    c["rim_col"] = [0.38, 0.68, 1.0]
    c["planet"]["light"] = [0.60, 0.50, -0.10]
    c["planet"]["ambient"] = 0.02
    c["planet"]["gain"] = 0.62
    c["planet"]["limb_gain"] = 0.62
    for s in c["ships"]:
        if s["name"] == "flag":
            s["keys"] = [
                [0.0, 0.46, 0.29, 0.16, 0.55, 0.10, 0.83, -12],
                [1.2, 0.45, 0.32, 0.30, 0.58, 0.08, 0.81, -13],
                [2.0, 0.46, 0.34, 0.42, 0.60, 0.07, 0.79, -14],
                [2.6, 0.48, 0.33, 0.60, 0.62, 0.06, 0.78, -15],
                [3.0, 0.51, 0.30, 0.76, 0.64, 0.05, 0.76, -16],
                [3.3, 0.54, 0.25, 0.92, 0.66, 0.04, 0.75, -17],
                [3.6, 0.57, 0.20, 1.12, 0.68, 0.03, 0.73, -18],
                [3.9, 0.62, 0.12, 1.42, 0.70, 0.02, 0.71, -19],
            ]
    cands["C"] = ("backlit_broadside", c)

    # D: Slightly higher 3/4 view angling left-to-right across planet equator (rule of thirds)
    d = copy.deepcopy(base_cut)
    d["sun"] = [-0.78, 0.45, 0.42]
    d["sun_power"] = 5.4
    d["rim"] = [0.82, 0.12, -0.55]
    d["rim_power"] = 1.3
    d["planet"]["col0"] = [0.05, 0.048, 0.022]
    d["planet"]["col1"] = [0.27, 0.24, 0.11]
    d["planet"]["gain"] = 0.70
    d["planet"]["limb_gain"] = 0.45
    for s in d["ships"]:
        if s["name"] == "flag":
            s["keys"] = [
                [0.0, 0.40, 0.31, 0.16, 0.78, 0.08, 0.62, 8],
                [1.2, 0.41, 0.34, 0.30, 0.76, 0.08, 0.64, 6],
                [2.0, 0.43, 0.36, 0.44, 0.74, 0.08, 0.66, 4],
                [2.6, 0.47, 0.35, 0.62, 0.72, 0.08, 0.68, 2],
                [3.0, 0.51, 0.31, 0.78, 0.70, 0.08, 0.70, 0],
                [3.3, 0.55, 0.27, 0.94, 0.68, 0.08, 0.72, -2],
                [3.6, 0.59, 0.22, 1.14, 0.66, 0.08, 0.74, -4],
                [3.9, 0.64, 0.15, 1.44, 0.64, 0.08, 0.76, -6],
            ]
    cands["D"] = ("left_to_right_broad", d)
    return cands


def build_candidates_c8(base_cut):
    """4 distinct c8 candidates testing sweeping horizontal nebula shape, ship scale, and rim backlight."""
    cands = {}

    a = copy.deepcopy(base_cut)
    cands["A"] = ("band_v08_base", a)

    # B: Tighter cinematic cyan horizon band + brighter nebula core + slightly larger elevated survivors
    b = copy.deepcopy(base_cut)
    b["sky"].update({
        "neb_z": 0.05,
        "neb_tilt": 0.04,
        "neb_half_h": 0.14,
        "neb_stretch": [0.9, 1.0, 6.8],
        "neb_gain": 1.25,
        "neb_core_col": [0.30, 0.88, 1.0],
    })
    b["sun"] = [-0.88, 0.28, -0.38]
    b["sun_power"] = 4.6
    b["rim"] = [0.68, 0.12, -0.72]
    b["rim_power"] = 1.8
    for s in b["ships"]:
        if s["name"] == "yL":
            s["keys"] = [k[:2] + [max(0.36, k[2] - 0.03), k[3] * 1.12] + k[4:] for k in s["keys"]]
        elif s["name"] == "yR":
            s["keys"] = [k[:2] + [max(0.38, k[2] - 0.03), k[3] * 1.12] + k[4:] for k in s["keys"]]
    cands["B"] = ("tight_streak_hero_scale", b)

    # C: Moody dark-blue wide nebula with warm-vs-cool contrast on survivors
    c = copy.deepcopy(base_cut)
    c["sky"].update({
        "neb_z": 0.09,
        "neb_tilt": -0.05,
        "neb_half_h": 0.24,
        "neb_stretch": [1.3, 1.0, 4.2],
        "neb_col": [0.03, 0.22, 0.62],
        "neb_core_col": [0.16, 0.64, 0.96],
        "neb_gain": 1.05,
        "star_gain": 2.1,
    })
    c["sun"] = [-0.75, 0.52, 0.40]
    c["sun_power"] = 4.9
    c["rim_power"] = 1.6
    cands["C"] = ("wide_moody_nebula", c)

    # D: High-contrast silhouette pass (stronger backlight, lower front fill, dramatic cyan engines)
    d = copy.deepcopy(base_cut)
    d["sky"].update({
        "neb_z": 0.06,
        "neb_tilt": 0.03,
        "neb_half_h": 0.17,
        "neb_stretch": [1.0, 1.0, 5.8],
        "neb_gain": 1.4,
        "neb_lo": 0.16,
        "neb_hi": 0.72,
    })
    d["sun"] = [0.40, 0.30, -0.86]
    d["sun_power"] = 5.4
    d["rim"] = [-0.82, 0.22, -0.52]
    d["rim_power"] = 1.7
    d["cdl"] = {"slope": [0.96, 0.98, 1.05], "offset": [0.0, 0.002, 0.008], "power": [1.08, 1.06, 1.02]}
    for s in d["ships"]:
        if s["name"] == "yL":
            s["keys"] = [k[:2] + [max(0.35, k[2] - 0.04), k[3] * 1.15] + k[4:] for k in s["keys"]]
        elif s["name"] == "yR":
            s["keys"] = [k[:2] + [max(0.37, k[2] - 0.04), k[3] * 1.15] + k[4:] for k in s["keys"]]
    cands["D"] = ("backlit_silhouette_band", d)
    return cands


def render_candidate(root, base_table, cut_id, label_key, cut_cfg, frame_list, res, samples):
    work_dir = os.path.join(root, "work", "candidates", f"{cut_id}_{label_key}")
    out_dir = os.path.join(work_dir, "png")
    if os.path.isdir(work_dir):
        shutil.rmtree(work_dir)
    os.makedirs(out_dir, exist_ok=True)

    # Write isolated temp scene_table so main scene_table.json is untouched
    tbl = copy.deepcopy(base_table)
    tbl["res"] = list(res)
    tbl["out_res"] = list(res)
    tbl["samples"] = samples
    tbl["cuts"] = [cut_cfg if c["id"] == cut_id else c for c in tbl["cuts"]]
    tmp_root = os.path.join(work_dir, "cfg")
    os.makedirs(tmp_root, exist_ok=True)
    with open(os.path.join(tmp_root, "scene_table.json"), "w", encoding="utf-8") as f:
        json.dump(tbl, f, indent=2)

    # Run build_cut.py (GPU EEVEE, 1 Blender at a time!)
    env = os.environ.copy()
    env["FLEET_ROOT"] = tmp_root
    f_arg = ",".join(str(x) for x in frame_list)
    log_path = os.path.join(work_dir, "render.log")
    t0 = time.time()
    with open(log_path, "w", encoding="utf-8") as log:
        p = subprocess.run(
            [BLENDER, "-b", "--factory-startup", "-P", os.path.join(root, "scripts", "build_cut.py"),
             "--", cut_id, "--frames", f_arg, "--res", str(res[0]), str(res[1]), "--samples", str(samples), "--out", work_dir],
            stdout=log, stderr=subprocess.STDOUT, env=env, creationflags=NO
        )
    if p.returncode != 0:
        tail = open(log_path, errors="ignore").read()[-600:]
        raise RuntimeError(f"Blender failed for {cut_id}_{label_key} rc={p.returncode}:\n{tail}")

    # Post-process those exact frames
    p2 = subprocess.run(
        [sys.executable, os.path.join(root, "scripts", "post.py"), cut_id,
         "--frames", f_arg, "--src", work_dir, "--out", out_dir],
        capture_output=True, text=True, env=env, creationflags=NO
    )
    if p2.returncode != 0:
        raise RuntimeError(f"post.py failed for {cut_id}_{label_key}: {p2.stderr[-400:]}")
    dt = round(time.time() - t0, 1)
    imgs = [cv2.imread(os.path.join(out_dir, f"f_{fi:04d}.png")) for fi in frame_list]
    print(f"CAND {cut_id}/{label_key} done in {dt}s frames={frame_list}")
    return imgs, dt


def make_grid(cut_id, cand_imgs, frame_list, out_path):
    """Build blind A/B/C/D 2x2 grid per hero frame (or stacked multi-frame contact sheet)."""
    rows = []
    for k, fi in enumerate(frame_list):
        panels = []
        for key in ("A", "B", "C", "D"):
            im = cand_imgs[key][k].copy()
            h, w = im.shape[:2]
            tw, th = 640, int(round(640 * h / w))
            im = cv2.resize(im, (tw, th), interpolation=cv2.INTER_AREA)
            cv2.rectangle(im, (0, 0), (140, 32), (0, 0, 0), -1)
            cv2.putText(im, f"{cut_id}  [{key}]  f{fi}", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (120, 255, 170), 1, cv2.LINE_AA)
            panels.append(im)
        top = np.hstack([panels[0], panels[1]])
        bot = np.hstack([panels[2], panels[3]])
        rows.append(np.vstack([top, bot]))
    sheet = np.vstack(rows)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    cv2.imwrite(out_path, sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cuts", default="c12,c8")
    ap.add_argument("--res", default="960x408")
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--ui-dir", default="")
    args = ap.parse_args()

    rw, rh = [int(x) for x in args.res.split("x")]
    base_table = json.load(open(os.path.join(args.root, "scene_table.json"), encoding="utf-8"))
    cut_map = {c["id"]: c for c in base_table["cuts"]}
    want = [x.strip() for x in args.cuts.split(",") if x.strip()]

    summary = {}
    for cid in want:
        if cid == "c12":
            cands = build_candidates_c12(cut_map[cid])
            frames = [56, 82]  # ~2.33s approach + 3.42s overhead pass
        elif cid == "c8":
            cands = build_candidates_c8(cut_map[cid])
            frames = [28, 62]  # ~18.0s flyby + 19.4s formation hold against nebula
        else:
            continue

        cand_imgs = {}
        meta = {}
        for key, (desc, cfg) in cands.items():
            imgs, dt = render_candidate(args.root, base_table, cid, key, cfg, frames, (rw, rh), args.samples)
            cand_imgs[key] = imgs
            meta[key] = {"desc": desc, "render_s": dt}
        grid_path = os.path.join(args.root, "work", "candidates", f"{cid}_grid.jpg")
        make_grid(cid, cand_imgs, frames, grid_path)
        summary[cid] = {"grid": grid_path, "frames": frames, "candidates": meta}
        if args.ui_dir:
            os.makedirs(args.ui_dir, exist_ok=True)
            shutil.copy2(grid_path, os.path.join(args.ui_dir, f"{cid}_candidates.jpg"))

    rep_path = os.path.join(args.root, "work", "candidates", "summary.json")
    with open(rep_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print("CANDIDATES READY:", rep_path)


if __name__ == "__main__":
    main()
