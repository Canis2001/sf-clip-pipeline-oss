"""Upgrade scene_table_v07_backup.json -> scene_table.json (v08 baseline).

Adds Priority #1 metadata (coord_system, camera_moves, subject, planet_edge,
ship role/bow_space/world_up), style_bible color management (AgX + ASC CDL),
real HDR explosion roll-off (plate_lw=7.0), dynamic fire bounce lights (fx_lights),
horizontal wispy nebula band for c8, and fixes major v07 flaws visible in sheet_v07.jpg.
"""
import json
import math
import os

ROOT = os.environ.get("FLEET_ROOT", "D:/ai_tmp/fleet_fable")
SRC = os.path.join(ROOT, "work", "scene_table_v07_backup.json")
DST = os.path.join(ROOT, "scene_table.json")

T = json.load(open(SRC, encoding="utf-8"))
W, H = T.get("res", [1280, 544])

T["_doc"] = (
    "Single source of truth for fleet_fable v08. Units=meters, world_up=+Z, ship_bow=+Y. "
    "Ship keys=[t, u, v, size_w, bow_x, bow_y, bow_z, roll] in camera space (x right, y up, z toward camera). "
    "Validated by scripts/precheck.py before every Blender render."
)
T["version"] = "v08"
T["style_bible"] = "style_bible.md"
T["coord_system"] = {
    "units": "meters",
    "up": "+Z",
    "ship_bow": "+Y",
    "cam_forward_world": "+Y (-Z_cam)",
    "cam_right_world": "+X (+X_cam)",
    "cam_up_world": "+Z (+Y_cam)",
    "ship_len_m": 140.0,
}
T["color_management"] = {
    "view_transform": "AgX",
    "look": "AgX - Medium High Contrast",
    "exposure": 0.0,
    "tonemap": "agx",
    "aberration": 0.0012,
    "sat": 1.06,
    "cdl": {
        "slope": [1.00, 0.99, 1.03],
        "offset": [0.000, 0.002, 0.006],
        "power": [1.04, 1.03, 1.00],
    },
}
T["exposure"] = 0.88
T["plate_lw"] = 7.0
T["grain"] = 0.009
T["emit_gain"] = 3.0
T["glow"] = {"thr": 1.35, "gain": 0.82, "streak": 0.22}
T["asset_paths"] = {
    "BLUE": "D:/ai_tmp/fleet_fable/assets/BLUE.blend",
    "YELLOW": "D:/ai_tmp/fleet_fable/assets/YELLOW.blend",
}

CUT_META = {
    "c12": {
        "subject": "flag",
        "subject_anchor": [0.48, 0.36],
        "camera_moves": [
            {"move": "dolly_in", "t": [0.0, 2.6], "ease": "in_out", "note": "Slow approach toward orbital planet and fleet"},
            {"move": "tilt", "t": [2.6, 3.9], "ease": "in_out", "note": "Tilt/pan with flagship sweeping overhead"},
        ],
    },
    "c45": {
        "subject": "tgt",
        "subject_anchor": [0.48, 0.54],
        "camera_moves": [
            {"move": "static_hold", "t": [5.4, 6.2], "ease": "in_out", "note": "Lock on doomed yellow destroyer under salvo"},
            {"move": "pan", "t": [6.2, 10.48], "ease": "in_out", "note": "Gentle drift following expanding blast and fgB flyby"},
        ],
    },
    "c6": {
        "subject": "yB",
        "subject_anchor": [0.50, 0.52],
        "camera_moves": [
            {"move": "pan", "t": [10.48, 11.88], "ease": "in_out", "note": "Slight left pan tracking yellow squadron return fire"},
        ],
    },
    "c7": {
        "subject": "hit",
        "subject_anchor": [0.40, 0.44],
        "camera_moves": [
            {"move": "track_follow", "t": [11.88, 16.82], "ease": "in_out", "note": "Track burning blue cruiser drifting and rolling"},
        ],
    },
    "c8": {
        "subject": "wreck",
        "subject_anchor": [0.52, 0.25],
        "camera_moves": [
            {"move": "dolly_out", "t": [16.82, 18.8], "ease": "in_out", "note": "Reveal survivors emerging past camera"},
            {"move": "static_hold", "t": [18.8, 20.6], "ease": "in_out", "note": "Hold silhouette formation against horizontal cyan nebula"},
        ],
    },
}

HERO_NAMES = {"flag", "tgt", "yB", "hit", "wreck"}
ALLOW_EXIT_NAMES = {"ya", "yb", "yc", "yd", "ye", "fgA", "fgB", "yL", "yR", "yC"}

for c in T["cuts"]:
    cid = c["id"]
    if cid == "c3":
        c["plate_cdl"] = {
            "slope": [0.96, 0.96, 1.02],
            "offset": [0.000, 0.002, 0.008],
            "power": [1.08, 1.06, 1.02],
        }
        continue

    meta = CUT_META[cid]
    c["subject"] = meta["subject"]
    c["subject_anchor"] = meta["subject_anchor"]
    c["camera_moves"] = meta["camera_moves"]

    # Explicit planet_edge metadata synced with planet keys
    if c.get("planet"):
        pk0 = c["planet"]["keys"][0]
        pk1 = c["planet"]["keys"][-1]
        r_u0, r_v0 = pk0[3] * 0.5, pk0[3] * 0.5 * (W / H)
        r_u1, r_v1 = pk1[3] * 0.5, pk1[3] * 0.5 * (W / H)
        c["planet"]["planet_edge"] = {
            "t0_center_uv": [round(pk0[1], 3), round(pk0[2], 3)],
            "t0_diameter_w": round(pk0[3], 3),
            "t0_edge_uv": [round(pk0[1] - r_u0, 3), round(pk0[2] - r_v0, 3), round(pk0[1] + r_u0, 3), round(pk0[2] + r_v0, 3)],
            "t1_center_uv": [round(pk1[1], 3), round(pk1[2], 3)],
            "t1_diameter_w": round(pk1[3], 3),
            "t1_edge_uv": [round(pk1[1] - r_u1, 3), round(pk1[2] - r_v1, 3), round(pk1[1] + r_u1, 3), round(pk1[2] + r_v1, 3)],
        }

    # Explicit ship metadata
    for s in c.get("ships", []):
        nm = s["name"]
        if nm in HERO_NAMES:
            s["role"] = "wreck" if nm == "wreck" else ("target" if nm == "tgt" else "hero")
        elif s.get("layer") == "fg":
            s["role"] = "fg"
        else:
            s["role"] = "escort"
        s["bow_space"] = "camera"
        s["world_up"] = "+Z"
        if nm in ALLOW_EXIT_NAMES:
            s["allow_exit"] = True
        if nm in {"yL", "yR"}:
            s["role"] = "hero"
            s["allow_exit"] = True

    # Cut-specific v08 lookdev & staging improvements
    if cid == "c12":
        c["sun"] = [0.85, 0.25, 0.45]
        c["sun_power"] = 4.8
        c["rim"] = [-0.85, 0.15, -0.50]
        c["rim_power"] = 1.15
        c["planet"]["col0"] = [0.04, 0.04, 0.018]
        c["planet"]["col1"] = [0.22, 0.20, 0.085]
        c["planet"]["ambient"] = 0.025
        c["planet"]["gain"] = 0.65
        c["planet"]["light"] = [0.68, 0.42, 0.38]
        c["planet"]["limb_gain"] = 0.42
        c["planet"]["limb_col"] = [0.34, 0.54, 0.86]
        c["sky"]["neb_gain"] = 0.35
        c["sky"]["star_gain"] = 2.6
        # Fix flagship bow angle: sweeping 3/4 prow-forward-right-overhead instead of vertical belly arrow
        for s in c["ships"]:
            if s["name"] == "flag":
                s["allow_exit"] = True  # exits overhead slightly at t=3.9
                s["keys"] = [
                    [0.0, 0.44, 0.28, 0.15, 0.35, 0.18, 0.92, -8],
                    [1.2, 0.42, 0.33, 0.29, 0.40, 0.16, 0.90, -10],
                    [2.0, 0.43, 0.36, 0.40, 0.45, 0.14, 0.88, -12],
                    [2.6, 0.46, 0.36, 0.58, 0.50, 0.12, 0.86, -14],
                    [3.0, 0.50, 0.32, 0.72, 0.54, 0.10, 0.84, -15],
                    [3.3, 0.53, 0.28, 0.86, 0.58, 0.08, 0.81, -16],
                    [3.6, 0.56, 0.23, 1.04, 0.62, 0.06, 0.78, -17],
                    [3.9, 0.61, 0.15, 1.38, 0.66, 0.05, 0.75, -18],
                ]

    elif cid == "c45":
        c["sun"] = [-0.75, 0.40, 0.52]
        c["sun_power"] = 5.0
        c["rim"] = [0.78, 0.12, -0.60]
        c["rim_power"] = 1.15
        c["sky"]["star_gain"] = 2.8
        # Slightly larger target & centered blast at [0.48, 0.54]
        for s in c["ships"]:
            if s["name"] == "tgt":
                s["keys"] = [
                    [5.4, 0.48, 0.54, 0.55, -0.75, 0.04, 0.66, -8],
                    [6.4, 0.48, 0.54, 0.58, -0.75, 0.04, 0.66, -10],
                ]
        for fx in c["fx"]:
            if fx["type"] == "flash":
                fx["at"] = [0.48, 0.54]
                fx["peak"] = 0.42
            elif fx["type"] == "explosion":
                fx["at"] = [0.48, 0.54]
                fx["plate_lw"] = 7.5
                fx["halo_gain"] = 0.55
        # Real dynamic 3D warm orange-red fire bounce lighting on fgB & nearby escorts
        c["fx_lights"] = [
            {
                "at": [0.48, 0.54],
                "depth": 380.0,
                "t0": 6.1,
                "t1": 10.48,
                "color": [1.0, 0.34, 0.08],
                "radius": 60.0,
                "flicker": 0.25,
                "energy_keys": [[6.1, 0.0], [6.6, 3.5e6], [7.5, 4.8e6], [9.2, 2.8e6], [10.48, 1.4e6]],
            }
        ]

    elif cid == "c6":
        # Hard grazing side-back key so yellow cruisers lose flat canary plastic look
        c["sun"] = [-0.90, 0.35, -0.22]
        c["sun_power"] = 4.4
        c["rim"] = [0.75, 0.12, -0.65]
        c["rim_power"] = 1.05
        c["exposure"] = 0.72
        c["cdl"] = {
            "slope": [0.97, 0.92, 0.94],
            "offset": [0.000, 0.002, 0.006],
            "power": [1.14, 1.12, 1.08],
        }
        c["planet"]["col0"] = [0.04, 0.04, 0.018]
        c["planet"]["col1"] = [0.22, 0.21, 0.095]
        c["planet"]["ambient"] = 0.025
        c["planet"]["gain"] = 0.58
        c["planet"]["limb_gain"] = 0.40
        c["planet"]["limb_col"] = [0.34, 0.52, 0.80]
        c["planet"]["glint_gain"] = 0.75

    elif cid == "c7":
        c["sun"] = [-0.72, 0.48, 0.32]
        c["sun_power"] = 4.2
        c["rim"] = [0.80, 0.10, -0.58]
        c["rim_power"] = 1.0
        c["sky"]["neb_gain"] = 0.30
        # Broader dramatic 3/4 silhouette for hit blue cruiser
        for s in c["ships"]:
            if s["name"] == "hit":
                s["allow_exit"] = True
                s["keys"] = [
                    [11.88, 0.42, 0.49, 0.64, -0.78, 0.22, -0.58, -32],
                    [12.5,  0.39, 0.46, 0.82, -0.76, 0.24, -0.60, -26],
                    [13.0,  0.36, 0.43, 0.98, -0.74, 0.26, -0.62, -20],
                    [13.6,  0.36, 0.41, 1.12, -0.72, 0.28, -0.64, -12],
                    [14.5,  0.36, 0.39, 1.18, -0.70, 0.30, -0.65, -2],
                    [15.2,  0.38, 0.39, 1.16, -0.68, 0.32, -0.66, 6],
                    [16.0,  0.42, 0.41, 1.08, -0.66, 0.34, -0.67, 14],
                    [16.82, 0.47, 0.43, 1.02, -0.64, 0.36, -0.68, 20],
                ]
        # Control secondary explosion scale & whiteout flash + warm red halo
        for fx in c["fx"]:
            if fx["type"] == "explosion" and fx.get("t0", 0) >= 13.0:
                fx["scale_keys"] = [[13.4, 0.50], [14.0, 1.15], [15.2, 1.25]]
                fx["plate_lw"] = 6.5
                fx["halo_gain"] = 0.58
            elif fx["type"] == "explosion":
                fx["plate_lw"] = 6.5
                fx["halo_gain"] = 0.52
            elif fx["type"] == "flash":
                fx["peak"] = 0.12
                fx["r0"] = 0.12
                fx["r1"] = 0.34
        # Dynamic real 3D orange-red fire bounce on damaged hull
        c["fx_lights"] = [
            {
                "at": "hit:stbd",
                "offset": [12.0, 0.0, 8.0],
                "t0": 12.1,
                "t1": 16.82,
                "color": [1.0, 0.28, 0.05],
                "radius": 28.0,
                "flicker": 0.35,
                "energy_keys": [[12.1, 0.0], [12.7, 9.0e5], [13.9, 2.2e6], [15.5, 1.1e6], [16.82, 8.5e5]],
            },
            {
                "at": "hit:eng",
                "offset": [0.0, -14.0, 10.0],
                "t0": 12.5,
                "t1": 16.82,
                "color": [1.0, 0.38, 0.08],
                "radius": 32.0,
                "flicker": 0.30,
                "energy_keys": [[12.5, 0.0], [13.1, 1.0e6], [14.2, 1.6e6], [16.82, 9.0e5]],
            },
        ]

    elif cid == "c8":
        # Dramatic backlit rim against sweeping horizontal cyan nebula band (NOT circular orb!)
        c["sun"] = [-0.82, 0.38, -0.35]
        c["sun_power"] = 4.3
        c["rim"] = [0.65, 0.18, -0.74]
        c["rim_power"] = 1.45
        c["rim_col"] = [0.32, 0.72, 1.0]
        c["sky"] = {
            "neb_shape": "band",
            "neb_dir": [0.12, 1.0, 0.06],
            "neb_h_from": 0.70,
            "neb_z": 0.08,
            "neb_tilt": 0.06,
            "neb_half_h": 0.19,
            "neb_stretch": [1.1, 1.0, 5.2],
            "neb_scale": 3.4,
            "neb_warp": 0.14,
            "neb_pow": 1.6,
            "neb_lo": 0.12,
            "neb_hi": 0.76,
            "neb_col": [0.04, 0.32, 0.76],
            "neb_core_col": [0.24, 0.80, 1.0],
            "neb_gain": 0.92,
            "star_gain": 1.6,
        }
        # Lift survivors slightly higher & larger in formation around higher wreck
        for s in c["ships"]:
            if s["name"] == "wreck":
                s["keys"] = [
                    [16.82, 0.53, 0.22, 0.19, -0.62, 0.18, 0.76, 22],
                    [19.0,  0.53, 0.26, 0.19, -0.62, 0.18, 0.76, 25],
                    [20.6,  0.52, 0.27, 0.19, -0.62, 0.18, 0.76, 28],
                ]
            elif s["name"] == "yL":
                s["keys"] = [
                    [16.82, -0.10, 0.98, 1.80, 0.55, 0.05, -0.83, -12],
                    [17.2,  0.10, 0.82, 1.35, 0.55, 0.05, -0.83, -11],
                    [17.5,  0.16, 0.62, 1.05, 0.55, 0.05, -0.83, -10],
                    [17.8,  0.19, 0.48, 0.92, 0.55, 0.05, -0.83, -9],
                    [18.1,  0.22, 0.41, 0.76, 0.55, 0.05, -0.83, -8],
                    [18.5,  0.26, 0.40, 0.56, 0.55, 0.05, -0.83, -7],
                    [19.0,  0.30, 0.39, 0.41, 0.55, 0.05, -0.83, -6],
                    [19.6,  0.33, 0.39, 0.33, 0.55, 0.05, -0.83, -5],
                    [20.6,  0.35, 0.40, 0.27, 0.55, 0.05, -0.83, -4],
                ]
            elif s["name"] == "yR":
                s["keys"] = [
                    [16.82, 1.18, 1.08, 1.95, -0.46, 0.05, -0.88, 10],
                    [17.2,  0.98, 0.90, 1.50, -0.46, 0.05, -0.88, 10],
                    [17.5,  0.86, 0.72, 1.15, -0.46, 0.05, -0.88, 9],
                    [17.8,  0.81, 0.55, 1.00, -0.46, 0.05, -0.88, 8],
                    [18.1,  0.78, 0.45, 0.84, -0.46, 0.05, -0.88, 7],
                    [18.5,  0.72, 0.42, 0.62, -0.46, 0.05, -0.88, 7],
                    [19.0,  0.67, 0.41, 0.46, -0.46, 0.05, -0.88, 6],
                    [19.6,  0.61, 0.41, 0.36, -0.46, 0.05, -0.88, 5],
                    [20.6,  0.57, 0.42, 0.30, -0.46, 0.05, -0.88, 4],
                ]

with open(DST, "w", encoding="utf-8") as f:
    json.dump(T, f, indent=2, ensure_ascii=False)
print("UPGRADED", DST, "cuts=", len(T["cuts"]))
