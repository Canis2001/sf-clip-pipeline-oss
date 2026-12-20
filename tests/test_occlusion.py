"""Occlusion: a ship inside an explosion's opaque core (or out of frame) is not rendered on those frames."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from harness import occlusion as O  # noqa: E402

FPS, W, H = 24, 960, 540
SL = {"duration_s": 2.0, "fps": FPS,
      "actors": {"blue": {"shape": "ship", "size": 30}, "yellow": {"shape": "ship", "size": 30},
                 "planet1": {"shape": "planet", "size": 2000, "pos": [0, 9000, -500]}},
      "paths": {"blue": {"type": "keys", "keys": [[0, [0, 0, 0]], [2, [0, 0, 0]]]},
                "yellow": {"type": "keys", "keys": [[0, [5000, 0, 0]], [2, [5000, 0, 0]]]}},  # far off to the side
      "shots": [{"name": "c", "start": 0, "end": 2.0,
                 "camera": {"type": "fixed", "pos": [0, -400, 0], "look_at": [0, 0, 0], "lens": 35}}]}


def boom(size, t=0.0, dur=2.0):
    # an explosion centred on blue (screen centre), sprite size as a share of the width
    y = 0.5 - size / (9 / 16) * (0.5 - O.ANCHOR_Y["explosion"])  # hit point placed so the sprite centre is mid-frame
    return {"type": "explosion", "t": t, "dur": dur, "x": 0.5, "y": y, "size": size, "blend": "over",
            "track": [[t, 0.5, y, 0.03], [t + dur, 0.5, y, 0.03]], "to": "blue"}


class Occlusion(unittest.TestCase):
    def test_a_big_fireball_hides_the_ship_in_its_opaque_life(self):
        occ = O.compute(SL, [boom(0.6)], 48, FPS, W, H)
        self.assertIn("blue", occ["hidden"])
        a, b = occ["hidden"]["blue"][0]
        life = O.occluders()["explosion"]["life"]
        self.assertGreaterEqual(a, int(life[0] * 48))  # not before the core is opaque
        self.assertLessEqual(b, int(life[1] * 48) + 2)
        self.assertGreater(occ["savings"]["actor_frames_hidden"], 0)

    def test_a_small_flash_hides_nothing(self):
        occ = O.compute(SL, [boom(0.05)], 48, FPS, W, H)
        self.assertNotIn("blue", occ["hidden"])

    def test_off_frame_ships_are_hidden_on_screen_ones_are_not(self):
        occ = O.compute(SL, [], 48, FPS, W, H)
        self.assertIn("yellow", occ["hidden"])
        self.assertNotIn("blue", occ["hidden"])
        self.assertNotIn("planet1", occ["hidden"])  # scenery is never culled

    def test_runs_are_shrunk_and_short_ones_dropped(self):
        self.assertEqual(O._runs([1, 2, 3, 4, 5, 9, 10], 3), [[2, 4]])
        self.assertEqual(O.arg_string({"blue": [[2, 4], [8, 12]]}), "blue:2-4,8-12")


if __name__ == "__main__":
    unittest.main()
