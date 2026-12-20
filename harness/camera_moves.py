"""CinemaTraj-style camera move vocabulary and trajectory generator (pure Python, Blender optional).

Coordinate conventions:
  - world: right-handed, meters, +Z up, +Y bow
  - camera: +X right, +Y up, +Z toward camera (matching Blender TRACK_NEGATIVE_Z / UP_Y)
"""
from __future__ import annotations

import math
from typing import Callable, Iterable, Optional

MOVE_VOCAB = ("static_hold", "orbit", "dolly", "crane", "pan", "track_follow")
EASE_MODES = ("linear", "in_out", "ease_in", "ease_out")


def ease_value(u: float, mode: str = "in_out") -> float:
    """Clamp u to [0, 1] and apply easing curve."""
    x = 0.0 if u <= 0.0 else (1.0 if u >= 1.0 else float(u))
    if mode == "linear":
        return x
    if mode == "ease_in":
        return x * x
    if mode == "ease_out":
        return 1.0 - (1.0 - x) * (1.0 - x)
    # smoothstep (ease-in-out)
    return x * x * (3.0 - 2.0 * x)


def _lerp(a: float, b: float, u: float) -> float:
    return a + (b - a) * u


def _lerp3(a: Iterable[float], b: Iterable[float], u: float) -> list[float]:
    ax, ay, az = a
    bx, by, bz = b
    return [_lerp(ax, bx, u), _lerp(ay, by, u), _lerp(az, bz, u)]


def _add3(a: Iterable[float], b: Iterable[float]) -> list[float]:
    ax, ay, az = a
    bx, by, bz = b
    return [ax + bx, ay + by, az + bz]


def _sub3(a: Iterable[float], b: Iterable[float]) -> list[float]:
    ax, ay, az = a
    bx, by, bz = b
    return [ax - bx, ay - by, az - bz]


def _dist3(a: Iterable[float], b: Iterable[float]) -> float:
    dx, dy, dz = _sub3(a, b)
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def _norm3(v: Iterable[float], fallback: tuple[float, float, float] = (0.0, 1.0, 0.0)) -> list[float]:
    x, y, z = v
    n = math.sqrt(x * x + y * y + z * z)
    if n < 1e-9:
        return list(fallback)
    return [x / n, y / n, z / n]


def _resolve_target(
    target: object,
    t: float,
    target_fn: Optional[Callable[[str, float], list[float]]],
    default_target: list[float],
) -> list[float]:
    if target is None:
        return list(default_target)
    if isinstance(target, (list, tuple)) and len(target) == 3 and all(isinstance(v, (int, float)) for v in target):
        return [float(target[0]), float(target[1]), float(target[2])]
    if isinstance(target, str) and target_fn is not None:
        res = target_fn(target, t)
        return [float(res[0]), float(res[1]), float(res[2])]
    if isinstance(target, (list, tuple)) and target and all(isinstance(v, str) for v in target) and target_fn is not None:
        pts = [target_fn(name, t) for name in target]
        k = float(len(pts))
        return [sum(p[i] for p in pts) / k for i in range(3)]
    return list(default_target)


def validate_camera_moves(moves: list[dict], duration_s: Optional[float] = None) -> dict:
    """Validate an ordered sequence of CinemaTraj camera move dicts."""
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(moves, list) or not moves:
        return {"ok": False, "errors": ["camera_moves must be a non-empty list"], "warnings": []}

    parsed = []
    for idx, mv in enumerate(moves):
        if not isinstance(mv, dict):
            errors.append(f"move[{idx}] must be an object")
            continue
        kind = mv.get("move")
        if kind not in MOVE_VOCAB:
            errors.append(f"move[{idx}].move={kind!r} not in {MOVE_VOCAB}")
        ease = mv.get("ease", "in_out")
        if ease not in EASE_MODES:
            errors.append(f"move[{idx}].ease={ease!r} not in {EASE_MODES}")
        tr = mv.get("t")
        if not (isinstance(tr, (list, tuple)) and len(tr) == 2 and all(isinstance(v, (int, float)) for v in tr)):
            errors.append(f"move[{idx}].t must be [t0, t1]")
            continue
        t0, t1 = float(tr[0]), float(tr[1])
        if t1 <= t0:
            errors.append(f"move[{idx}].t has t1 ({t1}) <= t0 ({t0})")
        if duration_s is not None and (t0 < -1e-6 or t1 > duration_s + 1e-6):
            warnings.append(f"move[{idx}].t=[{t0}, {t1}] extends outside shot duration [0, {duration_s}]")
        if "radius_m" in mv and float(mv["radius_m"]) < 0:
            errors.append(f"move[{idx}].radius_m must be >= 0")
        if "lens_mm" in mv and float(mv["lens_mm"]) <= 0:
            errors.append(f"move[{idx}].lens_mm must be > 0")
        parsed.append((t0, t1, idx))

    parsed.sort(key=lambda x: (x[0], x[1]))
    for i in range(1, len(parsed)):
        prev_t0, prev_t1, prev_idx = parsed[i - 1]
        cur_t0, cur_t1, cur_idx = parsed[i]
        if cur_t0 < prev_t1 - 1e-6:
            errors.append(f"move[{prev_idx}] [{prev_t0}, {prev_t1}] overlaps move[{cur_idx}] [{cur_t0}, {cur_t1}]")
        elif cur_t0 > prev_t1 + 1e-3:
            warnings.append(f"gap between move[{prev_idx}] end {prev_t1} and move[{cur_idx}] start {cur_t0}")

    return {"ok": len(errors) == 0, "errors": errors, "warnings": warnings}


def _eval_move(
    mv: dict,
    u_raw: float,
    t: float,
    prev_pos: list[float],
    prev_look: list[float],
    prev_lens: float,
    target_fn: Optional[Callable[[str, float], list[float]]],
    default_target: list[float],
) -> tuple[list[float], list[float], float]:
    kind = mv["move"]
    u = ease_value(u_raw, mv.get("ease", "in_out"))
    lens = float(mv.get("lens_mm", prev_lens))
    tgt = _resolve_target(mv.get("target"), t, target_fn, prev_look if mv.get("target") is None else default_target)

    if kind == "static_hold":
        pos = [float(v) for v in mv["pos"]] if "pos" in mv else list(prev_pos)
        look = tgt if mv.get("target") is not None else list(prev_look)
        return pos, look, lens

    if kind == "orbit":
        center = [float(v) for v in mv["center"]] if "center" in mv else tgt
        radius = float(mv.get("radius_m", max(_dist3(prev_pos, center), 10.0)))
        h = mv.get("height_m", prev_pos[2] - center[2])
        if isinstance(h, (list, tuple)) and len(h) == 2:
            hz = _lerp(float(h[0]), float(h[1]), u)
        else:
            hz = float(h)
        ang = math.radians(_lerp(float(mv.get("deg_from", 0.0)), float(mv.get("deg_to", 45.0)), u))
        pos = [center[0] + radius * math.cos(ang), center[1] + radius * math.sin(ang), center[2] + hz]
        return pos, tgt, lens

    if kind == "dolly":
        if "start_pos" in mv and "end_pos" in mv:
            pos = _lerp3(mv["start_pos"], mv["end_pos"], u)
        elif "drift" in mv and isinstance(mv["drift"], list) and len(mv["drift"]) >= 1:
            dk = sorted(mv["drift"], key=lambda row: float(row[0]))
            if len(dk) == 1:
                pos = [float(dk[0][1]), float(dk[0][2]), float(dk[0][3])]
            else:
                p0 = [float(dk[0][1]), float(dk[0][2]), float(dk[0][3])]
                p1 = [float(dk[-1][1]), float(dk[-1][2]), float(dk[-1][3])]
                if len(dk) == 2:
                    pos = _lerp3(p0, p1, u)
                else:
                    t0, t1 = float(mv["t"][0]), float(mv["t"][1])
                    tk = t0 + (t1 - t0) * u
                    if tk <= float(dk[0][0]):
                        pos = p0
                    elif tk >= float(dk[-1][0]):
                        pos = p1
                    else:
                        idx = max(j for j in range(len(dk) - 1) if float(dk[j][0]) <= tk)
                        a, b = dk[idx], dk[idx + 1]
                        seg_u = (tk - float(a[0])) / max(float(b[0]) - float(a[0]), 1e-9)
                        pos = _lerp3([float(a[1]), float(a[2]), float(a[3])], [float(b[1]), float(b[2]), float(b[3])], seg_u)
        elif "distance_m" in mv and isinstance(mv["distance_m"], (list, tuple)) and len(mv["distance_m"]) == 2:
            d0, d1 = float(mv["distance_m"][0]), float(mv["distance_m"][1])
            direction = _norm3(_sub3(prev_pos, tgt), fallback=(0.0, -1.0, 0.0))
            dist = _lerp(d0, d1, u)
            pos = _add3(tgt, [direction[0] * dist, direction[1] * dist, direction[2] * dist])
        else:
            pos = _lerp3(prev_pos, mv.get("end_pos", prev_pos), u)
        return pos, tgt, lens

    if kind == "crane":
        base = [float(v) for v in mv["pos"]] if "pos" in mv else list(prev_pos)
        h = mv.get("height_m", [base[2], base[2] + 20.0])
        if isinstance(h, (list, tuple)) and len(h) == 2:
            z = _lerp(float(h[0]), float(h[1]), u)
        else:
            z = _lerp(base[2], float(h), u)
        pos = [base[0], base[1], z]
        if "distance_m" in mv and isinstance(mv["distance_m"], (list, tuple)) and len(mv["distance_m"]) == 2:
            d = _lerp(float(mv["distance_m"][0]), float(mv["distance_m"][1]), u)
            horiz = _norm3([pos[0] - tgt[0], pos[1] - tgt[1], 0.0], fallback=(0.0, -1.0, 0.0))
            pos = [tgt[0] + horiz[0] * d, tgt[1] + horiz[1] * d, z]
        return pos, tgt, lens

    if kind == "pan":
        pos = [float(v) for v in mv["pos"]] if "pos" in mv else list(prev_pos)
        yaw = math.radians(_lerp(float(mv.get("yaw_from_deg", 0.0)), float(mv.get("yaw_to_deg", 30.0)), u))
        pitch = math.radians(_lerp(float(mv.get("pitch_from_deg", 0.0)), float(mv.get("pitch_to_deg", 0.0)), u))
        dist = float(mv.get("look_dist_m", max(_dist3(pos, tgt), 100.0)))
        dx = math.cos(pitch) * math.sin(yaw) * dist
        dy = math.cos(pitch) * math.cos(yaw) * dist
        dz = math.sin(pitch) * dist
        return pos, _add3(pos, [dx, dy, dz]), lens

    if kind == "track_follow":
        offset = [float(v) for v in mv.get("offset", [0.0, -60.0, 15.0])]
        pos = _add3(tgt, offset)
        return pos, tgt, lens

    raise ValueError(f"Unsupported camera move: {kind!r}")


def generate_trajectory(
    moves: list[dict],
    fps: int = 24,
    target_fn: Optional[Callable[[str, float], list[float]]] = None,
    default_pos: Iterable[float] = (0.0, -100.0, 20.0),
    default_target: Iterable[float] = (0.0, 0.0, 0.0),
    default_lens_mm: float = 35.0,
) -> list[dict]:
    """Generate per-frame camera trajectory dicts from an ordered CinemaTraj move list."""
    val = validate_camera_moves(moves)
    if not val["ok"]:
        raise ValueError("Invalid camera_moves: " + "; ".join(val["errors"]))
    if fps <= 0:
        raise ValueError("fps must be > 0")

    ordered = sorted(moves, key=lambda m: float(m["t"][0]))
    t_start = float(ordered[0]["t"][0])
    t_end = float(ordered[-1]["t"][1])
    f_start = int(round(t_start * fps))
    f_end = int(round(t_end * fps))

    prev_pos = [float(v) for v in default_pos]
    prev_look = [float(v) for v in default_target]
    prev_lens = float(default_lens_mm)
    frames: list[dict] = []

    mv_idx = 0
    for frame in range(f_start, f_end + 1):
        t = frame / float(fps)
        while mv_idx < len(ordered) - 1 and t > float(ordered[mv_idx]["t"][1]) + 1e-9:
            mv_idx += 1
        mv = ordered[mv_idx]
        m0, m1 = float(mv["t"][0]), float(mv["t"][1])
        u_raw = (t - m0) / max(m1 - m0, 1e-9)
        pos, look, lens = _eval_move(mv, u_raw, t, prev_pos, prev_look, prev_lens, target_fn, list(default_target))
        frames.append({
            "frame": frame,
            "t": round(t, 6),
            "pos": [round(v, 4) for v in pos],
            "look_at": [round(v, 4) for v in look],
            "lens_mm": round(lens, 3),
            "move": mv["move"],
        })
        prev_pos, prev_look, prev_lens = pos, look, lens

    return frames


def check_velocity_spikes(
    trajectory: list[dict],
    max_speed_mps: float = 500.0,
    max_accel_mps2: Optional[float] = None,
) -> dict:
    """Detect sudden speed or acceleration spikes across a generated camera trajectory."""
    if len(trajectory) < 2:
        return {"check": "camera_velocity", "passed": True, "max_speed_mps": 0.0, "max_accel_mps2": 0.0, "spikes": []}

    spikes = []
    max_speed = 0.0
    max_accel = 0.0
    prev_speed: Optional[float] = None

    for i in range(1, len(trajectory)):
        dt = float(trajectory[i]["t"]) - float(trajectory[i - 1]["t"])
        if dt <= 1e-9:
            continue
        speed = _dist3(trajectory[i]["pos"], trajectory[i - 1]["pos"]) / dt
        if speed > max_speed:
            max_speed = speed
        if speed > max_speed_mps:
            spikes.append({"frame": trajectory[i]["frame"], "kind": "speed", "value": round(speed, 2), "limit": max_speed_mps})
        if prev_speed is not None:
            accel = abs(speed - prev_speed) / dt
            if accel > max_accel:
                max_accel = accel
            if max_accel_mps2 is not None and accel > max_accel_mps2:
                spikes.append({"frame": trajectory[i]["frame"], "kind": "accel", "value": round(accel, 2), "limit": max_accel_mps2})
        prev_speed = speed

    return {
        "check": "camera_velocity",
        "passed": len(spikes) == 0,
        "max_speed_mps": round(max_speed, 3),
        "max_accel_mps2": round(max_accel, 3),
        "spikes": spikes,
    }


def apply_to_blender(cam_obj, trajectory: list[dict], target_obj=None) -> int:
    """Optional bpy helper: insert camera location/lens keyframes and optional TRACK_TO constraint."""
    try:
        import bpy  # noqa: F401
    except ImportError as exc:
        raise RuntimeError("apply_to_blender requires Blender's bpy module") from exc

    if target_obj is not None:
        con = cam_obj.constraints.new("TRACK_TO")
        con.target = target_obj
        con.track_axis = "TRACK_NEGATIVE_Z"
        con.up_axis = "UP_Y"

    for row in trajectory:
        f = int(row["frame"])
        cam_obj.location = tuple(row["pos"])
        cam_obj.keyframe_insert("location", frame=f)
        if getattr(cam_obj, "data", None) is not None:
            cam_obj.data.lens = float(row["lens_mm"])
            cam_obj.data.keyframe_insert("lens", frame=f)
    return len(trajectory)
