"""Apply @verifier #32 blind pairwise winners & P1/P2/P3 fixes to scene_table.json:
  - c12: Winner B (menace_prow_crescent) + P1 pull back f82 wings, P2 soften planet & lift dorsal rim, P3 lift bottom escorts
  - c8:  Winner A (band_v08_base) + P1 widen f28 bow gap & tighter horizontal nebula band, P2 dial down engine glare, P3 shift wreck higher/left
  - c45/c7: crisp plate_lw HDR rolloff + full-canvas crimson halo + smooth EEVEE shadows
"""
import json
import os

ROOT = os.environ.get("FLEET_ROOT", "D:/ai_tmp/fleet_fable")
P = os.path.join(ROOT, "scene_table.json")
T = json.load(open(P, encoding="utf-8"))

# Set final production-grade preview resolution & samples (fast & crisp on RTX 5070 EEVEE)
T["res"] = [1280, 544]
T["out_res"] = [1280, 544]
T["samples"] = 32  # clean shadows with EEVEE ray_count=4, step_count=12 & jitter

for c in T["cuts"]:
    cid = c["id"]
    if cid == "c12":
        # Winner B lighting + P2 dorsal rim lift
        c["sun"] = [0.92, 0.18, 0.30]
        c["sun_power"] = 5.8
        c["sun_angle"] = 2.2
        c["rim"] = [-0.75, 0.45, -0.48]
        c["rim_power"] = 1.65
        c["rim_col"] = [0.46, 0.72, 1.0]
        # P2 soften olive planet noise behind hull
        c["planet"]["light"] = [0.78, 0.30, 0.20]
        c["planet"]["ambient"] = 0.018
        c["planet"]["gain"] = 0.56
        c["planet"]["limb_gain"] = 0.55
        c["planet"]["tex_scale"] = 1.8
        c["planet"]["vein_scale"] = 10.0

        for s in c["ships"]:
            nm = s["name"]
            if nm == "flag":
                # P1: pull back ~16% at f82 so wings stay monumental without awkward edge cropping
                s["keys"] = [
                    [0.0, 0.45, 0.29, 0.15, 0.28, 0.12, 0.95, -6],
                    [1.2, 0.43, 0.33, 0.29, 0.32, 0.10, 0.94, -8],
                    [2.0, 0.44, 0.35, 0.41, 0.36, 0.08, 0.93, -10],
                    [2.6, 0.46, 0.34, 0.58, 0.40, 0.06, 0.91, -12],
                    [3.0, 0.49, 0.31, 0.70, 0.44, 0.05, 0.89, -13],
                    [3.3, 0.50, 0.29, 0.79, 0.48, 0.04, 0.87, -14],
                    [3.6, 0.52, 0.26, 0.90, 0.52, 0.03, 0.85, -15],
                    [3.9, 0.55, 0.22, 1.08, 0.56, 0.02, 0.83, -16],
                ]
            elif nm in ("ya", "yb", "yc", "yd", "ye"):
                # P3: lift bottom yellow escorts slightly so they aren't sliced at bottom border on f82
                for k in s["keys"]:
                    if k[0] >= 2.0:
                        k[2] = round(max(0.55, k[2] - 0.07), 3)

    elif cid == "c45":
        c["sun_angle"] = 2.2
        c["rim_power"] = 1.25
        for fx in c["fx"]:
            if fx["type"] == "explosion":
                fx["plate_lw"] = 7.5
                fx["halo_gain"] = 0.52

    elif cid == "c6":
        c["sun_angle"] = 2.2
        c["rim_power"] = 1.15

    elif cid == "c7":
        c["sun_angle"] = 2.6
        c["rim_power"] = 1.25
        for fx in c["fx"]:
            if fx["type"] == "explosion":
                fx["plate_lw"] = 6.5
                fx["halo_gain"] = 0.52

    elif cid == "c8":
        # Winner A lighting (clean metallic key:fill drama!) + P1/P2/P3 fixes
        c["sun"] = [-0.82, 0.38, -0.35]
        c["sun_power"] = 4.4
        c["sun_angle"] = 2.4
        c["rim"] = [0.65, 0.18, -0.74]
        c["rim_power"] = 1.45
        c["rim_col"] = [0.34, 0.72, 1.0]
        # P1: tighter sweeping horizontal cyan nebula band with dark starfield above & below
        c["sky"].update({
            "neb_shape": "band",
            "neb_z": 0.04,
            "neb_tilt": 0.05,
            "neb_half_h": 0.145,
            "neb_stretch": [1.0, 1.0, 6.2],
            "neb_gain": 1.02,
            "star_gain": 2.0,
        })
        # P2: dial down thruster glare horizontal blobbing so engine pods stay crisp
        c["glow"] = {"thr": 1.75, "gain": 0.56, "streak": 0.13}

        for s in c["ships"]:
            if s["name"] == "wreck":
                # P3: shift wreck slightly higher & left into open gap between yL and yR
                s["keys"] = [
                    [16.82, 0.49, 0.20, 0.18, -0.62, 0.18, 0.76, 22],
                    [19.0,  0.49, 0.23, 0.18, -0.62, 0.18, 0.76, 25],
                    [20.6,  0.48, 0.24, 0.18, -0.62, 0.18, 0.76, 28],
                ]
            elif s["name"] == "yL":
                # P1: widen f28 horizontal gap so bows never kiss near center
                s["keys"] = [
                    [16.82, -0.14, 0.98, 1.70, 0.55, 0.05, -0.83, -12],
                    [17.2,   0.04, 0.82, 1.28, 0.55, 0.05, -0.83, -11],
                    [17.5,   0.10, 0.62, 0.98, 0.55, 0.05, -0.83, -10],
                    [17.8,   0.13, 0.48, 0.85, 0.55, 0.05, -0.83, -9],
                    [18.1,   0.17, 0.41, 0.70, 0.55, 0.05, -0.83, -8],
                    [18.5,   0.22, 0.40, 0.53, 0.55, 0.05, -0.83, -7],
                    [19.0,   0.27, 0.39, 0.40, 0.55, 0.05, -0.83, -6],
                    [19.6,   0.31, 0.39, 0.32, 0.55, 0.05, -0.83, -5],
                    [20.6,   0.33, 0.40, 0.27, 0.55, 0.05, -0.83, -4],
                ]
            elif s["name"] == "yR":
                s["keys"] = [
                    [16.82, 1.22, 1.08, 1.85, -0.46, 0.05, -0.88, 10],
                    [17.2,  1.02, 0.90, 1.42, -0.46, 0.05, -0.88, 10],
                    [17.5,  0.90, 0.72, 1.08, -0.46, 0.05, -0.88, 9],
                    [17.8,  0.86, 0.55, 0.92, -0.46, 0.05, -0.88, 8],
                    [18.1,  0.82, 0.45, 0.78, -0.46, 0.05, -0.88, 7],
                    [18.5,  0.76, 0.42, 0.59, -0.46, 0.05, -0.88, 7],
                    [19.0,  0.71, 0.41, 0.45, -0.46, 0.05, -0.88, 6],
                    [19.6,  0.65, 0.41, 0.35, -0.46, 0.05, -0.88, 5],
                    [20.6,  0.61, 0.42, 0.30, -0.46, 0.05, -0.88, 4],
                ]

with open(P, "w", encoding="utf-8") as f:
    json.dump(T, f, indent=2, ensure_ascii=False)
print("APPLIED P1-P3 FIXES TO", P)
