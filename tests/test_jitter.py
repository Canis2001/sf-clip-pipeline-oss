"""Shaking: measured from the motion, and the solver's zoom no longer pumps."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from harness import camera, jitter  # noqa: E402

SL = {"duration_s": 2.0, "fps": 24, "actors": {"a": {"shape": "ship", "size": 30}},
      "paths": {"a": {"type": "keys", "keys": [[0, [-100, 0, 0]], [2, [100, 0, 0]]]}},
      "shots": [{"name": "s", "start": 0, "end": 2, "camera": {"type": "fixed", "pos": [0, -600, 0], "look_at": [0, 0, 0], "lens": 35}}]}


class Jitter(unittest.TestCase):
    def test_steady_move_is_still(self):
        j = jitter.scene_jitter(SL, 24, 960, 540)
        self.assertLess(jitter.p90([x for _, x in j["a"]]), 0.2)

    def test_a_wobbling_ship_is_caught(self):
        keys = [[k / 24, [-100 + 200 * k / 48, (6 if k % 2 else -6), 0]] for k in range(49)]
        sl = dict(SL, paths={"a": {"type": "keys", "keys": keys}})
        j = jitter.scene_jitter(sl, 24, 960, 540)
        self.assertGreater(jitter.p90([x for _, x in j["a"]]), jitter.JITTER_PX)

    def test_envelope_smooth_rounds_corners_and_never_goes_tighter(self):
        lens = [30 - abs(i - 20) for i in range(41)]  # a sharp V
        out = camera.envelope_smooth(lens, 8, lower=True)
        self.assertTrue(all(o <= x + 1e-9 for o, x in zip(out, lens)))
        d2 = lambda xs: max(abs(xs[i - 1] - 2 * xs[i] + xs[i + 1]) for i in range(1, len(xs) - 1))
        self.assertLess(d2(out), d2(lens) / 3)


if __name__ == "__main__":
    unittest.main()