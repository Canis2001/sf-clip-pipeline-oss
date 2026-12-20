"""Production plan: what, where, how and how long (docs/PRODUCTION_PLAN.ja.md section 4).

    python -m harness schedule <run>   ->   <run>/production_plan.json

Deterministic: the same clip, jobs, look decisions, profiles and history give the same plan (and fingerprint).
Progress never goes in here; it lives in run_state.json (harness/board.py).
"""
import glob
import hashlib
import json
import os
import statistics

from .core import load_json, save_json

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, ".."))
GATES = ["idea", "motion", "look", "plan", "delivery"]
RENDER_KINDS = ("render.beauty", "render.layer", "upscale", "ext.flow")
HISTORY = os.path.join(os.path.expanduser("~"), ".sfcp", "history.jsonl")


def _hist_path(path=None):
    return path or os.environ.get("SFCP_HISTORY") or HISTORY  # tests point it at a temp file


# ---- inputs ----------------------------------------------------------------------------------------------------

def profiles(cfg_h=None):
    p = load_json(os.path.join(REPO, "config", "resource_profiles.json"))
    cfg_h = cfg_h or {}
    for k, v in (cfg_h.get("resources") or {}).items():
        p["resources"][k] = {**p["resources"].get(k, {}), **v}
    p["rules"] = list(cfg_h.get("assign") or []) + p["rules"]  # overrides first: the first match wins
    return p


def _cfg_h():
    for c in (os.path.join(REPO, "sfcp.config.json"),):
        if os.path.exists(c):
            try:
                return load_json(c).get("harness", {})
            except Exception:
                return {}
    return {}


def history(path=None):
    path = _hist_path(path)
    out = []
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def record_history(kind, resource, res, pack, frames, seconds, path=None):
    """One line per finished job (no personal paths): the estimates learn from it."""
    path = _hist_path(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps({"kind": kind, "resource": resource, "res": list(res or []), "pack": pack,
                            "frames": frames, "seconds": round(float(seconds), 2)}) + "\n")


def gate_states(run, cfg_h):
    enabled = cfg_h.get("gates", ["idea", "motion", "look", "plan"])
    out = {}
    for g in GATES:
        p = os.path.join(run, "gates", f"{g}.json")
        if g == "motion" and not os.path.exists(p) and os.path.exists(os.path.join(run, "rough_lock.json")):
            p = os.path.join(run, "rough_lock.json")  # the existing G1 record
        if os.path.exists(p):
            r = load_json(p)
            out[g] = {"status": r.get("status", "locked"), "locked_at": r.get("locked_at") or r.get("at"),
                      "by": r.get("by", "person"), "digest": r.get("digest")}
            if r.get("quote"):
                out[g]["quote"] = r["quote"]
        else:
            out[g] = {"status": "open" if (g in enabled or g == "delivery") else "disabled"}
    return out


# ---- assignment and estimates ---------------------------------------------------------------------------------

def _matches(rule, kind, engine):
    m = rule.get("match", {})
    if "kind" in m and kind not in m["kind"]:
        return False
    if "kind_prefix" in m and not kind.startswith(m["kind_prefix"]):
        return False
    if "engine" in m and engine != m["engine"]:
        return False
    return True


def estimate(kind, resource, frames, engine, res, prof, hist, pack=None):
    """seconds = setup + frames x sec_per_frame (+ transfer); history median wins over the profile."""
    px = (res[0] * res[1]) / (960 * 540) if res and res[0] else 1.0
    sp = prof["speed"].get(kind, {}).get(resource) or {}
    hs = [h for h in hist if h.get("kind") == kind and h.get("resource") == resource and h.get("frames")]
    hs = [h for h in hs if not pack or h.get("pack") in (None, pack)][-10:]
    if "per_item_s" in sp:  # web work: items x time each + the person's wait
        items = frames or 1
        s = items * sp["per_item_s"] + sp.get("person_wait_s", 0)
        return {"seconds": round(s, 1), "basis": "profile", "person_wait_s": sp.get("person_wait_s", 0)}
    setup = sp.get("setup_s", 0)
    if hs:
        spf = statistics.median(h["seconds"] / h["frames"] for h in hs)
        basis, n = "history", len(hs)
    elif sp:
        spf = sp.get(engine, sp.get("any", 1.0)) * px
        basis, n = "profile", 0
    else:
        d = prof["speed"].get("default", {}).get("any", {}).get("per_job_s", 30)
        return {"seconds": float(d), "basis": "default"}
    tr = sp.get("transfer_s_per_frame", 0) * (frames or 0)
    e = {"seconds": round(setup + (frames or 1) * spf + tr, 1), "frames": frames or 1, "sec_per_frame": round(spf, 3),
         "setup_s": setup, "basis": basis}
    if tr:
        e["transfer_s"] = round(tr, 1)
    if n:
        e["samples"] = n
    return e


def assign(kind, engine, frames, res, prof, hist, pack, busy=None):
    for rule in prof["rules"]:
        if not _matches(rule, kind, engine):
            continue
        a = dict(rule["assign"])
        cands = a["resource"] if isinstance(a["resource"], list) else [a["resource"]]
        cands = [c for c in cands if prof["resources"].get(c, {}).get("available", True)] or cands
        ests = {c: estimate(kind, c, frames, engine, res, prof, hist, pack) for c in cands}
        w = prof.get("weights", {})

        def score(c):
            cost = prof["resources"].get(c, {}).get("unit_cost", {})
            s = ests[c]["seconds"]
            return (s + w.get("lambda_colab_s_per_hour", 1800) * cost.get("colab_hours", 0) * s / 3600
                    + w.get("lambda_flow_s_per_credit", 30) * cost.get("flow_credits", 0)
                    + w.get("lambda_img_s_per_image", 20) * cost.get("aistudio_images", 0))
        pick = cands[0]
        lim = rule.get("prefer_first_unless", {}).get("estimate_over_s")
        if len(cands) > 1 and (lim is None or ests[cands[0]]["seconds"] > lim):
            pick = min(cands, key=score)
        why = f"{engine or kind} -> {pick}"
        if len(cands) > 1:
            other = [f"{c} {ests[c]['seconds']:.0f}s" for c in cands if c != pick]
            why += f" ({ests[pick]['seconds']:.0f}s vs {', '.join(other)}" + (f"; first choice under {lim}s" if lim else "") + ")"
        r = prof["resources"].get(pick, {})
        a.update(resource=pick, executor=r.get("executor", "local"), rule=rule["id"], why=why)
        if r.get("gpu"):
            a["gpu"] = r["gpu"]
        api = dict(a.get("api", {"type": "none"}))
        api["ref"] = api.get("ref", "").replace("<kind>", kind)
        a["api"] = api
        return a, ests[pick]
    return ({"resource": "pc_cpu", "executor": "local", "app": "python", "model": "-", "api": {"type": "none"},
             "agent_role": "render_worker", "rule": "none", "why": "no rule matched"},
            estimate(kind, "pc_cpu", frames, engine, res, prof, hist, pack))


def _coord(path):
    p = path.lower()
    if p.endswith(".blend") or "shotlist" in p or "trajectory" in p or p.endswith("rough_lock.json"):
        return "world"
    if "occlusion" in p or "comp_recipe" in p:
        return "screen_norm"
    if p.endswith("frames") or p.endswith(".mp4") or p.endswith(".png"):
        return "screen_px"
    return "none"


def _gate_of(job):
    if job.get("phase") == "rough":
        return "motion"
    if job["kind"] in ("comp.scene", "edit.timeline", "frames.join"):
        return "finish"
    return "render"


# ---- plan ------------------------------------------------------------------------------------------------------

def build(run, prof=None, hist=None, cfg_h=None):
    cfg_h = cfg_h if cfg_h is not None else _cfg_h()
    prof = prof or profiles(cfg_h)
    hist = hist if hist is not None else history()
    clip = load_json(os.path.join(run, "clip.json"))
    jobs = load_json(os.path.join(run, "jobs.json"))["jobs"]
    sp = load_json(os.path.join(run, "scene_plan.json"))
    look_p = os.path.join(run, "look", "look.json")
    look = load_json(look_p) if os.path.exists(look_p) else {}
    fps, res = sp["fps"], sp.get("render_res", [960, 540])
    pack = clip.get("look", {}).get("style_pack", "cel")
    engines = {s["id"]: s.get("engine", "eevee") for s in sp.get("scenes", [])}
    frames_of = {s["id"]: s.get("frames", 0) for s in sp.get("scenes", [])}
    out_by_job = {j["id"]: j.get("outputs", []) for j in jobs}
    tasks = []

    def gate_task(g, deps):
        a, e = assign(f"gate.{g}", None, 0, res, prof, hist, pack)
        e = {"seconds": float(prof["speed"].get("look.still", {}).get("aistudio_web", {}).get("person_wait_s", 900)),
             "basis": "profile", "person_wait_s": 900}
        tasks.append({"id": f"gate.{g}", "job": None, "kind": f"gate.{g}", "gate": g, "scene": None,
                      "title": f"関門 {g}: 人の合意", "assign": a,
                      "io": {"inputs": [], "outputs": [{"path": f"gates/{g}.json", "coord": "none"}]},
                      "estimate": e, "depends": deps})

    # G2 work per scene: keyframes from the G1 paths, then key images in AI Studio
    for s in sp.get("scenes", []):
        sid = s["id"]
        a, e = assign("look.keyframe", engines.get(sid), 1, res, prof, hist, pack)
        tasks.append({"id": f"look.keyframe:{sid}", "job": None, "kind": "look.keyframe", "gate": "look", "scene": sid,
                      "title": f"{sid} キーフレームと構図ガイド", "assign": a,
                      "io": {"inputs": [{"path": f"scenes/{sid}/shotlist.json", "coord": "world"}],
                             "outputs": [{"path": f"look/{sid}/guide.png", "coord": "screen_px", "format": "png"}],
                             "transforms": [f"world→camera: scenes/{sid}/shotlist.json#cameras", f"camera→screen_px: {res[0]}x{res[1]}"]},
                      "estimate": e, "depends": ["gate.motion"]})
        n_img = int(look.get("scenes", {}).get(sid, {}).get("candidates", 3))
        a, e = assign("look.still", engines.get(sid), n_img, res, prof, hist, pack)
        tasks.append({"id": f"look.still:{sid}", "job": None, "kind": "look.still", "gate": "look", "scene": sid,
                      "title": f"{sid} キー画像の候補（AI Studio）", "assign": a,
                      "io": {"inputs": [{"path": f"look/{sid}/guide.png", "coord": "screen_px"}],
                             "outputs": [{"path": f"look/{sid}", "coord": "none", "format": "png"}]},
                      "estimate": e, "cost": {"aistudio_images": n_img}, "depends": [f"look.keyframe:{sid}"]})
        if look.get("scenes", {}).get(sid, {}).get("outsource") == "flow":
            a, e = assign("ext.flow", None, 1, res, prof, hist, pack)
            tasks.append({"id": f"ext.flow:{sid}", "job": None, "kind": "ext.flow", "gate": "render", "scene": sid,
                          "title": f"{sid} Flow に外注", "assign": a,
                          "io": {"inputs": [{"path": f"look/{sid}", "coord": "none"}],
                                 "outputs": [{"path": f"work/{sid}/ext/flow.mp4", "coord": "screen_px"}]},
                          "estimate": e, "cost": {"flow_credits": prof["resources"]["flow_web"].get("unit_cost", {}).get("flow_credits", 20)},
                          "depends": ["gate.plan"]})

    rough_ids = [j["id"] for j in jobs if j.get("phase") == "rough"]
    gate_task("idea", [])
    gate_task("motion", rough_ids)
    gate_task("look", [t["id"] for t in tasks if t["kind"] == "look.still"])
    gate_task("plan", ["gate.look"])

    for j in jobs:
        sid = j.get("scene")
        fr = j.get("args", {}).get("frames")
        frames = (fr[1] - fr[0] + 1) if isinstance(fr, list) else (frames_of.get(sid) if j["kind"].startswith(("render", "comp", "upscale")) else 0)
        a, e = assign(j["kind"], engines.get(sid), frames, res, prof, hist, pack)
        ins = [{"path": p, "coord": _coord(p)} for d in j.get("needs", []) for p in out_by_job.get(d, [])]
        if j.get("args", {}).get("shotlist"):
            ins.append({"path": j["args"]["shotlist"], "coord": "world"})
        t = {"id": j["id"], "job": j["id"], "kind": j["kind"], "gate": _gate_of(j), "scene": sid,
             "title": f"{sid or '全体'} {j['kind']}", "assign": a,
             "io": {"inputs": ins, "outputs": [{"path": p, "coord": _coord(p)} for p in j.get("outputs", [])]},
             "estimate": e, "depends": list(j.get("needs", [])) + (["gate.idea"] if j.get("phase") == "rough" and not j.get("needs") else [])}
        if j["kind"] in ("render.beauty", "render.layer"):
            t["io"]["transforms"] = [f"world→camera: scenes/{sid}/shotlist.json#cameras",
                                     f"camera→screen_px: {res[0]}x{res[1]} (sketch.project)"]
            occ_p = os.path.join(run, "work", sid, "occlusion.json")
            hide = j.get("args", {}).get("hide") or {}
            hf = sum(b - a_ + 1 for rs in hide.values() for a_, b in rs)
            if hf:
                n_ships = max(1, len([1 for a_, v in clip_actors(run, sid).items() if v.get("shape", "ship") != "planet"]))
                saved = round(e.get("sec_per_frame", 0) * hf / n_ships, 1)
                t["savings"] = {"occlusion": {"frames_skipped": 0, "actor_frames_hidden": hf, "seconds_saved": saved,
                                              "source": f"work/{sid}/occlusion.json"}}
                e["seconds"] = round(max(e.get("setup_s", 0), e["seconds"] - saved), 1)
            t["depends"] += ["gate.motion", "gate.look", "gate.plan"]
        if j["kind"] == "upscale":
            t["depends"] += ["gate.plan"]
        cost_unit = prof["resources"].get(a["resource"], {}).get("unit_cost", {})
        if cost_unit.get("colab_hours"):
            t["cost"] = {"colab_hours": round(e["seconds"] / 3600, 3)}
        tasks.append(t)
    gate_task("delivery", [j["id"] for j in jobs if j["kind"] == "edit.timeline"])

    sched = schedule(tasks, prof)
    budget = cfg_h.get("budget", {})
    tot = {"seconds": sched["makespan_s"],
           "colab_hours": round(sum(t.get("cost", {}).get("colab_hours", 0) for t in tasks), 3),
           "aistudio_images": int(sum(t.get("cost", {}).get("aistudio_images", 0) for t in tasks)),
           "flow_credits": sum(t.get("cost", {}).get("flow_credits", 0) for t in tasks),
           "saved_seconds": round(sum(t.get("savings", {}).get("occlusion", {}).get("seconds_saved", 0) for t in tasks), 1)}
    over = []
    for k, lim in (("max_hours", tot["seconds"] / 3600), ("max_colab_hours", tot["colab_hours"]),
                   ("max_aistudio_images", tot["aistudio_images"]), ("max_flow_credits", tot["flow_credits"])):
        if budget.get(k) is not None and lim > budget[k]:
            over.append(k)
    tot["over_budget"] = over
    goal = {"duration_s": round(sum(s.get("frames", 0) for s in sp.get("scenes", [])) / fps, 3),
            "resolution": list(sp.get("final_res", res)), "fps": fps, "style_pack": pack,
            "deadline": budget.get("deadline"), "budget": {k: v for k, v in budget.items() if k != "deadline"}}
    plan = {"version": 1, "run": os.path.basename(os.path.abspath(run)), "goal": goal, "gates": gate_states(run, cfg_h),
            "coord_systems": {k: v for k, v in prof["coord_systems"].items()},
            "resources": {k: v for k, v in prof["resources"].items()}, "tasks": tasks, "schedule": sched, "totals": tot}
    plan["fingerprint"] = hashlib.sha256(json.dumps({k: plan[k] for k in ("goal", "tasks", "resources")},
                                                    sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    if budget.get("deadline"):
        plan["schedule"]["slack_s"] = None  # needs the wall clock; the board shows it live
    return plan


def clip_actors(run, sid):
    p = os.path.join(run, "scenes", sid, "shotlist.json")
    return load_json(p).get("actors", {}) if os.path.exists(p) else {}


def schedule(tasks, prof):
    """List scheduling by resource slots in dependency order, longest remaining path first."""
    by = {t["id"]: t for t in tasks}
    dur = {t["id"]: float(t["estimate"]["seconds"]) for t in tasks}
    deps = {t["id"]: [d for d in t["depends"] if d in by] for t in tasks}
    kids = {k: [] for k in by}
    for k, ds in deps.items():
        for d in ds:
            kids[d].append(k)
    rank = {}

    def r(k):
        if k not in rank:
            rank[k] = dur[k] + max([r(c) for c in kids[k]] or [0.0])
        return rank[k]
    for k in by:
        r(k)
    slots = {name: [0.0] * int(v.get("slots", 1)) for name, v in prof["resources"].items()}
    end, lanes, done = {}, {}, set()
    pending = sorted(by, key=lambda k: (-rank[k], k))
    while pending:
        ready = [k for k in pending if all(d in done for d in deps[k])]
        if not ready:  # a cycle or a missing dependency: place the rest after everything
            ready = pending[:1]
        k = ready[0]
        res = by[k]["assign"]["resource"]
        sl = slots.setdefault(res, [0.0])
        i = min(range(len(sl)), key=lambda x: sl[x])
        start = max([sl[i]] + [end.get(d, 0.0) for d in deps[k]])
        end[k] = start + dur[k]
        sl[i] = end[k]
        lanes.setdefault(res, []).append({"task": k, "start_s": round(start, 1), "end_s": round(end[k], 1), "slot": i})
        done.add(k)
        pending.remove(k)
    make = max(end.values() or [0.0])
    # critical path: walk back from the last finisher through the dependency that ended last
    cp, k = [], max(end, key=end.get) if end else None
    while k:
        cp.append(k)
        k = max(deps[k], key=lambda d: end.get(d, 0.0)) if deps[k] else None
    return {"makespan_s": round(make, 1), "critical_path": cp[::-1], "slack_s": None, "lanes": lanes}


def write(run):
    plan = build(run)
    save_json(os.path.join(run, "production_plan.json"), plan)
    return plan


def summary(plan):
    t = plan["totals"]
    lines = [f"plan {plan['run']}: makespan {t['seconds'] / 60:.1f} min, Colab {t['colab_hours']:.2f} h, "
             f"AI Studio {t['aistudio_images']} images, Flow {t['flow_credits']} credits, occlusion saves {t['saved_seconds']:.0f} s"
             + (f", OVER BUDGET: {', '.join(t['over_budget'])}" if t["over_budget"] else "")]
    lines.append("gates: " + ", ".join(f"{g}={v['status']}" for g, v in plan["gates"].items()))
    lines.append("critical path: " + " -> ".join(plan["schedule"]["critical_path"]))
    return "\n".join(lines)
