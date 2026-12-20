"""Stage C scheduler: run jobs.json in dependency order, in parallel within each executor's limit.

State goes to run_state.json after every change, so an interrupted run resumes where it stopped:
a job is skipped when its state is done and its outputs are still on disk. Every write goes through harness.board
(locked read-modify-write), so the dashboard and sub-agents can share the ledger while a run is going.
"""
import os
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

import hashlib
import json

from . import board
from .core import load_json
from .executors import EXECUTORS, outputs_exist


_CODE = {}


def _code_hash(kind):
    if kind in _CODE:
        return _CODE[kind]
    import re
    from . import commands
    from .core import REPO
    tm = list(commands.TEMPLATES.get(kind) or [])
    for k2, v in commands.TEMPLATES.items():
        if k2.startswith(kind + "."):
            tm += list(v)
    h = hashlib.sha256()
    for tok in tm:
        m = re.match(r"\{repo\}/(.+\.py)$", str(tok))
        if m:
            f = os.path.join(REPO, m.group(1))
            if os.path.isfile(f):
                h.update(open(f, "rb").read().replace(b"\r\n", b"\n"))
    # and the shared tables every stage script reads (effect presets, render presets): a retuned explosion redoes fx
    if kind.startswith(("scene.", "render.", "comp.", "asset.")):
        for d in ("assets", "config"):
            dd = os.path.join(REPO, d)
            for f in sorted(os.listdir(dd)) if os.path.isdir(dd) else []:
                fp = os.path.join(dd, f)
                if f.endswith(".json") and not f.endswith(".local.json") and os.path.getsize(fp) < 1_000_000:
                    h.update(f.encode()); h.update(open(fp, "rb").read().replace(b"\r\n", b"\n"))
    _CODE[kind] = h.hexdigest()[:16]
    return _CODE[kind]


def fingerprints(run, jobs):
    """Per job: hash of its own settings, the files it reads (shot list, ship spec) and the fingerprints of what it
    needs. Edit one scene's trajectory or a planet's position and only that scene's chain (and the final edit) gets a
    new fingerprint; change only the style pack and only style jobs do. Everything else is reused as it is."""
    fp = {}
    rp = os.path.join(run, "comp_recipe.json")
    recipe = json.load(open(rp, encoding="utf-8-sig")) if os.path.isfile(rp) else {}
    by_scene = {s.get("id"): s for s in recipe.get("scenes", [])}

    def one(i, seen=()):
        if i in fp:
            return fp[i]
        j = jobs[i]
        h = hashlib.sha256(json.dumps([j["kind"], j.get("args", {}), j["outputs"]], sort_keys=True).encode())
        # the composite and the edit read the recipe: an edit-layer effect added or moved redoes them (and only them)
        if j["kind"] == "comp.scene":
            h.update(json.dumps(by_scene.get(j.get("scene") or j.get("args", {}).get("scene")), sort_keys=True).encode())
        elif j["kind"] == "edit.timeline":
            h.update(json.dumps({k: v for k, v in recipe.items() if k != "scenes"}, sort_keys=True).encode())
        # the code that makes it: the stage script(s) its command runs. A fixed script must redo its outputs, or a
        # bug fixed in code keeps showing in the frames (engine glows fixed in build_from_spec, model not rebuilt)
        h.update(_code_hash(j["kind"]).encode())
        for key in ("shotlist", "spec", "poses"):
            f = j.get("args", {}).get(key)
            for c in ([os.path.join(run, f)] if f else []):
                if os.path.isfile(c):
                    with open(c, "rb") as fh:
                        h.update(fh.read())
        for n in j["needs"]:
            if n in jobs and n not in seen:
                h.update(one(n, seen + (i,)).encode())
        fp[i] = h.hexdigest()[:16]
        return fp[i]
    for i in jobs:
        one(i)
    return fp


PRODUCTION_KINDS = ("render.", "upscale", "ext.flow")
RESOURCE_OF = {"local": "pc_gpu", "colab": "colab_l4", "openclaw": "planner"}


def _history(j, executor, seconds):
    """Actual time per finished job -> ~/.sfcp/history.jsonl, which the plan's estimates use (plan_data.estimate)."""
    try:
        from .plan_data import record_history
        fr = j.get("args", {}).get("frames")
        frames = fr[1] - fr[0] + 1 if isinstance(fr, list) else None
        res = RESOURCE_OF.get(executor, executor)
        if not j["kind"].startswith(("render", "upscale")):
            res = "pc_cpu" if executor == "local" else res
        record_history(j["kind"], res, j.get("args", {}).get("res"), j.get("args", {}).get("style_pack"), frames, seconds)
    except Exception:
        pass


def run_jobs(run, cfg_h, tools, dry=False, only=None, executor=None, log=print, phase=None):
    bundle = load_json(os.path.join(run, "jobs.json"))
    jobs = {j["id"]: j for j in bundle["jobs"]}
    sp = os.path.join(run, "run_state.json")
    state = board.load_state(run) if os.path.exists(sp) and not dry else {"jobs": {}}
    lock = threading.Lock()
    _log, log_lock = log, threading.Lock()

    def log(msg):  # one line at a time from parallel jobs
        with log_lock:
            _log(msg)

    def put(jid, **kv):
        with lock:
            state["jobs"].setdefault(jid, {}).update(kv)
            if not dry:  # merge into what is on disk: others (claims, reports) may have written since
                board.update(run, lambda st: st["jobs"].setdefault(jid, {}).update(kv))

    def ex_name(j):
        return "dry" if dry else (executor or j.get("executor") or "local")

    selected = set(jobs)
    if only:  # a kind prefix ("render") or a job id; dependencies that are already done are fine
        selected = {i for i, j in jobs.items() if i == only or j["kind"].startswith(only)}

    if phase:
        selected &= {i for i, j in jobs.items() if j.get("phase", "style") == phase}
    waiting = set()
    if cfg_h.get("rough_gate", True) and not dry:
        from .styles import check_lock
        why = check_lock(run)
        if why:  # rough first: the look waits until a person has locked the trajectory and rough
            waiting = {i for i in selected if jobs[i].get("phase", "style") != "rough"}
            selected -= waiting
            if waiting:
                log(f"[gate] {len(waiting)} style jobs wait: {why}")
            for i in waiting:
                if state["jobs"].get(i, {}).get("status") != "done":
                    put(i, status="waiting", note="rough not locked")
        # production (render, upscale, Flow) also waits for the look (G2) and plan (G3) gates when they are enabled
        enabled = cfg_h.get("gates", ["idea", "motion", "look", "plan"])
        gst = board.gates(run, cfg_h)
        missing = [g for g in ("look", "plan") if g in enabled and gst[g]["status"] != "locked"]
        prod = {i for i in jobs if jobs[i]["kind"].startswith(PRODUCTION_KINDS)} if missing else set()
        while missing:  # and everything downstream of them (frame joins, comps, the edit)
            more = {i for i in jobs if i not in prod and any(n in prod for n in jobs[i]["needs"])}
            if not more:
                break
            prod |= more
        prod &= selected
        if prod:
            selected -= prod
            waiting |= prod
            log(f"[gate] {len(prod)} production jobs wait for: {', '.join(missing)} (python -m harness board {run})")
            for i in prod:
                if state["jobs"].get(i, {}).get("status") != "done":
                    put(i, status="waiting", note="gates: " + ",".join(missing))
        # a task a subagent holds under a live lease is theirs
        now = time.time()
        held = {i for i in selected if (state["jobs"].get(i, {}).get("lease_until") or 0) > now
                and not str(state["jobs"][i].get("owner", "")).startswith("harness.run")}
        if held:
            log(f"[board] {len(held)} jobs claimed by other workers: {', '.join(sorted(held))}")
            selected -= held
            waiting |= held
    only = only or phase or waiting

    fp = fingerprints(run, jobs)

    def fresh(i):  # done, outputs on disk, and nothing it depends on changed since (older states have no fp: trust them)
        s_ = state["jobs"].get(i, {})
        return s_.get("status") == "done" and outputs_exist(run, jobs[i]) and s_.get("fp", fp[i]) == fp[i]
    done = {i for i in jobs if fresh(i)}
    stale = [i for i in jobs if state["jobs"].get(i, {}).get("status") == "done" and i not in done]
    if stale:
        log(f"[changed] recompute {len(stale)} jobs whose inputs changed: {', '.join(stale)}")
    if only:  # a selected job never runs on a stale input: its out-of-date ancestors run first
        # (--only render once rendered from a 30-minute-old fx.blend: the new ships never reached the frames)
        todo = [i for i in selected]
        while todo:
            for n in jobs[todo.pop()]["needs"]:
                if n in jobs and n not in done and n not in selected and n not in waiting:
                    selected.add(n); todo.append(n)
                    log(f"[needs] {n} is out of date: run it first")
    done |= set(jobs) - selected if only else set()
    failed = set()
    pending = [i for i in jobs if i not in done]
    # GPU check before any frame is rendered here: one job renders 2 frames while the GPU is watched; over budget,
    # idle GPU or a CPU-only feature stops every local render of this run (harness/gpucheck.py)
    rend = [i for i in pending if jobs[i]["kind"] == "render.beauty" and ex_name(jobs[i]) == "local"]
    if rend and not dry and cfg_h.get("gpu_check", True):
        from . import gpucheck
        r = gpucheck.probe_job(run, jobs[rend[0]], tools, overrides=cfg_h.get("commands"))
        log(f"[gpu] {rend[0]}: {r['detail']}")
        from . import qa as _qa
        for i in list(rend):  # trembling, measured on the very scene that goes to the renderer
            if r["detail"].startswith("skipped: not a Blender render"):
                break  # the render command is replaced (another renderer, a test double): there is no Blender scene to measure
            if not all(n in done for n in jobs[i]["needs"]):
                continue  # its scene is rebuilt in this run: checked when the run comes back to it
            sh = _qa.screen_shake(run, i.split(":")[1].split("#")[0], tools)
            log(f"[shake] {i}: {sh['detail']}")
            if not sh["ok"] and sh["level"] == "stop":
                put(i, status="failed", note="shake: " + sh["detail"]); failed.add(i); rend.remove(i)
                pending = [p for p in pending if p != i]
        if not r["ok"]:
            for i in rend:
                put(i, status="failed", note="gpu check: " + r["detail"])
            pending = [i for i in pending if i not in rend]
            failed.update(rend)
    insts, sems = {}, {}
    limits = cfg_h.get("limits", {})

    def get_ex(name):
        with lock:
            if name not in insts:
                insts[name] = EXECUTORS[name](run, tools, cfg_h, log=log)
                sems[name] = threading.Semaphore(max(1, int(limits.get(name, 1))))
            return insts[name], sems[name]

    def work(jid):
        j = jobs[jid]
        name = ex_name(j)
        ex, sem = get_ex(name)
        with sem:
            t0 = time.time()
            put(jid, status="running", executor=name, owner=f"harness.run/{name}", started=time.strftime("%Y-%m-%dT%H:%M:%S"))
            try:
                r = ex.execute(j)
            except Exception as e:  # an executor bug must not stop the other scenes
                r = {"status": "failed", "note": f"{type(e).__name__}: {e}", "log": ""}
            put(jid, status=r["status"], note=r.get("note", ""), log=r.get("log", ""), ended=time.strftime("%Y-%m-%dT%H:%M:%S"),
                fp=fp[jid], actual_seconds=round(time.time() - t0, 1))
            log(f"[{name}] {jid}: {r['status']} {r.get('note', '')}".rstrip())
            if r["status"] == "done" and name != "dry":
                _history(j, name, time.time() - t0)
            return jid, r["status"]

    pool = ThreadPoolExecutor(max_workers=max(4, sum(int(v) for v in limits.values())))
    running = {}
    try:
        while pending or running:
            ready = [i for i in pending if all(n in done for n in jobs[i]["needs"])]
            blocked = [i for i in pending if any(n in failed for n in jobs[i]["needs"])]
            for i in blocked:
                pending.remove(i)
                failed.add(i)
                put(i, status="blocked", note="a job it needs failed")
                log(f"[-] {i}: blocked")
            for i in ready:
                pending.remove(i)
                running[pool.submit(work, i)] = i
            if not running:
                if pending:  # unknown dependency id
                    for i in pending:
                        put(i, status="blocked", note="unmet dependency")
                    failed.update(pending)
                    pending.clear()
                break
            fin, _ = wait(list(running), return_when=FIRST_COMPLETED)
            for f in fin:
                jid, st = f.result()
                running.pop(f)
                (done if st in ("done", "dry") else failed).add(jid)
    finally:
        pool.shutdown(wait=True)
        for ex in insts.values():
            ex.close()  # e.g. stop the Colab session so the GPU stops billing
    summary = {"done": len(done - waiting), "failed": sorted(failed), "total": len(jobs), "waiting": len(waiting)}
    log(f"run: {summary['done']}/{summary['total']} {'checked (dry run)' if dry else 'done'}, failed/blocked: {summary['failed'] or 'none'}")
    return state, summary
