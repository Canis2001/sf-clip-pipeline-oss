"""Unit & contract tests for the Colab-unified AI3D + Hollywood + zero-local-compute pipeline.

Stdlib unittest only: zero local Blender, zero GPU, zero network calls.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))


class TestZeroLocalComputeAndColab(unittest.TestCase):
    def test_no_local_compute_blocks_heavy_kinds_and_allows_builtin(self):
        from harness import executors

        with tempfile.TemporaryDirectory() as td:
            tools = {"python": sys.executable, "ffmpeg": "ffmpeg", "blender": "blender"}
            with mock.patch.dict(os.environ, {"SFCP_NO_LOCAL_COMPUTE": "1"}):
                self.assertTrue(executors.no_local_compute_enabled({}))
                ex = executors.LocalExecutor(td, tools, {}, log=lambda *_: None)
                for kind in ("render.beauty", "render.hollywood", "upscale", "ai3d.pipeline", "ai3d.mesh"):
                    job = {"id": f"j_{kind}", "kind": kind, "scene": "", "args": {}, "outputs": ["out.bin"]}
                    res = ex.execute(job)
                    self.assertEqual(res["status"], "failed")
                    self.assertIn("SFCP_NO_LOCAL_COMPUTE=1", res["note"])

    def test_colab_kinds_and_pull_routing(self):
        from harness import executors

        for kind in ("render.beauty", "render.hollywood", "upscale", "ai3d.blockout", "ai3d.mesh", "ai3d.clean", "ai3d.pipeline"):
            self.assertIn(kind, executors.ColabExecutor.KINDS)
        self.assertEqual(executors.resolve_transfer_mode({"kind": "ai3d.pipeline"}, {}), "pull")
        self.assertEqual(executors.resolve_transfer_mode({"kind": "render.hollywood"}, {}), "pull")

    def test_pull_manifest_strips_secrets_and_stays_under_4kb(self):
        from harness import executors

        with tempfile.TemporaryDirectory() as td:
            job = {
                "id": "ai3d:turret",
                "kind": "ai3d.pipeline",
                "scene": "",
                "args": {
                    "ai3d_spec": "step1_ai3d/sample_starship_turret.json",
                    "mesh_provider": "hunyuan3d_colab",
                    "texture_mode": "preserve_pbr",
                    "render_device": "AUTO",
                    "api_key": "SHOULD_BE_STRIPPED",
                    "auth_token": "ALSO_STRIPPED",
                },
                "outputs": ["ai3d/turret/04_clean_model.glb"],
            }
            mf = executors.build_pull_manifest(td, job, {"rw": 1024, "rh": 1024, "fa": 1, "fb": 1}, {})
            raw = json.dumps(mf)
            self.assertLess(len(raw.encode("utf-8")), 4096)
            self.assertNotIn("SHOULD_BE_STRIPPED", raw)
            self.assertNotIn("ALSO_STRIPPED", raw)
            self.assertEqual(mf["mesh_provider"], "hunyuan3d_colab")
            self.assertEqual(mf["texture_mode"], "preserve_pbr")

    def test_mesh_provider_capability_defaults_to_hunyuan3d_colab(self):
        from harness import providers

        picked = providers.pick({}, "mesh")
        self.assertIsNotNone(picked)
        self.assertEqual(picked.kind, "hunyuan3d_colab")
        for kind in ("hunyuan3d_colab", "tripo_mesh", "varco_mesh", "mock_mesh"):
            self.assertIn(kind, providers.BUILTIN)


class TestStep1AI3DDryRun(unittest.TestCase):
    def test_runner_mock_dry_run_end_to_end(self):
        from step1_ai3d import runner

        spec = REPO / "step1_ai3d" / "sample_starship_turret.json"
        with tempfile.TemporaryDirectory() as td:
            mf = runner.run_pipeline(
                spec_path=spec,
                provider_override="mock",
                stage="all",
                texture_mode="preserve_pbr",
                out_root=Path(td),
                auto_crop=True,
                dry_run=True,
            )
            self.assertEqual(mf["provider3d"], "mock")
            self.assertEqual(mf["textureMode"], "preserve_pbr")
            clean_glb = Path(mf["outputs"]["cleanGlb"])
            self.assertTrue(clean_glb.is_file())
            self.assertEqual(clean_glb.read_bytes()[:4], b"glTF")
            job_dir = Path(td) / mf["jobId"]
            self.assertTrue((job_dir / "ai3d_manifest.json").is_file())
            self.assertTrue((job_dir / "video_spec_bridge.json").is_file())

    def test_hunyuan3d_colab_refuses_local_without_cuda_or_no_local(self):
        from step1_ai3d import stage3_mesh

        p = stage3_mesh.get_provider("hunyuan3d_colab")
        with tempfile.TemporaryDirectory() as td:
            img = Path(td) / "in.png"
            img.write_bytes(b"\x89PNG\r\n\x1a\n")
            with mock.patch.dict(os.environ, {"SFCP_NO_LOCAL_COMPUTE": "1"}):
                with self.assertRaises(RuntimeError) as cm:
                    p.generate(img, Path(td) / "out.glb", {}, Path(td))
                self.assertIn("SFCP_NO_LOCAL_COMPUTE=1", str(cm.exception))
            fake_torch = mock.Mock()
            fake_torch.cuda.is_available.return_value = False
            with mock.patch.dict(os.environ, {"SFCP_NO_LOCAL_COMPUTE": "0"}):
                with mock.patch.dict(sys.modules, {"torch": fake_torch}):
                    with self.assertRaises(RuntimeError) as cm2:
                        p.generate(img, Path(td) / "out.glb", {}, Path(td))
                    self.assertIn("CUDA GPU", str(cm2.exception))


class TestAudioAndMCPv3(unittest.TestCase):
    def test_audio_synth_short_mix(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("numpy not installed")
        from harness import audio_synth

        with tempfile.TemporaryDirectory() as td:
            wav = os.path.join(td, "mix.wav")
            stats = audio_synth.generate_mix(wav, duration=1.0, seed=7)
            self.assertTrue(os.path.isfile(wav))
            self.assertGreater(stats["bytes"], 1000)
            self.assertEqual(stats["sample_rate"], 48000)
            self.assertEqual(stats["channels"], 2)
            self.assertLessEqual(stats["true_peak_dbtp"], 0.0)
            wav60 = os.path.join(td, "mix60.wav")
            stats60 = audio_synth.generate_mix(wav60, duration=2.0, seed=11, preset="orbital_siege_60s")
            self.assertTrue(os.path.isfile(wav60))
            self.assertGreater(stats60["sub_500hz_pct"], 85.0)
            self.assertLessEqual(stats60["true_peak_dbtp"], 0.0)

    def test_mcp_v3_tools_and_dry_run_submit(self):
        from harness import mcp_server

        names = {t[0] for t in mcp_server.TOOLS}
        for tool_name in ("colab_guard_status", "ai3d_colab_submit", "colab_hollywood_submit"):
            self.assertIn(tool_name, names)

        with tempfile.TemporaryDirectory() as td:
            with mock.patch.dict(os.environ, {"SFCP_NO_LOCAL_COMPUTE": "1", "SFCP_SAFE_MODE": "0"}):
                st = mcp_server.call("colab_guard_status", {})
                self.assertTrue(st["no_local_compute"])
                self.assertIn("ai3d.pipeline", st["colab_kinds"])

                ai3d_res = mcp_server.call(
                    "ai3d_colab_submit",
                    {"run": td, "job_id": "turret_test", "prompt_detail": "Original turret", "dry_run": True},
                )
                self.assertEqual(ai3d_res["mode"], "dry_run")
                self.assertLess(ai3d_res["manifest_bytes"], 4096)
                self.assertTrue(os.path.isfile(ai3d_res["spec_path"]))

                hol_res = mcp_server.call(
                    "colab_hollywood_submit",
                    {"run": td, "res": [1280, 536], "frames": [1, 48], "dry_run": True},
                )
                self.assertEqual(hol_res["mode"], "dry_run")
                self.assertLess(hol_res["manifest_bytes"], 4096)
                self.assertTrue(os.path.isfile(hol_res["manifest_path"]))

    def test_openclaw_setup_sets_no_local_compute_by_default(self):
        from harness import openclaw_setup

        argv = openclaw_setup.build_mcp_add_argv(name="sfcp", python_exe=sys.executable, repo=str(REPO))
        self.assertIn("SFCP_NO_LOCAL_COMPUTE=1", argv)
        argv_off = openclaw_setup.build_mcp_add_argv(
            name="sfcp", python_exe=sys.executable, repo=str(REPO), no_local_compute=False
        )
        self.assertNotIn("SFCP_NO_LOCAL_COMPUTE=1", argv_off)

    def test_colab_pull_job_contains_ai3d_and_hollywood(self):
        src = (REPO / "tools" / "colab_pull_job.sh").read_text(encoding="utf-8")
        self.assertIn("ai3d.*)", src)
        self.assertIn("render.hollywood)", src)
        self.assertIn("step1_ai3d.runner", src)
        self.assertIn("step4_fx.hollywood_deliver", src)

    def test_stage5_rig_lookdev_dry_run(self):
        from step1_ai3d import runner, stage5_rig_lookdev

        with tempfile.TemporaryDirectory() as td:
            mf = stage5_rig_lookdev.run_stage5(
                out_dir=Path(td) / "s5",
                width=1080,
                height=1920,
                frames=144,
                procedural_demo=True,
                dry_run=True,
            )
            self.assertTrue(mf["dryRun"])
            self.assertEqual(mf["resolution"], [1080, 1920])
            self.assertEqual(mf["sourceMode"], "procedural_carapace_droid")
            self.assertTrue((Path(td) / "s5" / "rig_lookdev_manifest.json").is_file())

            spec = REPO / "step1_ai3d" / "sample_starship_turret.json"
            rmf = runner.run_pipeline(
                spec_path=spec,
                provider_override="mock",
                stage="rig_lookdev",
                out_root=Path(td),
                dry_run=True,
            )
            self.assertEqual(rmf["stage"], "rig_lookdev")
            self.assertTrue(rmf["stages"]["stage5"]["dryRun"])


if __name__ == "__main__":
    unittest.main()
