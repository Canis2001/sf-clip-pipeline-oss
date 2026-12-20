"""How each planet is seen in every frame, grouped into a few "views", and the cheapest way to make each view look real.

Per frame of every scene (the same camera the renders use, harness/sketch.py):
  camera id, lens (field of view), on-screen centre and radius of the planet, the side of the planet facing the
  camera (longitude / latitude of the sub-camera point) and the phase angle (sun - planet - camera: how much of the
  disc is lit).
Frames are binned (45 deg of longitude, 30 deg of latitude, 45 deg of phase); one bin is one view.

Cost rule (cheapest that still looks real, harness.planet_views in sfcp.config.json can change the numbers):
  biggest on-screen radius < still_min_px  -> "procedural": Blender's realistic planet (step4_fx/planet_real.py),
                                             costs nothing extra
  otherwise                                -> "still": one photoreal still for the view (Gemini AI Studio image,
                                             request in look/planet/<view>/request.md), laid in the edit layer
                                             over the planet's disc in every frame of that view
Writes <run>/look/planet_views.json (views, per-frame table, plan with costs). python -m harness.planet_views <run>
"""
import json
import math
import os
import sys

from .core import load_json

SUN_EULER_DEG = (40, 10, 35)  # step3_merge/merge.py "key" sun
DEFAULTS = {"still_min_px": 90, "lon_bin": 0, "lat_bin": 0, "phase_bin": 45, "cost_still_usd": 0.04,
            "still_px": 1024}


def _sun_dir():
    """Direction the key sun's light travels (Blender sun: -Z rotated by XYZ euler)."""
    ax, ay, az = (math.radians(a) for a in SUN_EULER_DEG)
    v = [0.0, 0.0, -1.0]
    # rotate X, then Y, then Z (Blender XYZ euler applies X first)
    v = [v[0], v[1] * math.cos(ax) - v[2] * math.sin(ax), v[1] * math.sin(ax) + v[2] * math.cos(ax)]
    v = [v[0] * math.cos(ay) + v[2] * math.sin(ay), v[1], -v[0] * math.sin(ay) + v[2] * math.cos(ay)]
    v = [v[0] * math.cos(az) - v[1] * math.sin(az), v[0] * math.sin(az) + v[1] * math.cos(az), v[2]]
    return v


def frames_of(sl, sid, fps, W, H):
    from .sketch import Motion, project, norm, sub, dot
    m = Motion(sl)
    shots = sl.get("shots") or []
    n = int(round(sl.get("duration_s", 0) * fps))
    to_sun = [-c for c in _sun_dir()]
    out = []
    for name, a in sl["actors"].items():
        if a.get("shape") != "planet":
            continue
        P = a.get("pos") or m.pos(name, 0)
        R = float(a.get("size", 1000)) / 2
        for f in range(1, n + 1):
            t = (f - 1) / fps
            sh = next((s for s in shots if s["start"] <= t < s["end"]), shots[-1] if shots else None)
            if sh is None:
                break
            cp, la, lens = m.camera(sh, t)
            q = project(cp, la, lens, P, W, H)
            if q is None:
                continue
            x, y, z, fp = q
            d = math.dist(cp, P)
            r = fp * math.tan(math.asin(min(0.999, R / max(d, R * 1.001))))  # disc radius on screen
            if x + r < 0 or x - r > W or y + r < 0 or y - r > H:
                continue
            v = norm(sub(cp, P))  # planet -> camera
            lon = math.degrees(math.atan2(v[1], v[0])) % 360
            lat = math.degrees(math.asin(max(-1, min(1, v[2]))))
            phase = math.degrees(math.acos(max(-1, min(1, dot(v, to_sun)))))
            s2 = project(cp, la, lens, [P[i] + to_sun[i] * R for i in range(3)], W, H)
            sun_ang = math.degrees(math.atan2(-(s2[1] - y), s2[0] - x)) if s2 else 0.0  # lit side, screen, CCW from right
            cam = sh["camera"] if isinstance(sh["camera"], str) else sh["camera"].get("rig") or sh["camera"].get("from") or "camera"
            out.append({"scene": sid, "planet": name, "f": f, "camera": cam, "lens": round(lens, 2),
                        "fov_deg": round(math.degrees(2 * math.atan(18 / lens)), 1),
                        "x": round(x, 1), "y": round(y, 1), "r": round(r, 1),
                        "lon": round(lon, 1), "lat": round(lat, 1), "phase": round(phase, 1), "sun_angle": round(sun_ang, 1)})
    return out


def view_key(fr, cfg):
    """By phase (how much is lit) only, by default: an unmapped planet looks the same from any longitude, and the
    lit side's direction on screen is matched by turning the still (sun_angle), so one still serves many cameras.
    Set lon_bin / lat_bin > 0 for a planet with known landmarks."""
    k = f"{fr['planet']}_ph{int(fr['phase'] // cfg['phase_bin']) * cfg['phase_bin']:03d}"
    if cfg["lon_bin"]:
        k += f"_lon{int(fr['lon'] // cfg['lon_bin']) * cfg['lon_bin']:03d}"
    if cfg["lat_bin"]:
        k += f"_lat{int((fr['lat'] + 90) // cfg['lat_bin']) * cfg['lat_bin'] - 90:+03d}"
    return k


def prompt(v):
    lit = "fully lit" if v["phase"] < 45 else "half lit with a sharp terminator" if v["phase"] < 110 else "a thin lit crescent, mostly night side"
    return (f"Photoreal planet seen from orbit, {lit}, sunlight coming from the right side of the image, "
            f"rocky grey-brown and olive continents with dark cracks and craters, thin bluish atmosphere at the limb, "
            f"no clouds bands, no text, pure black background, the whole planet disc centred and filling 90% of a square "
            f"{v['still_px']}x{v['still_px']} image. Matte, high detail, like a real space photograph.")


def build(run, cfg_h=None):
    cfg = dict(DEFAULTS, **((cfg_h or {}).get("planet_views") or {}))
    rec_p = os.path.join(run, "comp_recipe.json")
    rec = load_json(rec_p) if os.path.isfile(rec_p) else {"fps": 24, "final_res": [960, 540]}
    fps = rec.get("fps", 24)
    W, H = (rec.get("final_res") or [960, 540])[:2]
    rows = []
    for d in sorted(os.listdir(os.path.join(run, "scenes"))):
        p = os.path.join(run, "scenes", d, "shotlist.json")
        if os.path.isfile(p):
            rows += frames_of(load_json(p), d, fps, W, H)
    views = {}
    for fr in rows:
        k = view_key(fr, cfg)
        fr["view"] = k
        v = views.setdefault(k, {"planet": fr["planet"], "frames": 0, "max_r_px": 0, "cameras": set(), "scenes": set(),
                                 "lon": [], "lat": [], "phase": []})
        v["frames"] += 1
        v["max_r_px"] = max(v["max_r_px"], fr["r"])
        v["cameras"].add(fr["camera"]); v["scenes"].add(fr["scene"])
        v["lon"].append(fr["lon"]); v["lat"].append(fr["lat"]); v["phase"].append(fr["phase"])
    plan, cost = [], 0.0
    for k, v in sorted(views.items()):
        mid = lambda xs: sorted(xs)[len(xs) // 2]
        v.update(lon=mid(v["lon"]), lat=mid(v["lat"]), phase=mid(v["phase"]), cameras=sorted(v["cameras"]),
                 scenes=sorted(v["scenes"]), still_px=cfg["still_px"])
        if v["max_r_px"] < cfg["still_min_px"]:
            v["method"], v["why"] = "procedural", f"at most {v['max_r_px']:.0f} px on screen: Blender's planet is enough"
        else:
            v["method"], v["why"] = "still", f"up to {v['max_r_px']:.0f} px on screen: one photoreal still"
            v["still"] = f"look/planet/{k}/still.png"
            v["prompt"] = prompt(v)
            cost += cfg["cost_still_usd"]
        plan.append({"view": k, "method": v["method"], "frames": v["frames"], "scenes": v["scenes"], "why": v["why"]})
    out = {"config": cfg, "views": views, "plan": plan, "cost_usd": round(cost, 2),
           "stills_needed": [k for k, v in views.items() if v["method"] == "still"], "frames": rows}
    os.makedirs(os.path.join(run, "look"), exist_ok=True)
    json.dump(out, open(os.path.join(run, "look", "planet_views.json"), "w", encoding="utf-8"), indent=1)
    for k in out["stills_needed"]:
        d = os.path.join(run, "look", "planet", k)
        os.makedirs(d, exist_ok=True)
        v = views[k]
        open(os.path.join(d, "request.md"), "w", encoding="utf-8").write(
            f"# Planet still {k}\n\nTool: Gemini AI Studio (image), web. Save as `still.png` in this folder.\n\n"
            f"Seen by cameras {', '.join(v['cameras'])} in scenes {', '.join(v['scenes'])}; "
            f"side facing camera lon {v['lon']:.0f} lat {v['lat']:.0f}, phase {v['phase']:.0f} deg, up to {v['max_r_px']:.0f} px.\n\n"
            f"Prompt:\n\n{v['prompt']}\n")
    return out


if __name__ == "__main__":
    o = build(sys.argv[1])
    for p in o["plan"]:
        print(p["view"], p["method"], p["frames"], "frames", ",".join(p["scenes"]), "-", p["why"])
    print("stills:", len(o["stills_needed"]), "cost ~$", o["cost_usd"])
