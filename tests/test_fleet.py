"""Fleets in features: members, formations that turn with the leader, volleys."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from harness import features, sketch  # noqa: E402


FEATS = {"title": "fleet", "style_pack": "cel",
         "actors": {"yellow": {"shape": "ship", "size": 70, "fleet": 4, "formation": "line"},
                    "blue": {"shape": "ship", "size": 30, "fleet": 3, "formation": "column"}},
         "cuts": [{"cut": 1, "start": 0.0, "end": 4.0, "motion": "pursuit", "attacker": "yellow", "target": "blue",
                   "camera": "follow",
                   "events": [{"t": 1.0, "type": "volley", "from": "yellow", "to": "blue"},
                              {"t": 2.5, "type": "volley", "from": "blue", "to": "yellow"}]}]}


class Fleet(unittest.TestCase):
    def setUp(self):
        self.clip = features.to_clip(FEATS, run=".")
        self.sl = self.clip["scenes"][0]["shotlist"]

    def test_members_are_in_the_scene_with_their_leader(self):
        for n in ("yellow", "yellow2", "yellow3", "yellow4", "blue", "blue2", "blue3"):
            self.assertIn(n, self.sl["actors"])
        self.assertEqual(self.sl["actors"]["yellow3"]["size"], 70)
        self.assertTrue(self.sl["paths"]["yellow2"]["formation"])

    def test_a_volley_is_one_shot_per_ship(self):
        f = self.sl["fire"]
        first = [x for x in f if x["t"] < 2.0]
        self.assertEqual(sorted(x["from"] for x in first), ["yellow", "yellow2", "yellow3", "yellow4"])
        self.assertEqual({x["to"] for x in first}, {"blue", "blue2", "blue3"})
        self.assertEqual(len([x for x in f if x["t"] >= 2.5]), 3)
        ts = [x["t"] for x in first]
        self.assertGreater(max(ts) - min(ts), 0.1)  # a ripple, not one frame

    def test_the_formation_turns_with_the_leader(self):
        m = sketch.Motion(self.sl)
        # the target weaves, so its heading changes: the member keeps the same place in the leader's frame
        rel = []
        for t in (0.5, 1.5, 2.5, 3.5):
            lead, mem = m.pos("blue", t), m.pos("blue2", t)
            v = sketch.norm(m.vel("blue", t))
            d = [mem[i] - lead[i] for i in range(3)]
            rel.append(sum(d[i] * v[i] for i in range(3)))  # distance along the leader's heading
        for r in rel:
            self.assertAlmostEqual(r, rel[0], delta=0.15 * abs(rel[0]) + 1.0)
        self.assertLess(rel[0], 0)  # column: behind the leader


if __name__ == "__main__":
    unittest.main()
