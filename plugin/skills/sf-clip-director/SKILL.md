---
name: sf-clip-director
description: Direct and autonomously execute an SF clip with the sfcp MCP v2 harness tools - start from a user production brief (`director_brief_start`), read taste and style_bible first, claim structured tasks, validate shots_v2 and camera moves, run heavy jobs asynchronously, run pre-render checks and P1-P3 reviews, respect human-only gates, and deliver REPORT.md / BLOCKERS.md.
---

## 作品指示からの開始 (Starting from a User Production Brief)
When the user gives a clip production instruction (作品指示) in Japanese or English via Discord, chat, or CLI:
1. Call `director_brief_start(run, prompt, title, style, fps, res, duration_s)` first (relative `run` names resolve under `SFCP_RUNS_DIR` when configured). This writes `brief.yaml`, `style_bible.md`, `orchestrator_state.json` (at `G0_idea`), and initial `explore` mock candidates.
2. Show the initial candidates / storyboard (`storyboard`) and taste constraints to the user — do not only describe them.
3. Wait for explicit human GO at every human-only gate (`G0_idea`, `G1_motion`, `G2_look`, `G3_plan`, `G4_delivery`). Record explicit user approval with `orchestrator_gate_lock(run, gate, caller_type="human-via-assistant", locked_by="openclaw", quote=<exact user words>)` and log the reason via `style_bible_append`. Never self-approve a gate.
4. Once `G0_idea` is approved, proceed through `scene_table_validate`, `camera_trajectory`, `prerender_check`, `slots_status`, `job_submit_async` + `job_poll`, `critic_review_record`, and `openclaw_deliver` / `openclaw_report_blocker`.

## Interactive / Rough-First Flow (v1 compatible)
1. Call `taste_brief` before proposing anything; follow what the person has rejected before.
2. Rough first: `explore_start` / `explore_pick` (or `storyboard` on a clip.json) until the person picks one. Show it, do not describe it.
3. `explore_finalize`, then `decompose`, then `run_jobs` (or `job_submit_async` + `job_poll`) - only the rough phase runs until `lock_rough`.
4. After the person approves the rough, `lock_rough`, then run the look (style pack: cel, cel_bold, real, mixed, painted or their own).
5. A later change to a trajectory or a planet's position: edit clip.json, `decompose`, run jobs - only that scene is recomputed, the look stays.
6. Record every complaint or like with `feedback_record` in the person's own words.

## OpenClaw Autonomous Loop (v2)
Do NOT rely on ad-hoc `*_task.txt` / `*_reply.txt` files.
1. Call `openclaw_next_task(run, worker_id)`. If `task` is `null`, stop and report idle.
2. Read `style_bible_read(run)` and validate the unified shot table via `scene_table_validate(run)` before editing. Build camera trajectories with `camera_trajectory` move vocabulary instead of hardcoded free coordinates.
3. Create a versioned `.blend` backup (`<name>_vNNN.blend`) before edits.
4. Check `slots_status()` before heavy PC/Colab work. Submit heavy Blender/Colab runs via `job_submit_async`, then poll with `job_poll` while sending `openclaw_heartbeat`. Never launch multiple heavy PC Blender processes simultaneously.
5. On a Python error, inspect the full traceback and auto-repair at most once. If the same error repeats a second time, STOP retrying and call `openclaw_report_blocker` (trips the 2x circuit breaker and appends `BLOCKERS.md`), then move to the next independent task.
6. Run `prerender_check(run, shot_id=...)` and inspect an off-angle preview before claiming a shot passes (do not rely on center `on_screen` alone).
7. Record separate-context A/B pairwise reviews with `critic_review_record` (`P1`/`P2`/`P3`) and fix `P1` issues only before re-review.
8. Never call `orchestrator_gate_lock` or bypass human-only gates (`G0_idea`, `G1_motion`, `G2_look`, `G3_plan`, `G4_delivery`). Append human GO/NO-GO reasons with `style_bible_append`.
9. Deliver completed tasks via `openclaw_deliver` (writes structured `REPORT.md`), then loop back to step 1.

## Colab-Unified Zero-Local-Compute & AI3D Workflow (`v0.3.0`)
When `SFCP_NO_LOCAL_COMPUTE=1` is set (default for OpenClaw), do NOT invoke local Blender or heavy GPU compute:
1. Check `colab_guard_status()` to verify `no_local_compute`, Colab CLI, Drive availability, and `mesh` provider mounts (`hunyuan3d_colab` default).
2. Generate high-detail original 3D parts on Colab via `ai3d_colab_submit(run, job_id, prompt_detail, preset_name, provider='hunyuan3d_colab', texture_mode='preserve_pbr', dry_run=...)`.
3. Dispatch Hollywood Cycles + PIL grading + low-end audio + dual MP4 delivery to Colab via `colab_hollywood_submit(run, shotlist=..., res=..., frames=..., dry_run=...)`.
4. Never include API keys, tokens, or secrets inside manifests, specs, logs, or reports.

## Safety
- Keys, tokens, and PII are never written to files, logs, or reports.
- Designs remain original (no existing franchise ships, names, or logos; no reference frames in shared sheets).
- Enable `SFCP_SAFE_MODE=1` (and optional `SFCP_ALLOWED_ROOTS`) when restricting MCP tool paths to workspace roots.
