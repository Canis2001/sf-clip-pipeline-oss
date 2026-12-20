"""Upgrade scene_table_v08_backup.json -> scene_table.json (v09 motion & lookdev overhaul).

Addresses ALL 5 verified root causes from user rejection of v08 (#44):
  1. Real Blender keyframes + 180-degree shutter motion blur (shutter=0.5, steps=4)
  2. Real 3D camera dolly/parallax + inertial handheld drift + shockwave kicks + ship auto-banking + c7 physical recoil/list
  3. Non-destructive weathered military ochre-titanium & dark naval slate-gunmetal shaders + muted distant c8 nebula mist
  4. Tapered plasma/energy bolts + directional flash spikes (in post.py)
  5. Heavy low-frequency cinematic audio (in audio.py; zero Atari pew-pew!)
"""
import json
import os

ROOT = os.environ.get("FLEET_ROOT", "D:/ai_tmp/fleet_fable")
SRC = os.path.join(ROOT, "work", "scene_table_v08_backup.json")
DST = os.path.join(ROOT, "scene_table.json")

T = json.load(open(SRC, encoding="utf-8"))

T["_doc"] = (
    "Single source of truth for fleet_fable v09 (motion blur + 3D parallax + weathered military shaders). "
    "Units=meters, world_up=+Z, ship_bow=+Y. Ship keys=[t, u, v, size_w, bow_x, bow_y, bow_z, roll] in camera space."
)
T["version"] = "v09"
T["style_bible"] = "style_bible.md"
T["motion_blur"] = {"enabled": True, "shutter": 0.5, "steps": 4}
T["weathering"] = {
    "yellow_sat": 0.42,
    "yellow_val": 0.54,
    "blue_sat": 0.36,
    "blue_val": 0.44,
}
T["color_management"] = {
    "view_transform": "AgX",
    "look": "AgX - Medium High Contrast",
    "exposure": 0.0,
    "tonemap": "agx",
    "aberration": 0.0014,
    "sat": 0.94,
    "cdl": {
        "slope": [1.00, 0.99, 1.02],
        "offset": [0.000, 0.001, 0.004],
        "power": [1.06, 1.05, 1.03],
    },
}
T["exposure"] = 0.96
T["grain"] = 0.011
T["glow"] = {"thr": 1.38, "gain": 0.72, "streak": 0.22}
T["samples"] = 32

for c in T["cuts"]:
    cid = c["id"]
    if cid == "c3":
        c["plate_cdl"] = {
            "slope": [0.95, 0.95, 1.01],
            "offset": [0.000, 0.001, 0.006],
            "power": [1.10, 1.08, 1.04],
        }
        continue

    if cid == "c12":
        c["camera_moves"] = [
            {"move": "dolly_in", "t": [0.0, 3.9], "ease": "in_out", "note": "Heavy 3D orbital dolly under flagship"},
            {"move": "tilt", "t": [2.2, 3.9], "ease": "in_out", "note": "Track sweeping overhead dreadnought pass"},
        ]
        c["cam"] = {
            "pos": [[0.0, 0.0, 0.0, 0.0], [2.0, -8.0, 22.0, 6.0], [3.9, -22.0, 52.0, 18.0]],
            "drift": [[0.0, 0.0, 0.0, 0.0], [2.0, -0.6, 1.8, -0.8], [3.9, -1.8, 5.2, -1.5]],
            "handheld_deg": 0.24,
            "handheld_m": 1.2,
            "kick": [{"t0": 2.78, "amp": 0.45, "dur": 0.55}],
        }
        c["sun"] = [0.90, 0.20, 0.34]
        c["sun_power"] = 6.2
        c["rim"] = [-0.78, 0.42, -0.45]
        c["rim_power"] = 1.9
        c["rim_col"] = [0.46, 0.66, 0.92]
        c["planet"]["col0"] = [0.035, 0.036, 0.024]
        c["planet"]["col1"] = [0.18, 0.17, 0.11]
        c["planet"]["gain"] = 0.54
        c["planet"]["limb_gain"] = 0.46
        c["planet"]["limb_col"] = [0.34, 0.50, 0.72]
        c["sky"]["neb_gain"] = 0.22
        c["sky"]["star_gain"] = 2.6
        for s in c["ships"]:
            s["auto_bank_gain"] = 24.0
            s["wobble"] = 0.55
            if s["name"] == "flag":
                # Heavy sweeping overhead pass with stronger perspective foreshortening & continuous momentum
                s["keys"] = [
                    [0.0, 0.45, 0.29, 0.145, 0.26, 0.13, 0.96, -5],
                    [1.2, 0.43, 0.33, 0.275, 0.30, 0.11, 0.95, -7],
                    [2.0, 0.44, 0.35, 0.395, 0.34, 0.09, 0.94, -9],
                    [2.6, 0.46, 0.34, 0.560, 0.39, 0.07, 0.92, -11],
                    [3.0, 0.49, 0.31, 0.690, 0.44, 0.05, 0.89, -13],
                    [3.3, 0.51, 0.28, 0.810, 0.49, 0.04, 0.87, -15],
                    [3.6, 0.53, 0.25, 0.950, 0.54, 0.03, 0.84, -17],
                    [3.9, 0.56, 0.21, 1.140, 0.59, 0.02, 0.81, -19],
                ]

    elif cid == "c45":
        c["camera_moves"] = [
            {"move": "dolly", "t": [5.4, 10.48], "ease": "in_out", "note": "Lateral tracking slide past exploding destroyer"},
        ]
        c["cam"] = {
            "pos": [[5.4, 0.0, 0.0, 0.0], [6.5, 8.0, 12.0, -2.0], [10.48, 28.0, 26.0, -7.0]],
            "drift": [[5.4, 0.0, 0.0, 0.0], [6.3, 0.5, 0.2, 0.6], [10.48, 1.8, 0.7, 1.0]],
            "handheld_deg": 0.30,
            "handheld_m": 1.6,
            "kick": [
                {"t0": 6.15, "amp": 1.35, "dur": 0.95},
                {"t0": 7.80, "amp": 0.55, "dur": 0.65},
            ],
        }
        c["sun_power"] = 5.6
        c["rim_power"] = 1.5
        c["sky"]["neb_gain"] = 0.20
        for s in c["ships"]:
            s["auto_bank_gain"] = 22.0
            s["wobble"] = 0.6

    elif cid == "c6":
        c["camera_moves"] = [
            {"move": "orbit", "t": [10.48, 11.88], "ease": "in_out", "note": "Sweeping side orbital slide around yellow squadron"},
        ]
        c["cam"] = {
            "pos": [[10.48, 0.0, 0.0, 0.0], [11.88, -22.0, 18.0, 8.0]],
            "drift": [[10.48, 0.0, 0.0, 0.0], [11.88, -2.2, 0.6, -1.0]],
            "handheld_deg": 0.28,
            "handheld_m": 1.2,
            "kick": [{"t0": 10.90, "amp": 0.35, "dur": 0.45}],
        }
        c["sun_power"] = 5.2
        c["rim_power"] = 1.45
        c["exposure"] = 0.86
        c["planet"]["col0"] = [0.032, 0.034, 0.022]
        c["planet"]["col1"] = [0.18, 0.17, 0.11]
        c["planet"]["gain"] = 0.52
        c["planet"]["limb_gain"] = 0.42
        c["sky"]["neb_gain"] = 0.24
        for s in c["ships"]:
            s["auto_bank_gain"] = 24.0
            s["wobble"] = 0.55

    elif cid == "c7":
        c["camera_moves"] = [
            {"move": "track_follow", "t": [11.88, 16.82], "ease": "in_out", "note": "Sweeping tracking camera under listing burning cruiser"},
        ]
        c["cam"] = {
            "pos": [[11.88, 0.0, 0.0, 0.0], [14.2, 14.0, 18.0, -5.0], [16.82, 24.0, 32.0, -10.0]],
            "drift": [[11.88, 0.0, 0.0, 0.0], [14.0, 1.8, 0.8, 1.5], [16.82, 3.6, 1.2, 2.2]],
            "handheld_deg": 0.38,
            "handheld_m": 2.0,
            "kick": [
                {"t0": 12.20, "amp": 0.85, "dur": 0.65},
                {"t0": 12.60, "amp": 0.70, "dur": 0.60},
                {"t0": 13.40, "amp": 1.45, "dur": 1.10},
            ],
        }
        c["sun_power"] = 5.0
        c["rim_power"] = 1.65
        c["sky"]["neb_gain"] = 0.18
        for s in c["ships"]:
            if s["name"] == "hit":
                s["auto_bank_gain"] = 18.0
                s["wobble"] = 0.95
                # Real physical hit-recoil, shudder, and slow uncontrolled hull listing!
                s["recoil"] = [
                    {
                        "t0": 12.20,
                        "dur": 0.9,
                        "freq": 10.5,
                        "dir": [-0.8, 0.1, -0.5],
                        "kick_m": 7.0,
                        "roll_list_deg": 6.0,
                        "roll_jolt_deg": 4.2,
                        "pitch_jolt_deg": 2.2,
                        "yaw_jolt_deg": 1.8,
                    },
                    {
                        "t0": 12.60,
                        "dur": 1.0,
                        "freq": 9.5,
                        "dir": [-0.6, 0.3, -0.7],
                        "kick_m": 9.0,
                        "roll_list_deg": 8.0,
                        "roll_jolt_deg": -3.8,
                        "pitch_jolt_deg": -2.0,
                        "yaw_jolt_deg": 1.5,
                    },
                    {
                        "t0": 13.40,
                        "dur": 1.6,
                        "freq": 7.5,
                        "dir": [-0.9, 0.2, -0.4],
                        "kick_m": 15.0,
                        "roll_list_deg": 16.0,
                        "roll_jolt_deg": 6.5,
                        "pitch_jolt_deg": 3.0,
                        "yaw_jolt_deg": -2.5,
                    },
                ]

    elif cid == "c8":
        c["camera_moves"] = [
            {"move": "dolly_out", "t": [16.82, 20.6], "ease": "in_out", "note": "Slow orbital tracking glide through dark space past wreck"},
        ]
        c["cam"] = {
            "pos": [[16.82, 0.0, 0.0, 0.0], [18.8, 10.0, -14.0, 5.0], [20.6, 20.0, -28.0, 10.0]],
            "drift": [[16.82, 0.0, 0.0, 0.0], [18.6, 1.2, 2.2, -0.8], [20.6, 2.4, 4.4, -1.2]],
            "handheld_deg": 0.26,
            "handheld_m": 1.4,
        }
        c["sun"] = [-0.82, 0.35, -0.35]
        c["sun_power"] = 5.4
        c["rim"] = [0.68, 0.22, -0.70]
        c["rim_power"] = 1.85
        c["rim_col"] = [0.42, 0.64, 0.88]
        # Deep dark space with SUBTLE, low-gain, smoky distant slate-cyan mist (NO bright blue wallpaper!)
        c["sky"] = {
            "neb_shape": "band",
            "neb_dir": [0.18, 1.0, 0.05],
            "neb_h_from": 0.78,
            "neb_z": 0.05,
            "neb_tilt": 0.06,
            "neb_half_h": 0.13,
            "neb_stretch": [1.2, 1.0, 6.2],
            "neb_scale": 3.0,
            "neb_warp": 0.16,
            "neb_pow": 2.2,
            "neb_lo": 0.22,
            "neb_hi": 0.86,
            "neb_col": [0.025, 0.10, 0.22],
            "neb_core_col": [0.09, 0.30, 0.50],
            "neb_gain": 0.26,
            "star_gain": 2.3,
        }
        c["glow"] = {"thr": 1.72, "gain": 0.54, "streak": 0.15}
        # BREAK mirrored robotic symmetry: stagger yL earlier/higher & yR later/closer/lower with steady forward momentum!
        for s in c["ships"]:
            s["auto_bank_gain"] = 28.0
            s["wobble"] = 0.65
            if s["name"] == "wreck":
                s["keys"] = [
                    [16.82, 0.49, 0.27, 0.18, -0.62, 0.18, 0.76, 22],
                    [19.0,  0.47, 0.29, 0.175, -0.60, 0.19, 0.78, 28],
                    [20.6,  0.45, 0.30, 0.17, -0.58, 0.20, 0.79, 34],
                ]
            elif s["name"] == "yL":
                # Enters FIRST (earlier, higher, angled slightly steeper right-inward, continuous glide!)
                s["keys"] = [
                    [16.82, -0.10, 0.78, 1.22, 0.58, 0.04, -0.81, -14],
                    [17.3,   0.03, 0.60, 0.90, 0.57, 0.04, -0.82, -12],
                    [17.8,   0.12, 0.47, 0.66, 0.56, 0.05, -0.83, -10],
                    [18.4,   0.19, 0.40, 0.48, 0.54, 0.05, -0.84, -8],
                    [19.1,   0.25, 0.37, 0.35, 0.53, 0.05, -0.85, -7],
                    [19.8,   0.29, 0.35, 0.27, 0.52, 0.05, -0.85, -6],
                    [20.6,   0.32, 0.34, 0.21, 0.50, 0.05, -0.86, -5],
                ]
            elif s["name"] == "yR":
                # Enters ~0.5s LATER (closer/lower/larger, overtaking independently — NOT mirrored!)
                s["show"] = [17.18, 20.6]
                s["keys"] = [
                    [17.18, 1.26, 0.98, 1.62, -0.44, 0.06, -0.90, 12],
                    [17.65, 1.04, 0.78, 1.22, -0.45, 0.06, -0.89, 11],
                    [18.15, 0.90, 0.61, 0.92, -0.46, 0.05, -0.88, 9],
                    [18.7,  0.80, 0.50, 0.68, -0.47, 0.05, -0.88, 8],
                    [19.3,  0.73, 0.45, 0.52, -0.48, 0.05, -0.87, 7],
                    [19.95, 0.67, 0.43, 0.40, -0.49, 0.05, -0.87, 6],
                    [20.6,  0.63, 0.42, 0.32, -0.50, 0.05, -0.86, 5],
                ]

with open(DST, "w", encoding="utf-8") as f:
    json.dump(T, f, indent=2, ensure_ascii=False)
print("UPGRADED", DST, "to v09")
