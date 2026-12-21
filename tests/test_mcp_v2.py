"""Unit tests for SFCP MCP Server v2, OpenClaw autonomy loop, and NullClaw integration."""
import io
import json
import os
import sys
import tempfile
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from harness import core, mcp_server, nullclaw  # noqa: E402

V1_TOOL_NAMES = {
    "taste_brief", "library_search", "feedback_record",
    "explore_start", "explore_pick", "explore_add_variants", "explore_finalize",
    "decompose", "run_jobs", "status", "mounts", "storyboard", "tune", "lock_rough",
    "video_study", "video_frames", "video_track", "features_write",
    "restyle", "finish_set", "result", "video_generate", "permissions", "runtimes",
    "open_sfcp_file",
}

V2_TOOL_NAMES = {
    "orchestrator_state", "orchestrator_gate_lock", "orchestrator_transition",
    "scene_table_validate", "camera_trajectory", "prerender_check",
    "style_bible_read", "style_bible_append", "critic_review_record",
    "slots_status", "job_submit_async", "job_poll",
    "openclaw_next_task", "openclaw_heartbeat", "openclaw_deliver", "openclaw_report_blocker",
    "director_brief_start",
}


def _rpc(method, params=None, mid=1):
    msg = {"jsonrpc": "2.0", "id": mid, "method": method}
    if params is not None:
        msg["params"] = params
    return mcp_server.handle(msg, os.path.join(tempfile.gettempdir(), "sfcp-no-such-config.json"))


def _call_tool(name, args, mid=1):
    r = _rpc("tools/call", {"name": name, "arguments": args}, mid=mid)
    res = r["result"]
    data = None
    if res["content"] and res["content"][0]["type"] == "text":
        txt = res["content"][0]["text"]
        try:
            data = json.loads(txt)
        except ValueError:
            data = txt
    return res["isError"], data


class McpV2DiscoveryAndCompat(unittest.TestCase):
    def test_initialize_tools_and_resources(self):
        init = _rpc("initialize", {"protocolVersion": "2025-06-18"})
        self.assertEqual(init["result"]["serverInfo"]["name"], "sfcp-harness")
        self.assertEqual(init["result"]["serverInfo"]["version"], "0.2.0")

        tl_resp = _rpc("tools/list")
        tools = {t["name"]: t for t in tl_resp["result"]["tools"]}
        self.assertTrue(V1_TOOL_NAMES.issubset(tools.keys()), V1_TOOL_NAMES - set(tools.keys()))
        self.assertTrue(V2_TOOL_NAMES.issubset(tools.keys()), V2_TOOL_NAMES - set(tools.keys()))

        # Preserve v1 UI metadata intact
        self.assertEqual(tools["storyboard"]["_meta"]["ui"]["resourceUri"], mcp_server.VIEWER_URI)
        ep = tools["open_sfcp_file"]["_meta"]["com.google.antigravity/ui"]["entrypoints"][0]
        self.assertEqual(ep["type"], "file")
        self.assertEqual(ep["extensions"], [".sfclip", ".sfshot"])

        # Resources include viewer + v2 schemas
        res_list = _rpc("resources/list")["result"]["resources"]
        uris = {r["uri"] for r in res_list}
        self.assertIn(mcp_server.VIEWER_URI, uris)
        self.assertIn("sfcp://schema/shots_v2", uris)
        self.assertIn("sfcp://schema/review_p1_p3", uris)
        self.assertIn("sfcp://schema/orchestrator_state", uris)

        rd = _rpc("resources/read", {"uri": "sfcp://schema/shots_v2"})
        schema_doc = json.loads(rd["result"]["contents"][0]["text"])
        self.assertEqual(rd["result"]["contents"][0]["mimeType"], "application/json")
        self.assertIn("properties", schema_doc)

        bad = _rpc("resources/read", {"uri": "sfcp://schema/does_not_exist"})
        self.assertEqual(bad["error"]["code"], -32002)

    def test_stdio_serve_roundtrip(self):
        lines = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "ping"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "slots_status", "arguments": {}}},
        ]
        out = io.StringIO()
        mcp_server.serve(os.path.join(tempfile.gettempdir(), "none.json"),
                         io.StringIO("\n".join(json.dumps(x) for x in lines)), out)
        res = [json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual([r["id"] for r in res], [1, 2, 3])
        self.assertFalse(res[2]["result"]["isError"])

    def test_required_schema_validation(self):
        err, data = _call_tool("orchestrator_gate_lock", {"run": "/tmp/x", "gate": "G0_idea"})
        self.assertTrue(err)
        self.assertIn("missing required arguments", data)

        err2, data2 = _call_tool("job_poll", {"job_id": "../evil"})
        self.assertTrue(err2)
        self.assertIn("invalid job_id", data2)


class HumanGatesAndOrchestrator(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="sfcp_mcp_v2_")

    def test_human_only_gate_enforcement(self):
        # Non-human caller must be rejected BEFORE creating state file
        for bad_role in ("agent", "openclaw", "critic", "worker"):
            err, msg = _call_tool("orchestrator_gate_lock", {
                "run": self.d, "gate": "G0_idea", "caller_type": bad_role, "locked_by": bad_role
            })
            self.assertTrue(err, f"{bad_role} should be denied")
            self.assertIn("GateLockError", msg)
        self.assertFalse(os.path.exists(os.path.join(self.d, "orchestrator_state.json")))

        # human-via-assistant without quote must be rejected
        err, msg = _call_tool("orchestrator_gate_lock", {
            "run": self.d, "gate": "G0_idea", "caller_type": "human-via-assistant", "locked_by": "assistant"
        })
        self.assertTrue(err)
        self.assertIn("quote", msg.lower())

        # human succeeds
        err, data = _call_tool("orchestrator_gate_lock", {
            "run": self.d, "gate": "G0_idea", "caller_type": "human", "locked_by": "haruka"
        })
        self.assertFalse(err, data)
        self.assertEqual(data["record"]["status"], "locked")
        self.assertEqual(data["stage"], "G1_motion")

        # Cannot bypass unlocked G1..G3 to RENDER
        err, msg = _call_tool("orchestrator_transition", {
            "run": self.d, "target_stage": "RENDER", "caller_type": "openclaw"
        })
        self.assertTrue(err)
        self.assertIn("GateLockError", msg)

        # Lock remaining prerequisite gates with human-via-assistant + quote
        for g in ("G1_motion", "G2_look", "G3_plan"):
            err, data = _call_tool("orchestrator_gate_lock", {
                "run": self.d, "gate": g, "caller_type": "human-via-assistant",
                "locked_by": "assistant", "quote": f"GO for {g}"
            })
            self.assertFalse(err, data)

        # All prereq gates locked -> advances cleanly (to G4_delivery since no render tasks)
        err, data = _call_tool("orchestrator_transition", {"run": self.d, "target_stage": "G4_delivery"})
        self.assertFalse(err, data)
        self.assertEqual(data["stage"], "G4_delivery")


class SceneChecksStyleAndCritic(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="sfcp_mcp_v2_scene_")

    def test_scene_camera_and_prerender_checks(self):
        moves = [
            {"move": "static_hold", "t": [0.0, 0.5]},
            {"move": "dolly", "t": [0.5, 1.5], "start": [0, -100, 10], "end": [0, -80, 10], "ease": "in_out"},
        ]
        err, traj = _call_tool("camera_trajectory", {"moves": moves, "fps": 12})
        self.assertFalse(err, traj)
        self.assertGreater(traj["frames"], 10)
        self.assertIn("velocity_check", traj)

        shot = {
            "id": "S01",
            "t0": 0.0,
            "t1": 1.5,
            "subject": "yellow",
            "camera_moves": moves,
            "composition": {"subject_anchor": "upper_right_third", "max_anchor_dist": 0.35},
            "ships": [
                {"name": "yellow", "asset": "yellow_ship.blend", "keys": [[0.0, 0.65, 0.38, 0.25, 0.0, 1.0, 0.0], [1.5, 0.66, 0.36, 0.28, 0.1, 0.99, 0.0]]},
            ],
        }
        err, pr = _call_tool("prerender_check", {
            "shot": shot, "fps": 12, "speckle_metrics": {"total_pixels": 1000, "hot_pixels": 3}
        })
        self.assertFalse(err, pr)
        self.assertTrue(pr["passed"])
        self.assertTrue(pr["speckle"]["passed"])

        err, pr_bad = _call_tool("prerender_check", {
            "shot": shot, "fps": 12, "speckle_metrics": [0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.99]
        })
        self.assertFalse(err, pr_bad)
        self.assertFalse(pr_bad["passed"])
        self.assertFalse(pr_bad["speckle"]["passed"])

        doc = {"version": 2, "units": "m", "up_axis": "+Z", "bow_axis": "+Y", "fps": 24, "res": [1280, 720], "shots": [shot]}
        err, val = _call_tool("scene_table_validate", {"scene_table": doc})
        self.assertFalse(err, val)
        self.assertTrue(val["ok"], val)

    def test_style_bible_and_critic_review(self):
        err, sb0 = _call_tool("style_bible_read", {"run": self.d})
        self.assertFalse(err)
        self.assertFalse(sb0["exists"])

        err, sb1 = _call_tool("style_bible_append", {
            "run": self.d, "decision": "GO", "reason": "Strong rim contrast", "shot_id": "S01", "tags": ["lighting"]
        })
        self.assertFalse(err, sb1)
        err, sb2 = _call_tool("style_bible_read", {"run": self.d})
        self.assertTrue(sb2["exists"])
        self.assertIn("Strong rim contrast", sb2["content"])

        # Same critic and generator context must be rejected
        err, msg = _call_tool("critic_review_record", {
            "run": self.d, "shot_id": "S01", "round": 1,
            "critic_context_id": "same_ctx", "generator_context_id": "same_ctx",
            "pairwise": {"winner": "A", "reasons": ["clear"], "P1": "fix bow"},
        })
        self.assertTrue(err)
        self.assertIn("critic_context_id", msg)

        # Initialize orchestrator state and record separate-context review
        _call_tool("orchestrator_state", {"run": self.d, "init_if_missing": True, "tasks": []})
        err, rev = _call_tool("critic_review_record", {
            "run": self.d, "shot_id": "S01", "round": 1,
            "critic_context_id": "critic_1", "generator_context_id": "gen_1",
            "pairwise": {"winner": "B", "reasons": ["better silhouette"], "P1": "lift planet rim"},
            "schedule": True,
        })
        self.assertFalse(err, rev)
        self.assertTrue(os.path.exists(rev["review_path"]))
        self.assertEqual(rev["scheduled"]["action"], "RETRY_P1")
        self.assertEqual(rev["scheduled"]["p1_count"], 1)


class OpenClawAutonomyCycle(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="sfcp_mcp_v2_oc_")

    def test_claim_heartbeat_deliver_and_blocker_circuit_breaker(self):
        tasks = [
            {"id": "T1", "kind": "shot.layout", "gate": "G0_idea"},
            {"id": "T2", "kind": "shot.look", "gate": "G0_idea"},
        ]
        err, st = _call_tool("orchestrator_state", {"run": self.d, "init_if_missing": True, "tasks": tasks})
        self.assertFalse(err, st)

        # Claim T1
        err, c1 = _call_tool("openclaw_next_task", {"run": self.d, "worker_id": "openclaw-1"})
        self.assertFalse(err, c1)
        self.assertEqual(c1["task"]["id"], "T1")
        self.assertIn("rules", c1)

        # Heartbeat T1
        err, hb = _call_tool("openclaw_heartbeat", {"run": self.d, "task_id": "T1", "worker_id": "openclaw-1", "note": "50%"})
        self.assertFalse(err, hb)
        self.assertEqual(hb["status"], "running")

        # Deliver T1 with real artifact file -> REPORT.md created
        art = os.path.join(self.d, "preview.png")
        with open(art, "wb") as f:
            f.write(b"fake")
        err, dlv = _call_tool("openclaw_deliver", {
            "run": self.d, "task_id": "T1", "worker_id": "openclaw-1",
            "summary": "Layout done", "artifacts": [art], "backup_blend": os.path.join(self.d, "s01_v001.blend"),
            "checks_result": {"passed": True}, "actual_seconds": 12.5,
        })
        self.assertFalse(err, dlv)
        self.assertEqual(dlv["status"], "done")
        self.assertTrue(os.path.exists(dlv["report_path"]))
        self.assertIn("Layout done", open(dlv["report_path"], encoding="utf-8").read())

        # Claim T2, hit same error twice -> circuit breaker trips + BLOCKERS.md written
        err, c2 = _call_tool("openclaw_next_task", {"run": self.d, "worker_id": "openclaw-1"})
        self.assertFalse(err, c2)
        self.assertEqual(c2["task"]["id"], "T2")

        err, b1 = _call_tool("openclaw_report_blocker", {
            "run": self.d, "task_id": "T2", "worker_id": "openclaw-1",
            "reason": "Python KeyError on material", "error": "KeyError: 'accent_mat' at line 42",
        })
        self.assertFalse(err, b1)
        self.assertFalse(b1["breaker_tripped"])
        self.assertEqual(b1["status"], "ready")

        err, b2 = _call_tool("openclaw_report_blocker", {
            "run": self.d, "task_id": "T2", "worker_id": "openclaw-1",
            "reason": "Repeated Python KeyError on material", "error": "KeyError: 'accent_mat' at line 99",
        })
        self.assertFalse(err, b2)
        self.assertTrue(b2["breaker_tripped"])
        self.assertEqual(b2["status"], "needs_person")
        self.assertEqual(b2["stage"], "HALTED")
        self.assertTrue(os.path.exists(b2["blockers_path"]))
        self.assertIn("Circuit Breaker Tripped: True", open(b2["blockers_path"], encoding="utf-8").read())

    def test_deliver_checks_declared_outputs_and_slot_arbitration(self):
        # Isolate SFCP_HOME so test locks never touch the user's real ~/.sfcp/slots/
        prev_home = os.environ.get("SFCP_HOME")
        os.environ["SFCP_HOME"] = tempfile.mkdtemp(prefix="sfcp_home_slot_")
        try:
            tasks = [
                {"id": "G1", "kind": "render.beauty", "gate": "G0_idea", "resource": "pc_gpu", "outputs": ["must_exist.png"]},
                {"id": "G2", "kind": "render.beauty", "gate": "G0_idea", "resource": "pc_gpu", "outputs": ["g2.png"]},
            ]
            err, _ = _call_tool("orchestrator_state", {"run": self.d, "init_if_missing": True, "tasks": tasks})
            self.assertFalse(err)

            # First pc_gpu claim acquires the single slot
            err, c1 = _call_tool("openclaw_next_task", {"run": self.d, "worker_id": "w1"})
            self.assertFalse(err, c1)
            self.assertEqual(c1["task"]["id"], "G1")
            self.assertIsNotNone(c1["task"]["slot_handle"])

            # Second pc_gpu claim must see slot busy and return None
            err, c2 = _call_tool("openclaw_next_task", {"run": self.d, "worker_id": "w2"})
            self.assertFalse(err, c2)
            self.assertIsNone(c2["task"])

            # Delivering G1 without creating declared must_exist.png MUST fail
            err, msg = _call_tool("openclaw_deliver", {
                "run": self.d, "task_id": "G1", "worker_id": "w1", "summary": "forgot output"
            })
            self.assertTrue(err)
            self.assertIn("missing outputs", msg.lower())

            # Create declared output -> deliver succeeds and releases slot
            with open(os.path.join(self.d, "must_exist.png"), "wb") as f:
                f.write(b"ok")
            err, dlv = _call_tool("openclaw_deliver", {
                "run": self.d, "task_id": "G1", "worker_id": "w1", "summary": "output ready"
            })
            self.assertFalse(err, dlv)
            self.assertEqual(dlv["status"], "done")

            # Now slot is free -> w2 can claim G2
            err, c3 = _call_tool("openclaw_next_task", {"run": self.d, "worker_id": "w2"})
            self.assertFalse(err, c3)
            self.assertEqual(c3["task"]["id"], "G2")
        finally:
            if prev_home is None:
                os.environ.pop("SFCP_HOME", None)
            else:
                os.environ["SFCP_HOME"] = prev_home

    def test_prerender_derives_aspect_from_scene_res(self):
        doc = {
            "version": 2, "units": "m", "up_axis": "+Z", "bow_axis": "+Y", "fps": 24,
            "res": [1280, 544],
            "shots": [{
                "id": "S21", "t0": 0.0, "t1": 1.0, "subject": "yellow",
                "ships": [{"name": "yellow", "asset": "y.blend", "keys": [[0.0, 0.5, 0.5, 0.3, 0.0, 1.0, 0.0]]}],
            }],
        }
        err, pr = _call_tool("prerender_check", {"scene_table": doc})
        self.assertFalse(err, pr)
        self.assertAlmostEqual(pr["aspect"], 1280 / 544, places=3)


class AsyncJobsSafeModeAndNullClaw(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="sfcp_mcp_v2_async_")

    def test_async_job_submit_and_poll(self):
        core.save_json(os.path.join(self.d, "jobs.json"), {
            "jobs": [{"id": "j1", "kind": "asset.base", "phase": "rough", "needs": [], "args": {}, "outputs": ["work/base.blend"]}]
        })
        err, sub = _call_tool("job_submit_async", {"run": self.d, "dry_run": True})
        self.assertFalse(err, sub)
        self.assertTrue(sub["job_id"].startswith("job_"))
        self.assertEqual(sub["status"], "queued")

        state = None
        for _ in range(50):
            err, pol = _call_tool("job_poll", {"job_id": sub["job_id"], "run": self.d})
            self.assertFalse(err, pol)
            if pol["status"] in ("done", "failed"):
                state = pol
                break
            time.sleep(0.05)
        self.assertIsNotNone(state)
        self.assertEqual(state["status"], "done")
        self.assertIn("elapsed_s", state)

    def test_safe_mode_blocks_outside_paths_and_redacts_secrets(self):
        allowed = tempfile.mkdtemp(prefix="sfcp_safe_ok_")
        outside = tempfile.mkdtemp(prefix="sfcp_safe_no_")
        prev_sm = os.environ.get("SFCP_SAFE_MODE")
        prev_rt = os.environ.get("SFCP_ALLOWED_ROOTS")
        os.environ["SFCP_SAFE_MODE"] = "1"
        os.environ["SFCP_ALLOWED_ROOTS"] = allowed
        try:
            err, msg = _call_tool("style_bible_read", {"run": outside})
            self.assertTrue(err)
            self.assertIn("SAFE_MODE", msg)

            err, msg2 = _call_tool("style_bible_read", {"run": os.path.join(allowed, "..", os.path.basename(outside))})
            self.assertTrue(err)
            self.assertIn("SAFE_MODE", msg2)

            err, ok = _call_tool("style_bible_read", {"run": allowed})
            self.assertFalse(err, ok)

            err, ap = _call_tool("style_bible_append", {
                "run": allowed,
                "decision": "NOTE",
                "reason": "bad leak " + ("Bear" + "er ") + "abcdef1234567890 api_key=" + ("sk" + "-") + "1234567890abcdef",
            })
            self.assertFalse(err, ap)
            self.assertNotIn("abcdef1234567890", ap["appended"])
            self.assertIn("[REDACTED]", ap["appended"])
        finally:
            if prev_sm is None:
                os.environ.pop("SFCP_SAFE_MODE", None)
            else:
                os.environ["SFCP_SAFE_MODE"] = prev_sm
            if prev_rt is None:
                os.environ.pop("SFCP_ALLOWED_ROOTS", None)
            else:
                os.environ["SFCP_ALLOWED_ROOTS"] = prev_rt

    def test_nullclaw_v2_entry_and_guidance(self):
        entry = nullclaw.mcp_entry(safe_mode=True, allowed_roots=["D:\\work"])
        self.assertEqual(entry["args"], ["-m", "harness", "mcp"])
        self.assertEqual(entry["env"]["SFCP_SAFE_MODE"], "1")
        self.assertIn("openclaw_next_task", nullclaw.autonomy_guidance())

        cfg_path = os.path.join(self.d, "config.json")
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump({"models": {"providers": {"x": {"api_key": "keep-me"}}}}, f)
        nullclaw.merge_config(cfg_path, safe_mode=True)
        merged = core.load_json(cfg_path)
        self.assertEqual(merged["models"]["providers"]["x"]["api_key"], "keep-me")
        self.assertEqual(merged["mcp_servers"]["sfcp"]["env"]["SFCP_SAFE_MODE"], "1")
        self.assertTrue(os.path.exists(cfg_path + ".bak"))

    def test_director_brief_start_with_runs_dir_and_safe_mode(self):
        runs_root = tempfile.mkdtemp(prefix="sfcp_runs_")
        prev_runs = os.environ.get("SFCP_RUNS_DIR")
        prev_sm = os.environ.get("SFCP_SAFE_MODE")
        prev_rt = os.environ.get("SFCP_ALLOWED_ROOTS")
        os.environ["SFCP_RUNS_DIR"] = runs_root
        os.environ["SFCP_SAFE_MODE"] = "1"
        os.environ["SFCP_ALLOWED_ROOTS"] = runs_root
        try:
            err, res = _call_tool("director_brief_start", {
                "run": "demo_brief_01",
                "prompt": "惑星上空で2隻の宇宙艦がすれ違う15秒のアニメ調クリップ",
                "title": "Orbit Pass",
                "style": "anime",
                "fps": 24,
                "res": "1280x544",
                "duration_s": 15,
            })
            self.assertFalse(err, res)
            run_dir = os.path.join(runs_root, "demo_brief_01")
            self.assertEqual(os.path.realpath(res["run"]), os.path.realpath(run_dir))
            self.assertTrue(os.path.exists(res["brief_path"]))
            self.assertTrue(os.path.exists(res["style_bible_path"]))
            self.assertTrue(os.path.exists(res["orchestrator_state_path"]))
            self.assertEqual(res["stage"], "G0_idea")
            with open(res["brief_path"], encoding="utf-8") as f:
                brief_txt = f.read()
            self.assertIn("Orbit Pass", brief_txt)
            self.assertIn("1280x544", brief_txt)
            self.assertIn("duration_s: 15", brief_txt)
            self.assertGreaterEqual(len(res["next_steps"]), 3)
            # Traversal outside SFCP_RUNS_DIR must be blocked by SAFE_MODE
            err2, msg2 = _call_tool("director_brief_start", {"run": "../escape_attempt", "prompt": "nope"})
            self.assertTrue(err2)
            self.assertIn("SAFE_MODE", msg2)
        finally:
            for k, v in (("SFCP_RUNS_DIR", prev_runs), ("SFCP_SAFE_MODE", prev_sm), ("SFCP_ALLOWED_ROOTS", prev_rt)):
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_openclaw_setup_builders_zero_secrets(self):
        from harness import openclaw_setup
        argv = openclaw_setup.build_mcp_add_argv(
            name="sfcp",
            python_exe=sys.executable,
            repo="D:\\work\\sfcp",
            runs_dir="D:\\work\\runs",
            home_dir="D:\\work\\home",
            safe_mode=True,
            openclaw_exe="openclaw",
        )
        self.assertEqual(argv[:4], ["openclaw", "mcp", "add", "sfcp"])
        self.assertIn("SFCP_SAFE_MODE=1", argv)
        self.assertIn("SFCP_RUNS_DIR=D:\\work\\runs", argv)
        self.assertIn("SFCP_HOME=D:\\work\\home", argv)
        joined = " ".join(argv).lower()
        self.assertNotIn("api_key", joined)
        self.assertNotIn("token=", joined)

        sargv = openclaw_setup.build_skill_install_argv(repo="D:\\work\\sfcp", openclaw_exe="openclaw")
        self.assertEqual(sargv[:3], ["openclaw", "skills", "install"])
        self.assertIn("sf-clip-director", sargv)
        dry = openclaw_setup.run_openclaw_setup(write=False, python_exe=sys.executable, runs_dir="D:\\work\\runs")
        self.assertEqual(dry["mode"], "dry_run")
        self.assertEqual(len(dry["commands"]), 2)


if __name__ == "__main__":
    unittest.main()
