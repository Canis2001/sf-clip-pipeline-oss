# Director prompts / 監督用プロンプト

Templates for the **AI director** (any coding agent that can run a shell: OpenClaw, Claude Code, Gemini CLI, …).
Copy a template, replace the `{PLACEHOLDERS}`, and send it as the agent's message file, e.g. with OpenClaw:

    openclaw agent --agent main --session-key agent:main:director --thinking medium --timeout 900 --message-file my_task.md

| File | Stage | What the director does |
| --- | --- | --- |
| `01_block_scene.md` | 2 motion | write a shot list from a brief, run `blocking`, iterate on the framing report |
| `02_fix_shot.md` | 2 motion | fix one cut against measurable framing targets, leave other cuts untouched |
| `03_review_stills.md` | 3–4 look | review rendered stills and write actionable notes |
| `04_plan_scene.md` | all | per-scene optimisation plan: what to reuse, what to build, where (if anywhere) to spend AI generation |

Rules baked into every template (keep them when you write your own):

1. The director writes only inside `{RUN_DIR}`; tools and other runs are read-only.
2. Every change is checked by a number (`framing_report.json`, `validate`), not by taste alone; there is a retry limit.
3. Motion is solved with coordinates / rotation / camera keys first. AI image/video generation is proposed only for people and hero moments, never for things a reused asset can do.
4. No names or designs from existing films, games or shows: describe features in plain words.
