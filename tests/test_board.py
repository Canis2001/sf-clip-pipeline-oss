"""harness.board: the locked run_state ledger, claim / heartbeat / report / gate, and its HTTP + MCP doors."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from harness import board  # noqa: E402
from harness.core import load_json, save_json  # noqa: E402

CFG = {"gates": ["idea", "motion", "look", "plan"], "board": {"lease_s": 600}}


def job(i, kind="render.beauty", needs=(), phase="style", outputs=None):
    return {"id": i, "kind": kind, "needs": list(needs), "phase": phase, "executor": "local", "args": {},
            "outputs": outputs if outputs is not None else [f"out/{i}.txt"]}


def task(i, kind="render.beauty", gate="render", resource="pc_gpu", depends=(), role="render_worker"):
    return {"id": i, "job": i, "kind": kind, "gate": gate, "scene": "S1", "title": i,
            "assign": {"resource": resource, "app": "blender", "model": "eevee", "api": {"type": "cli"},
                       "agent_role": role, "why": "test"},
            "io": {"inputs": [], "outputs": [{"path": f"out/{i}.txt", "coord": "none"}]},
            "estimate": {"seconds": 10, "basis": "default"}, "depends": list(depends)}


def make_run(n=6, plan=True, slots=8):
    d = tempfile.mkdtemp()
    ids = [f"render:S{k}" for k in range(n)]
    save_json(os.path.join(d, "jobs.json"), {"jobs": [job(i) for i in ids]})
    if plan:
        save_json(os.path.join(d, "production_plan.json"), {
            "version": 1, "run": "t", "goal": {}, "gates": {}, "coord_systems": {},
            "resources": {"pc_gpu": {"kind": "local_gpu", "slots": slots}},
            "tasks": [task(i) for i in ids], "schedule": {"makespan_s": 0, "critical_path": [], "lanes": {}},
            "totals": {}, "fingerprint": "x"})
    return d, ids


def lock_all(d):
    for g in ("idea", "motion", "look", "plan"):
        r = board.gate(d, g, "lock", "person")
        assert r["ok"], r


class Ledger(unittest.TestCase):
    def test_parallel_updates_lose_nothing(self):
        d, _ = make_run(1)

        def bump(k):
            for _ in range(15):
                board.update(d, lambda st: st.setdefault("n", {}).__setitem__(k, st["n"].get(k, 0) + 1))
        th = [threading.Thread(target=bump, args=(f"t{k}",)) for k in range(6)]
        [t.start() for t in th]
        [t.join() for t in th]
        st = board.load_state(d)
        self.assertEqual(sorted(st["n"].values()), [15] * 6)
        self.assertFalse(os.path.exists(os.path.join(d, board.LOCK)))

    def test_stale_lock_is_broken(self):
        d, _ = make_run(1)
        p = os.path.join(d, board.LOCK)
        open(p, "w").write("dead")
        old = time.time() - board.STALE_S - 5
        os.utime(p, (old, old))
        board.update(d, lambda st: st.__setitem__("ok", 1))
        self.assertEqual(board.load_state(d)["ok"], 1)

    def test_existing_keys_kept_and_fields_added(self):
        d, ids = make_run(1)
        save_json(os.path.join(d, "run_state.json"), {"jobs": {ids[0]: {"status": "done", "note": "n", "executor": "local",
                                                                          "started": "2026-01-01T00:00:00", "log": "L"}}})
        board.update(d, lambda st: None)
        e = load_json(os.path.join(d, "run_state.json"))["jobs"][ids[0]]
        for k in ("status", "note", "executor", "started", "log", "owner", "lease_until", "attempts", "actual_seconds", "evidence"):
            self.assertIn(k, e)
        self.assertEqual((e["status"], e["log"]), ("done", "L"))


class Claim(unittest.TestCase):
    def test_two_claims_never_get_the_same_task(self):
        d, ids = make_run(6)
        lock_all(d)
        got, errs = [], []

        def worker(k):
            try:
                for _ in range(3):
                    r = board.claim(d, f"agent{k}", "render_worker", ["pc_gpu"], [], CFG)
                    if r["task"]:
                        got.append(r["task"]["id"])
            except Exception as e:  # noqa: BLE001
                errs.append(e)
        th = [threading.Thread(target=worker, args=(k,)) for k in range(8)]
        [t.start() for t in th]
        [t.join() for t in th]
        self.assertEqual(errs, [])
        self.assertEqual(len(got), len(set(got)), got)
        self.assertEqual(sorted(got), sorted(ids))
        st = board.load_state(d)["jobs"]
        self.assertTrue(all(st[i]["status"] == "claimed" and st[i]["owner"] for i in ids))

    def test_claims_from_separate_processes_are_exclusive(self):  # threads share one in-process lock; this hits the file lock
        import subprocess
        d, ids = make_run(9, slots=20)
        lock_all(d)
        root = os.path.join(os.path.dirname(__file__), "..")
        code = ("import sys,json;sys.path.insert(0,sys.argv[1]);from harness import board;"
                "cfg=json.loads(sys.argv[3]);print(json.dumps([(board.claim(sys.argv[2],sys.argv[4],None,[],[],cfg)['task'] or {}).get('id') "
                "for _ in range(4)]))")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        ps = [subprocess.Popen([sys.executable, "-c", code, root, d, json.dumps(CFG), f"p{k}"], stdout=subprocess.PIPE,
                               creationflags=flags) for k in range(3)]
        got = [i for p in ps for i in json.loads(p.communicate(timeout=120)[0]) if i]
        self.assertEqual(sorted(got), sorted(ids))

    def test_slots_limit_claims(self):
        d, _ = make_run(4, slots=2)
        lock_all(d)
        got = [board.claim(d, f"a{k}", None, ["pc_gpu"], [], CFG)["task"] for k in range(4)]
        self.assertEqual(sum(1 for t in got if t), 2)

    def test_gates_hold_render_back(self):
        d, _ = make_run(2)
        r = board.claim(d, "a", None, [], [], CFG)
        self.assertIsNone(r["task"])
        board.gate(d, "idea", "lock", "person")
        board.gate(d, "motion", "lock", "person")
        board.gate(d, "look", "lock", "person")
        self.assertIsNone(board.claim(d, "a", None, [], [], CFG)["task"])
        board.gate(d, "plan", "lock", "person")
        self.assertIsNotNone(board.claim(d, "a", None, [], [], CFG)["task"])

    def test_deps_first(self):
        d, _ = make_run(0)
        p = load_json(os.path.join(d, "production_plan.json"))
        p["tasks"] = [task("a"), task("b", depends=["a", "gate.plan"])]
        save_json(os.path.join(d, "production_plan.json"), p)
        lock_all(d)
        self.assertEqual(board.claim(d, "x", None, [], [], CFG)["task"]["id"], "a")
        self.assertIsNone(board.claim(d, "y", None, [], [], CFG)["task"])
        os.makedirs(os.path.join(d, "out"))
        open(os.path.join(d, "out", "a.txt"), "w").write("x")
        self.assertTrue(board.report(d, "a", "x", "done", ["out/a.txt"], 3, "", CFG)["ok"])
        self.assertEqual(board.claim(d, "y", None, [], [], CFG)["task"]["id"], "b")

    def test_fallback_without_plan_uses_jobs(self):
        d, ids = make_run(2, plan=False)
        self.assertIsNone(board.claim(d, "a", None, ["pc_gpu"], [], CFG)["task"])  # style jobs wait for G1
        board.gate(d, "motion", "lock", "person")
        r = board.claim(d, "a", None, ["pc_gpu"], ["render"], CFG)
        self.assertIn(r["task"]["id"], ids)
        self.assertEqual(r["task"]["resource"], "any")


class Report(unittest.TestCase):
    def test_done_rejected_when_outputs_missing(self):
        d, ids = make_run(1)
        lock_all(d)
        t = board.claim(d, "a", None, [], [], CFG)["task"]["id"]
        r = board.report(d, t, "a", "done", [], 5, "", CFG)
        self.assertFalse(r["ok"])
        e = board.load_state(d)["jobs"][t]
        self.assertEqual(e["status"], "failed")
        self.assertTrue(e["note"].startswith("missing outputs"))
        os.makedirs(os.path.join(d, "out"))
        open(os.path.join(d, "out", f"{t}.txt"), "w").write("x")
        r = board.report(d, t, "person", "done", ["out/x.txt"], 5, "", CFG)
        self.assertTrue(r["ok"], r)
        e = board.load_state(d)["jobs"][t]
        self.assertEqual((e["status"], e["actual_seconds"], e["evidence"]), ("done", 5, ["out/x.txt"]))
        self.assertTrue(e.get("fp"))  # harness run will see it as fresh

    def test_report_by_someone_else_is_refused(self):
        d, _ = make_run(1)
        lock_all(d)
        t = board.claim(d, "a", None, [], [], CFG)["task"]["id"]
        self.assertFalse(board.report(d, t, "b", "failed", [], None, "x", CFG)["ok"])


class Gate(unittest.TestCase):
    def test_gate_rejects_subagent(self):
        d, _ = make_run(1)
        for by in ("subagent", "render_worker", "", "claude"):
            r = board.gate(d, "look", "lock", by)
            self.assertFalse(r["ok"], by)
        self.assertFalse(board.gate(d, "look", "lock", "claude-on-behalf", "  ")["ok"])
        self.assertFalse(os.path.exists(os.path.join(d, "gates", "look.json")))
        self.assertEqual(board.gates(d, CFG)["look"]["status"], "open")

    def test_gate_records_who_when_digest(self):
        d, _ = make_run(1)
        save_json(os.path.join(d, "clip.json"), {"title": "t"})
        r = board.gate(d, "idea", "lock", "claude-on-behalf", "これでOK")
        self.assertTrue(r["ok"])
        rec = load_json(os.path.join(d, "gates", "idea.json"))
        self.assertEqual((rec["status"], rec["by"], rec["quote"], rec["deliverables"]), ("locked", "claude-on-behalf", "これでOK", ["clip.json"]))
        self.assertTrue(rec["digest"] and rec["at"])
        board.gate(d, "idea", "reopen", "person", reason="cast changed")
        self.assertEqual(board.gates(d, CFG)["idea"]["status"], "reopened")
        self.assertEqual(len(load_json(os.path.join(d, "gates", "idea.json"))["history"]), 2)


class Lease(unittest.TestCase):
    def test_lease_expiry_returns_to_ready(self):
        d, _ = make_run(1)
        lock_all(d)
        for n in range(1, board.MAX_ATTEMPTS + 1):
            r = board.claim(d, f"a{n}", None, [], [], CFG)
            t = r["task"]["id"]
            self.assertTrue(board.heartbeat(d, t, f"a{n}", CFG)["ok"])
            board.update(d, lambda st: st["jobs"][t].__setitem__("lease_until", time.time() - 1))  # time passes
            self.assertFalse(board.heartbeat(d, t, f"a{n}", CFG)["ok"])  # the lease is gone
            e = board.load_state(d)["jobs"][t]
            self.assertEqual(e["attempts"], n)
            self.assertIsNone(e["owner"])
            if n < board.MAX_ATTEMPTS:
                self.assertEqual(e["status"], "ready")
            else:
                self.assertEqual(e["status"], "needs_person")
                self.assertIsNone(board.claim(d, "z", None, [], [], CFG)["task"])

    def test_view_state_expires_too(self):
        d, _ = make_run(1)
        lock_all(d)
        t = board.claim(d, "a", None, [], [], CFG)["task"]["id"]
        board.update(d, lambda st: st["jobs"][t].__setitem__("lease_until", time.time() - 1))
        v = board.view_state(d, CFG)
        self.assertEqual(next(x for x in v["tasks"] if x["id"] == t)["status"], "ready")


class Http(unittest.TestCase):
    def test_server_api(self):
        from harness import board_server
        d, ids = make_run(2)
        srv = board_server.make_server(d, CFG, 0)
        port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        base = f"http://127.0.0.1:{port}"

        def post(path, body):
            req = urllib.request.Request(base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read())
        try:
            self.assertEqual(srv.server_address[0], "127.0.0.1")
            with urllib.request.urlopen(base + "/", timeout=10) as r:
                self.assertIn(b"<html", r.read()[:400].lower())
            with urllib.request.urlopen(base + "/api/plan", timeout=10) as r:
                self.assertEqual(len(json.loads(r.read())["tasks"]), 2)
            code, r = post("/api/gate", {"gate": "plan", "action": "lock", "by": "subagent"})
            self.assertEqual(code, 403)
            for g in ("idea", "motion", "look", "plan"):
                self.assertEqual(post("/api/gate", {"gate": g, "action": "lock", "by": "person"})[0], 200)
            code, r = post("/api/claim", {"agent": "w1", "role": "render_worker", "resources": ["pc_gpu"]})
            self.assertEqual(code, 200)
            t = r["task"]["id"]
            self.assertEqual(post("/api/heartbeat", {"task": t, "agent": "w1"})[0], 200)
            code, r = post("/api/report", {"task": t, "agent": "w1", "status": "done"})
            self.assertEqual((code, r["status"]), (422, "failed"))
            with urllib.request.urlopen(base + "/api/state", timeout=10) as r:
                st = json.loads(r.read())
            self.assertEqual(st["gates"]["plan"]["status"], "locked")
            self.assertEqual(next(x for x in st["tasks"] if x["id"] == t)["status"], "failed")
            code, _ = post("/api/replan", {})
            self.assertIn(code, (200, 501, 500))
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(base + "/files/../jobs.json", timeout=10)
        finally:
            srv.shutdown()
            srv.server_close()


class Mcp(unittest.TestCase):
    def test_board_tools(self):
        from harness import mcp_server
        names = {t[0] for t in mcp_server.TOOLS}
        for n in ("plan_show", "task_claim", "task_heartbeat", "task_report", "gate_status", "gate_lock", "replan"):
            self.assertIn(n, names)
        d, _ = make_run(1)
        r = mcp_server.call("gate_lock", {"run": d, "gate": "idea", "by": "subagent"})
        self.assertFalse(r["ok"])
        r = mcp_server.call("gate_lock", {"run": d, "gate": "idea", "by": "claude-on-behalf", "quote": "OK"})
        self.assertTrue(r["ok"])
        self.assertEqual(mcp_server.call("gate_status", {"run": d})["idea"]["status"], "locked")
        self.assertEqual(len(mcp_server.call("plan_show", {"run": d})["tasks"]), 1)


if __name__ == "__main__":
    unittest.main()
