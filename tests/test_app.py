"""The app layer: keys, permissions (grants), runtime ledger, video mounts and the local app server. No network."""
import base64
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SFCP_HOME"] = tempfile.mkdtemp(prefix="sfcp_home_app_")
os.environ.pop("GEMINI_API_KEY", None)
os.environ.pop("SFCP_GRANTS", None)
from harness import app_server, core, grants, keys, providers, runtimes  # noqa: E402


def fresh_home():
    os.environ["SFCP_HOME"] = tempfile.mkdtemp(prefix="sfcp_home_app_")


class Grants(unittest.TestCase):
    def setUp(self):
        fresh_home()

    def test_defaults_and_switch(self):
        self.assertTrue(grants.allowed("plan"))
        self.assertFalse(grants.allowed("video"))
        with self.assertRaises(PermissionError):
            grants.need("video")
        grants.set_allowed("video", True)
        grants.need("video")
        grants.set_allowed("colab", False)
        self.assertFalse(grants.allowed("colab"))

    def test_env_all(self):
        os.environ["SFCP_GRANTS"] = "all"
        try:
            self.assertTrue(grants.allowed("image"))
        finally:
            os.environ.pop("SFCP_GRANTS")


class Keys(unittest.TestCase):
    def setUp(self):
        fresh_home()

    def test_store_get_delete_outside_repo(self):
        where = keys.store("gemini", "  k-123  ")
        self.assertEqual(keys.get("gemini"), "k-123")
        self.assertIsNotNone(keys.where("gemini"))
        if where.startswith("file"):
            p = where[5:]
            self.assertFalse(os.path.abspath(p).startswith(core.REPO))
            if os.name != "nt":
                self.assertEqual(os.stat(p).st_mode & 0o777, 0o600)
        keys.delete("gemini")
        self.assertIsNone(keys.get("gemini"))

    def test_env_wins(self):
        keys.store("gemini", "stored")
        os.environ["GEMINI_API_KEY"] = "env"
        try:
            self.assertEqual(keys.get("gemini"), "env")
        finally:
            os.environ.pop("GEMINI_API_KEY")


class Ledger(unittest.TestCase):
    def setUp(self):
        fresh_home()

    def test_open_until_stopped(self):
        runtimes.record("start", "cgi", gpu="L4")
        runtimes.record("start", "b", gpu="T4")
        runtimes.record("stop", "b")
        self.assertEqual([r["session"] for r in runtimes.open_sessions()], ["cgi"])
        runtimes.record("stop", "cgi")
        self.assertEqual(runtimes.open_sessions(), [])

    def test_start_needs_grant(self):
        grants.set_allowed("colab", False)
        with self.assertRaises(PermissionError):
            runtimes.colab_start("x")


class VideoMounts(unittest.TestCase):
    def setUp(self):
        fresh_home()
        keys.store("gemini", "test-key")
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_default_mounts_have_video(self):
        _, h = core.load_config(os.path.join(tempfile.gettempdir(), "no-such-config.json"))
        ms = providers.mounts(h)
        self.assertEqual(ms["video"].kind, "gemini_video")
        self.assertEqual(ms["flow-web"].kind, "flow_web")
        self.assertEqual(providers.pick(h, "video").name, "flow-web")  # free route first
        self.assertEqual(providers.pick(h, "image").name, "nano-banana-web")

    def test_gemini_video_needs_grant_then_saves_inline(self):
        sent = []

        def fetch(url, body, headers):
            sent.append((url, body, headers))
            return {"steps": [{"type": "model_output", "content": [
                {"type": "video", "mime_type": "video/mp4", "data": base64.b64encode(b"MP4DATA").decode()}]}]}
        v = providers.GeminiVideo("video", {}, {}, fetch=fetch)
        out = os.path.join(self.tmp, "a.mp4")
        with self.assertRaises(PermissionError):
            v.generate_video("ship", out)
        self.assertEqual(sent, [])  # nothing was sent before the permission
        grants.set_allowed("video", True)
        self.assertEqual(v.generate_video("ship", out), out)
        with open(out, "rb") as f:
            self.assertEqual(f.read(), b"MP4DATA")
        url, body, hdr = sent[0]
        self.assertTrue(url.endswith("/v1beta/interactions"))
        self.assertEqual(body["model"], "gemini-omni-1.1-flash")
        self.assertEqual(body["response_format"]["type"], "video")
        self.assertEqual(hdr["x-goog-api-key"], "test-key")

    def test_flow_web_writes_request(self):
        f = providers.FlowWeb("flow-web", {}, {})
        out = os.path.join(self.tmp, "s1.mp4")
        self.assertIsNone(f.generate_video("青い艦", out))
        with open(os.path.join(self.tmp, "s1.web_request.md"), encoding="utf-8") as fh:
            txt = fh.read()
        self.assertIn("青い艦", txt)
        self.assertIn(os.path.abspath(out), txt)

    def test_app_model_choice_reaches_mounts(self):
        st = {"mounts": [{"name": "gemini", "provider": "gemini_api", "model": "m-text"}],
              "mount_opts": {"video": {"model": "veo-x"}}, "planner": "gemini"}
        providers.save_settings(st)
        _, h = core.load_config(os.path.join(tempfile.gettempdir(), "no-such-config.json"))
        self.assertEqual(h["planner"], "gemini")
        ms = providers.mounts(h)
        self.assertEqual(ms["gemini"].opts["model"], "m-text")
        self.assertEqual(ms["video"].model(), "veo-x")


class AppServer(unittest.TestCase):
    def setUp(self):
        fresh_home()
        self.runs = tempfile.mkdtemp()
        self.app = app_server.App(self.runs, os.path.join(tempfile.gettempdir(), "no-such-config.json"))
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), app_server.make_handler(self.app))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.srv.server_port}"

    def tearDown(self):
        self.srv.shutdown()
        shutil.rmtree(self.runs, ignore_errors=True)

    def call(self, path, body=None, headers=None):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.load(r) if "json" in r.headers.get("Content-Type", "") else r.read()
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_page_and_overview(self):
        code, page = self.call("/")
        self.assertEqual(code, 200)
        self.assertIn(b"SF Clip", page)
        code, o = self.call("/api/overview")
        self.assertEqual({c["id"] for c in o["cards"]}, {"web", "openclaw", "colab", "gemini"})
        self.assertTrue(any(m["name"] == "video" for m in o["mounts"]))

    def test_key_and_grant_round_trip(self):
        self.assertEqual(self.call("/api/key", {"name": "gemini", "value": "abc"})[0], 200)
        self.assertEqual(keys.get("gemini"), "abc")
        _, o = self.call("/api/overview")
        self.assertTrue(next(c for c in o["cards"] if c["id"] == "gemini")["key_where"])
        self.call("/api/grant", {"service": "video", "on": True})
        self.assertTrue(grants.allowed("video"))
        self.assertNotIn("abc", json.dumps(o))  # the key itself never goes back to the page

    def test_other_origin_refused(self):
        code, _ = self.call("/api/grant", {"service": "video", "on": True}, {"Origin": "http://evil.example"})
        self.assertEqual(code, 403)
        self.assertFalse(grants.allowed("video"))

    def test_new_run_and_file_scope(self):
        _, r = self.call("/api/run/new", {"name": "demo"})
        self.assertTrue(r["url"].startswith("http://127.0.0.1:"))
        _, o = self.call("/api/overview")
        self.assertEqual(o["runs"][0]["stage"], "new")
        self.assertEqual(self.call("/api/run/new", {"name": "../x"})[0], 400)
        self.assertEqual(self.call("/file?p=" + __file__)[0], 404)  # outside the runs folder


class WebHandoff(unittest.TestCase):
    def setUp(self):
        fresh_home()
        self.dl = tempfile.mkdtemp()
        self.drive = tempfile.mkdtemp()
        self.out = tempfile.mkdtemp()

    def test_download_is_picked_up(self):
        from harness import webhandoff
        import time as _t
        since = _t.time() - 1
        old = os.path.join(self.dl, "old.png")
        open(old, "wb").write(b"old")
        os.utime(old, (since - 100, since - 100))
        threading.Timer(0.3, lambda: open(os.path.join(self.dl, "Generated.png"), "wb").write(b"PNGDATA")).start()
        got = webhandoff.wait_for("image", os.path.join(self.out, "a.png"), since, [self.dl], timeout_s=10, poll_s=0.2)
        self.assertEqual(open(got, "rb").read(), b"PNGDATA")

    def test_aistudio_chat_image(self):
        from harness import webhandoff
        import time as _t
        since = _t.time() - 1
        chat = {"chunkedPrompt": {"chunks": [{"role": "user", "text": "ship"},
                                             {"role": "model", "parts": [{"inlineData": {"mimeType": "image/png", "data": base64.b64encode(b"IMG").decode()}}]}]}}
        json.dump(chat, open(os.path.join(self.drive, "ship chat"), "w"))
        got = webhandoff.wait_for("image", os.path.join(self.out, "b.png"), since, [], self.drive, timeout_s=5, poll_s=0.2)
        self.assertEqual(open(got, "rb").read(), b"IMG")

    def test_timeout_says_so(self):
        from harness import webhandoff
        import time as _t
        with self.assertRaises(TimeoutError):
            webhandoff.wait_for("video", os.path.join(self.out, "c.mp4"), _t.time(), [self.dl], timeout_s=0.5, poll_s=0.1)

    def test_app_try_image_opens_web_and_waits(self):
        providers.save_settings({"watch_dirs": [self.dl]})
        runs = tempfile.mkdtemp()
        app = app_server.App(runs, os.path.join(tempfile.gettempdir(), "no-such-config.json"))
        rec = app.try_one("image", "青い艦", None)
        self.assertEqual(rec["handoff"]["site"], "AI Studio")
        self.assertTrue(rec["handoff"]["url"].startswith("https://aistudio.google.com"))
        self.assertTrue(os.path.exists(rec["handoff"]["request"]))
        open(os.path.join(self.dl, "x.png"), "wb").write(b"P")
        import time as _t
        for _ in range(50):
            if app.tasks.items[rec["id"]]["state"] != "running":
                break
            _t.sleep(0.2)
        self.assertEqual(app.tasks.items[rec["id"]]["state"], "done")
        self.assertTrue(app.tasks.items[rec["id"]]["result"]["file"].startswith(runs))


class Fixes(unittest.TestCase):
    def test_colab_notes_are_not_sessions(self):
        out = "[colab] Using cached credentials\nWarning: something deprecated\nNAME  GPU  STATUS\ncgi   L4   RUNNING\nNo other sessions"
        self.assertEqual(runtimes.session_names(out), ["cgi"])
        self.assertEqual(runtimes.session_names("[colab] No active sessions\nWarning: x"), [])

    def test_http_error_keeps_reason(self):
        import io
        import urllib.error
        body = json.dumps({"error": {"code": 429, "message": "Quota exceeded for metric: generate_content_free_tier_requests, limit: 0",
                                     "details": [{"violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}]}})
        e = urllib.error.HTTPError("https://x", 429, "Too Many Requests", {}, io.BytesIO(body.encode()))
        msg = str(providers.ServiceError.from_http(e, "video"))
        self.assertIn("429", msg)
        self.assertIn("limit: 0", msg)
        self.assertIn("FreeTier", msg)
        self.assertIn("無料枠", msg)

    def test_text_model_recommendation(self):
        self.assertEqual(app_server.recommend_text(["gemini-3.5-flash", "gemini-flash-latest"]), "gemini-flash-latest")
        self.assertEqual(app_server.recommend_text(["gemini-2.5-flash", "gemini-3.5-flash-preview"]), "gemini-2.5-flash")


if __name__ == "__main__":
    unittest.main()
