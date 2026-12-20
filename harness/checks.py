"""Numeric pre-render & preview validators and P1-P3 report builder (pure Python, Blender optional).

Implements deterministic checks before expensive GPU renders:
  - Rule-of-thirds anchor distance
  - Framing bounds / clipping / subject scale
  - Ship bow-vector continuity (supports tuple & dict keys)
  - Subject-vs-background luminance contrast
  - Occlusion / intersection hook (sphere-sphere + ray-sphere, pluggable BVH/raycast)
  - Speckle / firefly threshold
  - P1 / P2 / P3 structured review report builder (schemas/review_p1_p3.schema.json)
"""
from __future__ import annotations

import datetime as _dt
import math
import statistics
from typing import Callable, Iterable, Optional

from . import camera_moves

THIRDS_ANCHORS: dict[str, tuple[float, float]] = {
    "upper_left_third": (1.0 / 3.0, 1.0 / 3.0),
    "upper_right_third": (2.0 / 3.0, 1.0 / 3.0),
    "lower_left_third": (1.0 / 3.0, 2.0 / 3.0),
    "lower_right_third": (2.0 / 3.0, 2.0 / 3.0),
    "left_third": (1.0 / 3.0, 0.5),
    "right_third": (2.0 / 3.0, 0.5),
    "center": (0.5, 0.5),
}


def _vec_norm(v: Iterable[float]) -> float:
    x, y, z = float(v[0]), float(v[1]), float(v[2])
    return math.sqrt(x * x + y * y + z * z)


def _dot(a: Iterable[float], b: Iterable[float]) -> float:
    return float(a[0]) * float(b[0]) + float(a[1]) * float(b[1]) + float(a[2]) * float(b[2])


def _sub(a: Iterable[float], b: Iterable[float]) -> list[float]:
    return [float(a[0]) - float(b[0]), float(a[1]) - float(b[1]), float(a[2]) - float(b[2])]


def check_rule_of_thirds(
    u: float,
    v: float,
    anchor: str = "upper_right_third",
    max_dist: float = 0.25,
) -> dict:
    """Measure normalized distance from projected subject (u, v) to a rule-of-thirds anchor."""
    if anchor not in THIRDS_ANCHORS:
        raise ValueError(f"Unknown anchor {anchor!r}; expected one of {sorted(THIRDS_ANCHORS)}")
    au, av = THIRDS_ANCHORS[anchor]
    dist = math.hypot(float(u) - au, float(v) - av)
    return {
        "check": "rule_of_thirds",
        "passed": dist <= max_dist,
        "priority": "P2",
        "anchor": anchor,
        "anchor_uv": [round(au, 4), round(av, 4)],
        "actual_uv": [round(float(u), 4), round(float(v), 4)],
        "distance": round(dist, 4),
        "threshold": max_dist,
        "message": (
            f"subject anchor distance {dist:.3f} <= {max_dist:.3f}"
            if dist <= max_dist
            else f"subject ({u:.2f}, {v:.2f}) is {dist:.3f} away from {anchor} ({au:.2f}, {av:.2f}) > {max_dist:.3f}"
        ),
    }


def check_framing_bounds(
    u: float,
    v: float,
    size_w: float,
    margin: float = 0.05,
    aspect: float = 16.0 / 9.0,
    min_size_w: float = 0.03,
    max_size_w: float = 1.6,
    allow_edge_clip: bool = False,
) -> dict:
    """Validate that a subject's estimated screen-space box stays inside safe bounds and readable scale."""
    u, v, size_w = float(u), float(v), float(size_w)
    half_w = 0.5 * size_w
    half_h = 0.5 * size_w * 0.35 * aspect  # typical broadside ship height ratio in normalized frame coords
    u0, u1 = u - half_w, u + half_w
    v0, v1 = v - half_h, v + half_h

    clipped = (u0 < margin) or (u1 > 1.0 - margin) or (v0 < margin) or (v1 > 1.0 - margin)
    center_oob = (u < 0.0) or (u > 1.0) or (v < 0.0) or (v > 1.0)
    too_small = size_w < min_size_w
    too_large = size_w > max_size_w

    reasons = []
    if center_oob:
        reasons.append(f"center ({u:.2f}, {v:.2f}) outside frame [0,1]")
    elif clipped and not allow_edge_clip:
        reasons.append(f"bbox [{u0:.2f},{v0:.2f},{u1:.2f},{v1:.2f}] clips safe margin {margin}")
    if too_small:
        reasons.append(f"size_w {size_w:.3f} < min {min_size_w}")
    if too_large:
        reasons.append(f"size_w {size_w:.3f} > max {max_size_w}")

    passed = len(reasons) == 0
    return {
        "check": "framing_bounds",
        "passed": passed,
        "priority": "P1" if (center_oob or too_small or too_large) else "P2",
        "bbox": [round(u0, 4), round(v0, 4), round(u1, 4), round(v1, 4)],
        "center_oob": center_oob,
        "clipped": clipped,
        "size_w": round(size_w, 4),
        "message": "framing OK" if passed else "; ".join(reasons),
    }


def _extract_bow_entry(key) -> tuple[float, list[float]]:
    if isinstance(key, dict):
        return float(key["t"]), [float(x) for x in key["bow"]]
    # fleet_fable tuple: [t, u, v, size_w, bow_x, bow_y, bow_z, (roll)]
    return float(key[0]), [float(key[4]), float(key[5]), float(key[6])]


def check_bow_vector_continuity(
    keys: list,
    max_angle_deg: float = 45.0,
    min_norm: float = 1e-4,
    ship_name: str = "ship",
) -> dict:
    """Validate non-degenerate bow vectors and smooth orientation transitions between keyframes."""
    if not keys:
        return {
            "check": "bow_vector_continuity",
            "ship": ship_name,
            "passed": False,
            "priority": "P1",
            "max_angle_deg": 0.0,
            "issues": ["no keyframes"],
            "message": f"{ship_name}: no keyframes",
        }

    issues = []
    max_angle = 0.0
    prev_t: Optional[float] = None
    prev_u: Optional[list[float]] = None

    for idx, k in enumerate(keys):
        t, bow = _extract_bow_entry(k)
        n = _vec_norm(bow)
        if n < min_norm:
            issues.append(f"key[{idx}] t={t}: zero/degenerate bow vector norm={n:.2e}")
            continue
        unit = [bow[0] / n, bow[1] / n, bow[2] / n]
        if prev_t is not None and t < prev_t - 1e-9:
            issues.append(f"key[{idx}] t={t} < previous t={prev_t}")
        if prev_u is not None:
            cos_a = max(-1.0, min(1.0, _dot(prev_u, unit)))
            ang = math.degrees(math.acos(cos_a))
            if ang > max_angle:
                max_angle = ang
            if ang > max_angle_deg:
                issues.append(f"key[{idx}] t={t}: bow jump {ang:.1f} deg > {max_angle_deg:.1f} deg")
        prev_t, prev_u = t, unit

    passed = len(issues) == 0
    return {
        "check": "bow_vector_continuity",
        "ship": ship_name,
        "passed": passed,
        "priority": "P1",
        "max_angle_deg": round(max_angle, 2),
        "threshold_deg": max_angle_deg,
        "issues": issues,
        "message": f"{ship_name}: bow OK (max delta {max_angle:.1f} deg)" if passed else f"{ship_name}: " + "; ".join(issues),
    }


def check_luminance_contrast(
    subject_luma: float,
    bg_luma: float,
    min_ratio: float = 2.0,
    min_delta: float = 0.12,
) -> dict:
    """Compare subject luminance against surrounding background luminance (values in [0, 1])."""
    s = max(0.0, float(subject_luma))
    b = max(0.0, float(bg_luma))
    delta = abs(s - b)
    ratio = (max(s, b) + 0.05) / (min(s, b) + 0.05)
    passed = (ratio >= min_ratio) and (delta >= min_delta)
    return {
        "check": "luminance_contrast",
        "passed": passed,
        "priority": "P1" if ratio < 1.35 else "P2",
        "subject_luma": round(s, 4),
        "bg_luma": round(b, 4),
        "delta": round(delta, 4),
        "contrast_ratio": round(ratio, 3),
        "min_ratio": min_ratio,
        "min_delta": min_delta,
        "message": (
            f"contrast OK (ratio {ratio:.2f}, delta {delta:.3f})"
            if passed
            else f"low subject contrast (ratio {ratio:.2f} < {min_ratio} or delta {delta:.3f} < {min_delta})"
        ),
    }


def check_luminance_contrast_from_grid(
    luma_values: list[float],
    subject_mask: list[bool],
    min_ratio: float = 2.0,
    min_delta: float = 0.12,
) -> dict:
    """Compute subject vs background luminance contrast from flat pixel arrays."""
    if len(luma_values) != len(subject_mask) or not luma_values:
        raise ValueError("luma_values and subject_mask must be non-empty and same length")
    subj = [float(v) for v, m in zip(luma_values, subject_mask) if m]
    bg = [float(v) for v, m in zip(luma_values, subject_mask) if not m]
    if not subj or not bg:
        return {
            "check": "luminance_contrast",
            "passed": False,
            "priority": "P1",
            "message": "mask must contain both subject and background pixels",
        }
    return check_luminance_contrast(sum(subj) / len(subj), sum(bg) / len(bg), min_ratio=min_ratio, min_delta=min_delta)


def _ray_hits_sphere(
    origin: Iterable[float],
    target: Iterable[float],
    center: Iterable[float],
    radius: float,
) -> bool:
    """Return True if segment origin->target intersects sphere (center, radius)."""
    d = _sub(target, origin)
    seg_len_sq = _dot(d, d)
    if seg_len_sq < 1e-12:
        return False
    f = _sub(origin, center)
    t = max(0.0, min(1.0, -_dot(f, d) / seg_len_sq))
    closest = [origin[i] + d[i] * t for i in range(3)]
    diff = _sub(closest, center)
    return _dot(diff, diff) < radius * radius


def check_occlusion_intersection(
    subject_pos: list[float],
    subject_radius: float,
    obstacles: list[dict],
    cam_pos: Optional[list[float]] = None,
    min_clearance_m: float = 0.0,
    raycast_fn: Optional[Callable[[list[float], list[float]], Optional[str]]] = None,
) -> dict:
    """Check bounding-sphere intersections and camera->subject line-of-sight occlusion.

    Each obstacle dict: {"name": str, "pos": [x, y, z], "radius": float}.
    Optional `raycast_fn(cam_pos, subject_pos) -> blocker_name | None` lets Blender BVH plug in directly.
    """
    collisions = []
    occluders = []

    for ob in obstacles:
        name = ob.get("name", "obstacle")
        pos = [float(x) for x in ob["pos"]]
        rad = float(ob["radius"])
        dist = _vec_norm(_sub(subject_pos, pos))
        clearance = dist - (float(subject_radius) + rad)
        if clearance < min_clearance_m:
            collisions.append({"name": name, "distance_m": round(dist, 3), "clearance_m": round(clearance, 3)})
        if cam_pos is not None and _ray_hits_sphere(cam_pos, subject_pos, pos, rad):
            occluders.append(name)

    if cam_pos is not None and raycast_fn is not None:
        hit = raycast_fn(cam_pos, subject_pos)
        if hit and hit not in occluders:
            occluders.append(hit)

    passed = (len(collisions) == 0) and (len(occluders) == 0)
    msgs = []
    if collisions:
        msgs.append(f"intersection with {[c['name'] for c in collisions]}")
    if occluders:
        msgs.append(f"occluded from camera by {occluders}")
    return {
        "check": "occlusion_intersection",
        "passed": passed,
        "priority": "P1",
        "collisions": collisions,
        "occluders": occluders,
        "occluded": len(occluders) > 0,
        "message": "no collision or occlusion" if passed else "; ".join(msgs),
    }


def check_speckle(
    samples_or_stats,
    max_speckle_ratio: float = 0.01,
    spike_sigma: float = 4.5,
    abs_spike: float = 0.90,
) -> dict:
    """Detect high-frequency fireflies/speckles from luminance samples or precomputed stats dict."""
    if isinstance(samples_or_stats, dict):
        total = int(samples_or_stats.get("total_pixels", 0))
        hot = int(samples_or_stats.get("hot_pixels", 0))
        ratio = (hot / total) if total > 0 else 0.0
    else:
        vals = [float(v) for v in samples_or_stats]
        total = len(vals)
        if total < 2:
            return {"check": "speckle", "passed": True, "priority": "P2", "total_pixels": total, "hot_pixels": 0, "speckle_ratio": 0.0, "message": "insufficient samples"}
        med = statistics.median(vals)
        mad = statistics.median(abs(v - med) for v in vals)
        robust_sigma = max(1.4826 * mad, 1e-6)
        thresh = max(med + spike_sigma * robust_sigma, abs_spike)
        hot = sum(1 for v in vals if v > thresh)
        ratio = hot / total

    passed = ratio <= max_speckle_ratio
    return {
        "check": "speckle",
        "passed": passed,
        "priority": "P2" if passed or ratio <= max_speckle_ratio * 3 else "P1",
        "total_pixels": total,
        "hot_pixels": hot,
        "speckle_ratio": round(ratio, 6),
        "threshold": max_speckle_ratio,
        "message": f"speckle OK ({ratio:.4%} <= {max_speckle_ratio:.4%})" if passed else f"speckle ratio {ratio:.4%} > {max_speckle_ratio:.4%} ({hot}/{total} hot)",
    }


def build_p1_p3_report(
    shot_id: str,
    round_num: int,
    check_results: list[dict],
    pairwise: Optional[dict] = None,
    critic_context_id: Optional[str] = None,
    generator_context_id: Optional[str] = None,
    candidate_id: Optional[str] = None,
    max_p1_retries: int = 3,
    p1_retries_used: int = 0,
) -> dict:
    """Build a schemas/review_p1_p3.schema.json-conformant review report."""
    if critic_context_id and generator_context_id and critic_context_id == generator_context_id:
        raise ValueError("critic_context_id must differ from generator_context_id (separate-context critic invariant)")

    issues: list[dict] = []
    metrics: dict = {}
    failed_checks: list[str] = []

    for res in check_results:
        cname = res.get("check", "unknown")
        metrics[cname] = {k: v for k, v in res.items() if k not in ("message",)}
        if not res.get("passed", True):
            failed_checks.append(cname)
            issues.append({
                "priority": res.get("priority", "P2"),
                "code": cname.upper(),
                "message": res.get("message", f"{cname} failed"),
                "target": res.get("ship") or res.get("target"),
                "frame": res.get("frame"),
                "value": res.get("distance", res.get("contrast_ratio", res.get("speckle_ratio", res.get("max_angle_deg")))),
                "threshold": res.get("threshold", res.get("threshold_deg", res.get("min_ratio"))),
                "suggested_fix": res.get("suggested_fix"),
            })

    if pairwise:
        for prio in ("P1", "P2", "P3"):
            txt = pairwise.get(prio)
            if txt:
                issues.append({
                    "priority": prio,
                    "code": f"PAIRWISE_{prio}",
                    "message": str(txt),
                    "target": pairwise.get("winner_id") or pairwise.get("winner"),
                    "frame": None,
                    "suggested_fix": str(txt),
                })

    p1_count = sum(1 for i in issues if i["priority"] == "P1")
    p2_count = sum(1 for i in issues if i["priority"] == "P2")
    p3_count = sum(1 for i in issues if i["priority"] == "P3")

    if p1_count == 0:
        verdict = "PASS"
    elif p1_retries_used >= max_p1_retries:
        verdict = "ESCALATE_HUMAN"
    else:
        verdict = "RETRY_P1"

    return {
        "version": 1,
        "shot_id": shot_id,
        "round": int(round_num),
        "critic_context_id": critic_context_id,
        "generator_context_id": generator_context_id,
        "candidate_id": candidate_id,
        "verdict": verdict,
        "pairwise": pairwise,
        "numeric_checks": {
            "passed": len(failed_checks) == 0,
            "metrics": metrics,
            "failed_checks": failed_checks,
        },
        "issues": issues,
        "summary": {"p1_count": p1_count, "p2_count": p2_count, "p3_count": p3_count},
        "created_at": _dt.datetime.now().isoformat(timespec="seconds"),
    }


def _extract_uv_size(key) -> tuple[float, float, float]:
    if isinstance(key, dict):
        return float(key["u"]), float(key["v"]), float(key["size_w"])
    return float(key[1]), float(key[2]), float(key[3])


def run_pre_render_checks(
    shot: dict,
    fps: int = 24,
    aspect: float = 16.0 / 9.0,
    target_fn: Optional[Callable[[str, float], list[float]]] = None,
    max_cam_speed_mps: float = 500.0,
    max_bow_angle_deg: float = 45.0,
) -> dict:
    """Run deterministic pre-render numeric checks on a unified shots_v2 shot dict."""
    shot_id = shot.get("id", "unknown")
    dur = float(shot.get("t1", 0.0)) - float(shot.get("t0", 0.0))
    results: list[dict] = []

    if shot.get("camera_moves"):
        mv_val = camera_moves.validate_camera_moves(shot["camera_moves"], duration_s=dur if dur > 0 else None)
        results.append({
            "check": "camera_moves_schema",
            "passed": mv_val["ok"],
            "priority": "P1",
            "errors": mv_val["errors"],
            "warnings": mv_val["warnings"],
            "message": "camera moves OK" if mv_val["ok"] else "; ".join(mv_val["errors"]),
        })
        if mv_val["ok"]:
            traj = camera_moves.generate_trajectory(shot["camera_moves"], fps=fps, target_fn=target_fn)
            vel = camera_moves.check_velocity_spikes(traj, max_speed_mps=max_cam_speed_mps)
            vel["priority"] = "P1"
            vel["message"] = "camera velocity OK" if vel["passed"] else f"{len(vel['spikes'])} velocity spike(s)"
            results.append(vel)

    comp = shot.get("composition") or {}
    subject_name = shot.get("subject")
    safe_margin = float(comp.get("safe_margin", 0.05))
    anchor = comp.get("subject_anchor", "upper_right_third")
    max_anchor_dist = float(comp.get("max_anchor_dist", 0.25))

    ships = shot.get("ships") or []
    planet = shot.get("planet")
    if subject_name and ships:
        ship_names = {s.get("name") for s in ships}
        planet_id = planet.get("id") if isinstance(planet, dict) else None
        if subject_name not in ship_names and subject_name != planet_id:
            results.append({
                "check": "subject_exists",
                "passed": False,
                "priority": "P1",
                "target": subject_name,
                "message": f"subject {subject_name!r} not found in shot ships ({sorted(n for n in ship_names if n)})",
            })

    for ship in ships:
        sname = ship.get("name", "ship")
        keys = ship.get("keys") or []
        results.append(check_bow_vector_continuity(keys, max_angle_deg=max_bow_angle_deg, ship_name=sname))
        if keys and (subject_name is None or sname == subject_name):
            mid = keys[len(keys) // 2]
            u, v, size_w = _extract_uv_size(mid)
            fr = check_framing_bounds(
                u, v, size_w,
                margin=safe_margin,
                aspect=aspect,
                allow_edge_clip=(ship.get("role") == "hero" and size_w > 0.7),
            )
            fr["ship"] = sname
            results.append(fr)
            if sname == subject_name and anchor in THIRDS_ANCHORS:
                rot = check_rule_of_thirds(u, v, anchor=anchor, max_dist=max_anchor_dist)
                rot["ship"] = sname
                results.append(rot)

    if isinstance(planet, dict):
        keys = planet.get("keys") or []
        if keys:
            bad = [k for k in keys if len(k) < 4 or float(k[3]) <= 0]
            results.append({
                "check": "planet_edge_bounds",
                "passed": len(bad) == 0,
                "priority": "P1",
                "message": "planet keys OK" if not bad else f"{len(bad)} invalid planet key(s)",
            })
        elif "diameter_w" in planet and float(planet["diameter_w"]) <= 0:
            results.append({
                "check": "planet_edge_bounds",
                "passed": False,
                "priority": "P1",
                "message": f"planet diameter_w must be > 0, got {planet['diameter_w']}",
            })

    report = build_p1_p3_report(shot_id=shot_id, round_num=0, check_results=results)
    p1 = [i for i in report["issues"] if i["priority"] == "P1"]
    p2 = [i for i in report["issues"] if i["priority"] == "P2"]
    p3 = [i for i in report["issues"] if i["priority"] == "P3"]
    return {
        "shot_id": shot_id,
        "passed": len(p1) == 0,
        "checks": results,
        "p1_failures": p1,
        "p2_warnings": p2,
        "p3_notes": p3,
        "report": report,
    }
