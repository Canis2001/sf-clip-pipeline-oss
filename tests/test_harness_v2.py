"""Unit tests for Harness v2: schemas, camera_moves, checks, and orchestrator (pure Python, no Blender)."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

import jsonschema

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from harness import camera_moves, checks, orchestrator

SCHEMAS_DIR = os.path.join(REPO, "schemas")


def _load_schema(name: str) -> dict:
    with open(os.path.join(SCHEMAS_DIR, name), encoding="utf-8") as f:
        return json.load(f)


def _validate(doc: dict, schema_name: str) -> None:
    schema = _load_schema(schema_name)
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.Draft202012Validator(schema).validate(doc)


class TestHarnessV2Schemas(unittest.TestCase):
    # ---------------------------------------------------------------------------
    # 1. JSON Schema sanity & real-world SceneTable unification
    # ---------------------------------------------------------------------------

    def test_schemas_are_valid_draft202012(self):
        for name in ("shots_v2.schema.json", "review_p1_p3.schema.json", "orchestrator_state.schema.json"):
            jsonschema.Draft202012Validator.check_schema(_load_schema(name))

    def test_unify_fleet_bench_scene_table(self):
        p = os.path.join(REPO, "examples", "fleet_bench", "scene_table.json")
        if not os.path.exists(p):
            self.skipTest("fleet_bench scene_table.json not present")
        with open(p, encoding="utf-8") as f:
            raw = json.load(f)
        doc = orchestrator.unify_scene_table(raw)
        self.assertEqual(doc["version"], 2)
        self.assertEqual(doc["source_format"], "fleet_bench")
        self.assertEqual(len(doc["shots"]), len(raw["cuts"]))
        self.assertIn("planet", doc["shots"][0])
        self.assertIn("edge_norm", doc["shots"][0]["planet"])
        val = orchestrator.validate_shots_v2(doc)
        self.assertTrue(val["ok"], val["errors"])
        _validate(doc, "shots_v2.schema.json")

    def test_unify_fleet_fable_scene_table(self):
        p = os.path.join(REPO, "wip", "fleet_fable", "scene_table.json")
        if not os.path.exists(p):
            self.skipTest("fleet_fable scene_table.json not present")
        with open(p, encoding="utf-8") as f:
            raw = json.load(f)
        doc = orchestrator.unify_scene_table(raw)
        self.assertEqual(doc["version"], 2)
        self.assertEqual(doc["source_format"], "fleet_fable")
        self.assertEqual(len(doc["shots"]), len(raw["cuts"]))
        c12 = next(s for s in doc["shots"] if s["id"] == "c12")
        self.assertGreaterEqual(len(c12["ships"]), 1)
        self.assertEqual(len(c12["ships"][0]["keys"][0]["bow"]), 3)
        self.assertIn("edge_norm", c12["planet"])
        val = orchestrator.validate_shots_v2(doc)
        self.assertTrue(val["ok"], val["errors"])
        _validate(doc, "shots_v2.schema.json")

    def test_unify_rejects_unknown_format(self):
        with self.assertRaises(ValueError):
            orchestrator.unify_scene_table({"foo": "bar"})


class TestCameraMoves(unittest.TestCase):
    # ---------------------------------------------------------------------------
    # 2. camera_moves.py
    # ---------------------------------------------------------------------------

    def test_ease_modes(self):
        self.assertEqual(camera_moves.ease_value(-0.5, "in_out"), 0.0)
        self.assertEqual(camera_moves.ease_value(1.5, "in_out"), 1.0)
        self.assertEqual(camera_moves.ease_value(0.5, "linear"), 0.5)
        self.assertAlmostEqual(camera_moves.ease_value(0.5, "in_out"), 0.5, places=6)
        self.assertLess(camera_moves.ease_value(0.5, "ease_in"), 0.5)
        self.assertGreater(camera_moves.ease_value(0.5, "ease_out"), 0.5)

    def test_all_six_camera_moves_generate_trajectory(self):
        moves = [
            {"move": "static_hold", "t": [0.0, 0.5], "pos": [0, -100, 10], "target": [0, 0, 0]},
            {"move": "orbit", "t": [0.5, 1.0], "center": [0, 0, 0], "radius_m": 100, "height_m": [10, 20], "deg_from": -90, "deg_to": 0},
            {"move": "dolly", "t": [1.0, 1.5], "start_pos": [100, 0, 20], "end_pos": [60, 0, 20], "target": [0, 0, 0]},
            {"move": "crane", "t": [1.5, 2.0], "pos": [60, 0, 20], "height_m": [20, 50], "target": [0, 0, 0]},
            {"move": "pan", "t": [2.0, 2.5], "pos": [60, 0, 50], "yaw_from_deg": 0, "yaw_to_deg": 30, "pitch_from_deg": 0, "pitch_to_deg": -10},
            {"move": "track_follow", "t": [2.5, 3.0], "target": "flagship", "offset": [0, -40, 10]},
        ]
        val = camera_moves.validate_camera_moves(moves, duration_s=3.0)
        self.assertTrue(val["ok"], val["errors"])
        target_fn = lambda name, t: [t * 10.0, 0.0, 0.0]
        traj = camera_moves.generate_trajectory(moves, fps=10, target_fn=target_fn)
        self.assertEqual(len(traj), 31)
        self.assertEqual({row["move"] for row in traj}, set(camera_moves.MOVE_VOCAB))
        # track_follow tracks moving target at t=3.0 -> [30, 0, 0] + [0, -40, 10]
        for got, exp in zip(traj[-1]["pos"], [30.0, -40.0, 10.0]):
            self.assertAlmostEqual(got, exp, places=6)

    def test_camera_moves_validation_rejects_overlap_and_unknown(self):
        bad = [
            {"move": "warp_jump", "t": [0, 1]},
            {"move": "dolly", "t": [0.5, 1.5]},
        ]
        val = camera_moves.validate_camera_moves(bad)
        self.assertFalse(val["ok"])
        self.assertTrue(any("warp_jump" in e for e in val["errors"]))
        self.assertTrue(any("overlaps" in e for e in val["errors"]))

    def test_camera_velocity_spike_detection(self):
        traj = [
            {"frame": 0, "t": 0.0, "pos": [0.0, 0.0, 0.0]},
            {"frame": 1, "t": 0.1, "pos": [1.0, 0.0, 0.0]},
            {"frame": 2, "t": 0.2, "pos": [200.0, 0.0, 0.0]},
        ]
        res = camera_moves.check_velocity_spikes(traj, max_speed_mps=500.0)
        self.assertFalse(res["passed"])
        self.assertEqual(len(res["spikes"]), 1)
        self.assertEqual(res["spikes"][0]["frame"], 2)

    def test_apply_to_blender_fails_cleanly_without_bpy(self):
        with self.assertRaisesRegex(RuntimeError, "bpy"):
            camera_moves.apply_to_blender(None, [])


class TestChecks(unittest.TestCase):
    # ---------------------------------------------------------------------------
    # 3. checks.py
    # ---------------------------------------------------------------------------

    def test_rule_of_thirds_and_framing(self):
        ok = checks.check_rule_of_thirds(0.66, 0.34, anchor="upper_right_third", max_dist=0.1)
        self.assertTrue(ok["passed"])
        bad = checks.check_rule_of_thirds(0.1, 0.9, anchor="upper_right_third", max_dist=0.2)
        self.assertFalse(bad["passed"])

        fr_ok = checks.check_framing_bounds(0.5, 0.5, 0.3)
        self.assertTrue(fr_ok["passed"])
        fr_oob = checks.check_framing_bounds(1.2, 0.5, 0.3)
        self.assertFalse(fr_oob["passed"])
        self.assertEqual(fr_oob["priority"], "P1")
        fr_tiny = checks.check_framing_bounds(0.5, 0.5, 0.01)
        self.assertFalse(fr_tiny["passed"])
        self.assertEqual(fr_tiny["priority"], "P1")

    def test_bow_vector_continuity_tuple_and_dict(self):
        good_tuple = [
            [0.0, 0.5, 0.5, 0.3, 0.0, 1.0, 0.0, 0.0],
            [1.0, 0.5, 0.5, 0.3, 0.2, 0.98, 0.0, 0.0],
        ]
        self.assertTrue(checks.check_bow_vector_continuity(good_tuple)["passed"])

        bad_flip = [
            {"t": 0.0, "bow": [0.0, 1.0, 0.0]},
            {"t": 1.0, "bow": [0.0, -1.0, 0.0]},
        ]
        r_flip = checks.check_bow_vector_continuity(bad_flip, max_angle_deg=45.0)
        self.assertFalse(r_flip["passed"])
        self.assertAlmostEqual(r_flip["max_angle_deg"], 180.0, delta=0.1)

        bad_zero = [{"t": 0.0, "bow": [0.0, 0.0, 0.0]}]
        self.assertFalse(checks.check_bow_vector_continuity(bad_zero)["passed"])

    def test_luminance_contrast_and_speckle(self):
        self.assertTrue(checks.check_luminance_contrast(0.8, 0.1)["passed"])
        self.assertFalse(checks.check_luminance_contrast(0.22, 0.20)["passed"])
        grid_res = checks.check_luminance_contrast_from_grid([0.8, 0.85, 0.1, 0.1], [True, True, False, False])
        self.assertTrue(grid_res["passed"])

        clean = [0.2] * 200
        self.assertTrue(checks.check_speckle(clean)["passed"])
        noisy = [0.2] * 190 + [1.0] * 10
        self.assertFalse(checks.check_speckle(noisy, max_speckle_ratio=0.01)["passed"])
        self.assertTrue(checks.check_speckle({"total_pixels": 1000, "hot_pixels": 2}, max_speckle_ratio=0.01)["passed"])

    def test_occlusion_intersection_and_raycast_hook(self):
        r_hit = checks.check_occlusion_intersection(
            subject_pos=[0, 0, 0],
            subject_radius=10,
            obstacles=[{"name": "planet", "pos": [0, -50, 0], "radius": 20}],
            cam_pos=[0, -100, 0],
        )
        self.assertFalse(r_hit["passed"])
        self.assertEqual(r_hit["occluders"], ["planet"])

        r_collide = checks.check_occlusion_intersection(
            subject_pos=[0, 0, 0],
            subject_radius=10,
            obstacles=[{"name": "escort", "pos": [15, 0, 0], "radius": 10}],
        )
        self.assertFalse(r_collide["passed"])
        self.assertEqual(len(r_collide["collisions"]), 1)

        r_hook = checks.check_occlusion_intersection(
            subject_pos=[0, 0, 0],
            subject_radius=5,
            obstacles=[],
            cam_pos=[0, -100, 0],
            raycast_fn=lambda c, s: "bvh_wall",
        )
        self.assertFalse(r_hook["passed"])
        self.assertIn("bvh_wall", r_hook["occluders"])

    def test_build_p1_p3_report_and_schema(self):
        with self.assertRaisesRegex(ValueError, "differ"):
            checks.build_p1_p3_report("S01", 1, [], critic_context_id="same", generator_context_id="same")

        c_list = [
            checks.check_rule_of_thirds(0.1, 0.9, anchor="upper_right_third"),
            checks.check_bow_vector_continuity([{"t": 0, "bow": [0, 1, 0]}, {"t": 1, "bow": [0, -1, 0]}]),
        ]
        pw = {
            "candidate_a": "c1",
            "candidate_b": "c2",
            "winner": "B",
            "winner_id": "c2",
            "reasons": ["stronger silhouette"],
            "P1": "flagship clips top edge",
            "P2": "dim rim light",
            "P3": None,
        }
        report = checks.build_p1_p3_report(
            "S01", 1, c_list, pairwise=pw,
            critic_context_id="critic-ctx-1", generator_context_id="gen-ctx-1",
        )
        self.assertEqual(report["verdict"], "RETRY_P1")
        self.assertEqual(report["summary"]["p1_count"], 2)
        _validate(report, "review_p1_p3.schema.json")

    def test_run_pre_render_checks_passes_clean_shot(self):
        shot = {
            "id": "S01",
            "t0": 0.0,
            "t1": 2.0,
            "subject": "flag",
            "composition": {"subject_anchor": "upper_right_third", "safe_margin": 0.05, "max_anchor_dist": 0.2},
            "camera_moves": [{"move": "dolly", "t": [0.0, 2.0], "start_pos": [0, -200, 30], "end_pos": [0, -150, 30]}],
            "ships": [
                {
                    "name": "flag",
                    "asset": "BLUE",
                    "role": "hero",
                    "keys": [
                        {"t": 0.0, "u": 0.65, "v": 0.35, "size_w": 0.3, "bow": [0.2, 0.9, 0.1]},
                        {"t": 2.0, "u": 0.67, "v": 0.33, "size_w": 0.35, "bow": [0.3, 0.85, 0.15]},
                    ],
                }
            ],
            "planet": {"keys": [[0.0, 0.2, 0.6, 0.4]]},
        }
        res = checks.run_pre_render_checks(shot)
        self.assertTrue(res["passed"], res["p1_failures"])
        _validate(res["report"], "review_p1_p3.schema.json")


class TestOrchestrator(unittest.TestCase):
    # ---------------------------------------------------------------------------
    # 4. orchestrator.py
    # ---------------------------------------------------------------------------

    def test_human_only_gate_lock_invariant(self):
        state = orchestrator.init_state("run_test", tasks=[
            {"id": "render:S1", "kind": "render.beauty", "gate": "RENDER", "needs": [], "outputs": ["out.exr"], "resource": "pc_gpu"},
        ])
        for bad_caller in ("agent", "openclaw", "subagent", "orchestrator", "critic", ""):
            with self.assertRaises(orchestrator.GateLockError):
                orchestrator.gate_lock(state, "G0_idea", caller_type=bad_caller, locked_by="bot")

        # human-via-assistant requires non-empty quote
        with self.assertRaises(orchestrator.GateLockError):
            orchestrator.gate_lock(state, "G0_idea", caller_type="human-via-assistant", locked_by="claude", quote="")

        ok, why = orchestrator.can_start_render(state)
        self.assertFalse(ok)
        self.assertIn("G0_idea", why)

        # Lock G0..G3 as human / human-via-assistant with quote
        orchestrator.gate_lock(state, "G0_idea", caller_type="human", locked_by="director_user")
        orchestrator.gate_lock(state, "G1_motion", caller_type="human-via-assistant", locked_by="claude", quote="G1 OK")
        orchestrator.gate_lock(state, "G2_look", caller_type="human", locked_by="director_user")
        self.assertFalse(orchestrator.can_start_render(state)[0])
        orchestrator.gate_lock(state, "G3_plan", caller_type="human", locked_by="director_user")
        self.assertTrue(orchestrator.can_start_render(state)[0])
        self.assertEqual(state["stage"], "RENDER")
        self.assertEqual(state["tasks"]["render:S1"]["status"], "ready")
        _validate(state, "orchestrator_state.schema.json")

    def test_task_lifecycle_lease_recovery_and_slot_arbitration(self):
        state = orchestrator.init_state("run_ops", tasks=[
            {"id": "r1", "kind": "render.beauty", "gate": "RENDER", "needs": [], "outputs": ["r1.exr"], "resource": "pc_gpu"},
            {"id": "c1", "kind": "comp.scene", "gate": "RENDER", "needs": ["r1"], "outputs": ["c1.mp4"], "resource": "pc_cpu"},
        ])
        for g in orchestrator.RENDER_PREREQ_GATES:
            orchestrator.gate_lock(state, g, caller_type="human", locked_by="director_user")

        # Slot busy -> pc_gpu task skipped
        self.assertIsNone(orchestrator.claim_task(state, "worker1", slot_acquire_fn=lambda tid: None))

        # Slot free -> claimed
        t = orchestrator.claim_task(state, "worker1", lease_s=100, now=1000.0, slot_acquire_fn=lambda tid: "heavy0.lock")
        self.assertIsNotNone(t)
        self.assertEqual(t["id"], "r1")
        self.assertEqual(t["owner"], "worker1")

        # Wrong owner cannot heartbeat or complete
        with self.assertRaises(orchestrator.OrchestratorError):
            orchestrator.heartbeat_task(state, "r1", "other_worker", now=1050.0)
        with self.assertRaises(orchestrator.OrchestratorError):
            orchestrator.complete_task(state, "r1", "other_worker", outputs_exist_ok=True)

        # Missing outputs rejected
        with self.assertRaises(orchestrator.OrchestratorError):
            orchestrator.complete_task(state, "r1", "worker1", outputs_exist_ok=False)

        # Lease expires -> recovered back to ready
        rec = orchestrator.recover_stale_leases(state, now=1200.0)
        self.assertEqual(rec, ["r1"])
        self.assertEqual(state["tasks"]["r1"]["status"], "ready")

        # Re-claim & complete -> unlocks c1
        orchestrator.claim_task(state, "worker2", lease_s=100, now=1300.0)
        orchestrator.complete_task(state, "r1", "worker2", outputs_exist_ok=True, evidence=["r1.exr"], actual_seconds=12.5)
        self.assertEqual(state["tasks"]["c1"]["status"], "ready")

        orchestrator.claim_task(state, "worker2", now=1310.0)
        orchestrator.complete_task(state, "c1", "worker2", outputs_exist_ok=True, evidence=["c1.mp4"])
        self.assertEqual(state["stage"], "G4_delivery")

        orchestrator.gate_lock(state, "G4_delivery", caller_type="human", locked_by="director_user")
        self.assertEqual(state["stage"], "DONE")

        with tempfile.TemporaryDirectory() as td:
            sp = os.path.join(td, "orchestrator_state.json")
            orchestrator.save_state(sp, state)
            loaded = orchestrator.load_state(sp)
            self.assertEqual(loaded["stage"], "DONE")
            _validate(loaded, "orchestrator_state.schema.json")

    def test_circuit_breaker_on_two_identical_errors(self):
        state = orchestrator.init_state("run_cb", tasks=[
            {"id": "b1", "kind": "asset.build", "gate": "G0_idea", "needs": [], "outputs": ["ship.blend"]},
        ])
        err1 = "ValueError: missing socket at C:\\tmp\\run1\\ship.py line 42 (2026-12-20 12:00:01)"
        err2 = "ValueError: missing socket at D:\\work\\run2\\ship.py line 99 (2026-12-20 12:05:10)"

        r1 = orchestrator.fail_task(state, "b1", "worker", err1, max_same_error=2)
        self.assertFalse(r1["breaker_tripped"])
        self.assertEqual(state["tasks"]["b1"]["status"], "ready")

        r2 = orchestrator.fail_task(state, "b1", "worker", err2, max_same_error=2)
        self.assertTrue(r2["breaker_tripped"])
        self.assertEqual(r2["error_sig"], r1["error_sig"])
        self.assertEqual(state["tasks"]["b1"]["status"], "needs_person")
        self.assertEqual(state["stage"], "HALTED")
        self.assertEqual(len(state["circuit_breakers"]), 1)
        _validate(state, "orchestrator_state.schema.json")

    def test_dag_diff_recompute_only_invalidates_changed_and_downstream(self):
        specs = [
            {"id": "s1_render", "kind": "render.beauty", "gate": "G0_idea", "needs": [], "inputs": ["s1.json"], "outputs": ["s1.exr"]},
            {"id": "s2_render", "kind": "render.beauty", "gate": "G0_idea", "needs": [], "inputs": ["s2.json"], "outputs": ["s2.exr"]},
            {"id": "edit", "kind": "edit.timeline", "gate": "G0_idea", "needs": ["s1_render", "s2_render"], "outputs": ["final.mp4"]},
        ]
        state = orchestrator.init_state("run_dag")
        orchestrator.diff_recompute(state, specs, file_digests={"s1.json": "aaa", "s2.json": "bbb"})
        for tid in ("s1_render", "s2_render", "edit"):
            orchestrator.complete_task(state, tid, "w", outputs_exist_ok=True)

        res = orchestrator.diff_recompute(state, specs, file_digests={"s1.json": "aaa_changed", "s2.json": "bbb"})
        self.assertIn("s2_render", res["kept"])
        self.assertIn("s1_render", res["recomputed"])
        self.assertIn("edit", res["recomputed"])
        self.assertEqual(state["tasks"]["s2_render"]["status"], "done")
        self.assertEqual(state["tasks"]["s1_render"]["status"], "ready")
        self.assertEqual(state["tasks"]["edit"]["status"], "waiting")

    def test_critic_scheduling_p1_only_and_escalation(self):
        state = orchestrator.init_state("run_crit")

        # Same context rejected
        with self.assertRaises(orchestrator.OrchestratorError):
            orchestrator.schedule_critic_outcome(state, "S01", {
                "critic_context_id": "ctxA", "generator_context_id": "ctxA", "issues": [],
            })

        # P2/P3 only -> PASS (no retry)
        r_pass = orchestrator.schedule_critic_outcome(state, "S02", {
            "round": 0, "critic_context_id": "c1", "generator_context_id": "g1",
            "issues": [{"priority": "P2", "code": "ROT", "message": "slightly off"}],
        })
        self.assertEqual(r_pass["action"], "PASS")
        self.assertEqual(r_pass["p1_retries"], 0)

        # P1 retries up to max_p1_retries=2 then escalates
        p1_rep = {
            "round": 0, "critic_context_id": "c1", "generator_context_id": "g1",
            "issues": [{"priority": "P1", "code": "CLIP", "message": "clipped"}],
        }
        self.assertEqual(orchestrator.schedule_critic_outcome(state, "S01", p1_rep, max_p1_retries=2)["action"], "RETRY_P1")
        self.assertEqual(orchestrator.schedule_critic_outcome(state, "S01", p1_rep, max_p1_retries=2)["action"], "RETRY_P1")
        self.assertEqual(orchestrator.schedule_critic_outcome(state, "S01", p1_rep, max_p1_retries=2)["action"], "ESCALATE_HUMAN")


class TestHarnessV2Regressions(unittest.TestCase):
    # ---------------------------------------------------------------------------
    # 5. Regression tests for verifier audit findings
    # ---------------------------------------------------------------------------

    def test_diff_recompute_updates_task_metadata(self):
        state = orchestrator.init_state("run_meta")
        orchestrator.diff_recompute(state, [
            {"id": "t1", "kind": "render.beauty", "gate": "G0_idea", "resource": "pc_gpu", "role": "render_worker",
             "needs": [], "inputs": ["a.json"], "outputs": ["a.exr"]},
        ], file_digests={"a.json": "v1"})
        orchestrator.complete_task(state, "t1", "w", outputs_exist_ok=True)

        res = orchestrator.diff_recompute(state, [
            {"id": "t1", "kind": "upscale", "gate": "G0_idea", "resource": "colab_t4", "role": "colab_worker",
             "max_p1_retries": 5, "needs": [], "inputs": ["b.json"], "outputs": ["b.png"]},
        ], file_digests={"b.json": "v2"})
        self.assertIn("t1", res["recomputed"])
        t1 = state["tasks"]["t1"]
        self.assertEqual(t1["kind"], "upscale")
        self.assertEqual(t1["resource"], "colab_t4")
        self.assertEqual(t1["role"], "colab_worker")
        self.assertEqual(t1["max_p1_retries"], 5)
        self.assertEqual(t1["inputs"], ["b.json"])
        self.assertEqual(t1["status"], "ready")

    def test_planet_edge_norm_aspect_corrected_and_drift_interpolated(self):
        raw_fable = {
            "fps": 24,
            "res": [1280, 544],
            "fov": 40,
            "cuts": [{
                "id": "c12",
                "t0": 0.0,
                "t1": 2.0,
                "cam": {"drift": [[0.0, 0.0, 0.0, 0.0], [2.0, -1.5, 5.0, 0.0]]},
                "planet": {"keys": [[0.0, 0.51, -0.08, 0.62]]},
                "ships": [{"name": "flag", "asset": "BLUE", "keys": [[0.0, 0.5, 0.5, 0.3, 0, 1, 0, 0]]}],
            }],
        }
        doc = orchestrator.unify_scene_table(raw_fable, source_hint="fleet_fable")
        edge = doc["shots"][0]["planet"]["edge_norm"]
        expected_h = 0.62 * (1280.0 / 544.0)
        self.assertAlmostEqual(edge["right"] - edge["left"], 0.62, delta=1e-3)
        self.assertAlmostEqual(edge["bottom"] - edge["top"], expected_h, delta=1e-3)

        # Both converted move (start_pos/end_pos) and standalone drift move must interpolate
        mv_converted = doc["shots"][0]["camera_moves"][0]
        self.assertEqual(mv_converted["start_pos"], [0.0, 0.0, 0.0])
        self.assertEqual(mv_converted["end_pos"], [-1.5, 5.0, 0.0])
        traj_drift = camera_moves.generate_trajectory(
            [{"move": "dolly", "t": [0.0, 2.0], "ease": "linear", "drift": [[0.0, 0.0, 0.0, 0.0], [2.0, -1.5, 5.0, 0.0]]}],
            fps=10,
        )
        for got, exp in zip(traj_drift[0]["pos"], [0.0, 0.0, 0.0]):
            self.assertAlmostEqual(got, exp, places=6)
        for got, exp in zip(traj_drift[-1]["pos"], [-1.5, 5.0, 0.0]):
            self.assertAlmostEqual(got, exp, places=6)
        for got, exp in zip(traj_drift[len(traj_drift) // 2]["pos"], [-0.75, 2.5, 0.0]):
            self.assertAlmostEqual(got, exp, places=6)

    def test_slot_handle_released_on_all_exits_and_fail_checks_owner(self):
        released = []
        state = orchestrator.init_state("run_slot", tasks=[
            {"id": "g1", "kind": "render.beauty", "gate": "G0_idea", "resource": "pc_gpu", "needs": [], "outputs": ["1.exr"]},
        ])

        # Lease expiry releases slot
        orchestrator.claim_task(state, "w1", lease_s=10, now=100.0, slot_acquire_fn=lambda tid: "slotA")
        self.assertEqual(state["tasks"]["g1"]["slot_handle"], "slotA")
        orchestrator.recover_stale_leases(state, now=200.0, slot_release_fn=released.append)
        self.assertIsNone(state["tasks"]["g1"]["slot_handle"])
        self.assertEqual(released, ["slotA"])

        # Wrong owner cannot fail_task
        orchestrator.claim_task(state, "w2", lease_s=100, now=210.0, slot_acquire_fn=lambda tid: "slotB")
        with self.assertRaises(orchestrator.OrchestratorError):
            orchestrator.fail_task(state, "g1", "intruder", "boom")

        # fail_task releases slot
        orchestrator.fail_task(state, "g1", "w2", "transient error", slot_release_fn=released.append)
        self.assertIsNone(state["tasks"]["g1"]["slot_handle"])
        self.assertEqual(released, ["slotA", "slotB"])

        # report_blocker releases slot
        orchestrator.claim_task(state, "w3", lease_s=100, now=220.0, slot_acquire_fn=lambda tid: "slotC")
        orchestrator.report_blocker(state, "g1", "w3", "blocked", slot_release_fn=released.append)
        self.assertIsNone(state["tasks"]["g1"]["slot_handle"])
        self.assertEqual(released, ["slotA", "slotB", "slotC"])
        _validate(state, "orchestrator_state.schema.json")

    def test_pre_render_checks_flags_missing_subject(self):
        shot = {
            "id": "S_ghost",
            "t0": 0.0,
            "t1": 2.0,
            "subject": "ghost_ship",
            "ships": [{"name": "flag", "asset": "BLUE", "keys": [{"t": 0.0, "u": 0.5, "v": 0.5, "size_w": 0.3, "bow": [0, 1, 0]}]}],
        }
        res = checks.run_pre_render_checks(shot)
        self.assertFalse(res["passed"])
        self.assertTrue(any(i["code"] == "SUBJECT_EXISTS" and i["priority"] == "P1" for i in res["p1_failures"]))


if __name__ == "__main__":
    unittest.main()
