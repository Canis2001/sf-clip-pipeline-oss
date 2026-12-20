"""Fixes found by running the harness end to end on a real reference (2026-12-20):
- run_jobs(only=...) that matches nothing ran nothing and reported "44/44 done"
- run_jobs(only=<a job>) started that job although a job it needs was neither done nor in the run
- the Colab session list showed the CLI's notices ("[colab]", "Warning:") as sessions
- the Colab upscale waited 4 h for a file that was never sent, and ~13 min before making a session
- the GPU check stops a render that is slow while the GPU idles, and Freestyle (CPU-only) ink
"""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SFCP_HOME", tempfile.mkdtemp(prefix="sfcp_run_fixes_home_"))
from harness import executors, gpucheck, runtimes  # noqa: E402
from harness.core import save_json  # noqa: E402
from harness.run import run_jobs  # noqa: E402

FAKE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake_job.py")


def two_job_run():
    run = tempfile.mkdtemp()
    save_json(os.path.join(run, "jobs.json"), {"jobs": [
        {"id": "a:S1", "kind": "step.a", "scene": "S1", "needs": [], "outputs": ["work/S1/a.txt"], "executor": "local", "args": {}},
        {"id": "b:S1", "kind": "step.b", "scene": "S1", "needs": ["a:S1"], "outputs": ["work/S1/b.txt"], "executor": "local", "args": {}}]})
    cfg = {"rough_gate": False, "gpu_check": False, "limits": {"local": 1},
           "commands": {"step.a": [sys.executable, FAKE, "{run}/work/S1/a.txt"],
                        "step.b": [sys.executable, FAKE, "{run}/work/S1/b.txt"]}}
    tools = {"python": sys.executable, "ffmpeg": "ffmpeg", "blender": "blender"}
    return run, cfg, tools


class OnlySelection(unittest.TestCase):
    def test_only_that_matches_nothing_is_an_error_not_all_done(self):
        run, cfg, tools = two_job_run()
        _, s = run_jobs(run, cfg, tools, only="fx", log=lambda m: None)
        self.assertEqual(s["done"], 0)
        self.assertIn("error", s)
        self.assertFalse(os.path.exists(os.path.join(run, "work", "S1", "a.txt")))

    def test_only_job_whose_need_is_not_done_is_blocked_not_started(self):
        run, cfg, tools = two_job_run()
        _, s = run_jobs(run, cfg, tools, only="b:S1", log=lambda m: None)
        self.assertEqual(s["failed"], ["b:S1"])
        self.assertEqual(s["ran"], 0)
        self.assertFalse(os.path.exists(os.path.join(run, "work", "S1", "b.txt")))
        st = json.load(open(os.path.join(run, "run_state.json"), encoding="utf-8"))
        self.assertIn("needs a:S1", st["jobs"]["b:S1"]["note"])

    def test_only_job_runs_once_its_need_is_done(self):
        run, cfg, tools = two_job_run()
        run_jobs(run, cfg, tools, only="a:S1", log=lambda m: None)
        _, s = run_jobs(run, cfg, tools, only="b:S1", log=lambda m: None)
        self.assertEqual((s["failed"], s["ran"]), ([], 1))


class ColabSessions(unittest.TestCase):
    NOISY = ("[colab] A new version of Colab CLI is available: 0.8.1 (current: 0.8.0)\n"
             "[colab] Run 'colab update' to update.\n"
             "Warning: Could not read the OAuth token from the OS keyring (No recommended backend was available. "
             "See https://pypi.org/project/keyring for details.).\n"
             "Warning: Could not save the OAuth token to the OS keyring. You will be asked to sign in again.\n")

    def test_notices_are_not_sessions(self):
        self.assertEqual(runtimes.parse_sessions(self.NOISY), [])

    def test_cli_08_rows_are_sessions(self):
        out = self.NOISY + "[copy8j] gpu-t4-s-usw1b1-3fqv1bq4fia5n | Hardware: T4 | Shape: Standard | Variant: GPU\n"
        self.assertEqual(runtimes.parse_sessions(out), ["copy8j"])

    def test_table_rows_are_sessions(self):
        out = self.NOISY + "NAME   GPU   STATE\ncgi    L4    running\ncopy8j T4    idle\n"
        self.assertEqual(runtimes.parse_sessions(out), ["cgi", "copy8j"])


class FakeColab(executors.ColabExecutor):
    """Records the colab_cgi.sh calls; the remote job.log is a string the test writes."""
    def __init__(self, run, joblog, sessions, launch="UP_OK up_code.tgz\nUP_OK comp.mp4\nUPVIDEO_LAUNCHED"):
        super().__init__(run, {"colab_session": "cgi", "colab_cli": "colab", "ffmpeg": "ffmpeg", "blender": "blender", "python": sys.executable},
                         {"colab": {"poll_s": 0, "timeout_s": 5}}, log=lambda m: None)
        self.calls, self.joblog, self.launch, self.sessions = [], joblog, launch, sessions

    def _path(self, p):
        return p

    def sh(self, *args, timeout=900):
        self.calls.append(args)
        if args[0] == "new":
            return "W_OK Tesla T4"
        if args[0] == "upvideo":
            return self.launch
        if args[0] == "status":
            return self.joblog()
        return ""


class ColabUpscale(unittest.TestCase):
    def setUp(self):
        self.tmp_home = tempfile.mkdtemp(prefix="sfcp_up_home_")
        self.env = mock.patch.dict(os.environ, {"SFCP_HOME": self.tmp_home})
        self.env.start()
        self.run = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.run, "work", "S1", "comp"))
        open(os.path.join(self.run, "work", "S1", "comp", "comp.mp4"), "w").write("x")
        self.job = {"id": "upscale:S1", "kind": "upscale", "scene": "S1", "needs": [], "executor": "colab",
                    "outputs": ["work/S1/up/upscaled.mp4"], "args": {"src": "work/S1/comp/comp.mp4", "scale": 2}}
        self.p = [mock.patch("harness.grants.need", lambda s: None),
                  mock.patch("harness.runtimes.record", lambda *a, **k: None),
                  mock.patch("harness.runtimes.record_ledger", lambda *a, **k: None)]
        for p in self.p:
            p.start()

    def tearDown(self):
        for p in self.p:
            p.stop()
        self.env.stop()
        import shutil
        shutil.rmtree(self.tmp_home, ignore_errors=True)

    def status(self, signed=True, sessions=()):
        return mock.patch("harness.runtimes.colab_status", lambda cli="": {
            "installed": True, "signed_in": signed, "sessions": list(sessions), "detail": "" if signed else "sign in again"})

    def test_no_session_makes_one_at_once(self):
        ex = FakeColab(self.run, lambda: "VIDEO_UP_START\nVIDEO_UP_DONE\n", [])
        with self.status(sessions=[]):
            ex.ensure()
        self.assertEqual(ex.calls[0][0], "new")  # no remote status probing first
        self.assertTrue(ex.started)

    def test_session_that_did_not_come_up_fails_the_next_jobs_too(self):
        ex = FakeColab(self.run, lambda: "", [])
        ex.sh = lambda *a, **k: (ex.calls.append(a), "colab: command not found")[1]
        with self.status(sessions=[]):
            r1, r2 = ex.execute(self.job), ex.execute(self.job)
        self.assertEqual((r1["status"], r2["status"]), ("failed", "failed"))
        self.assertIn("did not come up", r2["note"])
        self.assertNotIn("upvideo", [c[0] for c in ex.calls])  # no upload into a session that is not there
        self.assertTrue(ex.started)  # recorded, so close() still stops whatever came up

    def test_existing_session_is_reused(self):
        ex = FakeColab(self.run, lambda: "", [])
        with self.status(sessions=["cgi"]):
            ex.ensure()
        self.assertEqual(ex.calls, [])

    def test_lost_sign_in_fails_now_with_the_cause(self):
        ex = FakeColab(self.run, lambda: "", [])
        with self.status(signed=False):
            r = ex.execute(self.job)
        self.assertEqual(r["status"], "failed")
        self.assertIn("colab", r["note"])
        self.assertEqual(ex.calls, [])

    def test_missing_upscaler_fails_at_once_not_after_hours(self):
        log = "older run\nVIDEO_UP_DONE\nVIDEO_UP_START\npython: can't open file '/content/w/step5_upscale/upscale.py'\n"
        ex = FakeColab(self.run, lambda: log, [])
        with self.status(sessions=["cgi"]):
            r = ex.execute(self.job)
        self.assertEqual(r["status"], "failed")
        self.assertIn("can't open file", r["note"])
        self.assertEqual(sum(1 for c in ex.calls if c[0] == "status"), 2)  # one before launch, one poll

    def test_wait_has_a_short_limit(self):
        ex = FakeColab(self.run, lambda: "VIDEO_UP_START\nworking\n", [])
        with self.status(sessions=["cgi"]):
            r = ex.execute(self.job)
        self.assertEqual(r["status"], "failed")
        self.assertIn("timeout", r["note"])

    def test_script_sends_the_upscaler_with_every_clip(self):
        src = open(os.path.join(executors.REPO, "tools", "colab_cgi.sh"), encoding="utf-8").read()
        block = src.split("upvideo)")[1].split(";;")[0]
        self.assertIn("step5_upscale", block.split("ex ")[0])  # packed and uploaded before the remote command
        self.assertIn("tar xzf up_code.tgz", block)
        self.assertIn("VIDEO_UP_FAIL", block)


class GpuCheck(unittest.TestCase):
    def test_slow_frames_with_idle_gpu_are_stopped(self):
        job = {"id": "render:S1", "kind": "render.beauty", "args": {"frames": [1, 10], "res": [960, 540]}}
        log = "\n".join(f"00:{10 + 6 * i:02d}.000  render           | Saved: 'f{i}.png'" for i in range(3))
        with mock.patch("harness.commands.build", lambda *a, **k: (["blender", "-b", "x", "--", "out", "--frames", "1", "10"], None)), \
                mock.patch("shutil.which", lambda x: "/usr/bin/" + x), \
                mock.patch("harness.gpucheck.gpu_info", lambda: ("RTX", 3)), \
                mock.patch("subprocess.run", lambda *a, **k: mock.Mock(returncode=0, stdout=log)):
            r = gpucheck.probe_job("run", job, {})
        self.assertFalse(r["ok"])
        self.assertIn("over budget", r["detail"])

    def test_freestyle_is_refused(self):
        job = {"id": "render:S1", "kind": "render.beauty", "args": {"frames": [1, 10], "res": [960, 540]}}
        log = "\n".join(f"00:{10 + i:02d}.000  render           | Saved: 'f{i}.png'" for i in range(3))
        argv = ["blender", "-b", "x", "--", "out", "--frames", "1", "10", "--ink", "freestyle"]
        with mock.patch("harness.commands.build", lambda *a, **k: (argv, None)), \
                mock.patch("shutil.which", lambda x: "/usr/bin/" + x), \
                mock.patch("harness.gpucheck.gpu_info", lambda: ("RTX", 50)), \
                mock.patch("subprocess.run", lambda *a, **k: mock.Mock(returncode=0, stdout=log)):
            r = gpucheck.probe_job("run", job, {})
        self.assertFalse(r["ok"])
        self.assertIn("Freestyle", r["detail"])

    def test_fast_gpu_render_passes(self):
        job = {"id": "render:S1", "kind": "render.beauty", "args": {"frames": [1, 10], "res": [960, 540]}}
        log = "\n".join(f"00:{10 + i:02d}.400  render           | Saved: 'f{i}.png'" for i in range(3))
        with mock.patch("harness.commands.build", lambda *a, **k: (["blender", "-b", "x", "--", "out"], None)), \
                mock.patch("shutil.which", lambda x: "/usr/bin/" + x), \
                mock.patch("harness.gpucheck.gpu_info", lambda: ("RTX", 60)), \
                mock.patch("subprocess.run", lambda *a, **k: mock.Mock(returncode=0, stdout=log)):
            r = gpucheck.probe_job("run", job, {})
        self.assertTrue(r["ok"], r)


class SlotsAndRunWiring(unittest.TestCase):
    def setUp(self):
        self.tmp_home = tempfile.mkdtemp(prefix="sfcp_slots_home_")
        self.env = mock.patch.dict(os.environ, {"SFCP_HOME": self.tmp_home})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        import shutil
        shutil.rmtree(self.tmp_home, ignore_errors=True)

    def test_is_heavy_job_classification(self):
        from harness import slots
        for kind in ("render.beauty", "render.layer", "upscale", "fluid.bake", "scene.bake"):
            self.assertTrue(slots.is_heavy_job({"kind": kind}), kind)
        self.assertTrue(slots.is_heavy_job({"kind": "custom.step", "args": {"heavy": True}}))
        self.assertFalse(slots.is_heavy_job({"kind": "edit.timeline"}))
        self.assertFalse(slots.is_heavy_job({"kind": "motion.block"}))

    def test_slot_lease_releases_on_exception(self):
        from harness import slots
        with self.assertRaises(RuntimeError):
            with slots.slot_lease("render:S1", limit=1) as s:
                self.assertIsNotNone(s)
                self.assertEqual(slots.status(limit=1)["in_use"], 1)
                raise RuntimeError("boom")
        self.assertEqual(slots.status(limit=1)["in_use"], 0)

    def test_release_refuses_other_live_pid(self):
        from harness import slots
        s = slots.acquire("render:S1", limit=1)
        self.assertIsNotNone(s)
        # Write a different alive PID (parent process or self+mock _alive)
        data = json.load(open(s, encoding="utf-8"))
        data["pid"] = os.getpid() + 999999
        json.dump(data, open(s, "w", encoding="utf-8"))
        with mock.patch("harness.slots._alive", lambda pid: True):
            self.assertFalse(slots.release(s))
        self.assertTrue(os.path.exists(s))
        os.remove(s)

    def test_run_jobs_serializes_heavy_jobs_and_releases_slots(self):
        import threading
        from harness import slots
        run = tempfile.mkdtemp()
        save_json(os.path.join(run, "jobs.json"), {"jobs": [
            {"id": "render:S1", "kind": "render.beauty", "scene": "S1", "needs": [], "outputs": ["work/S1/f"], "executor": "local", "args": {}},
            {"id": "render:S2", "kind": "render.beauty", "scene": "S2", "needs": [], "outputs": ["work/S2/f"], "executor": "local", "args": {}},
        ]})
        cfg = {"rough_gate": False, "gpu_check": False, "pc_heavy_limit": 1, "slot_poll_s": 0.02,
               "limits": {"local": 2}, "routing": {"render.beauty": "local"}}
        tools = {"python": sys.executable, "ffmpeg": "ffmpeg", "blender": "blender"}
        active = {"n": 0, "max": 0}
        alock = threading.Lock()

        class TrackingLocal(executors.Executor):
            name = "local"

            def execute(self, job):
                import time
                with alock:
                    active["n"] += 1
                    active["max"] = max(active["max"], active["n"])
                time.sleep(0.08)
                out = os.path.join(self.run, job["outputs"][0])
                os.makedirs(out, exist_ok=True)
                open(os.path.join(out, "0001.png"), "w").write("ok")
                with alock:
                    active["n"] -= 1
                if job["id"] == "render:S1":
                    raise RuntimeError("simulated crash")
                return {"status": "done", "outputs": job["outputs"], "log": "", "note": "ok"}

        with mock.patch.dict(executors.EXECUTORS, {"local": TrackingLocal}):
            _, s = run_jobs(run, cfg, tools, log=lambda m: None)
        self.assertEqual(active["max"], 1)  # pc_heavy_limit=1 enforced
        self.assertEqual(s["failed"], ["render:S1"])
        self.assertEqual(s["done"], 1)
        self.assertEqual(slots.status(limit=1)["in_use"], 0)  # released in finally even on crash

    def test_busy_slot_overflows_eligible_job_to_colab(self):
        from harness import slots
        held = slots.acquire("other_thread:render", limit=1)
        try:
            run = tempfile.mkdtemp()
            os.makedirs(os.path.join(run, "work", "S1", "comp"))
            open(os.path.join(run, "work", "S1", "comp", "comp.mp4"), "w").write("x")
            save_json(os.path.join(run, "jobs.json"), {"jobs": [
                {"id": "upscale:S1", "kind": "upscale", "scene": "S1", "needs": [],
                 "outputs": ["work/S1/up/upscaled.mp4"], "executor": "local",
                 "args": {"src": "work/S1/comp/comp.mp4", "scale": 2}},
            ]})
            cfg = {"rough_gate": False, "gpu_check": False, "pc_heavy_limit": 1,
                   "overflow_to_colab": True, "limits": {"local": 1, "colab": 1},
                   "colab": {"poll_s": 0, "timeout_s": 5}}
            tools = {"python": sys.executable, "ffmpeg": "ffmpeg", "blender": "blender",
                     "colab_session": "cgi", "colab_cli": "colab"}

            class OkColab(executors.Executor):
                name = "colab"
                KINDS = {"upscale", "render.beauty"}

                def execute(self, job):
                    out = os.path.join(self.run, job["outputs"][0])
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    open(out, "w").write("up")
                    return {"status": "done", "outputs": job["outputs"], "log": "", "note": "colab ok"}

            with mock.patch("harness.grants.allowed", lambda s: True), \
                    mock.patch.dict(executors.EXECUTORS, {"colab": OkColab}):
                st, s = run_jobs(run, cfg, tools, log=lambda m: None)
            self.assertEqual(s["failed"], [])
            self.assertEqual(s["overflows"], 1)
            self.assertEqual(st["jobs"]["upscale:S1"]["overflow_from"], "local")
            self.assertEqual(st["jobs"]["upscale:S1"]["executor"], "colab")
        finally:
            slots.release(held)


class UpscaleFallback(unittest.TestCase):
    def setUp(self):
        self.tmp_home = tempfile.mkdtemp(prefix="sfcp_fb_home_")
        self.env = mock.patch.dict(os.environ, {"SFCP_HOME": self.tmp_home})
        self.env.start()
        self.run = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.run, "work", "S1", "comp"))
        open(os.path.join(self.run, "work", "S1", "comp", "comp.mp4"), "w").write("x")
        save_json(os.path.join(self.run, "jobs.json"), {"jobs": [
            {"id": "upscale:S1", "kind": "upscale", "scene": "S1", "needs": [],
             "outputs": ["work/S1/up/upscaled.mp4"], "executor": "colab",
             "args": {"src": "work/S1/comp/comp.mp4", "scale": 2}},
        ]})
        self.tools = {"python": sys.executable, "ffmpeg": "ffmpeg", "blender": "blender",
                      "colab_session": "cgi", "colab_cli": "colab"}

    def tearDown(self):
        self.env.stop()
        import shutil
        shutil.rmtree(self.tmp_home, ignore_errors=True)

    def test_colab_upscale_failure_falls_back_to_local_gpu(self):
        cfg = {"rough_gate": False, "gpu_check": False, "pc_heavy_limit": 1, "upscale_fallback": True,
               "limits": {"local": 1, "colab": 1}, "colab": {"poll_s": 0, "timeout_s": 5}}

        class FailingFakeColab(FakeColab):
            def __init__(self, run, tools, cfg_h, log=print):
                super().__init__(run, lambda: "VIDEO_UP_START\nVIDEO_UP_FAIL\n", [])

        class OkLocal(executors.Executor):
            name = "local"

            def execute(self, job):
                out = os.path.join(self.run, job["outputs"][0])
                os.makedirs(os.path.dirname(out), exist_ok=True)
                open(out, "w").write("local_upscaled")
                return {"status": "done", "outputs": job["outputs"], "log": "local.log", "note": "exit 0"}

        with mock.patch("harness.grants.need", lambda s: None), \
                mock.patch("harness.runtimes.colab_status", lambda cli="": {
                    "installed": True, "signed_in": False, "sessions": [], "detail": "sign in required"}), \
                mock.patch.dict(executors.EXECUTORS, {"colab": FailingFakeColab, "local": OkLocal}):
            st, s = run_jobs(self.run, cfg, self.tools, log=lambda m: None)
        self.assertEqual(s["failed"], [])
        self.assertEqual(s["done"], 1)
        self.assertEqual(s["fallbacks"], 1)
        rec = st["jobs"]["upscale:S1"]
        self.assertEqual(rec["executor"], "local")
        self.assertEqual(rec["fallback_from"], "colab")
        self.assertIn("not usable", rec["colab_note"])
        self.assertEqual(len(rec["attempts"]), 2)

    def test_fallback_disabled_leaves_job_failed(self):
        cfg = {"rough_gate": False, "gpu_check": False, "pc_heavy_limit": 1, "upscale_fallback": False,
               "limits": {"local": 1, "colab": 1}, "colab": {"poll_s": 0, "timeout_s": 5}}

        class FailingFakeColab(FakeColab):
            def __init__(self, run, tools, cfg_h, log=print):
                super().__init__(run, lambda: "", [])

        with mock.patch("harness.grants.need", lambda s: None), \
                mock.patch("harness.runtimes.colab_status", lambda cli="": {
                    "installed": True, "signed_in": False, "sessions": [], "detail": "no auth"}), \
                mock.patch.dict(executors.EXECUTORS, {"colab": FailingFakeColab}):
            _, s = run_jobs(self.run, cfg, self.tools, log=lambda m: None)
        self.assertEqual(s["failed"], ["upscale:S1"])
        self.assertEqual(s["fallbacks"], 0)


class ColabTransferModes(unittest.TestCase):
    def setUp(self):
        self.tmp_home = tempfile.mkdtemp(prefix="sfcp_tr_home_")
        self.drive = tempfile.mkdtemp(prefix="sfcp_drive_")
        self.run = tempfile.mkdtemp(prefix="sfcp_run_")
        self.env = mock.patch.dict(os.environ, {"SFCP_HOME": self.tmp_home})
        self.env.start()
        os.makedirs(os.path.join(self.run, "work", "S1", "comp"))
        self.src = os.path.join(self.run, "work", "S1", "comp", "comp.mp4")
        open(self.src, "wb").write(b"a" * 2048)

    def tearDown(self):
        self.env.stop()
        import shutil
        shutil.rmtree(self.tmp_home, ignore_errors=True)
        shutil.rmtree(self.drive, ignore_errors=True)

    def test_resolve_transfer_mode(self):
        j_up = {"kind": "upscale", "id": "upscale:S1", "args": {}}
        j_rn = {"kind": "render.beauty", "id": "render:S1", "args": {}}
        self.assertEqual(executors.resolve_transfer_mode(j_up, {"transfer_mode": "drive"}), "drive")
        self.assertEqual(executors.resolve_transfer_mode(j_up, {"transfer_mode": "pull"}), "pull")
        self.assertEqual(executors.resolve_transfer_mode(j_up, {"transfer_mode": "direct"}), "direct")
        self.assertEqual(
            executors.resolve_transfer_mode(j_up, {"transfer_mode": "auto", "drive_root": self.drive,
                                                   "direct_upload_max_bytes": 100}, src_path=self.src),
            "drive",
        )
        self.assertEqual(
            executors.resolve_transfer_mode(j_rn, {"transfer_mode": "auto", "pull_repo_url": "https://example.com/r.git"}),
            "pull",
        )

    def test_stage_and_collect_drive_with_sha256(self):
        st = executors.stage_to_drive(self.src, "demo_run", "upscale:S1", {"drive_root": self.drive})
        self.assertTrue(os.path.isfile(st["pc_path"]))
        self.assertTrue(os.path.isfile(st["manifest_pc"]))
        self.assertTrue(st["colab_path"].startswith("/content/drive/MyDrive/sfcp_colab/"))
        # Simulate Colab writing output + sha256 sidecar
        out_f = os.path.join(st["out_dir_pc"], "upscaled.mp4")
        open(out_f, "wb").write(b"upscaled-data")
        want = executors.sha256_file(out_f)
        open(out_f + ".sha256", "w", encoding="utf-8").write(f"{want}  upscaled.mp4\n")
        dst = os.path.join(self.run, "work", "S1", "up", "upscaled.mp4")
        ok = executors.collect_from_drive(st["out_dir_pc"], "upscaled.mp4", dst)
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["sha256"], want)
        bad = executors.collect_from_drive(st["out_dir_pc"], "upscaled.mp4", dst, expected_sha256="0" * 64)
        self.assertFalse(bad["ok"])
        self.assertIn("SHA256_MISMATCH", bad["detail"])

    def test_colab_drive_upscale_avoids_direct_upvideo(self):
        job = {"id": "upscale:S1", "kind": "upscale", "scene": "S1", "needs": [],
               "outputs": ["work/S1/up/upscaled.mp4"], "args": {"src": "work/S1/comp/comp.mp4", "scale": 2}}
        ex = FakeColab(self.run, lambda: "VIDEO_UP_START\nVIDEO_UP_DONE\n", [])
        ex.c = {"poll_s": 0, "timeout_s": 5, "transfer_mode": "drive", "drive_root": self.drive}

        launched = {"ok": False}

        def fake_sh(*args, timeout=900):
            ex.calls.append(args)
            if args[0] == "upvideo_drive":
                # Simulate Colab writing output to the staged Drive dir
                launched["ok"] = True
                out_dir = os.path.join(self.drive, "sfcp_colab", os.path.basename(self.run), "out", "upscale_S1")
                os.makedirs(out_dir, exist_ok=True)
                open(os.path.join(out_dir, "upscaled.mp4"), "wb").write(b"done")
                return "UP_OK up_code.tgz\nUPVIDEO_LAUNCHED"
            if args[0] == "status":
                return "VIDEO_UP_START\nVIDEO_UP_DONE\n" if launched["ok"] else ""
            return ""

        ex.sh = fake_sh
        with mock.patch("harness.grants.need", lambda s: None), \
                mock.patch("harness.runtimes.colab_status", lambda cli="": {
                    "installed": True, "signed_in": True, "sessions": ["cgi"], "detail": ""}):
            r = ex.execute(job)
        self.assertEqual(r["status"], "done")
        self.assertIn("upvideo_drive", [c[0] for c in ex.calls])
        self.assertNotIn("upvideo", [c[0] for c in ex.calls])

    def test_colab_pull_mode_sends_only_tiny_manifest(self):
        job = {"id": "render:S1", "kind": "render.beauty", "scene": "S1", "needs": [],
               "outputs": ["work/S1/render/frames"], "args": {"frames": [1, 2], "res": [640, 360], "shotlist": "scenes/S1/shotlist.json"}}
        ex = FakeColab(self.run, lambda: "PULL_START\nPULL_DONE\n", [])
        ex.c = {"poll_s": 0, "timeout_s": 5, "transfer_mode": "pull", "drive_root": self.drive,
                "pull_repo_url": "https://github.com/Canis2001/sf-clip-pipeline-oss"}
        seen_manifest = []
        launched = {"ok": False}

        def fake_sh(*args, timeout=900):
            ex.calls.append(args)
            if args[0] == "pull_send":
                seen_manifest.append(args[1])
                return "UP_OK job_manifest.json\nUP_OK colab_pull_job.sh"
            if args[0] == "pull_start":
                launched["ok"] = True
                out_dir = os.path.join(self.drive, "sfcp_colab", os.path.basename(self.run), "out", "render_S1")
                os.makedirs(out_dir, exist_ok=True)
                open(os.path.join(out_dir, "0001.png"), "wb").write(b"png")
                return "PULL_LAUNCHED"
            if args[0] == "status":
                return "PULL_START\nPULL_DONE\n" if launched["ok"] else ""
            return ""

        ex.sh = fake_sh
        with mock.patch("harness.grants.need", lambda s: None), \
                mock.patch("harness.runtimes.colab_status", lambda cli="": {
                    "installed": True, "signed_in": True, "sessions": ["cgi"], "detail": ""}):
            r = ex.execute(job)
        self.assertEqual(r["status"], "done")
        self.assertIn("pull_send", [c[0] for c in ex.calls])
        self.assertIn("pull_start", [c[0] for c in ex.calls])
        self.assertTrue(seen_manifest and os.path.getsize(seen_manifest[0]) < 4096)

    def test_direct_upload_strict_limit_refuses_large_file(self):
        job = {"id": "upscale:S1", "kind": "upscale", "scene": "S1", "needs": [],
               "outputs": ["work/S1/up/upscaled.mp4"], "args": {"src": "work/S1/comp/comp.mp4", "scale": 2}}
        ex = FakeColab(self.run, lambda: "", [])
        ex.c = {"poll_s": 0, "timeout_s": 5, "transfer_mode": "direct",
                "strict_direct_limit": True, "direct_upload_max_bytes": 100}
        with mock.patch("harness.grants.need", lambda s: None), \
                mock.patch("harness.runtimes.colab_status", lambda cli="": {
                    "installed": True, "signed_in": True, "sessions": ["cgi"], "detail": ""}):
            r = ex.execute(job)
        self.assertEqual(r["status"], "failed")
        self.assertIn("direct upload refused", r["note"])

    def test_shell_scripts_have_drive_and_pull_modes(self):
        cgi = open(os.path.join(executors.REPO, "tools", "colab_cgi.sh"), encoding="utf-8").read()
        for tok in ("upvideo_drive)", "pull_send)", "pull_start)", "DRIVE_NOT_MOUNTED"):
            self.assertIn(tok, cgi)
        pull = open(os.path.join(executors.REPO, "tools", "colab_pull_job.sh"), encoding="utf-8").read()
        for tok in ("JOB_MANIFEST", "PULL_START", "PULL_DONE", "PULL_FAIL", "OUT_NAME"):
            self.assertIn(tok, pull)
        up_drive_block = cgi.split("upvideo_drive)")[1].split(";;")[0]
        self.assertNotIn("|| true", up_drive_block)
        self.assertIn("base64", up_drive_block)
        self.assertIn("shlex.quote", up_drive_block)

    def test_colab_pull_upscale_stages_drive_in_and_custom_out_name(self):
        job = {"id": "upscale:S1", "kind": "upscale", "scene": "S1", "needs": [],
               "outputs": ["work/S1/up/S1_up.mp4"], "args": {"src": "work/S1/comp/comp.mp4", "scale": 2}}
        ex = FakeColab(self.run, lambda: "", [])
        ex.c = {"poll_s": 0, "timeout_s": 5, "transfer_mode": "pull", "drive_root": self.drive,
                "pull_repo_url": "https://github.com/Canis2001/sf-clip-pipeline-oss"}
        manifests = []
        launched = {"ok": False}

        def fake_sh(*args, timeout=900):
            ex.calls.append(args)
            if args[0] == "pull_send":
                manifests.append(json.load(open(args[1], encoding="utf-8")))
                return "UP_OK job_manifest.json\nUP_OK colab_pull_job.sh"
            if args[0] == "pull_start":
                launched["ok"] = True
                out_dir = os.path.join(self.drive, "sfcp_colab", os.path.basename(self.run), "out", "upscale_S1")
                os.makedirs(out_dir, exist_ok=True)
                p = os.path.join(out_dir, "S1_up.mp4")
                open(p, "wb").write(b"upscaled-custom")
                open(p + ".sha256", "w", encoding="utf-8").write(executors.sha256_file(p) + "  S1_up.mp4\n")
                return "PULL_LAUNCHED"
            if args[0] == "status":
                return "PULL_START\nPULL_DONE\n" if launched["ok"] else ""
            return ""

        ex.sh = fake_sh
        with mock.patch("harness.grants.need", lambda s: None), \
                mock.patch("harness.runtimes.colab_status", lambda cli="": {
                    "installed": True, "signed_in": True, "sessions": ["cgi"], "detail": ""}):
            r = ex.execute(job)
        self.assertEqual(r["status"], "done", r)
        self.assertTrue(manifests and manifests[0]["drive_in"].endswith("/comp.mp4"))
        self.assertEqual(manifests[0]["out_name"], "S1_up.mp4")
        self.assertTrue(manifests[0]["src_sha256"])
        self.assertTrue(os.path.isfile(os.path.join(self.run, "work", "S1", "up", "S1_up.mp4")))
        ex.close()


class RuntimeLeaseQueueLedger(unittest.TestCase):
    def setUp(self):
        self.tmp_home = tempfile.mkdtemp(prefix="sfcp_rt_home_")
        self.env = mock.patch.dict(os.environ, {"SFCP_HOME": self.tmp_home})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        import shutil
        shutil.rmtree(self.tmp_home, ignore_errors=True)

    def test_ledger_strips_secret_kwargs_and_blocks_other_owner_stop(self):
        runtimes.record_ledger("new", "copy8j", gpu="T4", ok=True, by="other-thread", api_key="SHOULD_NOT_WRITE")
        hist = runtimes.ledger_history(10)
        self.assertEqual(len(hist), 1)
        self.assertNotIn("api_key", hist[0])
        blocked, why = runtimes.is_owned_by_other("copy8j", owner="my-thread")
        self.assertTrue(blocked)
        self.assertIn("other-thread", why)
        with mock.patch("harness.runtimes.colab", lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not call stop"))):
            rc, out = runtimes.colab_stop("copy8j", owner="my-thread")
            self.assertEqual(rc, 2)
            self.assertIn("refused", out)
            # release_all skips other owner's session by default
            runtimes.record("start", "copy8j", gpu="T4", by="other-thread")
            rel = runtimes.release_all(owner="my-thread", only_owned=True)
            self.assertIn("skipped", rel["copy8j"])

    def test_colab_executor_never_hijacks_other_owner_session(self):
        runtimes.record_ledger("new", "cgi", gpu="T4", ok=True, by="other-driver")
        run = tempfile.mkdtemp()
        ex = FakeColab(run, lambda: "", ["cgi"])
        ex.owner = "my-driver"
        with mock.patch("harness.grants.need", lambda s: None), \
                mock.patch("harness.runtimes.colab_status", lambda cli="": {
                    "installed": True, "signed_in": True, "sessions": ["cgi"], "detail": ""}):
            with self.assertRaises(RuntimeError) as cm:
                ex.ensure()
        self.assertIn("owned by another thread", str(cm.exception))
        ex.close()
        self.assertNotIn("stop", [c[0] for c in ex.calls])

    def test_colab_executor_acquires_and_releases_shared_lease(self):
        run1 = tempfile.mkdtemp()
        run2 = tempfile.mkdtemp()
        ex1 = FakeColab(run1, lambda: "", ["cgi"])
        ex1.owner = "owner-1"
        ex2 = FakeColab(run2, lambda: "", ["cgi"])
        ex2.owner = "owner-2"
        with mock.patch("harness.grants.need", lambda s: None), \
                mock.patch("harness.runtimes.colab_status", lambda cli="": {
                    "installed": True, "signed_in": True, "sessions": ["cgi"], "detail": ""}):
            ex1.ensure()
            self.assertIsNotNone(ex1._lease)
            with self.assertRaises(RuntimeError) as cm:
                ex2.ensure()
            self.assertIn("owned by another thread", str(cm.exception))
            ex1.close()
            self.assertIsNone(ex1._lease)
            self.assertEqual(runtimes.lease_status(session="cgi"), [])

    def test_lease_acquire_renew_release_and_wrong_id(self):
        l1 = runtimes.lease_acquire("cgi", owner="agent-a", job_id="j1", ttl_s=60)
        self.assertIsNotNone(l1)
        self.assertIsNone(runtimes.lease_acquire("cgi", owner="agent-b", job_id="j2", ttl_s=60))
        self.assertFalse(runtimes.lease_release({"session": "cgi", "service": "colab", "lease_id": "wrong"}))
        r1 = runtimes.lease_renew(l1, ttl_s=120)
        self.assertIsNotNone(r1)
        self.assertGreaterEqual(r1["expires_at"], l1["expires_at"])
        self.assertTrue(runtimes.lease_release(l1))
        self.assertEqual(runtimes.lease_status(session="cgi"), [])

    def test_queue_priority_fifo_and_cancel(self):
        runtimes.enqueue_runtime_job("cgi", "a", "job_low", priority=10)
        runtimes.enqueue_runtime_job("cgi", "b", "job_hi1", priority=1)
        runtimes.enqueue_runtime_job("cgi", "c", "job_hi2", priority=1)
        self.assertEqual([x["job_id"] for x in runtimes.queue_status("cgi")], ["job_hi1", "job_hi2", "job_low"])
        self.assertTrue(runtimes.cancel_runtime_job("cgi", "job_hi2"))
        self.assertEqual(runtimes.dequeue_runtime_job("cgi")["job_id"], "job_hi1")
        self.assertEqual(runtimes.dequeue_runtime_job("cgi")["job_id"], "job_low")
        self.assertIsNone(runtimes.dequeue_runtime_job("cgi"))


class KaggleExecutorStub(unittest.TestCase):
    def test_missing_credentials_fails_cleanly(self):
        run = tempfile.mkdtemp()
        job = {"id": "upscale:S1", "kind": "upscale", "scene": "S1", "needs": [],
               "outputs": ["work/S1/up/upscaled.mp4"], "args": {}}
        missing_cfg = os.path.join(run, "no_kaggle.json")
        with mock.patch.dict(os.environ, {"KAGGLE_USERNAME": "", "KAGGLE_KEY": ""}, clear=False):
            info = executors.kaggle_readiness({"config_path": missing_cfg, "cli": ""})
            self.assertFalse(info["has_credentials"])
            ex = executors.EXECUTORS["kaggle"](run, {}, {"kaggle": {"config_path": missing_cfg, "cli": ""}})
            r = ex.execute(job)
        self.assertEqual(r["status"], "failed")
        self.assertIn("kaggle.json", r["note"])
        self.assertIn("Never commit", r["note"])


if __name__ == "__main__":
    unittest.main()
