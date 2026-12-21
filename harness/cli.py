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
    lb = sub.add_parser("library", help="your asset library: list | search <words> | harvest <run_dir> | profile")
    lb.add_argument("action", choices=["list", "search", "harvest", "profile"])
    lb.add_argument("arg", nargs="?", default="")
    ky = sub.add_parser("key", help="API keys in the OS keychain: set <name> | status")
    ky.add_argument("action", choices=["set", "status"])
    ky.add_argument("name", nargs="?")
    sub.add_parser("mounts", help="mounted providers and whether each is ready")
    apa = sub.add_parser("app", help="the app: keys, permissions, Colab/Flow/Gemini connections and runs in one page (127.0.0.1)")
    apa.add_argument("--runs", default="runs", help="folder of runs (default runs/)")
    apa.add_argument("--port", type=int, default=8770)
    apa.add_argument("--no-browser", action="store_true")
    gr = sub.add_parser("grant", help="allow or stop paid calls to a service: grant <plan|image|video|colab|openclaw> <on|off> | grant list")
    gr.add_argument("service")
    gr.add_argument("state", nargs="?", choices=["on", "off"])
    rt = sub.add_parser("runtimes", help="Colab sessions the harness started: list | release (stop every open one)")
    rt.add_argument("action", nargs="?", default="list", choices=["list", "release"])
    fb = sub.add_parser("feedback", help="record a remark: feedback \"ださい\" --target ui:explore")
    fb.add_argument("text")
    fb.add_argument("--target", default="")
    wk = sub.add_parser("wiki", help="taste wiki: update (LLM mount if configured, else rules) | show | brief")
    wk.add_argument("action", choices=["update", "show", "brief"])
    gl = sub.add_parser("glossary", help="your shorthand: add <phrase> <meaning> | list")
    gl.add_argument("action", choices=["add", "list"])
    gl.add_argument("phrase", nargs="?")
    gl.add_argument("meaning", nargs="?")
    sub.add_parser("mcp", help="serve the harness as an MCP server on stdio")
    ak = sub.add_parser("ask", help="send one prompt through a mount (to try a provider): ask <mount> <text>")
    ak.add_argument("mount")
    ak.add_argument("text")
    nc = sub.add_parser("nullclaw", help="mount the harness into NullClaw (the agent runtime): print or --write the MCP entry")
    nc.add_argument("--write", action="store_true", help="merge into ~/.nullclaw/config.json (a .bak copy is kept)")
    oc = sub.add_parser("openclaw", help="register the SFCP MCP v2 server and sf-clip-director skill into OpenClaw")
    oc.add_argument("--write", action="store_true", help="execute openclaw mcp add and openclaw skills install")
    oc.add_argument("--mcp-only", action="store_true", help="only register the MCP server")
    oc.add_argument("--skill-only", action="store_true", help="only install the sf-clip-director skill")
    oc.add_argument("--name", default="sfcp", help="MCP server name in OpenClaw config")
    oc.add_argument("--python", dest="python_exe", default=None, help="explicit Python executable for MCP stdio server")
    oc.add_argument("--runs-dir", default=None, help="shared writable runs directory (SFCP_RUNS_DIR)")
    oc.add_argument("--home-dir", default=None, help="shared writable SFCP home directory (SFCP_HOME)")
    oc.add_argument("--no-safe-mode", action="store_true", help="disable SFCP_SAFE_MODE=1 restriction")
    oc.add_argument("--allow-local-compute", action="store_true", help="omit SFCP_NO_LOCAL_COMPUTE=1 (not recommended for thin controller)")
    oc.add_argument("--no-probe", action="store_true", help="pass --no-probe to openclaw mcp add")
    oc.add_argument("--acknowledge-install-policy-warning", action="store_true", help="pass policy warning flag to openclaw skills install")
    v = sub.add_parser("validate", help="check clip.json")
    v.add_argument("run")
    d = sub.add_parser("decompose", help="B: clip.json -> scene_plan / jobs / comp_recipe")
    d.add_argument("run")
    r = sub.add_parser("run", help="C: execute jobs.json")
    r.add_argument("run")
    r.add_argument("--dry-run", action="store_true", help="print commands only")
    r.add_argument("--only", help="job id or kind prefix (e.g. render, upscale)")
    r.add_argument("--executor", choices=["local", "colab", "openclaw", "dry"], help="send every selected job to this executor")
    r.add_argument("--phase", choices=["rough", "style"], help="rough = trajectory + blocking (all looks share it); style = the look")
    tn = sub.add_parser("tune", help="say what is wrong; the director patches clip.json and only what changed is redone")
    tn.add_argument("run")
    tn.add_argument("remark", nargs="?", default="")
    tn.add_argument("--reply", help="the AI's answer to tune_request.md (manual mount)")
    tn.add_argument("--undo", action="store_true")
    tn.add_argument("--go", action="store_true", help="run the jobs right after the patch")
    tk = sub.add_parser("tracks", help="many objects' paths: import <tracks|scene3d.json> <clip.json> | formation <tracks> <leader> <n> | check <tracks>")
    tk.add_argument("action", choices=["import", "formation", "check"])
    tk.add_argument("src")
    tk.add_argument("arg", nargs="?")
    tk.add_argument("n", nargs="?", type=int, default=2)
    tk.add_argument("--scene")
    tk.add_argument("--every", type=float, default=0.25, help="seconds between keys when importing")
    tk.add_argument("--out")
    cm = sub.add_parser("camera", help="camera check: report <run> (share of frames each ship is inside the central 80%%)")
    cm.add_argument("action", choices=["report"])
    cm.add_argument("run")
    qa_ = sub.add_parser("qa", help="production gate: pre (scene numbers, before GPU) | post (rendered frames); exit 1 on a stop")
    qa_.add_argument("run")
    qa_.add_argument("--stage", choices=["pre", "post"], default="pre")
    bn = sub.add_parser("bench", help="benchmarks (camera framing, recompute correctness, speed); --check fails under the floors")
    bn.add_argument("--check", action="store_true")
    bn.add_argument("--out", default="bench_results.json")
    sc_ = sub.add_parser("schedule", help="production plan: who/where/how long for every task -> <run>/production_plan.json")
    sc_.add_argument("run")
    lo = sub.add_parser("look", help="G2: key moments, bars-and-circles guide PNGs and the AI Studio request per scene -> <run>/look/")
    lo.add_argument("run")
    lo.add_argument("--scene")
    lk = sub.add_parser("lock", help="approve the rough (trajectory + storyboard) so the style phase may run")
    lk.add_argument("run")
    lk.add_argument("--note", default="")
    rs = sub.add_parser("restyle", help="same locked rough, another look: restyle <run> <pack> -> sibling run <run>@<pack>")
    rs.add_argument("run")
    rs.add_argument("pack")
    rs.add_argument("--out")
    sy = sub.add_parser("style", help="style packs: list | add <pack.json>")
    sy.add_argument("action", choices=["list", "add"])
    sy.add_argument("file", nargs="?")
    m = sub.add_parser("merge", help="D: comp + edit only (same as run --only comp, then edit)")
    m.add_argument("run")
    s = sub.add_parser("status", help="show run_state.json")
    s.add_argument("run")
    bd = sub.add_parser("board", help="dashboard + claim/report API of a run (gates, resource lanes, tasks) on 127.0.0.1")
    bd.add_argument("run")
    bd.add_argument("--port", type=int, help="default harness.board.port (8766)")
    bd.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    tools, h = load_config(a.config)
    run = getattr(a, "run", None)
    import json as _j
    if a.cmd == "library":
        from . import workspace as W
        if a.action == "harvest":
            print(_j.dumps([i["id"] for i in W.harvest(a.arg)], ensure_ascii=False, indent=1))
        elif a.action == "profile":
            print(W.dumps())
        else:
            for it in W.search(a.arg if a.action == "search" else "", limit=200):
                print(f"{it['id']:40} uses {it['uses']:3} liked {it['liked']:2}  {', '.join(it['tags'])}")
        return 0
    if a.cmd == "key":
        from . import keys
        if a.action == "set":
            keys.set_interactive(a.name or "gemini")
            print(f"stored '{a.name or 'gemini'}' in the OS keychain")
        else:
            for n, w in keys.status().items():
                print(f"{n:10} {w}")
        return 0
    if a.cmd == "app":
        from .app_server import serve as app_serve
        app_serve(a.runs, a.port, not a.no_browser, a.config)
        return 0
    if a.cmd == "grant":
        from . import grants
        if a.service == "list" or not a.state:
            for g in grants.table():
                print(f"{g['service']:9} {'on ' if g['allowed'] else 'off'}  {g['label']}")
            return 0
        grants.set_allowed(a.service, a.state == "on")
        print(f"{a.service}: {a.state}")
        return 0
    if a.cmd == "runtimes":
        from . import runtimes
        if a.action == "release":
            print(_j.dumps(runtimes.release_all(), ensure_ascii=False, indent=1))
        else:
            print(_j.dumps({"open": runtimes.open_sessions(), "live": runtimes.colab_status()}, ensure_ascii=False, indent=1))
        return 0
    if a.cmd == "mounts":
        from .providers import table
        for m in table(h):
            print(f"{m['name']:16} {m['provider']:16} {','.join(m['can']):12} {m['status']}")
        return 0
    if a.cmd == "feedback":
        from . import feedback as F
        r = F.record(a.text, a.target)
        F.update_wiki(None)
        print(f"recorded: {r['polarity']} about {', '.join(r['aspects'])}")
        return 0
    if a.cmd == "wiki":
        from . import feedback as F
        from .workspace import home
        if a.action == "update":
            print(_j.dumps(F.update_wiki(h), ensure_ascii=False))
        elif a.action == "brief":
            print(F.director_brief() or "(no remarks yet)")
        else:
            p = os.path.join(home(), "wiki", "index.md")
            print(open(p, encoding="utf-8").read() if os.path.exists(p) else "(no wiki yet: python -m harness wiki update)")
        return 0
    if a.cmd == "glossary":
        from . import feedback as F
        if a.action == "add":
            F.teach(a.phrase, a.meaning)
        for k, e in F.glossary().items():
            print(f"{k}: {e['meaning']}")
        return 0
    if a.cmd == "ask":
        from .providers import CLIAgent, mounts
        m = mounts(h).get(a.mount)
        if not m and a.mount in CLIAgent.PRESETS:  # an installed AI CLI works without a config entry
            m = CLIAgent(a.mount, {"preset": a.mount}, h)
        if not m:
            print(f"no mount '{a.mount}' (python -m harness mounts)")
            return 1
        print(m.complete(a.text) or "(manual mount: paste this request into the web app yourself)")
        return 0
    if a.cmd == "nullclaw":
        from .nullclaw import mcp_entry, merge_config
        if a.write:
            print(merge_config())
        else:
            print(_j.dumps({"mcp_servers": {"sfcp": mcp_entry()}}, indent=2))
        return 0
    if a.cmd == "openclaw":
        from .openclaw_setup import format_result, run_openclaw_setup
        res = run_openclaw_setup(
            write=a.write,
            mcp_only=a.mcp_only,
            skill_only=a.skill_only,
            name=a.name,
            python_exe=a.python_exe,
            runs_dir=a.runs_dir,
            home_dir=a.home_dir,
            safe_mode=not a.no_safe_mode,
            no_local_compute=not a.allow_local_compute,
            no_probe=a.no_probe,
            acknowledge_policy_warning=a.acknowledge_install_policy_warning,
        )
        print(format_result(res))
        return 0 if (not a.write or res.get("ok")) else 1
    if a.cmd == "mcp":
        from .mcp_server import serve
        serve(a.config)
        return 0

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
        _, summ = run_jobs(run, h, tools, dry=a.dry_run, only=a.only, executor=a.executor, phase=a.phase)
        return 1 if summ["failed"] else 0
    if a.cmd == "tune":
        from . import tune as T
        if a.undo:
            r = T.undo(run, h)
        else:
            reply = open(a.reply, encoding="utf-8-sig").read() if a.reply else None
            r = T.tune(run, a.remark, h, reply)
        if r.get("manual"):
            print(f"Wrote {r['manual']}: paste it into your AI, save the answer, then: python -m harness tune {run} --reply <file>")
            return 0
        print(r.get("say", "undone"))
        print(f"redo {len(r['redo'])}: {', '.join(r['redo'])}\nkeep {len(r['keep'])}")
        if a.go:
            from .run import run_jobs
            return 1 if run_jobs(run, h, tools)[1]["failed"] else 0
        return 0
    if a.cmd == "tracks":
        from . import tracks as T
        tr = T.load(a.src)
        if a.action == "check":
            print(_j.dumps(T.min_distance(tr)[:10], ensure_ascii=False, indent=1))
        elif a.action == "formation":
            out = a.out or a.src
            T.save(out, T.formation(tr, a.arg, a.n))
            print(f"{a.n} followers of {a.arg} -> {out}")
        else:
            clip = load_json(a.arg)
            T.save(a.out or a.arg, T.import_into_clip(clip, tr, a.scene, a.every))
            print(f"{len(tr['objects'])} objects -> {a.out or a.arg}")
        return 0
    if a.cmd == "qa":
        from . import qa
        return qa.main([a.run, "--stage", a.stage])
    if a.cmd == "camera":
        from .camera import report
        plan_ = load_json(os.path.join(run, "scene_plan.json"))
        for sc in plan_["scenes"]:
            for r in report(load_json(os.path.join(run, sc["shotlist"]))):
                print(sc["id"], r["shot"], r["camera"], "inside80:", r["inside"], "size:", r["size"])
        return 0
    if a.cmd == "bench":
        from .bench import main as bench_main
        return bench_main(a.check, a.out)
    if a.cmd == "schedule":
        from .plan_data import summary, write
        print(summary(write(run)))
        return 0
    if a.cmd == "lock":
        from .styles import lock
        print(f"rough locked ({lock(run, a.note)}); the style phase can run: python -m harness run {run} --phase style")
        return 0
    if a.cmd == "restyle":
        from .styles import restyle
        out = restyle(run, a.pack, a.out)
        print(f"{out}: rough reused, only the '{a.pack}' look will render -> python -m harness run {out}")
        return 0
    if a.cmd == "style":
        from . import styles
        if a.action == "add":
            print(styles.add_pack(a.file)["id"])
        else:
            for k, p in styles.packs().items():
                print(f"{k:12} {p.get('source', ''):8} {p.get('name', '')}")
        return 0
    if a.cmd == "board":
        from .board_server import serve
        serve(run, h, a.port, not a.no_browser)
        return 0
    if a.cmd == "status":
        st = load_json(os.path.join(run, "run_state.json"))
        for jid, s in st["jobs"].items():
            print(f"{s.get('status', '?'):8} {s.get('executor', ''):8} {jid}  {s.get('note', '')[:100]}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
