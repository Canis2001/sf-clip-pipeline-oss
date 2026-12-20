"""Every failure seen while building the fleet bench has a check (harness/qa.py, poses.py, gpucheck.py, run.py,
commands.py, runtimes.py). Each test here feeds that check a broken example and makes sure it stops it, and feeds it
a sound one and makes sure it lets it through, so a later change cannot quietly switch a check off.

No Blender, no GPU, no network. Run: python -m unittest tests.test_regressions
"""
import copy
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SFCP_HOME"] = tempfile.mkdtemp(prefix="sfcp_home_")  # never touch the real ~/.sfcp in tests
from harness import commands, core, gpucheck, poses, qa, runtimes  # noqa: E402

REPO = core.REPO
HAVE_FFMPEG = shutil.which("ffmpeg") is not None


def _by(rows, name):
    return next(r for r in rows if r["check"] == name)


# ------------------------------------------------------------------ pose sheet: flight, turrets, beams, shake
class PoseSheet(unittest.TestCase):
    """poses.check over a baked shot list (the chase demo, repaired the way poses.write repairs it)."""

    @classmethod
    def setUpClass(cls):
        sl = core.load_json(os.path.join(REPO, "examples", "chase_demo", "shotlist_v4.json"))
        sl = poses.scale_beams(sl, [])
        ps = poses.bake(sl)
        cls.sl, cls.ps = poses.repair_fire(sl, ps, 960, 540, [])

    def fresh(self):
        return copy.deepcopy(self.sl), copy.deepcopy(self.ps)

    def stops(self, sl, ps):
        return {c["check"] for c in poses.check(sl, ps) if c["level"] == "stop" and not c["ok"]}

    def test_sound_scene_passes(self):
        self.assertEqual(self.stops(*self.fresh()), set())

    def test_unrepaired_scene_is_stopped(self):  # the v4 plan as written: hair-thin beams, guns firing through the deck
        sl = core.load_json(os.path.join(REPO, "examples", "chase_demo", "shotlist_v4.json"))
        self.assertTrue({"beam_scale", "turret_arc"} <= self.stops(sl, poses.bake(sl)))

    def test_ship_flying_sideways(self):
        sl, ps = self.fresh()
        a = next(iter(ps["turn_limit_deg_s"]))
        for f in ps["frames"]:
            b = f["actors"][a]["bow"]
            f["actors"][a]["bow"] = [-b[1], b[0], b[2]]  # bow turned 90 deg off the way it moves
        self.assertIn("bow_vs_travel", self.stops(sl, ps))

    def test_ship_flipping_in_one_frame(self):
        sl, ps = self.fresh()
        a = next(iter(ps["turn_limit_deg_s"]))
        f = ps["frames"][len(ps["frames"]) // 2]
        f["actors"][a]["up"] = [-v for v in f["actors"][a]["up"]]
        self.assertIn("flip", self.stops(sl, ps))

    def test_turning_faster_than_the_hull_can(self):
        sl, ps = self.fresh()
        a = next(iter(ps["turn_limit_deg_s"]))
        ps["turn_limit_deg_s"][a] = 0.01
        self.assertIn("turn_rate", self.stops(sl, ps))

    def test_beam_wider_than_scale(self):
        sl, ps = self.fresh()
        sl["fire"][0]["width"] = sl["actors"][sl["fire"][0]["from"]]["size"] * 0.2
        self.assertIn("beam_scale", self.stops(sl, ps))

    def test_shot_from_off_the_hull(self):
        sl, ps = self.fresh()
        f = next(f for f in ps["frames"] if f["turrets"])
        k, x = next(iter(f["turrets"].items()))
        x["muzzle"] = [c + 10 * sl["actors"][x["ship"]]["size"] for c in x["muzzle"]]
        self.assertIn("muzzle_on_hull", self.stops(sl, ps))

    def test_firing_through_the_deck(self):
        sl, ps = self.fresh()
        f = next(f for f in ps["frames"] if f["turrets"])
        next(iter(f["turrets"].values()))["in_arc"] = False
        self.assertIn("turret_arc", self.stops(sl, ps))

    def test_ship_trembling_on_screen(self):
        sl, ps = self.fresh()
        for i, f in enumerate(ps["frames"]):
            for q in f["screen"].values():
                q["x"] += 6 if i % 2 else -6
        self.assertIn("screen_shake", self.stops(sl, ps))

    def test_camera_flipping_inside_a_shot(self):
        sl, ps = self.fresh()
        fr = ps["frames"]
        i = next(i for i in range(1, len(fr)) if fr[i]["camera"]["shot_i"] == fr[i - 1]["camera"]["shot_i"])
        fr[i]["camera"]["up"] = [-v for v in fr[i]["camera"]["up"]]
        self.assertIn("camera_flip", self.stops(sl, ps))


# ------------------------------------------------------------------ scene files before any GPU time
def _scene(n=48, fps=24):
    """Two 300 m ships flying side by side 900 m apart, a camera 3 km behind them, all in metres."""
    keys = lambda x: [[0, [x, 0, 0]], [n / fps, [x, 2000, 0]]]  # noqa: E731
    frames = [{"f": f, "pos": [450, -3000 + 2000 * f / n, 300], "look_at": [450, 2000 * f / n, 0], "lens": 50}
              for f in range(n)]
    return {"fps": fps, "duration_s": n / fps, "resolution": [960, 540], "world": {"units": "m"},
            "actors": {"blue": {"shape": "ship", "size": 300}, "red": {"shape": "ship", "size": 300}},
            "paths": {"blue": {"type": "keys", "keys": keys(0)}, "red": {"type": "keys", "keys": keys(900)}},
            "shots": [{"camera": {"type": "baked", "frames": frames, "shake": 0}}]}


class ScenePre(unittest.TestCase):
    def stops(self, sl, lengths=None):
        R = qa.pre_checks(tempfile.mkdtemp(), "S1", sl, lengths or {"blue": 300, "red": 300})
        return {r["check"] for r in R if r["level"] == qa.STOP and not r["ok"]}

    def test_sound_scene_passes(self):
        self.assertEqual(self.stops(_scene()), set())

    def test_toy_sized_ships(self):  # 2026-12-20: sketch units, ships a few metres long
        sl = _scene()
        del sl["world"]
        self.assertIn("units", self.stops(sl))
        self.assertIn("units", self.stops(_scene(), {"blue": 1200, "red": 300}))

    def test_ships_overlapping(self):
        sl = _scene()
        sl["paths"]["red"]["keys"] = [[t, [100, y, 0]] for t, (x, y, z) in sl["paths"]["red"]["keys"]]
        self.assertIn("spacing", self.stops(sl))

    def test_camera_inside_a_hull(self):
        sl = _scene()
        for f in sl["shots"][0]["camera"]["frames"]:
            f["pos"] = [0, 2000 * f["f"] / 48, 20]
        self.assertIn("cam_clear", self.stops(sl))

    def test_camera_jumping(self):
        sl = _scene()
        sl["shots"][0]["camera"]["frames"][20]["pos"][0] += 400
        self.assertIn("cam_jitter", self.stops(sl))

    def test_ship_trembling(self):
        sl = _scene()
        sl["paths"]["blue"]["keys"] = [[t / 24, [(150 if t == 24 else 0), 2000 * t / 48, 0]] for t in range(49)]  # a jolt
        self.assertIn("ship_jitter", self.stops(sl))


# ------------------------------------------------------------------ rendered frames and the edit
def _png(path, pixels, w=320, h=180):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-i", "-",
                    path], input=bytes(pixels), check=True)


@unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
class Frames(unittest.TestCase):
    def hull(self, spots):
        """A lit hull with a little grain (sizes like a real frame), with or without dark specks on it."""
        px = [150 + (x * 7 + y * 13) % 11 for y in range(180) for x in range(320)]
        if spots:
            for y in range(6, 174, 6):
                for x in range(6, 314, 6):
                    px[y * 320 + x] = 0
        d = tempfile.mkdtemp()
        _png(os.path.join(d, "0001.png"), px)
        return d

    def test_spotted_hull_is_stopped(self):
        self.assertFalse(_by(qa.post_checks(tempfile.mkdtemp(), "S1", self.hull(True), 1), "speckle")["ok"])

    def test_clean_hull_passes(self):
        self.assertTrue(_by(qa.post_checks(tempfile.mkdtemp(), "S1", self.hull(False), 1), "speckle")["ok"])

    def test_missing_frames_are_stopped(self):  # an error render that left fewer frames than the shot needs
        self.assertFalse(_by(qa.post_checks(tempfile.mkdtemp(), "S1", self.hull(False), 24), "frames")["ok"])

    def test_grade_that_repaints_the_film(self):  # 2026-12-20: a tone curve turned the whole film green
        run = tempfile.mkdtemp()
        os.makedirs(os.path.join(run, "edit"))

        def clip(name, color):
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={color}:s=128x72:d=2:r=24",
                            "-pix_fmt", "yuv420p", os.path.join(run, name)], check=True)
        clip("comp.mp4", "0x9090a0")
        with open(os.path.join(run, "comp_recipe.json"), "w") as f:
            json.dump({"fps": 24, "scenes": [{"id": "S1", "frames": 48, "comp": "comp.mp4"}]}, f)
        clip("edit/final.mp4", "0x9090a0")
        self.assertTrue(qa.grade_drift(run)[0]["ok"])
        clip("edit/final.mp4", "0x30c040")
        self.assertFalse(qa.grade_drift(run)[0]["ok"])


# ------------------------------------------------------------------ renders, GPU, Colab
@unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
class StaleStage(unittest.TestCase):
    def test_only_render_reruns_its_out_of_date_ancestors(self):
        # --only render once rendered from a 30-minute-old fx.blend: the new ships never reached the frames
        from harness import decompose, run
        from tests.test_harness import FAKE_COMMANDS, cfg
        tools, h = cfg(commands=FAKE_COMMANDS)
        h["routing"] = {k: "local" for k in h["routing"]}
        h["gpu_check"] = False
        d = tempfile.mkdtemp()
        clip = core.load_json(os.path.join(REPO, "examples", "harness_demo", "clip.json"))
        _, bundle, _ = decompose.decompose(d, clip, h)
        _, s = run.run_jobs(d, h, tools, log=lambda *_: None)
        self.assertEqual(s["failed"], [])
        jobs = {j["id"]: j for j in bundle["jobs"]}
        fx, rend = "fx:S2", "render:S2"  # render:S2 needs occl:S2, which needs fx:S2
        self.assertEqual(jobs[rend]["kind"], "render.beauty")
        sl = next(jobs[i]["args"]["shotlist"] for i in ("motion:S2", fx) if jobs[i].get("args", {}).get("shotlist"))
        with open(os.path.join(d, sl), "a", encoding="utf-8") as f:  # the scene changed after the last render
            f.write("\n")
        logs = []
        run.run_jobs(d, h, tools, only=rend, log=logs.append)
        ran = [x.split("] ", 1)[1].rsplit(": ", 1)[0] for x in logs if x.startswith("[local]")]
        self.assertIn(fx, ran, logs)
        self.assertIn(rend, ran, logs)
        self.assertLess(ran.index(fx), ran.index(rend))


class RenderAndRuntimes(unittest.TestCase):
    def test_blender_errors_fail_the_job(self):  # Blender exits 0 after a traceback: the render used a stale scene
        job = {"id": "S1.fx", "kind": "scene.fx", "scene": "S1", "args": {}, "needs": [], "outputs": ["work/S1/fx/fx.blend"]}
        over = {"scene.fx": ["blender", "-b", "{work}/merged.blend", "-P", "x.py"]}
        argv, _ = commands.build(tempfile.mkdtemp(), job, core.load_config()[0], over)
        self.assertEqual(argv[1:3], ["--python-exit-code", "1"])

    def test_gpu_probe_skips_without_blender(self):  # CI and test doubles: no crash, and it says why
        job = {"id": "S1.render", "kind": "render.beauty", "scene": "S1", "args": {"frames": [1, 2]}, "needs": [], "outputs": ["work/S1/frames/"]}
        r = gpucheck.probe_job(tempfile.mkdtemp(), job, core.load_config()[0],
                               overrides={"render.beauty": [sys.executable, "-c", "pass"]})
        self.assertTrue(r["ok"])
        self.assertTrue(r["detail"].startswith("skipped: not a Blender render"), r["detail"])

    def test_lost_colab_sign_in_is_stopped(self):  # 9 of 13 batches died this way and were retried for 4 hours
        ok, why = gpucheck.colab_auth(lambda *a: (0, "Please sign in again: the keyring is locked"))
        self.assertFalse(ok, why)
        self.assertTrue(gpucheck.colab_auth(lambda *a: (0, "no sessions"))[0])
        self.assertFalse(gpucheck.colab_auth(lambda *a: (_ for _ in ()).throw(OSError("no wsl")))[0])

    def test_runtime_left_open_is_seen_by_every_caller(self):  # the L4 that stayed "full" was our own
        home = tempfile.mkdtemp()
        old = os.environ["SFCP_HOME"]
        os.environ["SFCP_HOME"] = home
        try:
            with open(os.path.join(home, "colab_ledger.jsonl"), "w") as f:  # the older ledger, before the two were joined
                f.write(json.dumps({"time": "2026-12-20 01:00:00", "action": "new", "session": "old", "ok": True}) + "\n")
                f.write(json.dumps({"time": "2026-12-20 01:05:00", "action": "new", "session": "dud", "ok": False}) + "\n")
            sys.path.insert(0, os.path.join(REPO, "tools"))
            import colab_ledger
            colab_ledger.record("new", "batch", "L4")
            self.assertEqual({s["session"] for s in runtimes.open_sessions()}, {"old", "batch"})
            self.assertTrue(all(s["time"] for s in colab_ledger.open_sessions()))  # colab_batch.py logs "time"
            colab_ledger.record("stop", "batch")
            runtimes.record("stop", "old")
            self.assertEqual(runtimes.open_sessions(), [])
            self.assertEqual(colab_ledger.open_sessions(), [])
        finally:
            os.environ["SFCP_HOME"] = old

    def test_colab_warnings_are_not_sessions(self):  # facb241: a warning line was "released" as a runtime
        self.assertEqual(runtimes.session_names("[colab] Warning: x\nNo sessions\n"), [])


if __name__ == "__main__":
    unittest.main()
