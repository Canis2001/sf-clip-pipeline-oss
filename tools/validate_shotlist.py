# Check a director's shot list before spending any render time (standard library only, no Blender needed).
# Catches what the JSON schema cannot: unknown actor names, overlapping/gapped shots, shots outside the clip,
# and camera fields missing for the chosen camera type. Exit code 0 = OK, 1 = errors (printed one per line).
# usage: python tools/validate_shotlist.py <shotlist.json> [more.json ...]
import json, sys

NEED = {"chase": ["target"], "orbit": ["target", "radius"], "fixed": ["pos"], "dolly": ["from", "to"], "track": ["target"],
        "over_shoulder": ["attacker", "target"], "follow": ["target"], "detail": ["target"], "baked": ["frames"], "keys": ["keys"]}  # smart types: harness/camera.py

def vec3(v): return isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) for x in v)

def check(sl):
    err = []
    for k in ("duration_s", "actors", "shots"):
        if k not in sl: err.append(f"missing top-level key '{k}'")
    if err: return err
    actors = sl["actors"]; dur = sl["duration_s"]
    def known(name, where):
        if isinstance(name, str) and name not in actors: err.append(f"{where}: unknown actor '{name}'")
    for n, a in actors.items():
        if a.get("shape") not in ("ship", "planet"): err.append(f"actors.{n}: shape must be ship or planet")
        if not isinstance(a.get("size"), (int, float)) or a["size"] <= 0: err.append(f"actors.{n}: size must be > 0")
        if "pos" in a and not vec3(a["pos"]): err.append(f"actors.{n}: pos must be [x,y,z]")
    for n, p in sl.get("paths", {}).items():
        known(n, f"paths.{n}")
        if p.get("type") == "keys":
            ts = [k[0] for k in p.get("keys", [])]
            if len(ts) < 2: err.append(f"paths.{n}: needs at least 2 keys")
            if ts != sorted(ts): err.append(f"paths.{n}: key times must increase")
            if any(not vec3(k[1]) for k in p.get("keys", [])): err.append(f"paths.{n}: every key is [t, [x,y,z]]")
        elif p.get("type") == "pursuit":
            known(p.get("target"), f"paths.{n}.target")
            if p.get("target") == n: err.append(f"paths.{n}: cannot pursue itself")
        else: err.append(f"paths.{n}: type must be keys or pursuit")
    for i, f in enumerate(sl.get("fire", [])):
        known(f.get("from"), f"fire[{i}].from"); known(f.get("to"), f"fire[{i}].to")
        if not 0 <= f.get("t", -1) < dur: err.append(f"fire[{i}]: t={f.get('t')} outside 0..{dur}")
    def check_cam(c, where):
        t = c.get("type")
        if t not in NEED: err.append(f"{where}: camera.type must be one of {sorted(NEED)}"); return
        for k in NEED[t]:
            if k not in c: err.append(f"{where}: {t} camera needs '{k}'")
        known(c.get("target"), f"{where}.target"); known(c.get("attacker"), f"{where}.attacker")
        for w in c.get("with", []) if isinstance(c.get("with"), list) else []: known(w, f"{where}.with")
        la = c.get("look_at")
        if isinstance(la, str): known(la, f"{where}.look_at")
        elif isinstance(la, list) and la and isinstance(la[0], str): [known(x, f"{where}.look_at") for x in la]
        if t == "keys":
            ts = [k.get("t") for k in c.get("keys", [])]
            if not ts or ts != sorted(ts) or any(not vec3(k.get("pos")) for k in c.get("keys", [])):
                err.append(f"{where}: keys need increasing t and pos [x,y,z]")
    cams = sl.get("cameras", {})
    for n, c in cams.items():  # the rig: camera1..N, each with its own path x(t)
        check_cam(c, f"cameras.{n}")
    shots = sorted(sl["shots"], key=lambda s: s.get("start", 0)); prev_end = 0.0
    for s in shots:
        nm = s.get("name", f"@{s.get('start')}"); c = s.get("camera", {})
        if s.get("end", 0) <= s.get("start", 0): err.append(f"shot {nm}: end must be after start")
        if abs(s.get("start", 0) - prev_end) > 1e-6: err.append(f"shot {nm}: starts at {s.get('start')} but previous ends at {prev_end} (gap/overlap)")
        prev_end = s.get("end", prev_end)
        if isinstance(c, str):  # a switch to a named camera of the rig
            if c not in cams: err.append(f"shot {nm}: no camera named '{c}' in cameras")
            continue
        check_cam(c, f"shot {nm}")
    if abs(prev_end - dur) > 1e-6: err.append(f"last shot ends at {prev_end}, clip is {dur} s")
    return err

if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__ or "usage: validate_shotlist.py <shotlist.json>")
    bad = 0
    for path in sys.argv[1:]:
        e = check(json.load(open(path, encoding="utf-8-sig")))
        for line in e: print(f"{path}: {line}")
        print(f"SHOTLIST_{'OK' if not e else 'ERRORS'} {path} ({len(e)} problems)"); bad += bool(e)
    sys.exit(1 if bad else 0)
