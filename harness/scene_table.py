"""Scene table: the one source of coordinates.  reference measurement -> camera -> rough -> render -> comp -> background thread.

examples/fleet_bench/scene_table.json lists, per cut, what the REFERENCE shows (key ship, its screen centre and length as
fractions of the frame width, planet centre/diameter).  `fit` closes the loop on the rough layer in seconds, without
rendering: project our key ship through the cut's real camera, compare with the table, scale the camera offset until they
agree, write features.json -> clip.json and report the numbers.  Only cuts whose numbers moved are touched.
usage: python -m harness.scene_table fit runs/fb1 [examples/fleet_bench/scene_table.json] [--apply]
       python -m harness.scene_table report runs/fb1 [table]        (numbers only)
Every step's wall time goes to <run>/timings.jsonl (see timed()).
"""
import json
import os
import sys
import time

from .core import load_json, save_json
from .sketch import Motion, project

DEFAULT_TABLE = os.path.join("examples", "fleet_bench", "scene_table.json")


def timed(run, step, t0, **kw):
    with open(os.path.join(run, "timings.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"t": time.strftime("%H:%M:%S"), "step": step, "s": round(time.time() - t0, 2), **kw}, ensure_ascii=False) + "\n")


def measure(run, sid, key, W=1920, H=1080):
    """Screen centre and length (fractions of W) of `key` at the middle of the cut, from the cut's own camera."""
    sl = load_json(os.path.join(run, "scenes", sid, "shotlist.json"))
    sl = sl.get("shotlist", sl)
    m = Motion(sl)
    shot = sl["shots"][0]
    t = (shot["start"] + shot["end"]) / 2
    cp, la, lens = m.camera(shot, t)
    p = m.pos(key, t)
    x, y, depth, focal = project(cp, la, lens, p, W, H)
    size = float(sl["actors"][key].get("size", 100))
    return {"x": round(x / W, 3), "y": round(y / H, 3), "len_w": round(focal * size / max(depth, 1e-6) / W, 3), "lens": round(lens, 1)}


def fit(run, table_path=DEFAULT_TABLE, apply=False, tol=0.15):
    t0 = time.time()
    table = load_json(table_path)
    feats = load_json(os.path.join(run, "features.json"))
    rows, changed = [], False
    for row in table["cuts"]:
        c = next((c for c in feats["cuts"] if c["cut"] == row["cut"]), None)
        if not c or not row.get("key") or not row.get("len_w"):
            continue
        sid = f"S{row['cut']}"
        try:
            now = measure(run, sid, row["key"])
        except Exception as e:  # noqa: BLE001
            rows.append({"cut": row["cut"], "error": str(e)[:80]})
            continue
        ratio = now["len_w"] / row["len_w"] if row["len_w"] else 1.0   # >1: ours too big; <1: too small
        dx, dy = round(now["x"] - row["x"], 3), round(now["y"] - row["y"], 3)
        rec = {"cut": row["cut"], "key": row["key"], "target": {k: row[k] for k in ("x", "y", "len_w")}, "ours": now,
               "len_ratio": round(ratio, 2), "dx": dx, "dy": dy}
        if abs(ratio - 1) > tol:
            # a numeric lens pins the camera (no automatic pull-back): apparent size is proportional to the lens
            old = float(now["lens"])
            damp = ratio ** 0.6                      # perspective is not linear close up: step part of the way
            raw = old / damp
            nl = round(max(18.0, min(400.0, raw)), 1)
            rec["lens"] = {"from": old, "to": nl}
            if apply:
                c["lens"] = nl
                if raw < 18.0 and c.get("offset"):   # widest lens reached and still too big: move the camera back instead
                    k = 18.0 / raw
                    c["offset"] = [round(v * k, 3) for v in c["offset"]]
                    rec["offset_scaled"] = round(k, 2)
                changed = True
        rows.append(rec)
    if apply and changed:
        from .features import write
        write(run, feats)
    out = {"changed": changed, "rows": rows}
    save_json(os.path.join(run, "scene_table_fit.json"), out)
    timed(run, "scene_table.fit", t0, apply=apply, changed=changed)
    return out


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    a = [x for x in a if x not in ("fit", "report")]
    run = a[0]
    res = fit(run, a[1] if len(a) > 1 else DEFAULT_TABLE, apply="--apply" in sys.argv)
    for r in res["rows"]:
        print(json.dumps(r, ensure_ascii=False))
