"""Production plan: every job becomes a task with a resource, app, model, api, coordinate path and estimate;
renders wait for the motion, look and plan gates; the plan is deterministic."""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from harness import plan_data as P  # noqa: E402


def _w(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(o, open(p, "w", encoding="utf-8"))


class Plan(unittest.TestCase):
    def setUp(self):
        self.run = tempfile.mkdtemp()
        _w(os.path.join(self.run, "clip.json"), {"look": {"style_pack": "cel"}})
        _w(os.path.join(self.run, "scene_plan.json"), {"fps": 24, "render_res": [960, 540], "final_res": [1920, 1080],
                                                       "scenes": [{"id": "S1", "frames": 48, "engine": "eevee"},
                                                                  {"id": "S2", "frames": 480, "engine": "cycles"}]})
        _w(os.path.join(self.run, "scenes", "S1", "shotlist.json"), {"actors": {"a": {"shape": "ship"}, "b": {"shape": "ship"}}})
        jobs = [{"id": "motion:S1", "kind": "motion.block", "scene": "S1", "needs": [], "outputs": ["work/S1/blocking.blend"], "phase": "rough", "args": {}},
                {"id": "fx:S1", "kind": "scene.fx", "scene": "S1", "needs": ["motion:S1"], "outputs": ["work/S1/fx/fx.blend"], "phase": "style", "args": {}},
                {"id": "render:S1", "kind": "render.beauty", "scene": "S1", "needs": ["fx:S1"], "outputs": ["work/S1/render/frames"],
                 "phase": "style", "args": {"frames": [1, 48], "hide": {"a": [[10, 19]]}}},
                {"id": "render:S2", "kind": "render.beauty", "scene": "S2", "needs": [], "outputs": ["work/S2/render/frames"],
                 "phase": "style", "args": {"frames": [1, 480]}},
                {"id": "edit", "kind": "edit.timeline", "scene": None, "needs": ["render:S1", "render:S2"], "outputs": ["edit/final.mp4"],
                 "phase": "style", "args": {}}]
        _w(os.path.join(self.run, "jobs.json"), {"jobs": jobs})

    def tearDown(self):
        shutil.rmtree(self.run, ignore_errors=True)

    def plan(self, hist=()):
        return P.build(self.run, hist=list(hist), cfg_h={"budget": {"max_aistudio_images": 2}})

    def test_every_task_is_fully_assigned(self):
        p = self.plan()
        for t in p["tasks"]:
            for k in ("resource", "app", "model", "api", "agent_role", "why"):
                self.assertIn(k, t["assign"], t["id"])
            self.assertIn(t["assign"]["resource"], p["resources"])
            for f in t["io"]["inputs"] + t["io"]["outputs"]:
                self.assertIn(f["coord"], list(p["coord_systems"]) + ["none"])

    def test_renders_wait_for_the_gates_and_cycles_goes_to_colab(self):
        t = {x["id"]: x for x in self.plan()["tasks"]}
        for g in ("gate.motion", "gate.look", "gate.plan"):
            self.assertIn(g, t["render:S1"]["depends"])
        self.assertEqual(t["render:S1"]["assign"]["resource"], "pc_gpu")
        self.assertEqual(t["render:S2"]["assign"]["resource"], "colab_l4")
        self.assertTrue(any("world→camera" in s for s in t["render:S1"]["io"]["transforms"]))

    def test_occlusion_savings_and_budget(self):
        p = self.plan()
        t = {x["id"]: x for x in p["tasks"]}
        self.assertEqual(t["render:S1"]["savings"]["occlusion"]["actor_frames_hidden"], 10)
        self.assertGreater(p["totals"]["saved_seconds"], 0)
        self.assertIn("max_aistudio_images", p["totals"]["over_budget"])  # 2 scenes x 3 candidates > 2

    def test_history_beats_the_profile(self):
        h = [{"kind": "render.beauty", "resource": "pc_gpu", "frames": 10, "seconds": 50.0}] * 3
        t = {x["id"]: x for x in self.plan(h)["tasks"]}
        self.assertEqual(t["render:S1"]["estimate"]["basis"], "history")
        self.assertAlmostEqual(t["render:S1"]["estimate"]["sec_per_frame"], 5.0)

    def test_deterministic(self):
        self.assertEqual(self.plan()["fingerprint"], self.plan()["fingerprint"])

    def test_schedule_respects_dependencies(self):
        p = self.plan()
        span = {e["task"]: e for lane in p["schedule"]["lanes"].values() for e in lane}
        for t in p["tasks"]:
            for d in t["depends"]:
                if d in span:
                    self.assertGreaterEqual(span[t["id"]]["start_s"] + 1e-6, span[d]["end_s"], (t["id"], d))
        self.assertEqual(p["schedule"]["critical_path"][-1], "gate.delivery")


if __name__ == "__main__":
    unittest.main()
