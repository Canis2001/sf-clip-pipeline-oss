"""The scene's world frame: real units, real ship sizes, a planet that behaves like a planet, cameras in ship lengths.

Why: shotlists were sketched in loose units (ships "size 60", a planet 2400 across 2800 away, a pursuer 30 behind
its target). Rendered with real ship models that reads as toys: ships nearly touching, a planet the size of a
moon a few ship lengths away that slides past whenever the camera moves.

world(sl, lengths) fixes that before anything else touches the scene, for every scene, the same way:
  1. metres. Each ship gets its true length (design spec length_m, e.g. 280 m battleship, 180 m cruiser), and the
     whole layout (paths, offsets, camera positions) is scaled by the same factor, so the choreography keeps its shape.
  2. spacing. No two ships closer than SPACING x (sum of their half lengths) at any time: formation offsets that
     break it are pushed out (reported).
  3. the planet. It keeps its size as seen from the action but moves PLANET_FAR times further out with a radius
     PLANET_FAR times larger: same picture from the start, almost no parallax when the camera travels a kilometre.
  4. a record, <run>/scenes/<S>/world.json: units, ship lengths, planet radius and distance, speeds in m/s, the
     spacing fixes, and every camera expressed as subject, distance in ship lengths and lens (mm), so the person and
     the director read the shot in the same terms.
"""
import json
import math
import os

SPACING = 1.3
PLANET_FAR = 12.0
CLIP_END_M = 480000  # step3_merge/merge.py camera clip_end is 500000


CAMERA_UNITLESS = ("offset", "point")  # camera offsets/points are in ship lengths: the metre scale must not touch them


def _scale3(x, k, skip=()):
    """Scale every [x, y, z] number triple inside x (paths, offsets, camera positions); leave times and others."""
    if isinstance(x, list):
        if len(x) == 3 and all(isinstance(v, (int, float)) for v in x):
            return [round(v * k, 3) for v in x]
        return [_scale3(v, k, skip) for v in x]
    if isinstance(x, dict):
        return {a: (_scale3(b, k, skip) if a not in ("lag_s", "t", "start", "end", "f") + tuple(skip) else b) for a, b in x.items()}
    return x


def _spacing(sl, notes):
    from .sketch import Motion
    ships = [a for a, v in sl["actors"].items() if v.get("shape", "ship") == "ship"]
    dur = float(sl.get("duration_s", 2))
    for _ in range(4):  # a few passes: pushing one pair can crowd another
        m = Motion(sl)
        worst = None
        for i, a in enumerate(ships):
            for b in ships[i + 1:]:
                need = SPACING * (sl["actors"][a]["size"] + sl["actors"][b]["size"]) / 2
                d = min(math.dist(m.pos(a, dur * k / 12), m.pos(b, dur * k / 12)) for k in range(13))
                if d < need and (worst is None or need / max(d, 1e-3) > worst[0]):
                    worst = (need / max(d, 1e-3), a, b, d, need)
        if not worst:
            return
        _, a, b, d, need = worst
        for x in (b, a):  # push the one that follows something with an offset
            p = sl["paths"].get(x) or {}
            if isinstance(p.get("offset"), list):
                k = need / max(d, 1e-3) * 1.05
                p["offset"] = [round(v * k, 2) for v in p["offset"]]
                notes.append(f"spacing: {x} offset x{k:.2f} ({d:.0f} m -> {need:.0f} m from {a if x == b else b})")
                break
        else:
            # keyed paths: move the second ship's whole path sideways, away from the first, at their closest moment
            p = sl["paths"].get(b) or {}
            if p.get("type") == "keys":
                tc = min((dur * k / 12 for k in range(13)), key=lambda tt: math.dist(m.pos(a, tt), m.pos(b, tt)))
                pa, pb = m.pos(a, tc), m.pos(b, tc)
                v = [pb[i] - pa[i] for i in range(3)]
                n = math.sqrt(sum(c * c for c in v)) or 1.0
                push = (need - d) * 1.05
                p["keys"] = [[kk[0], [round(kk[1][i] + v[i] / n * push, 2) for i in range(3)]] for kk in p["keys"]]
                notes.append(f"spacing: {b} path moved {push:.0f} m away from {a} ({d:.0f} m -> {need:.0f} m)")
                continue
            notes.append(f"spacing: {a} and {b} come within {d:.0f} m (need {need:.0f} m), no offset to push: fix the paths")
            return


def world(sl, lengths, sid=None, run=None):
    """lengths: {actor: metres} for ships with a design spec; others take their faction leader's (blue2 -> blue)."""
    notes = []
    ships = {a: v for a, v in sl["actors"].items() if v.get("shape", "ship") == "ship"}
    def true_len(a):
        if a in lengths:
            return lengths[a]
        base = a.rstrip("0123456789")
        return lengths.get(base)
    ks = [true_len(a) / float(v.get("size", 1)) for a, v in ships.items() if true_len(a)]
    if not ks or sl.get("world", {}).get("units") == "m":
        return notes
    k = sum(ks) / len(ks)
    for a, v in ships.items():
        v["size"] = round(true_len(a) or float(v.get("size", 50)) * k, 1)
    sl["paths"] = _scale3(sl.get("paths", {}), k)
    if isinstance(sl.get("cameras"), dict):
        sl["cameras"] = _scale3(sl["cameras"], k, CAMERA_UNITLESS)
    if isinstance(sl.get("shots"), list):
        sl["shots"] = [dict(s, camera=_scale3(s["camera"], k, CAMERA_UNITLESS)) if isinstance(s.get("camera"), dict) else s for s in sl["shots"]]
    # beams were sketched 0.6 wide: in metres that is a hair against a 300 m hull. Width follows the gun's ship
    # (3 % of its length: anime beams read as thick bars) and a near miss is moved by the same factor as the layout
    for f in sl.get("fire", []):
        src = ships.get(f.get("from"), {}).get("size")
        f["width"] = round(0.005 * float(src), 2) if src else round(float(f.get("width", 0.6)) * k, 2)  # = poses.BEAM_R
        if isinstance(f.get("miss"), list):
            f["miss"] = [round(v * k, 2) for v in f["miss"]]
    some = ", ".join("%s %.0f m" % (a, v["size"]) for a, v in list(ships.items())[:3])
    notes.append(f"metres: layout x{k:.2f} (ships {some}...)")
    _spacing(sl, notes)
    planets = {}
    for a, v in sl["actors"].items():
        if v.get("shape") != "planet":
            continue
        p = [c * k for c in (v.get("pos") or [0, 0, 0])]
        r = float(v.get("size", 1000)) * k / 2
        d = math.dist(p, [0, 0, 0]) or 1.0
        far = min(PLANET_FAR, CLIP_END_M / (d + r))
        v["pos"] = [round(c * far, 1) for c in p]
        v["size"] = round(2 * r * far, 1)
        planets[a] = {"radius_m": round(r * far), "distance_m": round(d * far), "angular_deg": round(2 * math.degrees(math.asin(min(1, r / d))), 1)}
        notes.append(f"{a}: radius {r * far / 1000:.1f} km at {d * far / 1000:.1f} km (same size on screen, {far:.0f}x less parallax)")
    if sl.get("planet_screen"):  # composition from the storyboard: the planet sits where the reference shows it
        from .features import place_planet
        place_planet(sl, sl["planet_screen"])
        notes.append("planet placed on screen at %s" % sl["planet_screen"])
    sl["world"] = {"units": "m", "scale_from_sketch": round(k, 3), "spacing": SPACING}
    if run and sid:
        from .sketch import Motion
        m = Motion(sl)
        dur = float(sl.get("duration_s", 2))
        speed = {a: round(math.dist(m.pos(a, 0), m.pos(a, dur)) / max(dur, 1e-3)) for a in ships}
        cams = {}
        for name, c in (sl.get("cameras") or {}).items():
            tgt = c.get("target")
            L = ships.get(tgt, {}).get("size")
            cams[name] = {"type": c.get("type"), "subject": tgt, "with": c.get("with"), "angle": c.get("angle"),
                          "offset_in_ship_lengths": c.get("offset"), "fit": c.get("fit"), "lens_mm": c.get("lens", "auto"),
                          "subject_length_m": L}
        rec = {"scene": sid, "units": "m", "ships_m": {a: v["size"] for a, v in ships.items()}, "speeds_m_s": speed,
               "planets": planets, "cameras": cams, "notes": notes}
        os.makedirs(os.path.join(run, "scenes", sid), exist_ok=True)
        json.dump(rec, open(os.path.join(run, "scenes", sid, "world.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return notes


def lengths_of(clip, repo):
    out = {}
    for actor, a in (clip.get("assets") or {}).items():
        spec = a.get("spec")
        if not spec:
            continue
        p = spec if os.path.isabs(spec) else os.path.join(repo, spec)
        try:
            out[actor] = float(json.load(open(p, encoding="utf-8")).get("length_m"))
        except (OSError, ValueError, TypeError):
            pass
    return out
