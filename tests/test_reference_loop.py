"""Reference video -> features -> finished video, driven only through the MCP tools (stand-in Blender, real ffmpeg)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from harness.core import DEFAULT_HARNESS, REPO, save_json  # noqa: E402
from harness import mcp_server  # noqa: E402

FAKE = os.path.join(REPO, "tests", "fake_job.py")


def synthetic_reference(path):
    """Three 'cuts' (different pictures) of 2 s each, 24 fps."""
    srcs = ["testsrc=size=320x180:rate=24", "color=c=navy:size=320x180:rate=24", "mandelbrot=size=320x180:rate=24"]
    args = ["ffmpeg", "-y", "-loglevel", "error"]
    for s in srcs:
        args += ["-f", "lavfi", "-t", "2", "-i", s]
    args += ["-filter_complex", "".join(f"[{i}:v]" for i in range(3)) + "concat=n=3:v=1[v]", "-map", "[v]",
             "-pix_fmt", "yuv420p", path]
    subprocess.run(args, check=True)


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class ReferenceLoop(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg = os.path.join(self.tmp, "sfcp.config.json")
        cmds = {k: ["{python}", FAKE, *rest] for k, rest in {
            "asset.base": ["{work}/models.blend"], "asset.impostor": ["{work}/meta.json"], "asset.build": ["{work}/models.blend"],
            "motion.block": ["{work}/stage1_blocking.blend"], "scene.merge": ["{work}/merged.blend"], "scene.fx": ["{work}/fx.blend"],
            "render.beauty": ["{work}/frames", "{fb}", "{rw}", "{rh}"], "render.layer": ["{work}/frames", "{fb}", "{rw}", "{rh}"],
            "upscale": ["{work}/upscaled.mp4", "{src}"]}.items()}
        save_json(self.cfg, {"python": sys.executable, "harness": {
            "commands": cmds, "routing": {k: "local" for k in DEFAULT_HARNESS["routing"]}}})
        self.ref = os.path.join(self.tmp, "ref.mp4")
        synthetic_reference(self.ref)
        self.run_dir = os.path.join(self.tmp, "run")
        self.n = 0

    def tool(self, name, **args):
        self.n += 1
        r = mcp_server.handle({"jsonrpc": "2.0", "id": self.n, "method": "tools/call",
                               "params": {"name": name, "arguments": args}}, self.cfg)["result"]
        self.assertFalse(r["isError"], r["content"][0]["text"])
        return json.loads(r["content"][0]["text"]), [c for c in r["content"] if c["type"] == "image"]

    def test_video_to_final(self):
        study, imgs = self.tool("video_study", run=self.run_dir, video=self.ref)
        self.assertEqual(len(study["cuts"]), 3, study["cuts"])
        self.assertGreaterEqual(len(imgs), 4)  # contact sheet + one frame per cut, as images the agent sees
        c = study["cuts"]
        feats = {"title": "reference loop", "style_pack": "cel",
                 "actors": {"blue": {"shape": "ship", "size": 30}, "yellow": {"shape": "ship", "size": 70},
                            "planet1": {"shape": "planet", "size": 1800}},
                 "cuts": [{"cut": 1, "start": c[0]["start"], "end": c[0]["end"],
                           "motion": "pursuit", "attacker": "yellow", "target": "blue", "camera": "over_shoulder",
                           "events": [{"t": 1.0, "from": "yellow", "to": "blue"}], "fx": ["beam"], "telop": "接敵"},
                          {"cut": 2, "start": c[1]["start"], "end": c[1]["end"], "motion": "pass", "attacker": "yellow",
                           "target": "blue", "camera": "fixed"},
                          {"cut": 3, "start": c[2]["start"], "end": c[2]["end"], "motion": "orbit", "target": "blue",
                           "attacker": "yellow", "camera": "follow", "fx": ["explosion"], "state": {"blue": "damaged"}}]}
        out, _ = self.tool("features_write", run=self.run_dir, features=feats)
        self.assertEqual(out["scenes"], 3)
        for sid, shots in out["framing"].items():  # the subject of every cut stays inside the central 80%
            self.assertGreaterEqual(shots[0]["inside"]["blue"], 0.95, (sid, shots))
        r, _ = self.tool("run_jobs", run=self.run_dir, phase="rough")
        self.assertFalse(r["summary"].get("failed"), r)
        self.tool("lock_rough", run=self.run_dir)
        for g in ("look", "plan"):  # the person's OK, passed on by Claude with their words
            self.tool("gate_lock", run=self.run_dir, gate=g, by="claude-on-behalf", quote="OK")
        r, _ = self.tool("run_jobs", run=self.run_dir)
        self.assertFalse(r["summary"].get("failed"), r["log"][-20:])
        res, imgs = self.tool("result", run=self.run_dir)
        self.assertTrue(res["final"] and os.path.exists(res["final"]), res)
        self.assertEqual(res["pending_jobs"], [])
        self.assertAlmostEqual(res["info"]["duration_s"], 6.0, delta=0.6)
        self.assertEqual(len(imgs), 1)
        # a telop change redoes only the edit
        fin, _ = self.tool("finish_set", run=self.run_dir, items=[{"type": "telop", "t": 0.3, "dur": 1.5, "text": "反撃"}])
        self.assertEqual(fin["redo"]["redo"], ["edit"])


def has_tracker():
    try:
        import cv2  # noqa: F401
        import scipy  # noqa: F401
        return True
    except ImportError:
        return False


@unittest.skipUnless(shutil.which("ffmpeg") and has_tracker(), "needs ffmpeg, OpenCV and SciPy")
class TrackAndMatch(ReferenceLoop):
    def setUp(self):
        super().setUp()
        stars = os.path.join(self.tmp, "stars.png")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                        "nullsrc=size=320x180:d=0.04,geq=lum='if(gt(random(1),0.992),255,0)':cb=128:cr=128",
                        "-frames:v", "1", stars], check=True)
        self.ref = os.path.join(self.tmp, "moving.mp4")  # a blue box flying right, a yellow one sinking, over stars
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "24", "-t", "2", "-i", stars,
                        "-f", "lavfi", "-i", "color=c=0x30a0ff:s=24x14:r=24:d=2", "-f", "lavfi", "-i", "color=c=0xffcc30:s=40x40:r=24:d=2",
                        "-filter_complex", "[0:v]format=yuv420p[b];[b][1:v]overlay=x='40+60*t':y=80[a];[a][2:v]overlay=x=220:y='40+20*t'[v]",
                        "-map", "[v]", "-pix_fmt", "yuv420p", self.ref], check=True)

    def test_video_to_final(self):
        study, _ = self.tool("video_study", run=self.run_dir, video=self.ref)
        tr, _ = self.tool("video_track", run=self.run_dir, video=self.ref, cut=1, tags=[
            {"name": "blue", "shape": "ship", "size": 4, "box": [40, 80, 24, 14]},
            {"name": "yellow", "shape": "ship", "size": 6, "box": [220, 40, 40, 40]}])
        from harness.tracks import load
        objs = load(os.path.join(self.run_dir, tr["tracks"]))["objects"]
        self.assertGreater(objs["blue"]["pos"][-1][0] - objs["blue"]["pos"][0][0], 10)  # moved right
        self.assertLess(objs["yellow"]["pos"][-1][2] - objs["yellow"]["pos"][0][2], -3)  # sank (z up)
        c = study["cuts"][0]
        out, _ = self.tool("features_write", run=self.run_dir, features={
            "actors": {"blue": {"shape": "ship", "size": 4}, "yellow": {"shape": "ship", "size": 6}},
            "cuts": [{"cut": 1, "start": c["start"], "end": c["end"], "tracks": tr["tracks"], "camera": "match",
                      "target": "blue", "attacker": "yellow"}]})
        shots = out["framing"]["S1"]
        self.assertEqual(shots[0]["camera"], "camera1")  # the reference camera, as camera1 of the rig
        self.assertGreaterEqual(min(shots[0]["inside"].values()), 0.9, shots)  # the reference framing comes back


if __name__ == "__main__":
    unittest.main()
