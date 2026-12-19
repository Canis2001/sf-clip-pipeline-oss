"""Benchmarks that run anywhere (no Blender, no GPU): speed of the pure-Python stages, whether the incremental
re-run redoes exactly what it should, and how well the auto camera keeps ships in frame on hard scenarios.

  python -m harness bench            # print a table, write bench_results.json
  python -m harness bench --check    # also fail (exit 1) when a score is under its floor (CI runs this)

Floors (FLOORS below) are the current agreed minimums; raise them as the harness improves, never lower them to pass.
"""
import copy
import json
import math
import os
import shutil
import sys
import tempfile
import time

from .core import REPO, load_config, load_json, save_json

FLOORS = {
    "camera.required_inside_min": 0.95,   # the ship a cut is about stays inside the central 80% (share of frames)
    "camera.lens_jump_max": 0.08,         # biggest frame-to-frame focal length change (log ratio) inside a cut
    "camera.cut_variety_min": 2,          # distinct cut lengths per scenario
    "recompute.correct": 1.0,             # share of edit scenarios where the redo set is exactly the expected one
    "taste.violations_max": 0,            # rules from the person's complaints that the default camera still breaks
    "taste.detects": 1.0,                 # the check catches a run that ignores the rules (automatic camera)
    "speed.decompose_s_per_scene_max": 1.5,
    "speed.rough_s_per_scene_max": 3.0,
    # fleet gunnery benchmark (examples/fleet_bench: features of a 20.6 s reference, 8 cuts, 5 vs 4 ships)
    "fleet.ships_min": 9,                 # every fleet member is in the scenes
    "fleet.jitter_px_max": 2.6,           # worst ship shaking (p90 of |3rd difference| / 2, px at 960 wide) in any scene
    "fleet.shaking_ships_max": 11,        # ship-scenes over 1 px
    "fleet.occlusion_saved_frames_min": 300,  # ship-frames hidden under explosion cores / off frame, not rendered
    "fleet.render_waits_for_gates": 1.0,  # with G2/G3 open, no production job is runnable
    "fleet.video_shortfalls_max": 12,     # last recorded compare against the reference video (compare_history.json)
}
FLEET = os.path.join(REPO, "examples", "fleet_bench")


# ---- camera scenarios ------------------------------------------------------------------------------------------

def _keys(fn, dur, step=0.25):
    n = int(round(dur / step))
    return {"type": "keys", "keys": [[round(i * step, 3), [round(v, 3) for v in fn(i * step)]] for i in range(n + 1)]}


def scenarios():
    S = {}
    # two ships cross at right angles at speed
    S["crossing"] = {"duration_s": 8, "actors": {"a": {"shape": "ship", "size": 40}, "b": {"shape": "ship", "size": 60}},
                     "paths": {"a": _keys(lambda t: [-600 + 150 * t, 0, 0], 8), "b": _keys(lambda t: [0, -600 + 150 * t, 30], 8)},
                     "fire": [{"t": 3.8, "from": "b", "to": "a"}]}
    # head-on pass
    S["headon"] = {"duration_s": 8, "actors": {"a": {"shape": "ship", "size": 50}, "b": {"shape": "ship", "size": 50}},
                   "paths": {"a": _keys(lambda t: [10, -500 + 120 * t, 0], 8), "b": _keys(lambda t: [-10, 500 - 120 * t, 20], 8)},
                   "fire": [{"t": 3.0, "from": "a", "to": "b"}, {"t": 4.5, "from": "b", "to": "a"}]}
    # weaving pursuit: the pursuer follows the target's path 0.8 s behind
    tgt = lambda t: [120 * math.sin(t * 0.9), 90 * t, 40 * math.sin(t * 1.7)]
    S["dogfight"] = {"duration_s": 12, "actors": {"t": {"shape": "ship", "size": 30}, "p": {"shape": "ship", "size": 45}},
                     "paths": {"t": _keys(tgt, 12), "p": _keys(lambda t: [v + o for v, o in zip(tgt(max(0, t - 0.8)), [0, -40, 10])], 12)},
                     "fire": [{"t": 2.5, "from": "p", "to": "t"}, {"t": 6.0, "from": "p", "to": "t"}, {"t": 9.5, "from": "p", "to": "t"}]}
    # a fleet of five turning together, attacked from the side
    lead = lambda t: [300 * math.sin(t * 0.25), 300 * (1 - math.cos(t * 0.25)), 0]
    fleet = {"lead": {"shape": "ship", "size": 80}}
    paths = {"lead": _keys(lead, 10)}
    for k in range(1, 5):
        off = [(-1) ** k * 60 * ((k + 1) // 2), -50 * k, 8 * k]
        fleet[f"w{k}"] = {"shape": "ship", "size": 50}
        paths[f"w{k}"] = _keys(lambda t, o=off: [a + b for a, b in zip(lead(t), o)], 10)
    fleet["raider"] = {"shape": "ship", "size": 35}
    paths["raider"] = _keys(lambda t: [500 - 70 * t, 100 + 20 * t, 60], 10)
    S["fleet"] = {"duration_s": 10, "actors": fleet, "paths": paths,
                  "fire": [{"t": 4.0, "from": "raider", "to": "lead"}, {"t": 7.0, "from": "w1", "to": "raider"}]}
    for v in S.values():
        v.update(fps=24, shots="auto")
    return S


def camera_scores(sl):
    from .camera import auto_cut, bake, report
    sl = copy.deepcopy(sl)
    sl["shots"] = auto_cut(sl)
    baked = bake(sl)
    rep = report(baked)
    req, sizes, jump = [], [], 0.0
    for sh, b, r in zip(sl["shots"], baked["shots"], rep):
        c = sh["camera"]
        must = [c["target"]] + ([] if c["type"] == "over_shoulder" else c.get("with", []))
        req += [r["inside"][a] for a in must]
        sizes.append(r["size"][c["target"]])
        fr = b["camera"].get("frames", [])
        for x, y in zip(fr, fr[1:]):
            jump = max(jump, abs(math.log(y["lens"] / x["lens"])))
    return {"cuts": len(sl["shots"]), "cut_lengths": sorted({round(s["end"] - s["start"], 2) for s in sl["shots"]}),
            "required_inside_min": min(req), "target_size_mean": round(sum(sizes) / len(sizes), 3), "lens_jump_max": round(jump, 3)}


# ---- recompute -------------------------------------------------------------------------------------------------

def recompute_scores(tmp):
    """Run the demo with stand-in Blender, then edit it in several ways; the planned redo set must match exactly."""
    from .decompose import decompose
    from .run import run_jobs
    from .styles import restyle
    from .tune import preview
    tools, h = load_config(os.path.join(tmp, "none.json"))
    fake = os.path.join(REPO, "tests", "fake_job.py")
    h["commands"] = {k: ["{python}", fake, *rest] for k, rest in {
        "asset.base": ["{work}/models.blend"], "asset.impostor": ["{work}/meta.json"], "asset.build": ["{work}/models.blend"],
        "motion.block": ["{work}/stage1_blocking.blend"], "scene.merge": ["{work}/merged.blend"], "scene.fx": ["{work}/fx.blend"],
        "render.beauty": ["{work}/frames", "{fb}", "{rw}", "{rh}"], "render.layer": ["{work}/frames", "{fb}", "{rw}", "{rh}"],
        "upscale": ["{work}/upscaled.mp4", "{src}"]}.items()}
    h["routing"] = {k: "local" for k in h["routing"]}
    h["rough_gate"] = False
    run = os.path.join(tmp, "run")
    clip = load_json(os.path.join(REPO, "examples", "harness_demo", "clip.json"))
    clip["output"]["resolution"] = [320, 180]
    save_json(os.path.join(run, "clip.json"), clip)
    t0 = time.time()
    decompose(run, clip, h)
    _, s = run_jobs(run, h, tools, log=lambda *_: None)
    full_s = time.time() - t0
    jobs = [j["id"] for j in load_json(os.path.join(run, "jobs.json"))["jobs"]]
    s1 = sorted(j for j in jobs if j.endswith(":S1") or ":S1#" in j or ":S1:" in j)

    def case(name, mutate, expect):
        c = copy.deepcopy(clip)
        mutate(c)
        decompose(run, c, h)
        got = sorted(preview(run, h)["redo"])
        decompose(run, clip, h)  # back to the run's state
        return {"case": name, "ok": got == sorted(expect), "redo": got, "expected": sorted(expect)}

    cases = [
        case("no change", lambda c: None, []),
        case("telop text", lambda c: c.setdefault("finish", []).append({"type": "telop", "t": 1, "dur": 1, "text": "x"}), ["edit"]),
        case("planet moved in S1", lambda c: c["scenes"][0]["shotlist"]["actors"]["planet1"]["pos"].__setitem__(0, -999),
             [j for j in s1 if not j.startswith("asset.")] + ["edit"]),
        case("line width (look)", lambda c: c["look"].__setitem__("line", 2.0),
             [j for j in jobs if j.startswith(("render:", "comp:", "upscale:")) or j == "edit"]),
    ]
    from .styles import lock
    lock(run)
    rs = restyle(run, "real", cfg_h=h)
    st = load_json(os.path.join(rs, "run_state.json"))["jobs"]
    rough_kept = all(st.get(j, {}).get("status") == "done" for j in jobs if j.startswith(("motion:", "rough:", "merge:", "asset.")))
    cases.append({"case": "restyle keeps the rough", "ok": rough_kept})
    return {"full_run_s": round(full_s, 2), "failed": s["failed"], "cases": cases,
            "correct": sum(c["ok"] for c in cases) / len(cases)}


# ---- speed -----------------------------------------------------------------------------------------------------

COMPLAINTS = ["カメラワークが初期より悪化してる", "カメラが移動してないんじゃない？", "カットが多すぎてせわしない",
              "ズームがぐらぐらして嫌", "片方しか映ってないカットがある"]  # what was actually said about the v10 camera


def taste_scores(tmp):
    """Record the complaints, decompose the demo and every camera scenario: the default must keep every rule,
    and a run forced onto the automatic camera must be caught."""
    from .core import load_config
    from .decompose import decompose
    from .feedback import record
    from . import taste
    for c in COMPLAINTS:
        record(c, "bench")
    _, h = load_config(os.path.join(tmp, "none.json"))
    demo = load_json(os.path.join(REPO, "examples", "harness_demo", "clip.json"))
    scen = [{"id": f"B{i + 1}", "summary": k, "shotlist": {**sl, "shots": "auto"}, "engine": "eevee"}
            for i, (k, sl) in enumerate(scenarios().items())]
    out, found = {}, {}
    for name, clip in (("demo", demo), ("scenarios", {**demo, "scenes": scen})):
        for mode in ("default", "tension"):
            c = json.loads(json.dumps(clip))
            if mode == "tension":
                c.setdefault("look", {})["camera"] = "tension"
            run = os.path.join(tmp, f"taste_{name}_{mode}")
            decompose(run, c, h)
            found[(name, mode)] = taste.check(run)
    out["violations"] = [v for (n, m), vs in found.items() if m == "default" for v in vs]
    out["detects"] = sum(bool(vs) for (n, m), vs in found.items() if m == "tension") / 2
    out["rules"] = [v["rule"] for v in taste.prefs().values()]
    return out


def speed_scores(tmp):
    from .decompose import decompose
    from .styles import write_trajectory
    _, h = load_config(os.path.join(tmp, "none.json"))
    clip = load_json(os.path.join(REPO, "examples", "harness_demo", "clip.json"))
    n = len(clip["scenes"])
    run = os.path.join(tmp, "speed")
    t0 = time.time()
    _, b, _ = decompose(run, clip, h)
    t_dec = time.time() - t0
    t0 = time.time()
    for j in b["jobs"]:
        if j["kind"] == "rough.trajectory":
            write_trajectory(run, j)
    t_rough = time.time() - t0
    return {"scenes": n, "decompose_s_per_scene": round(t_dec / n, 3), "rough_s_per_scene": round(t_rough / n, 3)}


def fleet_scores(tmp):
    """The fleet benchmark without Blender or the reference video: features -> scenes -> motion checks, occlusion,
    plan and gates. The video comparison itself runs where the reference and Blender are (compare_history.json)."""
    from . import board, features, plan_data
    from .decompose import decompose
    from .jitter import JITTER_PX, p90, scene_jitter
    _, h = load_config(os.path.join(tmp, "none.json"))
    run = os.path.join(tmp, "fleet")
    os.makedirs(os.path.join(run, "reference"), exist_ok=True)
    for f in ("study.json", "targets.json"):
        shutil.copy(os.path.join(FLEET, "reference", f), os.path.join(run, "reference", f))
    clip = features.write(run, load_json(os.path.join(FLEET, "features.json")))
    plan, bundle, _ = decompose(run, clip, h)
    ships, worst, shaking, hidden = set(), 0.0, 0, 0
    for sc in plan["scenes"]:
        sl = load_json(os.path.join(run, sc.get("shotlist", f"scenes/{sc['id']}/shotlist.json")))
        ships |= {a for a, v in sl["actors"].items() if v.get("shape", "ship") != "planet"}
        for a, js in scene_jitter(sl, plan["fps"], *plan["render_res"]).items():
            j = p90([x for _, x in js]) * 960 / plan["render_res"][0]
            worst = max(worst, j)
            shaking += j > JITTER_PX
    for j in bundle["jobs"]:
        if j["kind"].startswith("render"):
            hidden += sum(b - a + 1 for rs in (j["args"].get("hide") or {}).values() for a, b in rs)
    pl = plan_data.build(run, hist=[], cfg_h=h)
    st = board.gates(run, h)
    gated = all({"gate.look", "gate.plan"} <= set(t["depends"]) for t in pl["tasks"] if t["kind"].startswith("render"))
    gated = gated and st["look"]["status"] != "locked"
    hist = load_json(os.path.join(FLEET, "compare_history.json"))
    return {"ships": len(ships), "jitter_px_max": round(worst, 2), "shaking_ships": shaking,
            "occlusion_saved_frames": hidden, "render_waits_for_gates": 1.0 if gated else 0.0,
            "video_shortfalls": hist["rounds"][-1]["shortfalls"], "rounds": hist["rounds"]}


def run_all():
    tmp = tempfile.mkdtemp(prefix="sfcp_bench_")
    old = os.environ.get("SFCP_HOME")
    os.environ["SFCP_HOME"] = os.path.join(tmp, "home")
    try:
        res = {"camera": {k: camera_scores(v) for k, v in scenarios().items()},
               "speed": speed_scores(tmp), "taste": taste_scores(tmp), "fleet": fleet_scores(tmp)}
        if shutil.which("ffmpeg"):
            res["recompute"] = recompute_scores(tmp)
    finally:
        if old is None:
            os.environ.pop("SFCP_HOME", None)
        else:
            os.environ["SFCP_HOME"] = old
        shutil.rmtree(tmp, ignore_errors=True)
    cam = res["camera"].values()
    res["scores"] = {
        "camera.required_inside_min": min(c["required_inside_min"] for c in cam),
        "camera.lens_jump_max": max(c["lens_jump_max"] for c in cam),
        "camera.cut_variety_min": min(len(c["cut_lengths"]) for c in cam),
        "taste.violations_max": len(res["taste"]["violations"]),
        "taste.detects": res["taste"]["detects"],
        "speed.decompose_s_per_scene_max": res["speed"]["decompose_s_per_scene"],
        "speed.rough_s_per_scene_max": res["speed"]["rough_s_per_scene"],
        **({"recompute.correct": res["recompute"]["correct"]} if "recompute" in res else {}),
        "fleet.ships_min": res["fleet"]["ships"],
        "fleet.jitter_px_max": res["fleet"]["jitter_px_max"],
        "fleet.shaking_ships_max": res["fleet"]["shaking_ships"],
        "fleet.occlusion_saved_frames_min": res["fleet"]["occlusion_saved_frames"],
        "fleet.render_waits_for_gates": res["fleet"]["render_waits_for_gates"],
        "fleet.video_shortfalls_max": res["fleet"]["video_shortfalls"],
    }
    return res


def failures(scores):
    bad = []
    for k, floor in FLOORS.items():
        if k not in scores:
            continue
        v = scores[k]
        worse = v > floor if k.endswith("_max") or k == "camera.lens_jump_max" else v < floor
        if worse:
            bad.append(f"{k} = {v} (floor {floor})")
    return bad


def main(check=False, out="bench_results.json"):
    res = run_all()
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    for name, c in res["camera"].items():
        print(f"camera {name:9} cuts {c['cuts']:2}  inside80(min) {c['required_inside_min']:.3f}  "
              f"target size {c['target_size_mean']:.3f}  lens jump {c['lens_jump_max']:.3f}  lengths {c['cut_lengths']}")
    print("speed", res["speed"])
    print("fleet", {k: v for k, v in res["fleet"].items() if k != "rounds"},
          "rounds", [(r["round"], r["shortfalls"]) for r in res["fleet"]["rounds"]])
    for v in res["taste"]["violations"]:
        print(f"taste FAIL {v['scene']} {v['shot']}: {v['rule']} ({v['found']})")
    if "recompute" in res:
        for c in res["recompute"]["cases"]:
            print(f"recompute {'OK  ' if c['ok'] else 'FAIL'} {c['case']}" + ("" if c["ok"] or "redo" not in c else
                  f"  redo={c['redo']} expected={c['expected']}"))
    bad = failures(res["scores"])
    print("scores", res["scores"])
    if bad:
        print("BELOW FLOOR: " + "; ".join(bad))
    return 1 if (check and bad) else 0


if __name__ == "__main__":
    sys.exit(main("--check" in sys.argv))
