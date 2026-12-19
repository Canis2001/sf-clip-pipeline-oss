"""G2: key moments and a composition guide drawn from the locked motion."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from harness import look  # noqa: E402

SL = {"duration_s": 4.0, "fps": 24,
      "actors": {"blue": {"shape": "ship", "size": 30, "color": [0.2, 0.4, 1]}, "yellow": {"shape": "ship", "size": 30, "color": [1, 0.8, 0.1]}},
      "paths": {"blue": {"type": "keys", "keys": [[0, [0, 0, 0]], [4, [100, 0, 0]]]},
                "yellow": {"type": "keys", "keys": [[0, [0, -60, 0]], [4, [100, -60, 0]]]}},
      "fire": [{"t": 2.5, "from": "yellow", "to": "blue"}, {"t": 2.7, "from": "yellow", "to": "blue"}, {"t": 0.2, "from": "yellow", "to": "blue"}],
      "shots": [{"name": "a", "start": 0, "end": 2, "camera": {"type": "fixed", "pos": [50, -400, 0], "look_at": [50, 0, 0], "lens": 35}},
                {"name": "b", "start": 2, "end": 4, "camera": {"type": "fixed", "pos": [50, -400, 50], "look_at": [50, 0, 0], "lens": 35}}]}


class Look(unittest.TestCase):
    def test_keyframes_include_shot_middles_and_the_busiest_moment(self):
        ts = look.keyframes(SL)
        self.assertIn(1.0, ts)
        self.assertIn(2.8, ts)
        self.assertLessEqual(len(ts), 3)

    def test_guide_is_a_png_with_the_ships_drawn(self):
        d = tempfile.mkdtemp()
        try:
            p = look.guide_png(SL, 1.0, os.path.join(d, "g.png"), w=320, h=180)
            b = open(p, "rb").read()
            self.assertTrue(b.startswith(b"\x89PNG"))
            self.assertGreater(len(b), 400)  # not a blank frame
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()