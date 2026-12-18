"""Stage C scheduler: run jobs.json in dependency order, in parallel within each executor's limit.

State goes to run_state.json after every change, so an interrupted run resumes where it stopped:
a job is skipped when its state is done and its outputs are still on disk.
"""
import os
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from .core import load_json, save_json
from .executors import EXECUTORS, outputs_exist


def run_jobs(run, cfg_h, tools, dry=False, only=None, executor=None, log=print):
    bundle = load_json(os.path.join(run, "jobs.json"))
    jobs = {j["id"]: j for j in bundle["jobs"]}
    sp = os.path.join(run, "run_state.json")
    state = load_json(sp) if os.path.exists(sp) and not dry else {"jobs": {}}
    lock = threading.Lock()
    _log, log_lock = log, threading.Lock()

    def log(msg):  # one line at a time from parallel jobs
        with log_lock:
            _log(msg)

    def put(jid, **kv):
        with lock:
            state["jobs"].setdefault(jid, {}).update(kv)
            if not dry:
                save_json(sp, state)

    def ex_name(j):
        return "dry" if dry else (executor or j.get("executor") or "local")

    selected = set(jobs)
    if only:  # a kind prefix ("render") or a job id; dependencies that are already done are fine
        selected = {i for i, j in jobs.items() if i == only or j["kind"].startswith(only)}

    done = {i for i, j in jobs.items() if state["jobs"].get(i, {}).get("status") == "done" and outputs_exist(run, j)}
    done |= set(jobs) - selected if only else set()
    failed = set()
    pending = [i for i in jobs if i not in done]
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
            put(jid, status="running", executor=name, started=time.strftime("%Y-%m-%dT%H:%M:%S"))
            try:
                r = ex.execute(j)
            except Exception as e:  # an executor bug must not stop the other scenes
                r = {"status": "failed", "note": f"{type(e).__name__}: {e}", "log": ""}
            put(jid, status=r["status"], note=r.get("note", ""), log=r.get("log", ""), ended=time.strftime("%Y-%m-%dT%H:%M:%S"))
            log(f"[{name}] {jid}: {r['status']} {r.get('note', '')}".rstrip())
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
    summary = {"done": len(done), "failed": sorted(failed), "total": len(jobs)}
    log(f"run: {summary['done']}/{summary['total']} {'checked (dry run)' if dry else 'done'}, failed/blocked: {summary['failed'] or 'none'}")
    return state, summary
