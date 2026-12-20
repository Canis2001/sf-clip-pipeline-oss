"""Pre-render numeric checker for D:\\ai_tmp\\fleet_fable\\scene_table.json.

Validates BEFORE launching Blender:
  1. Coordinate system declaration (+Z up, +Y bow, meters).
  2. Every cut's camera_moves, subject, and planet_edge (when planet present).
  3. Every ship's role, bow_space, world_up, non-zero bow vector, world-space
     bow mapping, gimbal singularity (|dot(bow, cam_up)|), orientation continuity
     (angular jump per keyframe / per second), and roll continuity.
  4. Framing & bounds: hero ships stay within valid screen margins during visible
     window (unless allow_exit=true), depth stays inside [clip_start, clip_end],
     positive size_w, and rule-of-thirds distance telemetry.
  5. Planet edge bounds & temporal continuity.

Exits 0 on PASS, 1 on FAIL. Writes JSON report to work/precheck_report.json.
"""
import argparse
import json
import math
import os
import sys

# Avoid shadowing Python stdlib 'inspect' with scripts/inspect.py
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path = [p for p in sys.path if os.path.abspath(p or os.getcwd()) != _HERE]

import numpy as np

DEFAULT_ROOT = os.environ.get("FLEET_ROOT", "D:/ai_tmp/fleet_fable")
SHIP_LEN = 140.0
CLIP_START = 0.5
CLIP_END = 2.0e6
GIMBAL_DOT_LIMIT = 0.96
MAX_BOW_DEG_PER_SEC = 135.0
MAX_BOW_JUMP_DEG = 55.0
MAX_ROLL_DEG_PER_SEC = 90.0
VALID_MOVES = {"static_hold", "dolly", "dolly_in", "dolly_out", "pan", "tilt", "orbit", "crane", "track_follow", "drift"}
HERO_ROLES = {"hero", "target", "wreck"}


def spline(keys, t):
    """Same Hermite Catmull-Rom spline as build_cut.py."""
    k = np.array(keys, dtype=float)
    ts = k[:, 0]
    vs = k[:, 1:]
    if len(ts) == 1 or t <= ts[0]:
        return vs[0]
    if t >= ts[-1]:
        return vs[-1]
    i = int(np.searchsorted(ts, t) - 1)
    t0, t1 = ts[i], ts[i + 1]
    h = t1 - t0
    s = (t - t0) / h

    def tan(j):
        if j == 0:
            return (vs[1] - vs[0]) / (ts[1] - ts[0])
        if j == len(ts) - 1:
            return (vs[-1] - vs[-2]) / (ts[-1] - ts[-2])
        return (vs[j + 1] - vs[j - 1]) / (ts[j + 1] - ts[j - 1])

    m0, m1 = tan(i) * h, tan(i + 1) * h
    h00 = 2 * s**3 - 3 * s**2 + 1
    h10 = s**3 - 2 * s**2 + s
    h01 = -2 * s**3 + 3 * s**2
    h11 = s**3 - s**2
    return h00 * vs[i] + h10 * m0 + h01 * vs[i + 1] + h11 * m1


def _euler_xyz(rx, ry, rz):
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=float)
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=float)
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=float)
    return Rz @ Ry @ Rx


def cam_matrix(cut, t):
    """Exact parity with build_cut.py cam_matrix(t)."""
    base = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], dtype=float)
    drift = cut.get("cam", {}).get("drift")
    if not drift:
        return base
    yaw, pitch, roll = spline(drift, t)
    rot = (
        _euler_xyz(0.0, 0.0, math.radians(yaw))
        @ _euler_xyz(math.radians(pitch), 0.0, 0.0)
        @ _euler_xyz(0.0, math.radians(roll), 0.0)
    )
    return rot @ base


def _norm(v):
    arr = np.asarray(v, dtype=float)
    n = float(np.linalg.norm(arr))
    return arr, n


def _angle_deg(a, b):
    na = np.linalg.norm(a)
    nb = np.linalg.norm(b)
    if na < 1e-9 or nb < 1e-9:
        return 180.0
    c = float(np.clip(np.dot(a / na, b / nb), -1.0, 1.0))
    return math.degrees(math.acos(c))


def check_table(table, cut_filter=None, strict=True):
    errors = []
    warnings = []
    cut_reports = {}

    def err(code, msg, cut=None, obj=None):
        errors.append({"code": code, "cut": cut, "object": obj, "message": msg})

    def warn(code, msg, cut=None, obj=None):
        warnings.append({"code": code, "cut": cut, "object": obj, "message": msg})

    # 1. Global coordinate system & color management
    cs = table.get("coord_system")
    if not isinstance(cs, dict):
        err("COORD_MISSING", "Missing top-level coord_system declaration.")
    else:
        if cs.get("units") != "meters":
            err("COORD_UNITS", f"coord_system.units must be 'meters', got {cs.get('units')!r}")
        if cs.get("up") != "+Z":
            err("COORD_UP", f"coord_system.up must be '+Z', got {cs.get('up')!r}")
        if cs.get("ship_bow") != "+Y":
            err("COORD_BOW", f"coord_system.ship_bow must be '+Y', got {cs.get('ship_bow')!r}")

    w_res, h_res = table.get("res", [0, 0])
    if w_res <= 0 or h_res <= 0:
        err("RES_INVALID", f"Invalid res: {table.get('res')}")
    fps = float(table.get("fps", 0))
    if fps <= 0:
        err("FPS_INVALID", f"Invalid fps: {fps}")
    if not table.get("style_bible"):
        warn("STYLE_BIBLE_REF", "Missing top-level style_bible reference.")

    cm = table.get("color_management", {})
    if cm.get("view_transform") != "AgX":
        warn("COLOR_MGMT", f"Expected view_transform 'AgX', got {cm.get('view_transform')!r}")

    # Timeline continuity across all cuts
    all_cuts = table.get("cuts", [])
    if not all_cuts:
        err("NO_CUTS", "No cuts defined in scene_table.json")
    for idx in range(1, len(all_cuts)):
        prev_c, cur_c = all_cuts[idx - 1], all_cuts[idx]
        gap = float(cur_c["t0"]) - float(prev_c["t1"])
        if abs(gap) > 0.01:
            err("TIMELINE_GAP", f"Gap {gap:.3f}s between {prev_c['id']} and {cur_c['id']}", cut=cur_c["id"])

    thirds = [(1 / 3, 1 / 3), (2 / 3, 1 / 3), (1 / 3, 2 / 3), (2 / 3, 2 / 3)]

    for cut in all_cuts:
        cid = cut["id"]
        if cut_filter and cid not in cut_filter:
            continue
        t0, t1 = float(cut["t0"]), float(cut["t1"])
        if t1 <= t0:
            err("CUT_DURATION", f"Cut duration <= 0 ({t0}..{t1})", cut=cid)
            continue

        if cut.get("plate"):
            pat = cut["plate"].get("pattern", "")
            first = int(cut["plate"].get("first", 1))
            n_frames = int(round((t1 - t0) * fps))
            missing = 0
            for fi in range(n_frames):
                if not os.path.exists(pat % (first + fi)):
                    missing += 1
            if missing > 0:
                err("PLATE_MISSING", f"{missing}/{n_frames} plate frames missing for {pat}", cut=cid)
            cut_reports[cid] = {"kind": "plate", "frames": n_frames, "missing": missing}
            continue

        fov_deg = float(cut.get("fov", table.get("fov", 40)))
        tan_half = math.tan(math.radians(fov_deg) / 2.0)

        # Camera moves check
        cmoves = cut.get("camera_moves")
        if not cmoves or not isinstance(cmoves, list):
            err("CAM_MOVES_MISSING", "Missing explicit camera_moves list.", cut=cid)
        else:
            for mv in cmoves:
                mname = mv.get("move")
                if mname not in VALID_MOVES:
                    err("CAM_MOVE_INVALID", f"Unknown camera move {mname!r}", cut=cid)
                mt = mv.get("t", [])
                if len(mt) != 2 or mt[1] < mt[0]:
                    err("CAM_MOVE_TIME", f"Invalid camera move time range {mt}", cut=cid)

        # Subject & rule-of-thirds anchor
        subj_name = cut.get("subject")
        if not subj_name:
            err("SUBJECT_MISSING", "Missing explicit cut.subject", cut=cid)
        subj_anchor = cut.get("subject_anchor")

        # Planet validation
        planet_info = None
        if cut.get("planet"):
            pl = cut["planet"]
            pkeys = pl.get("keys", [])
            if not pkeys:
                err("PLANET_KEYS", "Planet missing keys", cut=cid, obj="PLANET")
            else:
                if not isinstance(pl.get("planet_edge"), dict):
                    err("PLANET_EDGE_MISSING", "Planet missing explicit planet_edge metadata", cut=cid, obj="PLANET")
                depth = float(pl.get("depth", 4.0e5))
                if not (CLIP_START < depth < CLIP_END):
                    err("PLANET_CLIP", f"Planet depth {depth} outside clip range", cut=cid, obj="PLANET")
                edges = []
                for ts in np.linspace(t0, t1, max(3, int(round((t1 - t0) * 4)) + 1)):
                    u, v, lw = spline([[k[0], k[1], k[2], math.log(k[3])] for k in pkeys], float(ts))
                    diam = math.exp(lw)
                    if not (0.05 <= diam <= 2.5):
                        err("PLANET_DIAM", f"Planet diameter_w={diam:.3f} out of range at t={ts:.2f}", cut=cid, obj="PLANET")
                    r_u = diam * 0.5
                    r_v = r_u * (w_res / h_res)
                    edges.append({
                        "t": round(float(ts), 3),
                        "center": [round(float(u), 3), round(float(v), 3)],
                        "diameter_w": round(float(diam), 3),
                        "edge_uv": [round(float(u - r_u), 3), round(float(v - r_v), 3),
                                    round(float(u + r_u), 3), round(float(v + r_v), 3)],
                    })
                planet_info = {"samples": len(edges), "t0_edge": edges[0], "t1_edge": edges[-1]}
                # Verify declared planet_edge matches actual t0/t1 within tolerance
                pe = pl.get("planet_edge", {})
                if "t0_center_uv" in pe:
                    du = abs(pe["t0_center_uv"][0] - edges[0]["center"][0])
                    dv = abs(pe["t0_center_uv"][1] - edges[0]["center"][1])
                    if du > 0.03 or dv > 0.03:
                        err("PLANET_EDGE_DRIFT", f"Declared t0_center_uv {pe['t0_center_uv']} != computed {edges[0]['center']}", cut=cid, obj="PLANET")
                if "t0_diameter_w" in pe and abs(pe["t0_diameter_w"] - edges[0]["diameter_w"]) > 0.04:
                    err("PLANET_EDGE_DRIFT", f"Declared t0_diameter_w {pe['t0_diameter_w']} != computed {edges[0]['diameter_w']}", cut=cid, obj="PLANET")

        # Ships validation
        ship_names = set()
        ship_reports = {}
        for s in cut.get("ships", []):
            sname = s.get("name", "<unnamed>")
            ship_names.add(sname)
            role = s.get("role")
            if not role:
                err("SHIP_ROLE_MISSING", "Missing explicit ship.role", cut=cid, obj=sname)
            if s.get("bow_space") != "camera":
                err("SHIP_BOW_SPACE", f"ship.bow_space must be 'camera', got {s.get('bow_space')!r}", cut=cid, obj=sname)
            if s.get("world_up") != "+Z":
                err("SHIP_WORLD_UP", f"ship.world_up must be '+Z', got {s.get('world_up')!r}", cut=cid, obj=sname)

            keys = s.get("keys", [])
            if len(keys) < 1:
                err("SHIP_NO_KEYS", "Ship has no keys", cut=cid, obj=sname)
                continue
            # Check strict monotonicity in time and valid numeric fields
            for ki, k in enumerate(keys):
                if len(k) < 7 or any(not math.isfinite(float(x)) for x in k):
                    err("SHIP_KEY_INVALID", f"Invalid key[{ki}]={k}", cut=cid, obj=sname)
                if k[3] <= 0:
                    err("SHIP_SIZE_INVALID", f"size_w <= 0 at key[{ki}]", cut=cid, obj=sname)
                _, bnorm = _norm(k[4:7])
                if bnorm < 1e-4:
                    err("SHIP_BOW_ZERO", f"Zero bow vector at key[{ki}]", cut=cid, obj=sname)
                if ki > 0 and k[0] <= keys[ki - 1][0]:
                    err("SHIP_KEY_ORDER", f"Non-increasing key time at key[{ki}]", cut=cid, obj=sname)

            # Check key-to-key angular jumps
            for ki in range(1, len(keys)):
                dt = float(keys[ki][0] - keys[ki - 1][0])
                if dt <= 0:
                    continue
                ang = _angle_deg(np.array(keys[ki - 1][4:7]), np.array(keys[ki][4:7]))
                if ang > MAX_BOW_JUMP_DEG:
                    err("BOW_JUMP", f"Bow jumps {ang:.1f} deg between key {ki-1} and {ki}", cut=cid, obj=sname)
                if ang / dt > MAX_BOW_DEG_PER_SEC:
                    warn("BOW_FAST", f"Bow turns {ang/dt:.1f} deg/s between key {ki-1} and {ki}", cut=cid, obj=sname)
                r0 = float(keys[ki - 1][7]) if len(keys[ki - 1]) > 7 else 0.0
                r1 = float(keys[ki][7]) if len(keys[ki]) > 7 else 0.0
                if abs(r1 - r0) / dt > MAX_ROLL_DEG_PER_SEC:
                    warn("ROLL_FAST", f"Roll changes {abs(r1-r0)/dt:.1f} deg/s between key {ki-1} and {ki}", cut=cid, obj=sname)

            # Sample along visible window
            vis0, vis1 = s.get("show", [t0, t1])
            vis0, vis1 = max(t0, float(vis0)), min(t1, float(vis1))
            if vis1 <= vis0:
                continue
            scale = float(s.get("scale", 1.0))
            log_keys = [[k[0], k[1], k[2], math.log(k[3]), k[4], k[5], k[6], k[7] if len(k) > 7 else 0.0] for k in keys]
            n_samp = max(5, int(round((vis1 - vis0) * 8)) + 1)
            ts_list = np.linspace(vis0, vis1, n_samp)

            prev_b = None
            min_d, max_d = float("inf"), 0.0
            max_gimbal_dot = 0.0
            u_vals, v_vals = [], []
            bow_world_t0 = None
            bow_world_t1 = None
            oob_count = 0
            is_hero = (sname == subj_name) or (role in HERO_ROLES)
            allow_exit = bool(s.get("allow_exit", False))
            margin = float(s.get("frame_margin", 0.12 if is_hero else 0.45))

            for si, ts in enumerate(ts_list):
                u, v, lsz, bx, by, bz, roll = spline(log_keys, float(ts))
                sz = math.exp(lsz)
                d = SHIP_LEN * scale / (2.0 * tan_half * sz)
                min_d, max_d = min(min_d, d), max(max_d, d)
                if d <= CLIP_START or d >= CLIP_END:
                    err("SHIP_CLIP_DEPTH", f"Depth d={d:.1f}m outside [{CLIP_START},{CLIP_END}] at t={ts:.2f}", cut=cid, obj=sname)
                b_cam, b_len = _norm([bx, by, bz])
                if b_len < 1e-4:
                    err("SHIP_BOW_DEGEN", f"Degenerate spline bow at t={ts:.2f}", cut=cid, obj=sname)
                    continue
                b_unit = b_cam / b_len
                g_dot = abs(float(np.dot(b_unit, np.array([0.0, 1.0, 0.0]))))
                max_gimbal_dot = max(max_gimbal_dot, g_dot)
                if prev_b is not None:
                    step_ang = _angle_deg(prev_b, b_unit)
                    if step_ang > 30.0:
                        err("BOW_FLIP", f"Bow flips {step_ang:.1f} deg at t={ts:.2f}", cut=cid, obj=sname)
                prev_b = b_unit

                Mc = cam_matrix(cut, float(ts))
                bw = Mc @ b_unit
                if si == 0:
                    bow_world_t0 = [round(float(x), 4) for x in bw]
                if si == n_samp - 1:
                    bow_world_t1 = [round(float(x), 4) for x in bw]

                u_vals.append(float(u))
                v_vals.append(float(v))
                if not (-margin <= u <= 1.0 + margin and -margin <= v <= 1.0 + margin):
                    oob_count += 1

            if max_gimbal_dot > GIMBAL_DOT_LIMIT:
                msg = f"Gimbal singularity risk: |dot(bow, cam_up)|={max_gimbal_dot:.3f} > {GIMBAL_DOT_LIMIT}"
                if is_hero:
                    err("GIMBAL_RISK", msg, cut=cid, obj=sname)
                else:
                    warn("GIMBAL_RISK", msg, cut=cid, obj=sname)

            if oob_count > 0 and not allow_exit:
                msg = f"Out-of-frame center in {oob_count}/{n_samp} samples (u=[{min(u_vals):.2f},{max(u_vals):.2f}], v=[{min(v_vals):.2f},{max(v_vals):.2f}])"
                if is_hero:
                    err("HERO_OOB", msg, cut=cid, obj=sname)
                else:
                    warn("ESCORT_OOB", msg, cut=cid, obj=sname)

            # Check hero rule-of-thirds distance at mid-frame
            mid_u = float(np.median(u_vals))
            mid_v = float(np.median(v_vals))
            thirds_dist = min(math.hypot(mid_u - tx, mid_v - ty) for tx, ty in thirds)
            ship_reports[sname] = {
                "role": role,
                "depth_m": [round(min_d, 1), round(max_d, 1)],
                "max_gimbal_dot": round(max_gimbal_dot, 3),
                "u_range": [round(min(u_vals), 3), round(max(u_vals), 3)],
                "v_range": [round(min(v_vals), 3), round(max(v_vals), 3)],
                "bow_world_t0": bow_world_t0,
                "bow_world_t1": bow_world_t1,
                "thirds_dist": round(thirds_dist, 3),
                "oob_samples": oob_count,
            }
            if sname == subj_name and subj_anchor:
                anchor_dist = math.hypot(mid_u - subj_anchor[0], mid_v - subj_anchor[1])
                ship_reports[sname]["anchor_dist"] = round(anchor_dist, 3)
                if anchor_dist > 0.25:
                    warn("ANCHOR_OFFSET", f"Hero median ({mid_u:.2f},{mid_v:.2f}) is {anchor_dist:.2f} from anchor {subj_anchor}", cut=cid, obj=sname)

        if subj_name and subj_name not in ship_names:
            err("SUBJECT_NOT_FOUND", f"cut.subject {subj_name!r} not in ships", cut=cid)

        # Verify beam and fx anchor references resolve
        for b in cut.get("beams", []):
            for end in ("from", "to"):
                pt = b.get(end)
                if isinstance(pt, str):
                    nm = pt.split(":")[0]
                    if nm not in ship_names:
                        err("BEAM_REF", f"Beam {end} references missing ship {nm!r}", cut=cid)
        for fx in cut.get("fx", []):
            pt = fx.get("at")
            if isinstance(pt, str):
                nm = pt.split(":")[0]
                if nm not in ship_names:
                    err("FX_REF", f"FX {fx.get('type')} references missing ship {nm!r}", cut=cid)
        for fl in cut.get("fx_lights", []):
            pt = fl.get("at")
            if isinstance(pt, str):
                nm = pt.split(":")[0]
                if nm not in ship_names:
                    err("FX_LIGHT_REF", f"fx_light references missing ship {nm!r}", cut=cid)

        cut_reports[cid] = {
            "kind": "cg",
            "duration_s": round(t1 - t0, 3),
            "subject": subj_name,
            "camera_moves": [m.get("move") for m in (cmoves or [])],
            "planet": planet_info,
            "ships": ship_reports,
        }

    # Check plate_lw sanity globally (once)
    plw = float(table.get("plate_lw", 1e6))
    if plw > 100.0:
        warn("PLATE_LW_HIGH", f"plate_lw={plw} disables HDR rolloff compression (may clip explosion white)")

    ok = len(errors) == 0 if strict else len([e for e in errors if not e["code"].endswith("WARN")]) == 0
    return {
        "ok": ok,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "cuts": cut_reports,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", default=DEFAULT_ROOT + "/scene_table.json")
    ap.add_argument("--cuts", default="", help="Comma-separated cut ids to check")
    ap.add_argument("--out", default=DEFAULT_ROOT + "/work/precheck_report.json")
    args = ap.parse_args()

    table = json.load(open(args.table, encoding="utf-8"))
    cut_filter = {x.strip() for x in args.cuts.split(",") if x.strip()} or None
    rep = check_table(table, cut_filter=cut_filter)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=2, ensure_ascii=False)

    status = "PASS" if rep["ok"] else "FAIL"
    print(f"PRECHECK {status}: errors={rep['error_count']} warnings={rep['warning_count']} report={args.out}")
    for e in rep["errors"]:
        print(f"  [ERROR] {e['code']} ({e.get('cut')}/{e.get('object')}): {e['message']}")
    for w in rep["warnings"]:
        print(f"  [WARN]  {w['code']} ({w.get('cut')}/{w.get('object')}): {w['message']}")
    sys.exit(0 if rep["ok"] else 1)


if __name__ == "__main__":
    main()
