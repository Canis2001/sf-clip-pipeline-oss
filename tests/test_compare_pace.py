"""Reference vs result (harness.compare) and the mechanisms that close the gap before rendering (harness.pace)."""
import copy
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from harness import compare, pace, sketch  # noqa: E402


def straight_pair(dur=4.0):
    """Two ships flying straight and level, a chase camera riding with them: the picture barely moves."""
    return {"duration_s": dur, "fps": 24,
            "actors": {"blue": {"shape": "ship", "size": 30}, "yellow": {"shape": "ship", "size": 60}},
            "paths": {"blue": {"type": "keys", "keys": [[0, [0, 0, 0]], [dur, [0, 120 * dur, 0]]]},
                      "yellow": {"type": "keys", "keys": [[0, [-40, -150, 20]], [dur, [-40, 120 * dur - 150, 20]]]}},
            "shots": [{"name": "C1 chase", "start": 0.0, "end": dur,
                       "camera": {"type": "chase", "target": "blue", "offset": [400, -300, 120],
                                  "look_at": ["blue", "yellow"], "lens": 35}}]}


class Swing(unittest.TestCase):
    def test_arc_about_the_look_at_point(self):
        la = [10.0, 20.0, 5.0]
        cp = [110.0, 20.0, 40.0]
        mid = sketch.swing(cp, la, 60, 0.5)
        self.assertAlmostEqual(mid[0], 110.0, places=6)  # the middle of the shot is where the camera was planned
        a, b = sketch.swing(cp, la, 60, 0.0), sketch.swing(cp, la, 60, 1.0)
        for p in (a, b):  # same distance and height, different side
            self.assertAlmostEqual(((p[0] - la[0]) ** 2 + (p[1] - la[1]) ** 2) ** 0.5, 100.0, places=6)
            self.assertEqual(p[2], 40.0)
        self.assertGreater(abs(a[1] - b[1]), 90)


class Pace(unittest.TestCase):
    def test_a_still_shot_gets_the_reference_motion_and_keeps_both_ships(self):
        sl = straight_pair()
        before, _ = pace.predicted(sl, sl["shots"][0], ["blue", "yellow"])
        sl2, notes = pace.pace(copy.deepcopy(sl), target=max(8.0, before * 4))
        after, inside = pace.predicted(sl2, sl2["shots"][0], ["blue", "yellow"])
        self.assertTrue(notes, notes)
        self.assertGreater(after, 2 * before + 1e-6, notes)
        self.assertGreaterEqual(inside, pace.MIN_INSIDE)
        self.assertGreater(sl2["shots"][0]["camera"].get("swing_deg", 0), 0)

    def test_enough_motion_is_left_alone(self):
        sl = straight_pair()
        before, _ = pace.predicted(sl, sl["shots"][0], ["blue", "yellow"])
        sl2, notes = pace.pace(copy.deepcopy(sl), target=before)
        self.assertEqual(notes, [])
        self.assertEqual(sl2["shots"], sl["shots"])

    def test_calibration_scales_the_target(self):
        sl = straight_pair()
        before, _ = pace.predicted(sl, sl["shots"][0], ["blue", "yellow"])
        # measured motion was twice the prediction last time: the same reference asks for half the predicted motion
        _, notes = pace.pace(copy.deepcopy(sl), target=1.9 * before, cal=2.0)
        self.assertEqual(notes, [])


class Beats(unittest.TestCase):
    def test_gaps_fill_before_the_climax(self):
        sl = {"duration_s": 10.0, "actors": {"blue": {"shape": "ship", "size": 30}},
              "fire": [{"t": 2.0, "from": "yellow", "to": "blue"}, {"t": 8.0, "from": "yellow", "to": "blue"}]}
        notes = pace.beats(sl, target_per_10s=5)
        ts = [f["t"] for f in sl["fire"]]
        self.assertEqual(len(ts), 5, notes)
        self.assertEqual(max(ts), 8.0)  # the last shot stays the last
        self.assertEqual(ts, sorted(ts))
        for f in sl["fire"]:
            self.assertEqual(len(f.get("miss", [0, 0, 0])), 3)  # an offset, as the overlay expects
        self.assertTrue(any(any(f["miss"]) for f in sl["fire"] if "miss" in f))  # some go wide

    def test_no_fire_no_change(self):
        sl = {"duration_s": 10.0, "actors": {}, "fire": []}
        self.assertEqual(pace.beats(sl, 5), [])
        self.assertEqual(sl["fire"], [])


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class Compare(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def clip(self, name, expr):
        p = os.path.join(self.tmp, name)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=320x180:r=24:d=3",
                        "-f", "lavfi", "-i", "color=c=0xE0B040:s=48x24:r=24:d=3", "-filter_complex",
                        f"[0][1]overlay=x='{expr}':y=80", "-pix_fmt", "yuv420p", p], check=True)
        return p

    def test_a_still_picture_is_flagged_against_a_moving_one(self):
        ref = self.clip("ref.mp4", "20+80*t")
        ours = self.clip("ours.mp4", "140")
        out = compare.compare({}, os.path.join(self.tmp, "run"), reference=ref, result=ours)
        row = out["cuts"][0]
        self.assertGreater(row["reference"]["image_motion"], row["ours"]["image_motion"])
        self.assertIn("camera", [s["mechanism"] for s in row["shortfalls"]], row)
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "run", "reference", "targets.json")))
        same = compare.compare({}, os.path.join(self.tmp, "run2"), reference=ref, result=ref)
        self.assertEqual(same["count"], 0, same["cuts"][0])


class Continuity(unittest.TestCase):
    def test_a_teleport_inside_a_shot_becomes_a_move(self):
        from harness import camera
        fr = [{"f": i, "pos": [float(i), 0.0, 0.0], "look_at": [i, 100.0, 0.0], "lens": 40.0} for i in range(40)]
        for f in fr[20:]:
            f["pos"] = [f["pos"][0] + 100.0, 0.0, 0.0]
        self.assertEqual(camera.smooth_jumps(fr), 1)
        steps = [abs(b["pos"][0] - a["pos"][0]) for a, b in zip(fr, fr[1:])]
        self.assertLess(max(steps), 30.0)
        self.assertEqual(fr[0]["pos"][0], 0.0)
        self.assertEqual(fr[-1]["pos"][0], 139.0)

    def test_steady_motion_is_untouched(self):
        from harness import camera
        fr = [{"f": i, "pos": [3.0 * i, 0.0, 0.0], "look_at": [0.0, 100.0, 0.0], "lens": 40.0} for i in range(30)]
        before = copy.deepcopy(fr)
        self.assertEqual(camera.smooth_jumps(fr), 0)
        self.assertEqual(fr, before)


if __name__ == "__main__":
    unittest.main()
