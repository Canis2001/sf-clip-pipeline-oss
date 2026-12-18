"""python -m harness <stage> <run_dir> ...   (see docs/HARNESS.md)"""
import argparse
import os
import sys

from .core import load_config, load_json


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m harness", description="prompt -> clip config -> jobs -> GPU/Colab/OpenClaw -> OSS edit")
    ap.add_argument("--config", help="sfcp.config.json (default: repo root, or SFCP_CONFIG)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="A: prompt -> plan_request.md, or a planner reply -> clip.json")
    p.add_argument("run")
    p.add_argument("--prompt", default="", help="the request (or @file.txt)")
    p.add_argument("--from", dest="reply", help="Gemini/agent reply to read back into clip.json")
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--res", default="1920x1080")
    p.add_argument("--style", default="anime")
    x = sub.add_parser("explore", help="A0: questions -> stick-figure mocks in the browser -> pick and refine -> clip.json")
    x.add_argument("run")
    x.add_argument("--port", type=int, default=8765)
    x.add_argument("--no-browser", action="store_true")
    v = sub.add_parser("validate", help="check clip.json")
    v.add_argument("run")
    d = sub.add_parser("decompose", help="B: clip.json -> scene_plan / jobs / comp_recipe")
    d.add_argument("run")
    r = sub.add_parser("run", help="C: execute jobs.json")
    r.add_argument("run")
    r.add_argument("--dry-run", action="store_true", help="print commands only")
    r.add_argument("--only", help="job id or kind prefix (e.g. render, upscale)")
    r.add_argument("--executor", choices=["local", "colab", "openclaw", "dry"], help="send every selected job to this executor")
    m = sub.add_parser("merge", help="D: comp + edit only (same as run --only comp, then edit)")
    m.add_argument("run")
    s = sub.add_parser("status", help="show run_state.json")
    s.add_argument("run")
    a = ap.parse_args(argv)
    tools, h = load_config(a.config)
    run = a.run

    if a.cmd == "plan":
        prompt = a.prompt
        if prompt.startswith("@"):
            prompt = open(prompt[1:], encoding="utf-8-sig").read()
        from .plan import plan
        w, hh = (int(x) for x in a.res.lower().split("x"))
        clip, err = plan(run, prompt, h, tools, a.fps, (w, hh), a.style, a.reply)
        if clip is not None:
            print(f"clip.json: {len(clip.get('scenes', []))} scenes" + ("" if not err else "\nproblems:\n  " + "\n  ".join(err)))
        return 1 if err else 0
    if a.cmd == "explore":
        from .explore_server import serve
        serve(run, h, a.port, not a.no_browser)
        return 0
    if a.cmd == "validate":
        from .plan import validate_clip
        clip = load_json(os.path.join(run, "clip.json"))
        clip["_dir"] = run
        err = validate_clip(clip)
        print("OK" if not err else "\n".join(err))
        return 1 if err else 0
    if a.cmd == "decompose":
        from .decompose import decompose
        from .plan import validate_clip
        clip = load_json(os.path.join(run, "clip.json"))
        err = validate_clip({**clip, "_dir": run})
        if err:
            print("clip.json has problems, fix them first:\n  " + "\n  ".join(err))
            return 1
        plan_, bundle, _ = decompose(run, clip, h)
        kinds = {}
        for j in bundle["jobs"]:
            kinds[j["kind"]] = kinds.get(j["kind"], 0) + 1
        print(f"{len(plan_['scenes'])} scenes, {len(bundle['jobs'])} jobs: " + ", ".join(f"{k} x{n}" for k, n in kinds.items()))
        return 0
    if a.cmd in ("run", "merge"):
        from .run import run_jobs
        if a.cmd == "merge":
            _, s1 = run_jobs(run, h, tools, only="comp")
            _, s2 = run_jobs(run, h, tools, only="edit")
            return 1 if s1["failed"] or s2["failed"] else 0
        _, summ = run_jobs(run, h, tools, dry=a.dry_run, only=a.only, executor=a.executor)
        return 1 if summ["failed"] else 0
    if a.cmd == "status":
        st = load_json(os.path.join(run, "run_state.json"))
        for jid, s in st["jobs"].items():
            print(f"{s.get('status', '?'):8} {s.get('executor', ''):8} {jid}  {s.get('note', '')[:100]}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
