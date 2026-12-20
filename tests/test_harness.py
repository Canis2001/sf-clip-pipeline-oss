"""Harness tests: no Blender, no GPU, no network. Run: python -m unittest discover tests"""
import copy
import http.server
import glob
import json
import math
import os
import shutil
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SFCP_HOME"] = tempfile.mkdtemp(prefix="sfcp_home_")  # never touch the real ~/.sfcp in tests
os.environ.pop("GEMINI_API_KEY", None)
from harness import core, decompose, executors, explore, plan, refs, run  # noqa: E402

REPO = core.REPO
DEMO = os.path.join(REPO, "examples", "harness_demo", "clip.json")
HAVE_FFMPEG = shutil.which("ffmpeg") is not None


def cfg(**over):
    tools, h = core.load_config(os.path.join(tempfile.gettempdir(), "no-such-config.json"))
    h = copy.deepcopy(h)
    h["rough_gate"] = False  # most tests run straight through; RoughThenStyle checks the gate
    h.update(over)
    return tools, h


class Decompose(unittest.TestCase):
    def setUp(self):
        self.run = tempfile.mkdtemp()
        self.clip = core.load_json(DEMO)

    def test_demo_is_valid(self):
        self.assertEqual(plan.validate_clip(self.clip), [])

    def test_jobs_form_a_dag_with_known_dependencies(self):
        _, h = cfg()
        _, bundle, comp = decompose.decompose(self.run, self.clip, h)
        ids = [j["id"] for j in bundle["jobs"]]
        self.assertEqual(len(ids), len(set(ids)))
        seen = set()
        for j in bundle["jobs"]:  # jobs are listed after everything they need
            self.assertTrue(set(j["needs"]) <= seen, j["id"])
            seen.add(j["id"])
        self.assertEqual(bundle["jobs"][-1]["kind"], "edit.timeline")
        ups = [j for j in bundle["jobs"] if j["kind"] == "upscale"]
        self.assertEqual({j["executor"] for j in ups}, {"colab"})
        self.assertEqual(len(comp["scenes"]), 2)
        self.assertTrue(os.path.exists(os.path.join(self.run, "scenes", "S1", "shotlist.json")))

    def test_outputs_match_schemas(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema not installed")
        _, h = cfg()
        clip = copy.deepcopy(self.clip)
        clip["look"]["layered"] = True
        decompose.decompose(self.run, clip, h)
        for name in ("scene_plan", "jobs", "comp_recipe"):
            jsonschema.validate(core.load_json(os.path.join(self.run, name + ".json")),
                                core.load_json(os.path.join(REPO, "schemas", name + ".schema.json")))

    def test_roles_choose_representation(self):
        _, h = cfg()
        p, bundle, _ = decompose.decompose(self.run, self.clip, h)
        s2 = {i["id"]: i for i in p["scenes"][1]["items"]}
        self.assertEqual(s2["blue"]["mode"], "mesh")
        self.assertEqual(s2["escort_a"]["mode"], "impostor")
        self.assertEqual(s2["planet1"]["mode"], "image")
        self.assertIn("asset.impostor:escort_a", [j["id"] for j in bundle["jobs"]])

    def test_layered_and_cycles(self):
        _, h = cfg()
        clip = copy.deepcopy(self.clip)
        clip["look"]["layered"] = True
        clip["scenes"][0]["engine"] = "cycles"
        _, bundle, comp = decompose.decompose(self.run, clip, h)
        r1 = [j for j in bundle["jobs"] if j["kind"] == "render.layer" and j["scene"] == "S1"]
        self.assertEqual(sorted(j["args"]["layer"] for j in r1), ["bg", "fx", "ships"])
        self.assertEqual({j["executor"] for j in r1}, {"colab"})
        self.assertEqual([s["blend"] for s in comp["scenes"][0]["sources"]], ["normal", "over", "add"])

    def test_local_render_splits_per_cut(self):
        _, h = cfg()
        p, bundle, _ = decompose.decompose(self.run, copy.deepcopy(self.clip), h)
        parts = [j for j in bundle["jobs"] if j["kind"] == "render.beauty" and j["scene"] == "S1"]
        self.assertEqual(len(parts), 3)  # S1 has 3 cuts
        n = p["scenes"][0]["frames"]
        self.assertEqual(sum(j["args"]["frames"][1] - j["args"]["frames"][0] + 1 for j in parts), n)
        join = next(j for j in bundle["jobs"] if j["id"] == "render:S1")
        self.assertEqual((join["kind"], sorted(join["needs"])), ("frames.join", sorted(j["id"] for j in parts)))
        self.assertTrue(all(j["args"]["preset"] == "cel_final" and j["args"]["threads"] >= 1 for j in parts))
        _, h1 = cfg(render_split="none")
        _, b1, _ = decompose.decompose(tempfile.mkdtemp(), copy.deepcopy(self.clip), h1)
        self.assertEqual(next(j for j in b1["jobs"] if j["id"] == "render:S1")["kind"], "render.beauty")

    def test_bad_clip_is_reported(self):
        clip = copy.deepcopy(self.clip)
        clip["scenes"][0]["roles"]["ghost"] = "hero"
        clip["scenes"][1]["shotlist"]["shots"][0]["end"] = 3
        err = plan.validate_clip(clip)
        self.assertTrue(any("ghost" in e for e in err))
        self.assertTrue(any("S2" in e and "clip is 4" in e for e in err))


class Plan(unittest.TestCase):
    def test_reply_with_prose_and_fence(self):
        d = tempfile.mkdtemp()
        reply = "Here is the plan.\n```json\n" + json.dumps(core.load_json(DEMO)) + "\n```\nEnjoy."
        clip, err = plan.accept_reply(d, reply, "p")
        self.assertEqual(err, [])
        self.assertTrue(os.path.exists(os.path.join(d, "clip.json")))

    def test_request_file(self):
        d = tempfile.mkdtemp()
        path, text = plan.write_request(d, "two ships", 24, (1280, 720))
        self.assertIn("two ships", text)
        self.assertIn("original", text)


class FakeGateway(http.server.BaseHTTPRequestHandler):
    seen = []
    reply = {"status": "done", "outputs": [], "notes": "ok"}

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeGateway.seen.append((self.path, {k.lower(): v for k, v in self.headers.items()}, body))
        content = "Done.\n```json\n" + json.dumps(FakeGateway.reply) + "\n```"
        out = json.dumps({"choices": [{"message": {"role": "assistant", "content": content}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


class OpenClaw(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.HTTPServer(("127.0.0.1", 0), FakeGateway)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def test_job_goes_through_gateway_and_outputs_are_verified(self):
        os.environ["SFCP_TEST_TOKEN"] = "t0ken"
        tools, h = cfg()
        h["openclaw"] = dict(h["openclaw"], url=f"http://127.0.0.1:{self.srv.server_port}", token_env="SFCP_TEST_TOKEN", agent="render")
        d = tempfile.mkdtemp()
        _, bundle, _ = decompose.decompose(d, core.load_json(DEMO), h)
        job = next(j for j in bundle["jobs"] if j["id"] == "motion:S1")
        ex = executors.OpenClawExecutor(d, tools, h, log=lambda *_: None)
        r = ex.execute(job)
        self.assertEqual(r["status"], "failed")  # agent said done, but the file is not there
        path, headers, body = FakeGateway.seen[-1]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(headers["authorization"], "Bearer t0ken")
        self.assertTrue(headers["x-openclaw-session-key"].startswith("sfcp:"))
        self.assertEqual(body["model"], "openclaw/render")
        self.assertIn("scene_from_shotlist.py", body["messages"][0]["content"])
        os.makedirs(os.path.join(d, "work/S1/motion"), exist_ok=True)
        open(os.path.join(d, "work/S1/motion/stage1_blocking.blend"), "w").write("x")
        self.assertEqual(ex.execute(job)["status"], "done")

    def test_remote_gateway_refused(self):
        _, h = cfg()
        with self.assertRaises(ValueError):
            executors.OpenClawClient(dict(h["openclaw"], url="http://203.0.113.5:18789"))


FAKE = os.path.join(REPO, "tests", "fake_job.py")
FAKE_COMMANDS = {
    "asset.base": ["{python}", FAKE, "{work}/models.blend"],
    "asset.impostor": ["{python}", FAKE, "{work}/meta.json"],
    "asset.build": ["{python}", FAKE, "{work}/models.blend"],
    "motion.block": ["{python}", FAKE, "{work}/stage1_blocking.blend"],
    "scene.merge": ["{python}", FAKE, "{work}/merged.blend"],
    "scene.fx": ["{python}", FAKE, "{work}/fx.blend"],
    "render.beauty": ["{python}", FAKE, "{work}/frames", "{fb}", "{rw}", "{rh}"],
    "render.layer": ["{python}", FAKE, "{work}/frames", "{fb}", "{rw}", "{rh}"],
    "upscale": ["{python}", FAKE, "{work}/upscaled.mp4", "{src}"],
}


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not installed")
class EndToEnd(unittest.TestCase):
    def go(self, layered):
        tools, h = cfg(commands=FAKE_COMMANDS)
        h["routing"] = {k: "local" for k in h["routing"]}
        d = tempfile.mkdtemp()
        clip = core.load_json(DEMO)
        clip["output"]["resolution"] = [320, 180]
        clip["look"]["layered"] = layered
        decompose.decompose(d, clip, h)
        logs = []
        _, s = run.run_jobs(d, h, tools, log=logs.append)
        self.assertEqual(s["failed"], [], "\n".join(logs))
        self.assertGreater(os.path.getsize(os.path.join(d, "edit/final.mp4")), 1000)
        tl = core.load_json(os.path.join(d, "edit/timeline.otio"))
        clips = tl["tracks"]["children"][0]["children"]
        self.assertEqual([c["name"] for c in clips], ["S1", "S2"])
        try:
            import opentimelineio as otio
            self.assertEqual(len(otio.adapters.read_from_file(os.path.join(d, "edit/timeline.otio")).video_tracks()[0]), 2)
        except ImportError:
            pass
        # resume: nothing runs again
        logs.clear()
        _, s2 = run.run_jobs(d, h, tools, log=logs.append)
        self.assertFalse(any(line.startswith("[local]") for line in logs), logs)

    def test_beauty(self):
        self.go(False)

    def test_layered(self):
        self.go(True)

    def test_failure_blocks_dependents(self):
        tools, h = cfg(commands=dict(FAKE_COMMANDS, **{"scene.fx": ["{python}", "-c", "raise SystemExit(3)"]}))
        h["routing"] = {k: "local" for k in h["routing"]}
        d = tempfile.mkdtemp()
        decompose.decompose(d, core.load_json(DEMO), h)
        _, s = run.run_jobs(d, h, tools, log=lambda *_: None)
        self.assertIn("fx:S1", s["failed"])
        self.assertIn("render:S1", s["failed"])
        self.assertIn("edit", s["failed"])
        st = core.load_json(os.path.join(d, "run_state.json"))["jobs"]
        self.assertEqual(st["render:S1"]["status"], "blocked")


class Explore(unittest.TestCase):
    def test_every_question_combination_gives_a_valid_shot_list(self):
        import itertools
        opts = [q["options"] for q in explore.QUESTIONS]
        for combo in itertools.product(*opts):
            a = {q["id"]: v for q, v in zip(explore.QUESTIONS, combo)}
            self.assertEqual(plan._shotlist_checker()(explore.template(a)), [], a)

    def test_pick_refine_ai_finalize(self):
        d = tempfile.mkdtemp()
        st = explore.start(d, "a chase", {"cast": "主役と護衛の小艦隊"})
        self.assertEqual(len(explore.children(st, "n1")), 3)
        st = explore.pick(d, "n3")
        kids = explore.children(st, "n3")
        self.assertEqual(len(kids), 3)
        self.assertEqual(len({k["label"] for k in kids}), 3)
        st = explore.pick(d, "n3")  # again: three more, of other kinds
        self.assertEqual(len({k["label"] for k in explore.children(st, "n3")}), 6)
        self.assertIn("<svg", explore.svg(d, kids[0]["id"]))
        good = copy.deepcopy(kids[0]["shotlist"])
        bad = copy.deepcopy(good)
        bad["shots"][0]["end"] = 999
        reply = "ok\n```json\n" + json.dumps({"variants": [{"label": "AI1", "why": "w", "shotlist": good},
                                                             {"label": "broken", "shotlist": bad}]}) + "\n```"
        self.assertIn("Original request", explore.ai_request(d, kids[0]["id"], "darker"))
        added, errs = explore.ai_ingest(d, kids[0]["id"], reply)
        self.assertEqual(len(added), 1)
        self.assertEqual(len(errs), 1)
        explore.like(d, added[0], "blue", "long hull")
        clip, req = explore.finalize(d, added[0])
        self.assertEqual(plan.validate_clip(clip), [])
        self.assertEqual(clip["scenes"][0]["roles"]["blue"], "hero")
        self.assertIn("long hull", req)
        self.assertTrue(os.path.exists(os.path.join(d, "storyboard.svg")))

    def test_ui_server_round_trip(self):
        from urllib.request import Request, urlopen
        from harness.explore_server import ThreadingHTTPServer, make_handler
        d = tempfile.mkdtemp()
        srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(d, cfg()[1]))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_port}"
        try:
            def post(path, body):
                return json.load(urlopen(Request(base + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})))
            self.assertIn("<title>ラフ選択</title>", urlopen(base + "/").read().decode())
            st = post("/api/start", {"prompt": "p", "answers": {}})
            self.assertEqual(len(st["nodes"]), 4)
            self.assertIn(b"<svg", urlopen(base + "/svg/n2.svg?123").read())
            st = post("/api/pick", {"node": "n2"})
            self.assertEqual(st["picked"][-1], "n2")
            self.assertTrue(post("/api/finalize", {"node": "n2"})["next"].endswith(d))
        finally:
            srv.shutdown()

    def test_refs_with_fake_services(self):
        def fetch(url):
            if "polyhaven" in url:
                return {"sci_fi_hull": {"name": "Sci-fi hull panel", "tags": ["spaceship", "panel"], "categories": ["props"]},
                        "chair": {"name": "Chair", "tags": [], "categories": []}}
            return {"items": [{"id": 7, "name": "Mecha LoRA", "type": "LORA", "allowCommercialUse": ["Image"],
                               "allowDerivatives": False, "allowNoCredit": False, "modelVersions": [{"images": [{"url": "u"}]}]}]}
        res, errs = refs.search("spaceship hull", fetch=fetch)
        self.assertEqual(errs, [])
        names = [r["name"] for r in res]
        self.assertIn("Sci-fi hull panel", names)
        self.assertNotIn("Chair", names)
        lora = next(r for r in res if r["source"] == "civitai")
        self.assertEqual(lora["license"], {"commercial": "Image", "derivatives": False, "credit_required": True})
        res, errs = refs.search("x", fetch=lambda u: (_ for _ in ()).throw(OSError("offline")))
        self.assertEqual(len(errs), 2)
        self.assertEqual({r["source"] for r in res}, {"sketchfab", "blenderkit"})


class FxStage(unittest.TestCase):
    def test_auto_and_override(self):
        _, h = cfg()
        clip = core.load_json(DEMO)
        clip["scenes"][0]["fx"] = ["beam", "explosion", "shockwave", "flash"]
        clip["scenes"][0]["fx_stage"] = {"explosion": "edit"}
        clip["look"]["layered"] = True
        self.assertEqual(plan.validate_clip(clip), [])
        d = tempfile.mkdtemp()
        p, bundle, comp = decompose.decompose(d, clip, h)
        self.assertEqual(p["scenes"][0]["fx_stage"], {"beam": "render", "explosion": "edit", "shockwave": "edit", "flash": "edit"})
        fx_layer = next(L for L in p["scenes"][0]["layers"] if L["id"] == "fx")
        self.assertEqual(fx_layer["types"], ["beam"])
        ev = comp["scenes"][0]["overlay_fx"]
        self.assertTrue(ev and all(0 <= e["x"] <= 1 and 0 <= e["y"] <= 1 for e in ev))
        self.assertEqual({e["type"] for e in ev if not e.get("muzzle")}, {"explosion", "shockwave", "flash"})
        self.assertTrue(all(e["type"] == "impact" for e in ev if e.get("muzzle")))  # every shot flashes at its gun
        self.assertFalse(any(L["id"] == "fx" for L in p["scenes"][1]["layers"]))  # no effects -> no fx layer
        clip["scenes"][0]["fx_stage"] = {"beam": "sometimes"}
        self.assertTrue(any("fx_stage" in e for e in plan.validate_clip(clip)))

    @unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not installed")
    def test_edit_layer_effects_are_added(self):
        tools, h = cfg(commands=FAKE_COMMANDS)
        h["routing"] = {k: "local" for k in h["routing"]}
        d = tempfile.mkdtemp()
        clip = core.load_json(DEMO)
        clip["output"].update(resolution=[320, 180], upscale=1)
        clip["scenes"][0]["fx"] = ["beam", "explosion", "shockwave"]
        clip["scenes"][0]["fx_stage"] = {"explosion": "edit"}
        decompose.decompose(d, clip, h)
        # 2D sprites over the 3D effects are off by default since 2026-12-20 (they doubled every effect); a render
        # without its own fireball asks for them with comp_recipe "sprite_fx": true
        rp = os.path.join(d, "comp_recipe.json")
        rec = core.load_json(rp)
        rec["sprite_fx"] = True
        core.save_json(rp, rec)
        logs = []
        _, s = run.run_jobs(d, h, tools, log=logs.append)
        self.assertEqual(s["failed"], [], "\n".join(logs))
        # the explosion comes either as cel sprites (step6_finish/fx_sprites.py, needs OpenCV) or as the glow stand-in
        sprites = glob.glob(os.path.join(d, "assets/fx/explosion_rgba/*.png"))
        self.assertTrue(sprites or os.path.exists(os.path.join(d, "assets/fx/explosion.mp4")), logs)
        self.assertTrue(any("edit-layer effects" in line and "comp:S1" in line and "+ 0 " not in line for line in logs), logs)


class AgentHarness(unittest.TestCase):
    def setUp(self):
        self._home = os.environ["SFCP_HOME"]
        os.environ["SFCP_HOME"] = tempfile.mkdtemp(prefix="sfcp_home_")

    def tearDown(self):
        os.environ["SFCP_HOME"] = self._home

    def test_library_reuse_and_taste(self):
        from harness import workspace
        d = tempfile.mkdtemp()
        st = explore.start(d, "a chase", {"beat": "撃ち合い"})
        self.assertFalse(any(n["source"] == "library" for n in st["nodes"].values()))
        st = explore.pick(d, "n3")
        kid = explore.children(st, "n3")[0]
        explore.pick(d, kid["id"])
        explore.like(d, kid["id"], "blue", "long hull")
        explore.finalize(d, kid["id"])
        harvested = workspace.harvest(d)
        self.assertTrue(any(i["kind"] == "shotlist" for i in harvested))
        self.assertTrue(any(i["kind"] == "reference" for i in harvested))
        self.assertEqual(workspace.profile()["picked_kinds"].get(kid["label"]), 1)
        self.assertEqual(workspace.preferred_answers()["beat"], "撃ち合い")
        # next clip: the earlier scene comes back as a candidate, and the usual kind of change comes first
        d2 = tempfile.mkdtemp()
        st2 = explore.start(d2, "another", {"beat": "撃ち合い"})
        self.assertTrue(any(n["source"] == "library" for n in st2["nodes"].values()))
        st2 = explore.pick(d2, "n2")
        self.assertEqual(explore.children(st2, "n2")[0]["label"], kid["label"])

    def test_ship_spec_reuse_in_decompose(self):
        from harness import workspace
        spec = os.path.join(REPO, "design", "specs")
        specs = [f for f in os.listdir(spec) if f.endswith(".json")] if os.path.isdir(spec) else []
        if not specs:
            self.skipTest("no ship spec in the repo")
        workspace.add("ship_spec", "blue", files=[os.path.join(spec, specs[0])], tags=["ship", "blue"])
        _, h = cfg()
        p, bundle, _ = decompose.decompose(tempfile.mkdtemp(), core.load_json(DEMO), h)
        self.assertEqual(p["reused_assets"], {"blue": "ship_spec:blue"})
        self.assertIn("asset.build:blue", [j["id"] for j in bundle["jobs"]])

    def test_feedback_wiki_and_brief(self):
        from harness import feedback
        r = feedback.record("ダーク背景ゴミ", "ui:explore")
        self.assertEqual(r["polarity"], "negative")
        self.assertIn("theme", r["aspects"])
        self.assertIn("camera", feedback.record("カメラが遠すぎる", "node:n3")["aspects"])
        feedback.teach("おｋ", "承認。そのまま進めてよい")
        self.assertEqual(feedback.record("おｋ")["meaning"], {"おｋ": "承認。そのまま進めてよい"})
        w = feedback.update_wiki(None)
        self.assertIn("theme", w["pages"])
        d = tempfile.mkdtemp()
        explore.start(d, "x", {})
        req = explore.ai_request(d, "n2", "主役をもっと小さく")
        self.assertIn("ダーク背景ゴミ", req)  # the director sees past complaints
        self.assertIn("おｋ", req)
        self.assertEqual(feedback.records()[-1]["target"], "node:n2")

    def test_llm_wiki_through_a_mount(self):
        from harness import feedback, providers
        os.environ["GEMINI_API_KEY"] = "k"
        try:
            feedback.record("背景が暗い、嫌", "ui")
            seen = {}

            def fetch(url, body, headers):
                seen.update(url=url, headers=headers)
                text = '```json\n{"pages": {"theme": "# 背景\\n明るい背景にする。"}}\n```'
                return {"candidates": [{"content": {"parts": [{"text": text}]}}]}
            _, h = cfg(mounts=[{"name": "g", "provider": "gemini_api", "model": "test-model"}], planner="g")
            self.assertEqual(providers.table(h)[0]["status"], "ready")
            w = feedback.update_wiki(h, fetch=fetch)
            self.assertEqual(w["by"], "g")
            self.assertIn("test-model:generateContent", seen["url"])
            self.assertEqual(seen["headers"]["x-goog-api-key"], "k")
            with open(os.path.join(os.environ["SFCP_HOME"], "wiki", "theme.md"), encoding="utf-8") as f:
                self.assertIn("明るい背景にする", f.read())
        finally:
            os.environ.pop("GEMINI_API_KEY", None)

    def test_mounts_and_keys(self):
        from harness import keys, providers
        _, h = cfg(mounts=[{"name": "g", "provider": "gemini_api"}, {"name": "r", "provider": "refs"}])
        t = {m["name"]: m for m in providers.table(h)}
        self.assertIn("needs key", t["g"]["status"])
        self.assertEqual(t["r"]["can"], ["search"])
        self.assertEqual(keys.status()["gemini"], "missing")
        self.assertIsNone(providers.pick(h, "image"))

    def test_mcp_server(self):
        import io
        from harness import mcp_server
        d = tempfile.mkdtemp()
        lines = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                 {"jsonrpc": "2.0", "method": "notifications/initialized"},
                 {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                 {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "explore_start", "arguments": {"run": d, "prompt": "p"}}},
                 {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "explore_pick", "arguments": {"run": d, "node": "nope"}}}]
        out = io.StringIO()
        mcp_server.serve(os.path.join(d, "none.json"), io.StringIO("\n".join(json.dumps(x) for x in lines)), out)
        res = [json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual([r["id"] for r in res], [1, 2, 3, 4])
        self.assertIn("taste_brief", [t["name"] for t in res[1]["result"]["tools"]])
        self.assertFalse(res[2]["result"]["isError"])
        self.assertTrue(res[3]["result"]["isError"])
        # MCP Apps viewer + Antigravity file entrypoint
        tl = {t["name"]: t for t in res[1]["result"]["tools"]}
        self.assertEqual(tl["storyboard"]["_meta"]["ui"]["resourceUri"], mcp_server.VIEWER_URI)
        ep = tl["open_sfcp_file"]["_meta"]["com.google.antigravity/ui"]["entrypoints"][0]
        self.assertEqual((ep["type"], ep["extensions"]), ("file", [".sfclip", ".sfshot"]))
        r = mcp_server.handle({"jsonrpc": "2.0", "id": 9, "method": "resources/read", "params": {"uri": mcp_server.VIEWER_URI}})
        self.assertEqual(r["result"]["contents"][0]["mimeType"], "text/html;profile=mcp-app")
        self.assertIn("ui/initialize", r["result"]["contents"][0]["text"])
        with open(DEMO, encoding="utf-8") as f:
            sb = mcp_server.call("storyboard", {"text": f.read()}, os.path.join(d, "none.json"))
        self.assertEqual(len(sb["scenes"]), 2)
        self.assertTrue(sb["scenes"][0]["svg"].startswith("<svg"))


class Providers(unittest.TestCase):
    def test_openai_compatible_endpoint(self):
        from harness import providers
        os.environ["TEST_PROXY_KEY"] = "sk-test"
        try:
            seen = {}

            def fetch(url, body, headers):
                seen.update(url=url, body=body, headers=headers)
                return {"choices": [{"message": {"content": "hello"}}]}
            _, h = cfg(mounts=[{"name": "q", "provider": "openai_compat", "preset": "dashscope_intl", "model": "m1",
                                "key_env": "TEST_PROXY_KEY"},
                               {"name": "nokey", "provider": "openai_compat", "base_url": "http://127.0.0.1:4000/v1", "model": "m",
                                "key_env": "TEST_MISSING_KEY"}])
            ms = providers.mounts(h, fetch)
            self.assertEqual(ms["q"].complete("hi"), "hello")
            self.assertEqual(seen["url"], "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions")
            self.assertEqual(seen["headers"]["Authorization"], "Bearer sk-test")
            self.assertEqual(seen["body"]["model"], "m1")
            self.assertIn("needs key", ms["nokey"].status())
        finally:
            os.environ.pop("TEST_PROXY_KEY", None)

    def test_cli_agent(self):
        from harness import providers
        _, h = cfg(mounts=[{"name": "echo", "provider": "cli", "command": [sys.executable, "-c", "import sys; print(sys.argv[1].upper())", "{prompt}"]},
                           {"name": "missing", "provider": "cli", "command": ["no-such-cli-xyz", "{prompt}"]}])
        ms = providers.mounts(h)
        self.assertEqual(ms["echo"].complete("abc").strip(), "ABC")  # no default role: custom command
        _, h2 = cfg(extra_mounts=[{"name": "argv", "provider": "cli", "preset": "opencode", "agent": "plan",
                                   "command": [sys.executable, "-c", "import os,sys; print(os.getcwd()); print(sys.argv[1:])", "{prompt}"]}])
        m = providers.mounts(h2)["argv"]
        self.assertIn("gemini-web", providers.mounts(h2))  # extra mounts add to the defaults
        out = m.complete("hello")
        self.assertIn("sfcp_cli_", out)  # runs in a scratch folder, not the repo
        self.assertIn("planning assistant", out)
        self.assertIn("'--agent', 'plan'", out)
        self.assertIn("not found", ms["missing"].status())

    def test_nullclaw_config_merge_keeps_keys(self):
        from harness import nullclaw
        d = tempfile.mkdtemp()
        p = os.path.join(d, "config.json")
        with open(p, "w") as f:
            json.dump({"models": {"providers": {"x": {"api_key": "secret"}}}}, f)
        nullclaw.merge_config(p)
        c = core.load_json(p)
        self.assertEqual(c["models"]["providers"]["x"]["api_key"], "secret")
        self.assertEqual(c["mcp_servers"]["sfcp"]["args"], ["-m", "harness", "mcp"])
        self.assertTrue(os.path.exists(p + ".bak"))


class RoughThenStyle(unittest.TestCase):
    def test_style_waits_for_lock_then_restyle_reuses_rough(self):
        from harness import styles
        tools, h = cfg(commands=FAKE_COMMANDS)
        h["rough_gate"] = True
        h["routing"] = {k: "local" for k in h["routing"]}
        d = tempfile.mkdtemp()
        clip = core.load_json(DEMO)
        clip["output"]["resolution"] = [320, 180]
        core.save_json(os.path.join(d, "clip.json"), clip)
        p, bundle, _ = decompose.decompose(d, clip, h)
        self.assertEqual(p["style_pack"], "cel")
        phases = {j["id"]: j["phase"] for j in bundle["jobs"]}
        self.assertEqual(phases["motion:S1"], "rough")
        self.assertEqual(phases["rough:S1"], "rough")
        self.assertEqual(phases["render:S1"], "style")
        logs = []
        st, s = run.run_jobs(d, h, tools, log=logs.append)
        self.assertEqual(s["failed"], [], "\n".join(logs))
        self.assertGreater(s["waiting"], 0)
        self.assertEqual(st["jobs"]["render:S1"]["status"], "waiting")
        traj = core.load_json(os.path.join(d, "work/S1/rough/trajectory.json"))
        self.assertEqual(len(traj["camera"]), traj["frames"])
        self.assertTrue(os.path.exists(os.path.join(d, "work/S1/rough/storyboard.svg")))
        styles.lock(d)
        # G1 alone is not enough: production waits for the look (G2) and plan (G3) gates, which only a person passes
        st, s = run.run_jobs(d, h, tools, log=logs.append)
        self.assertEqual(st["jobs"]["render:S1"]["status"], "waiting", "\n".join(logs))
        from harness import board
        self.assertFalse(board.gate(d, "look", "lock", by="subagent")["ok"])
        for g in ("look", "plan"):
            self.assertTrue(board.gate(d, g, "lock", by="person")["ok"])
        _, s = run.run_jobs(d, h, tools, log=logs.append)
        self.assertEqual((s["failed"], s["waiting"]), ([], 0), "\n".join(logs))
        self.assertTrue(os.path.exists(os.path.join(d, "edit/final.mp4")))
        # another look on the same motion: rough jobs are not run again
        d2 = styles.restyle(d, "cel_bold", cfg_h=h)
        for g in ("look", "plan"):  # a new look is a new G2 decision
            board.gate(d2, g, "lock", by="person")
        logs2 = []
        _, s2 = run.run_jobs(d2, h, tools, log=logs2.append)
        self.assertEqual(s2["failed"], [], "\n".join(logs2))
        ran = " ".join(logs2)
        self.assertNotIn("motion:S1", ran)
        self.assertIn("render:S1", ran)
        self.assertEqual(core.load_json(os.path.join(d2, "scene_plan.json"))["style_pack"], "cel_bold")
        # move something in S1 after the look is done: only S1's chain and the final edit run again, same look
        clip["scenes"][0]["shotlist"]["actors"]["planet1"]["pos"][0] += 50
        decompose.decompose(d, clip, h)
        self.assertEqual(styles.changed_scenes(d), ["S1"])
        logs3 = []
        _, s3 = run.run_jobs(d, h, tools, log=logs3.append)
        self.assertEqual(s3["failed"], [], "\n".join(logs3))
        ran_ids = [line.split("] ", 1)[1].rsplit(": ", 1)[0] for line in logs3 if line.startswith("[local]")]
        self.assertIn("motion:S1", ran_ids)
        self.assertIn("render:S1", ran_ids)
        self.assertIn("edit", ran_ids)
        self.assertFalse([i for i in ran_ids if i.endswith(":S2") or i.startswith("asset.")], ran_ids)
        self.assertEqual(core.load_json(os.path.join(d, "scene_plan.json"))["style_pack"], "cel")

    def test_user_style_pack_in_library(self):
        from harness import styles
        old = os.environ["SFCP_HOME"]
        os.environ["SFCP_HOME"] = tempfile.mkdtemp()
        try:
            f = os.path.join(tempfile.mkdtemp(), "pack.json")
            core.save_json(f, {"id": "inkwash", "name": "墨絵", "look": {"style": "anime", "line": 3.0}})
            styles.add_pack(f)
            self.assertIn("inkwash", styles.packs())
            c, p = styles.apply(core.load_json(DEMO), "inkwash")
            self.assertEqual(c["look"]["line"], core.load_json(DEMO).get("look", {}).get("line", 3.0))
        finally:
            os.environ["SFCP_HOME"] = old


@unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
class Finishing(unittest.TestCase):
    def test_telop_cutin_effects_rerun_only_the_edit(self):
        import subprocess
        tools, h = cfg(commands=FAKE_COMMANDS)
        h["routing"] = {k: "local" for k in h["routing"]}
        d = tempfile.mkdtemp()
        clip = core.load_json(DEMO)
        clip["output"]["resolution"] = [320, 180]
        os.makedirs(os.path.join(d, "assets"))
        subprocess.run([tools["ffmpeg"], "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=orange:s=80x80",
                        "-frames:v", "1", os.path.join(d, "assets", "face.png")], check=True)
        clip["finish"] = [{"type": "telop", "t": 0.5, "dur": 2, "text": "第一艦隊、接敵", "style": "title"},
                          {"type": "cutin", "t": 3, "dur": 1.2, "src": "assets/face.png", "text": "撃て", "from": "right"},
                          {"type": "cutin", "t": 5, "dur": 1, "src": "assets/none.png"},
                          {"type": "flash", "t": 6, "dur": 0.3}, {"type": "shake", "t": 6, "dur": 0.5},
                          {"type": "zoom_punch", "t": 7, "dur": 0.4}, {"type": "impact", "t": 8, "dur": 0.1},
                          {"type": "letterbox", "t": 9, "dur": 2}]
        decompose.decompose(d, clip, h)
        logs = []
        _, s = run.run_jobs(d, h, tools, log=logs.append)
        self.assertEqual(s["failed"], [], "\n".join(logs))
        self.assertTrue(os.path.exists(os.path.join(d, "edit", "telops.ass")))
        tl = core.load_json(os.path.join(d, "edit/timeline.otio"))
        self.assertEqual(len(tl["tracks"]["children"][0]["markers"]), 8)
        # change only a telop: only the edit job runs again
        clip["finish"][0]["text"] = "第二艦隊、接敵"
        decompose.decompose(d, clip, h)
        logs2 = []
        _, s2 = run.run_jobs(d, h, tools, log=logs2.append)
        ran = [x.split("] ", 1)[1].rsplit(": ", 1)[0] for x in logs2 if x.startswith("[local]")]
        self.assertEqual(ran, ["edit"], logs2)
        # the companion: a remark -> patch -> preview says only the edit is redone; undo restores
        from harness import tune
        reply = '```json\n{"say": "テロップを大きくしました", "patch": [{"op": "set", "path": "finish/0/style", "value": "alert"}]}\n```'
        core.save_json(os.path.join(d, "clip.json"), clip)
        r = tune.tune(d, "テロップ小さい", h, reply_text=reply)
        self.assertEqual(r["redo"], ["edit"])
        self.assertEqual(core.load_json(os.path.join(d, "clip.json"))["finish"][0]["style"], "alert")
        r = tune.tune(d, "S1の惑星もっと左", h, reply_text='{"patch": [{"op": "set", "path": "scenes/0/shotlist/actors/planet1/pos/0", "value": -400}]}')
        self.assertIn("motion:S1", r["redo"])
        self.assertNotIn("motion:S2", r["redo"])
        tune.undo(d, h)
        tune.undo(d, h)
        self.assertEqual(tune.preview(d, h)["redo"], [])


class TasteRules(unittest.TestCase):
    """Complaints become rules the next run keeps, and a run that breaks them says so."""
    def setUp(self):
        self._home = os.environ["SFCP_HOME"]
        os.environ["SFCP_HOME"] = tempfile.mkdtemp(prefix="sfcp_home_")

    def tearDown(self):
        os.environ["SFCP_HOME"] = self._home

    def test_complaints_become_rules(self):
        from harness import feedback, taste
        for text in ["なんでカメラワークが初期よりあっかしてるの", "たぶん今回はカメラいどうなかったんじゃない？",
                     "カットが多すぎてせわしない", "ズームがぐらぐらするのは嫌"]:
            feedback.record(text, "run:demo")
        p = taste.prefs()
        self.assertEqual(taste.value(p, "camera.preset"), "classic")
        for k in ("camera.moving", "camera.min_shot_s", "camera.fixed_lens"):
            self.assertIn(k, p)
        self.assertIn("守る規則", feedback.director_brief())
        self.assertIn("rules", feedback.update_wiki(None)["pages"])
        tools, h = cfg()
        clip = core.load_json(DEMO)
        good = tempfile.mkdtemp()
        decompose.decompose(good, copy.deepcopy(clip), h)  # the rules shape the cut: no violations
        self.assertEqual(taste.check(good), [])
        bad = tempfile.mkdtemp()
        clip["look"]["camera"] = "tension"  # the clip insists on the automatic camera: the check must catch it
        decompose.decompose(bad, clip, h)
        found = taste.check(bad)
        self.assertTrue(found)
        self.assertTrue(any("2.5秒" in v["rule"] or "焦点距離" in v["rule"] for v in found), found)


class CameraAndTracks(unittest.TestCase):
    def sl(self):
        sl = core.load_json(os.path.join(REPO, "stage1_motion", "shotlist_example.json"))
        sl["fps"] = 24
        return sl

    def test_auto_cut_and_framing(self):
        from harness import camera
        sl = self.sl()
        sl["shots"] = camera.auto_cut(sl)
        lens = [round(s["end"] - s["start"], 2) for s in sl["shots"]]
        self.assertGreater(len(set(lens)), 1, lens)  # not the same length over and over
        self.assertAlmostEqual(sl["shots"][-1]["end"], sl["duration_s"])
        rep = camera.report(camera.bake(sl))
        for r, sh in zip(rep, sl["shots"]):
            c = sh["camera"]
            must = [c["target"]] + ([] if c["type"] == "over_shoulder" else c.get("with", []))
            for a in must:  # the ship the shot is about never leaves the central 80 %
                self.assertEqual(r["inside"][a], 1.0, (sh, r))

    def test_camera_rig(self):
        """camera1..N each move on their own clock; the shots only switch which one is shown."""
        import importlib.util
        from harness import camera
        sl = self.sl()
        sl.update(camera.classic_rig(sl))
        self.assertTrue(set(sl["cameras"]) >= {"camera1", "camera2"})
        self.assertTrue(all(isinstance(s["camera"], str) and s["camera"] in sl["cameras"] for s in sl["shots"]))
        spec = importlib.util.spec_from_file_location("vs", os.path.join(REPO, "tools", "validate_shotlist.py"))
        vs = importlib.util.module_from_spec(spec); spec.loader.exec_module(vs)
        self.assertEqual(vs.check(sl), [])
        baked = camera.bake(sl)
        for sh in baked["shots"]:
            fr = sh["camera"]["frames"]
            self.assertEqual(sh["camera"]["type"], "baked")
            moved = math.dist(fr[0]["pos"], fr[-1]["pos"])
            self.assertGreater(moved, 1.0, sh["name"])  # every camera of the classic rig actually moves
        for r in camera.report(baked):  # and both ships stay in the frame
            self.assertGreaterEqual(min(r["inside"].values()), 0.6, r)
        # a camera keyed in time (x(t)), switched to twice: it keeps moving while off screen
        sl["cameras"]["camera9"] = {"type": "keys", "look_at": "blue", "keys": [
            {"t": 0, "pos": [0, -800, 100], "look_at": "blue", "lens": 35},
            {"t": sl["duration_s"], "pos": [400, 0, 300], "look_at": "blue", "lens": 50}]}
        d = sl["duration_s"]
        sl["shots"] = [{"start": 0, "end": d / 3, "camera": "camera9"}, {"start": d / 3, "end": 2 * d / 3, "camera": "camera1"},
                       {"start": 2 * d / 3, "end": d, "camera": "camera9"}]
        self.assertEqual(vs.check(sl), [])
        b = camera.bake(sl)
        a_end, c_start = b["shots"][0]["camera"]["frames"][-1]["pos"], b["shots"][2]["camera"]["frames"][0]["pos"]
        self.assertGreater(math.dist(a_end, c_start), 50)  # it went on moving during camera1's shot

    def test_follow_never_lags(self):
        from harness import camera
        sl = self.sl()
        sl["shots"] = [{"name": "f", "start": 0, "end": sl["duration_s"], "camera": {"type": "follow", "target": "blue"}}]
        self.assertEqual(camera.report(camera.bake(sl))[0]["inside"]["blue"], 1.0)

    def test_tracks_formation_and_import(self):
        from harness import tracks
        N = 49
        scene3d = {"W": 1280, "H": 720, "fps": 24, "lens": 35, "sensor": 36, "cams": [],
                   "objects": {"ship1": {"shape": "ship", "size": 30, "pos": [[i * 5.0, 400 + i * 2.0, 0] for i in range(N)],
                                         "lost": [i == 10 for i in range(N)]},
                               "planet1": {"shape": "planet", "size": 900, "pos": [[0, 3000, -400]] * N}}}
        d = tempfile.mkdtemp()
        core.save_json(os.path.join(d, "scene3d.json"), scene3d)
        tr = tracks.load(os.path.join(d, "scene3d.json"))
        tr = tracks.formation(tr, "ship1", 3, lag_s=0.25)
        self.assertEqual(len([n for n in tr["objects"] if n.startswith("ship1_w")]), 3)
        dist = tracks.min_distance(tr)
        self.assertGreater(min(r["min_m"] for r in dist if "planet1" not in (r["a"], r["b"])), 10)
        keys = tracks.to_paths(tr)["ship1"]["keys"]
        self.assertNotIn(round(10 / 24, 4), [k[0] for k in keys])  # lost frames dropped
        clip = core.load_json(DEMO)
        tracks.import_into_clip(clip, tr, scene="S1")
        self.assertEqual(plan.validate_clip(clip), [])
        _, h = cfg()
        decompose.decompose(tempfile.mkdtemp(), clip, h)
        sl = clip["scenes"][0]["shotlist"]
        self.assertEqual(sl["duration_s"], 2.0)
        self.assertEqual(len(tracks.retime(tr, speed=2.0)["objects"]["ship1"]["pos"]), 25)


if __name__ == "__main__":
    unittest.main()
