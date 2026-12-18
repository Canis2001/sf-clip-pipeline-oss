"""Harness tests: no Blender, no GPU, no network. Run: python -m unittest discover tests"""
import copy
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from harness import core, decompose, executors, plan, run  # noqa: E402

REPO = core.REPO
DEMO = os.path.join(REPO, "examples", "harness_demo", "clip.json")
HAVE_FFMPEG = shutil.which("ffmpeg") is not None


def cfg(**over):
    tools, h = core.load_config(os.path.join(tempfile.gettempdir(), "no-such-config.json"))
    h = copy.deepcopy(h)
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


if __name__ == "__main__":
    unittest.main()
