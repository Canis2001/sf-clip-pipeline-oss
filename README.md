# SF Clip Pipeline

**Make consistent sci-fi clips by reusing assets and moving them, not by generating every frame with AI.**

[日本語版 README はこちら](README.ja.md)

An AI *director* (any shell-capable agent, e.g. [OpenClaw](https://openclaw.ai/)) writes a shot list.
[Blender](https://www.blender.org/) turns it into motion with deterministic, reusable models.
Cloud GPUs ([Google Colab](https://github.com/googlecolab/google-colab-cli)) render and AI-upscale it.
AI image/video generation is spent only where nothing else works: still backgrounds once, and people or a few hero seconds.

> Status: working v0.2.0 prototype — Harness v2 (Orchestrator, human-only gates, pre-render numeric checks, P1–P3 critic loop, PC GPU slots, Colab pull/Drive transfer), MCP v2 server (50 tools including `director_brief_start`), OpenClaw setup CLI, v09 fleet demo, and procedural v3.2 Geometry Nodes ship assets. Interfaces may still evolve.

## Core principles

1. **Reuse assets; animate with transforms.** Ships, planets, backgrounds and effect sprites are made once.
   Every shot is built from **layers + position / rotation / camera keyframes**. A new cut or a re-take costs zero generations.
2. **Deterministic first.** Anything with a fixed shape (ships, parts) is a script + seed, so it rebuilds identically on any machine.
   Images (backgrounds, textures, design sheets) are generated once, stored as files, and listed in [`assets/registry.json`](assets/registry.json).
3. **AI generation only where it pays.** Per-frame AI is limited to **upscaling**. Video generation (e.g. Google Flow) is used only
   for people or a few-second hero moment, with CG frames as start/end references so ships and backgrounds stay identical.
4. **The AI director optimises each scene.** For every scene it plans what to reuse, which state variants to swap
   (intact → damaged → wreck), which assets to prepare, and how to join the cuts at the end — checked by numbers, not taste alone.
5. **Original designs only.** Describe features in plain words; never use names or designs of existing works.

## How it works

```mermaid
flowchart LR
  B[Brief] --> D[AI director<br/>shot list JSON]
  D -->|validate| V{schema +<br/>logic check}
  V --> S2[2 Motion / blocking<br/>Blender Workbench<br/>framing_report.json]
  S2 -->|numbers + contact sheet| D
  R[(Asset ledger<br/>assets/registry.json)] --> S1[1 Assets<br/>procedural models<br/>+ still images]
  S1 --> S3[3 Merge<br/>models on motion,<br/>planet, world, lights]
  S2 --> S3 --> S4[4 Effects + look<br/>damage, smoke, beams,<br/>toon shading + lines]
  S4 --> S5[5 AI upscale<br/>Real-ESRGAN via spandrel]
  G[AI video, optional<br/>people / hero seconds] --> E
  S5 --> E[6 Edit<br/>free NLE: cut, colour, sound]
  E --> OUT[Clip]
```

**Harness** (`python -m harness`): prompt → clip config → layered jobs → PC GPU / Colab / OpenClaw agents → ffmpeg + OpenTimelineIO edit, with file contracts for every stage: [docs/HARNESS.md](docs/HARNESS.md).

Details, data contracts and where each stage runs: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). The design for high-detail models at low cost (Gemini-written Blender model code, part library, texture-driven detail, state variants) is in [docs/DESIGN.ja.md](docs/DESIGN.ja.md) (Japanese).

| # | Stage | Script | Runs on |
|---|---|---|---|
| 1 | Assets: ships built from a Gemini-written spec (`step1_models/build_from_spec.py`, format in [`SHIP_SPEC.md`](step1_models/SHIP_SPEC.md)) with intact / damaged / wreck states, or procedural ships + turnaround sheets; still images (background, planet, explosion sprites) | `step1_models/build_models.py`, `tools/aistudio_extract.py` | local (seconds) / AI Studio web |
| 2 | Motion: director's shot list → grey blocking + framing report | `stage1_motion/scene_from_shotlist.py` | local |
| 3 | Merge: hero models onto the motion, planet, world, lights | `step3_merge/merge.py` | local or Colab GPU |
| 4 | Effects (damage, smoke, sparks, beams, fireball, shake, glare) and toon look | `step4_fx/effects.py`, `step4_fx/anime_look.py` | local (EEVEE) or Colab GPU |
| 5 | AI upscale | `step5_upscale/upscale.py` | Colab GPU |
| — | Per-cut parallel render: heaviest cuts first across local GPU jobs and one Colab GPU (Colab allows one GPU at a time) | `tools/render_cuts_parallel.ps1` | local + Colab |
| 6 | Edit, colour, insert AI-video shots, export | any free NLE (e.g. [FilmCraft](https://github.com/storytold/filmcraft)) | local |

## Quick start

Requirements: Blender 4.x/5.x, PowerShell (Windows; the Blender scripts themselves are cross-platform),
optional WSL + [Google Colab CLI](https://github.com/googlecolab/google-colab-cli) for cloud GPUs.

```powershell
git clone <this repo> sf-clip-pipeline; cd sf-clip-pipeline
copy sfcp.config.example.json sfcp.config.json        # optional: only if auto-detection does not find your tools
# extra libs for the helper tools, installed next to Blender's Python:
& "<blender dir>\<ver>\python\bin\python.exe" -m pip install --target pylib opencv-python-headless numpy scipy

.\pipeline.ps1 validate -Shotlist stage1_motion\shotlist_example.json        # SHOTLIST_OK
.\pipeline.ps1 blocking -Shotlist stage1_motion\shotlist_example.json -Out runs\demo   # review.mp4 + framing_report.json
.\pipeline.ps1 models -Out runs\models                                        # procedural ships + sheets
.\pipeline.ps1 merge -Blocking runs\demo\stage1_blocking.blend -Models runs\models\models.blend -Out runs\merge -Still 100
.\pipeline.ps1 selftest                                                       # all_match=True
```

Whole chain on a Colab GPU (from Windows via WSL; Linux/macOS can call `tools/colab_cgi.sh` directly):

```powershell
.\pipeline.ps1 colab -Shotlist stage1_motion\shotlist_example.json -Gpu L4
.\pipeline.ps1 colab-status
wsl bash tools/colab_cgi.sh get out/up/upscaled.mp4 ./upscaled.mp4 ; wsl bash tools/colab_cgi.sh stop
```

On Linux/macOS run the stages directly, e.g. `blender -b -P stage1_motion/scene_from_shotlist.py -- shotlist.json runs/demo`.

### Configuration

Nothing is tied to one machine. Each setting is resolved as **environment variable → `sfcp.config.json` → auto-detect**:
`SFCP_BLENDER`, `SFCP_PYTHON`, `SFCP_PYLIB`, `COLAB_CLI`, `COLAB_SESSION`, `COLAB_GPU`, `AISTUDIO_DRIVE_DIR`.
See [`sfcp.config.example.json`](sfcp.config.example.json). `sfcp.config.json` is git-ignored; never commit keys or tokens.

### Directing Clips via OpenClaw (作品指示)

Register the Harness v2 MCP server (`sfcp`, 50 tools including `director_brief_start`) and the `sf-clip-director` skill into OpenClaw with one command (no secrets written; on Windows, automatically selects Blender's bundled Python so isolated companion OS accounts can run it):

```powershell
# Preview exact commands (dry run)
python -m harness openclaw --runs-dir "C:\path\to\shared\runs" --home-dir "C:\path\to\shared\.sfcp"

# Register MCP server and skill (add --no-probe if the OpenClaw Gateway is currently running)
python -m harness openclaw --write --no-probe --runs-dir "C:\path\to\shared\runs" --home-dir "C:\path\to\shared\.sfcp"
openclaw mcp reload
openclaw mcp doctor
```

Then send a clip brief directly to OpenClaw in Japanese or English (for example via Discord or CLI):

> 「惑星上空で2隻の宇宙艦がすれ違う15秒のアニメ調クリップを作って。1280x544、24fps。」

OpenClaw calls `director_brief_start` to create `brief.yaml`, `style_bible.md`, `orchestrator_state.json` (at `G0_idea`), and initial `explore` mock candidates, shows the storyboard, and waits for your explicit GO at each human-only gate (`G0_idea` → `G1_motion` → `G2_look` → `G3_plan` → `G4_delivery`).

### Directing with an agent

Prompt templates are in [`director/`](director/README.md): block a scene, fix one cut against framing targets,
review stills, and plan a scene's reuse-vs-generate budget. The shot list format is in
[`stage1_motion/README_shotlist.md`](stage1_motion/README_shotlist.md) and [`schemas/shotlist.schema.json`](schemas/shotlist.schema.json).
A complete worked example (shot lists v3/v4 and the director's notes) is in [`examples/chase_demo/`](examples/chase_demo).

## Built on (use these instead of re-inventing them)

| Need | Project | How it is used here |
|---|---|---|
| 3D, render, compositing | [Blender](https://www.blender.org/) | all stages run as `blender -b -P <script>` |
| AI director / agent runtime | [OpenClaw](https://openclaw.ai/) (any shell agent works) | runs `pipeline.ps1` from `director/prompts` |
| Cloud GPU from the terminal | [Google Colab CLI](https://github.com/googlecolab/google-colab-cli) and its `colab-operator` agent skill | `tools/colab_cgi.sh` wraps `colab new/exec/upload/download/stop` |
| AI upscaling | [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) weights loaded with [spandrel](https://github.com/chaiNNer-org/spandrel) | `step5_upscale/upscale.py` |
| Still images | Nano Banana (Gemini image model) in [Google AI Studio](https://aistudio.google.com/) web UI | design sheets, backgrounds; pulled from Drive-synced chats by `tools/aistudio_extract.py` |
| AI video (optional) | [Google Flow](https://labs.google/flow/) | people / hero seconds with CG reference frames |
| Editing | [FilmCraft](https://github.com/storytold/filmcraft) or any free NLE | final cut, colour, sound |
| Agent runtime (suggested) | [NullClaw](https://github.com/nullclaw/nullclaw) (MIT), the harness mounts into it as an MCP server | `python -m harness nullclaw --write` |
| Viewer inside agent apps | [MCP Apps](https://github.com/modelcontextprotocol/ext-apps) + [Antigravity](https://antigravity.google/) file entrypoint | `.sfclip` opens as a storyboard (`plugin/`) |
| Interactive Blender from chat (optional) | [blender-mcp](https://github.com/ahujasid/blender-mcp) | handy for manual look-dev; the pipeline itself stays scripted and reproducible |

Full list and licences: [docs/CREDITS.md](docs/CREDITS.md).

## Repository layout

```
pipeline.ps1                 single entry point (validate, blocking, models, merge, fx, hero, colab, track, selftest)
sfcp.config.example.json     machine-specific settings template
stage1_motion/               shot list -> Blender blocking + framing report; format docs and example
step1_models/ step3_merge/ step4_fx/ step5_upscale/   production stages
stage4_hero/                 earlier single-pass Cycles "hero" build (kept for reference)
lib/hero_lib.py              shared Blender helpers: materials, procedural ship builders, render setup
assets/registry.json         asset ledger (procedural generators + seeds, image files)
tools/                       Colab controller + remote job, AI Studio extractor, review/mp4 helpers, shot list validator
director/                    prompt templates for the AI director
schemas/                     JSON schema for shot lists
examples/chase_demo/         worked example
experimental/track/          prototype: copy motion from a reference clip (tracking -> 3D -> proxy match)
docs/                        architecture, Japanese manual, credits
```

## Known limitations

- Stages 3–4 are written for the demo cast (actors `yellow`, `blue`, `planet1` and their `*_hero` models). Generalising effects to any cast via the asset ledger is the next step ([roadmap](docs/ARCHITECTURE.md#roadmap)).
- The `pipeline.ps1` wrapper is Windows-first; on Linux/macOS call the Blender scripts directly.
- `experimental/track` estimates camera rotation only, and depth from apparent size.
- Nano Banana image generation is done in the AI Studio web UI (the free API tier has no quota for it); results are pulled from Google Drive.

## Contributing / licence

See [CONTRIBUTING.md](CONTRIBUTING.md). Code is licensed under **GPL-3.0-or-later** (see [LICENSE](LICENSE); chosen because the scripts use Blender's Python API, which Blender distributes under the GPL).
Generated media you make with the pipeline are yours; third-party models and services keep their own terms.
