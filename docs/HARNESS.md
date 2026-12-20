# Harness: prompt → clip config → jobs → GPU / Colab / OpenClaw → OSS edit

**Why.** CG today takes either one person's skill plus a GPU, or video AI that costs per try and is tedious to
steer. This harness is a third way: an AI that works with you from the tuning stage. You say what is wrong in plain
words, it turns that into a small change of settings, and only what changed is recomputed, so steering costs
seconds. It only connects existing tools (Blender, ffmpeg/libass, OpenTimelineIO, MCP, NullClaw, vendor APIs/CLIs).

`python -m harness` turns the manual workflow into four stages. Each stage reads and writes plain JSON in one
run folder, so any stage can be redone by hand, by Gemini, or by an agent, and the next stage does not care who did it.

```mermaid
flowchart LR
  P[prompt] -->|A plan| C[clip.json]
  C -->|B decompose| SP[scene_plan.json]
  C --> J[jobs.json]
  C --> CR[comp_recipe.json]
  J -->|C run| X{executor per job}
  X -->|local| PC[PC GPU: Blender EEVEE, ffmpeg]
  X -->|colab| CO[Colab GPU x1: Cycles, AI upscale]
  X -->|openclaw| OC[OpenClaw agent via gateway API]
  PC --> W[work/...]
  CO --> W
  OC --> W
  W -->|D merge| E[edit/final.mp4 + edit/timeline.otio]
  E --> K[Kdenlive or any OTIO editor]
```

The three layers of the design map onto the stages: **decision** (A: what the clip is, who is hero, which damage
state, which effects; Gemini + a person), **direction** (B: deterministic rules turn that into jobs; an OpenClaw
director may also refine clip.json), **execution** (C/D: Blender, Colab, ffmpeg, or OpenClaw agents running them).

## A0 explore: pick stick-figure mocks instead of writing the plan

```bash
python -m harness app                       # one page: keys, permissions, Colab/Flow, runs (docs/APP.ja.md)
python -m harness explore runs/demo        # opens http://127.0.0.1:8765/ (local only)
```

1. Type what you want and answer four core questions (cast, key moment, point of view, length).
2. Three candidates appear, each a real shot list drawn as dots and lines: a top view of every path plus one
   frame per shot through that shot's camera (same motion and camera rules as stage 1, no Blender).
3. Pick one. It branches into three new candidates: **auto** (free, offline rules: closer, wider, from the front,
   side-by-side, telephoto, shake, more fire, tighter pursuit, split the longest shot) or **AI** (the request is
   shown to paste into Gemini Web and the reply pasted back, or sent to the OpenClaw director when `planner: openclaw`).
   Invalid AI variants are reported and dropped. Any earlier node can be picked again; picking twice gives other kinds of change.
4. "This mech" on a candidate records what you like and searches references with the license shown:
   Poly Haven (CC0 3D models), Civitai (checkpoints / LoRAs with commercial / derivative / credit flags), and search
   links for Sketchfab and BlenderKit. A LoRA runs in an SD / Flux setup (e.g. on Colab), not in Nano Banana;
   for Nano Banana a reference is direction only, and the design stays original.
5. "Decide" writes `clip.json` (stages B-D as usual), `storyboard.svg`, and `render_request.md` for a Nano Banana
   finish in AI Studio Web; "PNG" saves the mock as the composition guide to attach.

State is `explore.json` (every node with its parent, label, reason, source and shot list), so the tree survives restarts.

## Quick start

```bash
# A. write the planning request, paste it into Gemini (AI Studio, Web), save the reply as reply.txt
python -m harness plan runs/demo --prompt @examples/harness_demo/prompt.txt
python -m harness plan runs/demo --from reply.txt          # -> runs/demo/clip.json (validated)
#    (or start from the sample: cp examples/harness_demo/clip.json runs/demo/)
# B. split into scenes, layers and jobs
python -m harness decompose runs/demo
# C. look first, then run (resumable: finished jobs are skipped)
python -m harness run runs/demo --dry-run
python -m harness run runs/demo
python -m harness status runs/demo
# D. (part of run) composite + join; redo only this part after a manual fix:
python -m harness merge runs/demo
```

On Windows: `pipeline.ps1 harness <same arguments>` (uses the configured Python; run folders are relative to the repo).

## Run folder

| file | written by | read by |
|---|---|---|
| `plan_request.md`, `plan_reply.md` | A | person / Gemini / director agent |
| `clip.json` ([schema](../schemas/clip.schema.json)) | A (or by hand) | B |
| `scenes/<S>/shotlist.json` ([schema](../schemas/shotlist.schema.json)) | B | motion.block |
| `scene_plan.json` ([schema](../schemas/scene_plan.schema.json)) | B | people, layer renderer |
| `jobs.json` ([schema](../schemas/jobs.schema.json)) | B | C |
| `comp_recipe.json` ([schema](../schemas/comp_recipe.schema.json)) | B | D, layer renderer (effect colors) |
| `work/<S>/<step>/...`, `work/assets/...` | C | later jobs |
| `run_state.json` | C | `status`, resume |
| `edit/final.mp4`, `edit/timeline.otio` | D | you, an OSS editor |

## Stage contracts

**A plan** — in: a prompt. out: `clip.json`. A clip is a list of scenes; each scene carries an ordinary shot list plus
the decisions: `roles` (hero / support / crowd / far), `states` (intact / damaged / wreck), `fx` types, `engine`
(eevee for the anime look, cycles only when it must be photoreal), `ai_enhance` (showcase scene only), `transition`.
`planner: manual` writes the request for Gemini Web (no API key needed); `planner: openclaw` sends it to the director agent.
Replies are accepted with prose around them; the last fenced JSON block is used, then validated
(schema-level checks plus the shot-list logic checks from `tools/validate_shotlist.py`).

**B decompose** — in: `clip.json`. out: the three plan files. Deterministic, so the same clip always gives the same jobs:

| decision | becomes |
|---|---|
| role hero / support / crowd / far | representation mesh / proxy / impostor / image (hero + `ai_enhance` → mesh+ai) |
| a crowd actor | one `asset.impostor` job (12 azimuths × 5 elevations, per state), shared by every scene |
| `engine: cycles` | its render jobs go to `route_cycles_to` (Colab by default) |
| `look.layered: true` | three `render.layer` jobs (bg, ships with holdout, fx on black) instead of one `render.beauty` |
| `output.upscale > 1` | one `upscale` job per scene, after compositing (one AI pass on the finished picture) |
| assets with `spec` | chained `asset.build` jobs into one `models.blend` (Gemini-written ship specs) |

Job chain per scene: `motion.block → scene.merge → scene.fx → render.* → comp.scene → upscale`, then one `edit.timeline`.

**C run** — in: `jobs.json`. Each job names an executor (from `routing`, overridable with `--executor`):

| executor | runs | notes |
|---|---|---|
| `local` | the command template on this machine | default for Blender (EEVEE on the PC GPU is far faster than a Colab T4) |
| `colab` | `tools/colab_cgi.sh` (Google Colab CLI; through WSL on Windows) | limit 1: Colab grants one GPU session at a time. Opens a session if none, **stops it when the run ends** (billing) |
| `openclaw` | sends the job to an agent through the gateway | the agent gets the exact command, the expected output paths and the job JSON; it may fix failures. It replies with a JSON report, and the harness **checks the files exist** before calling the job done |
| `dry` | prints the command | `run --dry-run` |

A failed job blocks only the jobs that need it; other scenes keep going. `run_state.json` is saved after every
change; a re-run skips jobs that are done and whose outputs are still on disk.

**Effects: render layer or edit layer, per effect.** `fx_stage` in `look` (whole clip) or in a scene sets each
effect to `render` (drawn in Blender with the ships: it is hidden behind a ship or lights one), `edit` (a stock
clip on black, added over the finished picture at the hit point, which B projects through the shot camera), or
`auto` (default). The auto rule, which the director can override per scene: beam, shield, explosion → render;
shockwave, flash, warp, debris, smoke → edit. Edit-layer clips come from `assets/fx/<type>.mp4` when present,
otherwise a procedural stand-in (white core, colored glow or a ring, colors from `fx_colors`) is generated.

**D merge** — in: `comp_recipe.json` + rendered frames. `comp.scene` encodes the beauty pass, or composites
`bg`, `ships` (alpha, already holding out the effects) and `fx` (added, with the per-type gain), then adds the
edit-layer effects (`overlay_fx`: type, time, screen point, size, clip). `edit.timeline` scales
every scene to the final size, applies fades, concatenates with ffmpeg into `edit/final.mp4`, and writes the same
cut list as OpenTimelineIO JSON (`edit/timeline.otio`) for an OSS editor that imports OTIO (Kdenlive; OTIO import
there is still young, so the mp4 is the reference).

## OpenClaw over the API

The harness uses the gateway's OpenAI-compatible endpoint
([docs](https://docs.openclaw.ai/gateway/openai-http-api.md)): `POST /v1/chat/completions`, model `openclaw/<agentId>`,
`Authorization: Bearer <token>`, and `x-openclaw-session-key: sfcp:<run>:<scene>` so each scene keeps one agent session.

- The endpoint is **off by default**: set `gateway.http.endpoints.chatCompletions.enabled: true` in the OpenClaw config.
- The token is an **owner credential**. It is read from the env var named in `harness.openclaw.token_env`
  (default `OPENCLAW_GATEWAY_TOKEN`), never from a file in the repo. Non-loopback URLs are refused unless
  `allow_remote: true`.
- Output paths are absolute paths on the machine the gateway runs on, so the harness and OpenClaw normally run on
  the same PC (set `verify_outputs: false` only if they do not share a disk).

## Command templates

`harness/commands.py` holds one argv template per job kind; override any of them in `sfcp.config.json → harness.commands`.
If a template points at a script that is missing, the harness reports it as *not implemented* instead of failing halfway.

- `step1_models/render_impostor.py -- <out> --as <name> --views 12 5` → `<out>/<state>.png` (RGBA atlas per damage
  state: rows are elevations −60°…+60°, columns azimuths from the bow) and `<out>/meta.json`. Colour only; the card's
  depth is a sphere of `radius`, enough for crowd ships.
- `step4_fx/render_layer.py -- <out> --layer bg|ships|fx --frames a b --res w h` → RGBA PNGs in `<out>/frames/`;
  ships hold out the effects, effects render on black, colors per type from `comp_recipe.json → fx_colors`.

PC-side scripts that the harness does not call yet, usable by hand: `step4_fx/cine_camera.py` (lighting and haze pass;
its three camera angles now live in `harness/camera.py` as follow `angle` behind | side_low | front_quarter),
`step6_finish/layer_comp.py`, `step6_finish/cinematic.py`, `step6_finish/insert_showcase.py`, `step0_ref/*` (tracking
reference shots without tags), `tools/camera_audit.py`.

Stages 3–4 scripts (`merge.py`, `effects.py`) are still written for the demo cast; see the roadmap in ARCHITECTURE.md.

## Production plan, gates and dashboard (design)

Idea → 3D motion lines agreed → look decided with key images → plan approved → render. The plan data
(app / GPU / model / API / coordinate path / time per task), occlusion culling (skip what an explosion hides) and the
dashboard that sub-agents claim work from are specified in [PRODUCTION_PLAN.ja.md](PRODUCTION_PLAN.ja.md)
([schema](../schemas/production_plan.schema.json), [defaults](../config/resource_profiles.json)).

## Rough first, then the look (style packs)

Each prompt runs in two phases. Jobs carry `phase` in jobs.json.

| Phase | Jobs | Depends on the look? |
|---|---|---|
| rough | `asset.*`, `motion.block`, `rough.trajectory`, `scene.merge` | no |
| style | `scene.fx`, `render.*`, `comp.scene`, `upscale`, `edit.timeline` | yes: one style pack |

`rough.trajectory` writes `work/<scene>/rough/trajectory.json` (every actor and the camera, per frame) and
`storyboard.svg`. Style jobs wait (`status: waiting`) until a person locks the rough:

```
python -m harness run runs/x            # rough only, until locked
python -m harness lock runs/x           # approve trajectory + storyboard
python -m harness run runs/x            # now the look
python -m harness restyle runs/x real   # runs/x@real: same rough reused, only the new look renders
python -m harness style list            # cel, cel_bold, real, mixed, painted + your own (style add pack.json)
```

A style pack is look settings only (`look`, `engine`, `upscale`, optional `ai_enhance` + `ai_prompt`), stored in
the person's library (kind `style_pack`). Names describe the look, never an existing work.

**Changing something later recomputes only that part.** Every job has a fingerprint: its own settings, the files
it reads (shot list, ship spec) and the fingerprints of the jobs it needs (`run.fingerprints`). Move a planet or
edit a trajectory in one scene, run `decompose` and `run` again: that scene's rough and look are redone with the
same style pack, and the final edit is re-joined. Other scenes and the shared assets are kept. Switching only the
pack changes only style jobs. The first lock is the only gate.

## Providers: any key, any proxy, any CLI

`harness.mounts` in sfcp.config.json lists what is plugged in; `python -m harness mounts` shows which are ready and
`python -m harness ask <mount> "text"` tries one.

| provider | what | key |
|---|---|---|
| `openai_compat` | any OpenAI-compatible `/chat/completions`: presets `openai`, `openrouter`, `anthropic`, `gemini`, `dashscope_intl`, `dashscope_cn`, `deepseek`, `ollama`, `litellm`, or your own `base_url` (a proxy, a gateway, a token plan) | env var named in `key_env`, or `harness key set <mount>` (OS keychain) |
| `cli` | an AI CLI already signed in on this machine: presets `nullclaw`, `opencode`, `gemini`, `codex`, `claude`, `qwen`, or your own `command` with `{prompt}` | the CLI's own login |
| `gemini_api`, `nano_banana_api` | Google AI APIs | `GEMINI_API_KEY` |
| `web_via_agent` | a web app (AI Studio, ...) driven by an agent with a browser (OpenClaw, NullClaw). Opt-in: automated use of a web UI may break that site's terms; prefer an API or CLI mount | the agent's |

```json
"mounts": [
  {"name": "qwen", "provider": "openai_compat", "preset": "dashscope_intl", "model": "<model>", "key_env": "DASHSCOPE_API_KEY"},
  {"name": "opencode", "provider": "cli", "preset": "opencode"}
]
```

An Alibaba Model Studio plan that opencode already uses works with no key handling here: the `opencode` CLI mount
runs `opencode run "<prompt>"` with opencode's own provider setup (tested: about 23 s per answer). The example config
adds it through `extra_mounts` (added to the defaults); `python -m harness ask opencode "..."` also works with no
config. Preset CLIs are coding assistants, so each request is prefixed with a planning-assistant role and runs in an
empty scratch folder; set `"agent": "<name>"` to use one of opencode's agents, or `"role"` to change the prefix. Keys are never written to files by the harness.

## Foundation: NullClaw as the agent runtime

The harness does not run its own agent loop. [NullClaw](https://github.com/nullclaw/nullclaw) (MIT) is the
suggested runtime: a single static binary (its authors state about 678 KB and about 1 MB of RAM) with 50+ LLM
providers, any OpenAI-compatible endpoint, channels, memory and MCP. The harness plugs into it as an MCP server:

```
python -m harness nullclaw            # print the mcp_servers entry
python -m harness nullclaw --write    # add it to ~/.nullclaw/config.json (keys there are left untouched; .bak kept)
nullclaw agent -m "青い艦が黄色い艦を追うラフを3案"
```

Any other MCP client (OpenClaw, Claude, Antigravity, VS Code) can use the same server. Size figures are the
projects' own claims. Alternatives looked at: ZeroClaw (Rust), PicoClaw (Go), nanobot (Python), Gray (Rust).

## Plugin and viewer (MCP Apps, Antigravity file viewer)

`plugin/` is one package for several agent tools: `plugin.json` + `mcp_config.json` (Antigravity, Agent Plugins
spec), `.claude-plugin/plugin.json` + `.mcp.json` (Claude Code), and a director skill. It needs
`pip install -e .` (gives the `sfcp-harness` command).

The MCP server also serves an MCP Apps view (`ui://sfcp/viewer.html`, `text/html;profile=mcp-app`):

- the `storyboard` tool shows the stick-figure rough of a clip.json or shot list inline in hosts that render MCP
  Apps (Antigravity App, Claude, VS Code Insiders, ...);
- the `open_sfcp_file` tool claims `.sfclip` / `.sfshot` through Antigravity's `file` entrypoint, so opening such a
  file shows the storyboard; edit the JSON, redraw, and save back (local files only).

Save a clip as `name.sfclip` (same JSON as clip.json) to open it that way.

## Camera work that keeps the ships in frame

Two shot camera types are solved per frame by `harness/camera.py` and baked into the run's shot list (`"type":
"baked"`), so the storyboard, the trajectory file and Blender all use the same numbers:

| type | what | fixes |
|---|---|---|
| `over_shoulder` | behind the attacker's shoulder, looking past it at the target (`attacker`, `target`, `offset` in attacker sizes, `bias`) | a pursuit shot that showed only one ship |
| `follow` | rides with the target in the target's own frame; only the heading is smoothed, never the position; picks once per shot the side from which every `with` ship is in front of the camera | a smoothed camera that lagged a fast ship out of frame |

With `"lens": "auto"` (their default) the focal length is computed every frame so each subject fits inside the
central `fit` (0.8) of the frame: it widens at once, narrows slowly, and when even the widest lens is not enough the
camera pulls back along its line of sight. The foreground shoulder only needs its centre on screen.

`"shots": "auto"` in a shot list (or `"cutting": "auto"` on the scene) writes the cuts: length follows the tension
(shots fired, closing distance), from 3 s when calm to 1.2 s at the peak, alternating over-the-shoulder, follow the
target, follow the attacker. `rough.trajectory` writes `framing.json` next to the trajectory, and
`python -m harness camera report <run>` prints, per cut, the share of frames each ship's centre is inside the central
80 % and its mean size.

### The camera rig: camera1 … cameraN and a switch table

A scene's cameras are named and each one moves on its own path over time, x(t) = position, look-at and lens; the cuts
only say which camera's picture is shown when. The cameras keep moving whether they are on screen or not, so cutting
back to a camera shows it further along its move.

```json
"cameras": {"camera1": {"type": "dolly", "from": [..], "to": [..], "look_at": ["yellow", "blue"], "lens": 45, "start": 0, "end": 3.5},
            "camera2": {"type": "orbit", "target": "yellow", "radius": 150, "deg_per_s": 15, "look_at": ["yellow", "blue"]},
            "camera3": {"type": "keys", "keys": [{"t": 0, "pos": [..], "look_at": "blue", "lens": 35},
                                                 {"t": 6, "pos": [..], "look_at": "blue", "lens": 50}]}},
"shots": [{"start": 0, "end": 3.5, "camera": "camera1"}, {"start": 3.5, "end": 7, "camera": "camera2"}, ...]
```

Any camera type works as a rig camera, plus `keys` (x(t) keyed in time, eased between keys). `start`/`end` is the
camera's own life (default the whole scene; a dolly's move happens over it). Shots may still carry an inline camera.

**Default camera: `classic`.** Unless a scene says otherwise (`cutting`, or `look.camera` for the whole clip), every
scene is re-cut with the classic rig. It is modelled on the first cut, which read better than the later automatic
camera. The classic rig makes:

- long shots of 2.5–4.5 s;
- both ships in every frame;
- one lens per shot;
- every camera moving: a dolly from behind, a slow orbit, a chase from ahead, pacing alongside, and a long lens from far behind.

The other presets are `tension` (the automatic cutting above) and `manual` (keep the planner's shots). A scene that
already has `cameras` keeps them. So does a camera matched from a reference video.

## Many objects at once: tracks

`harness/tracks.py` keeps every object's path in one format, `sfcp.tracks/1`, which is a superset of the reference
clip analysis output (`experimental/track/lift3d.py` → `scene3d.json` loads as is) and is what `rough.trajectory`
writes. `objects: {name: {shape, size, pos: [[x, y, z] per frame], lost}}`, optional per-frame `camera`.

```
python -m harness tracks formation ref.json ship1 4 --out fleet.json   # 4 wingmen on the leader's path (offset, lag)
python -m harness tracks check fleet.json                              # closest approach of every pair
python -m harness tracks import fleet.json runs/x/clip.json --scene S1 # objects + keyed paths into a scene
```

`retime` (speed, delayed start) and `merge` (several clips side by side) are in the module.

## Blender settings and parallel rendering

Render settings are named presets in `config/render_presets.json` (`rough`, `cel_preview`, `cel_final`,
`real_preview`, `real_final`, `layer_rgba`). Every stage script takes `--preset a,b` (applied by
`lib/render_settings.py` just before rendering); each style pack names its preset and `harness.render_presets`
overrides it per pack (`{"cel": "cel_preview"}` for quick looks).

Local renders are split per cut (`harness.render_split: "cuts"`, the default) and run side by side within
`limits.local` (2 by default: two Blenders on one PC GPU was the fastest measured for EEVEE); each gets
`-t <cpu / jobs>` threads and a built-in `frames.join` puts the cuts back into one `frames/` folder. Renders routed
to Colab (Cycles) stay whole, because Colab gives one GPU at a time.

## Finishing in the merge layer: telops, cut-ins, screen effects

`clip.json -> finish` lists them in seconds on the final timeline (schema in `schemas/clip.schema.json`):

```json
"finish": [
  {"type": "telop", "t": 0.5, "dur": 2.5, "text": "第一艦隊、接敵", "style": "title"},
  {"type": "cutin", "t": 3.0, "dur": 1.4, "src": "assets/cutin/pilot.png", "text": "撃て！", "from": "left"},
  {"type": "flash", "t": 6.0, "dur": 0.3}, {"type": "shake", "t": 6.0, "dur": 0.5},
  {"type": "zoom_punch", "t": 7.0, "dur": 0.4}, {"type": "impact", "t": 8.0, "dur": 0.1}, {"type": "letterbox", "t": 9, "dur": 2}
]
```

Telops go through libass (`edit/telops.ass`, editable in Aegisub); the rest are ffmpeg filters. Each item is also an
OTIO marker. Japanese text in cut-ins needs a CJK font: `SFCP_FONT`, else fontconfig, else Windows fonts. Changing
only `finish` re-runs only the `edit` job.

## The tuning companion

```
python -m harness tune runs/x "テロップ小さい"      # planner mount -> clip.json patch -> preview of redo / keep
python -m harness tune runs/x --reply answer.txt    # manual: paste tune_request.md into any AI, save the answer
python -m harness tune runs/x --undo                # history/clip.NNN.json
python -m harness tune runs/x "..." --go            # patch and run
```

The remark is also recorded in the critique log and wiki. The MCP tool `tune` does the same for an agent.

## From a reference video to a finished clip (the agent loop over MCP)

The whole loop runs through MCP tools, so an agent (Claude, NullClaw, OpenClaw) can take any reference video to a finished
clip without a person driving each step. The reference is only studied: what reaches the output is motion, timing and
staging, written down as features; designs stay original. Use footage you have the rights to study.

| step | tool | what the agent gets back |
|---|---|---|
| look | `video_study(run, video)` | cuts (scene changes), contact sheet and a frame per cut **as images** |
| look closer | `video_frames(run, video, times)` | frames at those times, as images |
| measure (optional) | `video_track(run, video, cut, tags)` | 3D tracks of the tagged objects in that cut (OpenCV + SciPy) |
| write features | `features_write(run, features)` | clip.json + jobs; framing report per cut (share inside the central 80%) |
| rough | `storyboard(run)`, `run_jobs(run, phase="rough")`, `lock_rough(run)` | stick-figure board, trajectories |
| look | `run_jobs(run)` (or `restyle(run, pack)` for another look on the same rough) | renders, comp, edit |
| finish | `finish_set(run, items)` | telops / cut-ins / effects; only the edit is redone |
| judge | `result(run)` | final path, a contact sheet of it **as an image**, framing report, jobs not done |

`features.json` (see `harness/features.py`): actors, and per reference cut `start`/`end`, `summary`, `motion`
(pursuit | pass | cross | orbit | formation | still, used when there are no tracks) or `tracks`, `camera`
(`match` = the reference camera's rotation and lens from the tracks; or over_shoulder | follow | side | front | orbit | fixed),
`attacker` / `target` / `with`, `events` (fire), `fx`, `telop`, `state`. Each reference cut becomes one scene, so the
finished clip keeps the reference's rhythm. Tracks from `lift3d` are turned into the harness world (z up) on load.

The loop is tested end to end on synthetic videos (`tests/test_reference_loop.py`): three cuts -> features -> rough ->
lock -> look -> edit -> result, and a tracked cut whose `match` camera keeps both objects inside the frame.
Tracking needs `opencv-contrib-python` (CSRT tracker; plain `opencv-python` falls back to MIL, which drifts) and `scipy`.

## Complaints become rules (taste)

Every remark the person makes is recorded (`feedback_record`, `harness feedback "…"`, and every `tune` remark) and
grows the taste wiki. On top of the wiki, `harness/taste.py` turns the complaints that can be measured into rules the
harness keeps, newest remark first:

| said (examples) | rule | applied at decompose | checked by `taste.check(run)` |
|---|---|---|---|
| カメラが移動してない / カメラワークが初期より悪化 | every camera moves; classic camera | preset `classic` | camera travel per shot |
| カットが多い・せわしない | shots ≥ 2.5 s | `min_s` of the preset | shot length |
| ズームがぐらぐら | one focal length per shot | classic (fixed lens) | lens range per shot |
| 片方しか映ってない | both ships of the exchange in frame | classic pulls back until they fit | share of frames inside 90 % |
| 寄りすぎ / 艦が小さい | framing margin | `fit` | — |

What the clip says always wins over a rule. `features_write` and `result` return `taste_violations`, so the agent sees
a broken rule before showing the clip. The director brief and the wiki's first page list the rules with the remark
behind each. Set `harness.taste` to false to ignore them.

## Benchmarks

`python -m harness bench` (CI runs it with `--check`) needs no Blender or GPU:

- **camera**: four hard scenarios (crossing at speed, head-on pass, weaving pursuit, a five-ship fleet with a raider),
  auto-cut and solved: share of frames the ship each cut is about stays in the central 80 %, mean target size,
  biggest frame-to-frame lens change, number of distinct cut lengths;
- **recompute**: the demo is run with a stand-in Blender, then edited (nothing, a telop, a planet in S1, line width,
  restyle) and the planned redo set must be exactly the expected one;
- **taste**: the complaints made about the v10 camera are recorded, then the demo and the four scenarios are
  decomposed with the default camera; no rule may be broken, and a run forced onto the automatic camera must be
  caught. The first run found the classic camera losing a ship in a head-on pass, a tight turn and the fleet. Since then
  the classic camera keeps a distance proportional to the gap between the two ships, never orbits between them, and
  pulls back until both stay in the frame;
- **speed**: decompose and rough trajectory per scene.

Floors live in `harness/bench.py` (`FLOORS`); raise them as things improve. The first run found the auto lens
snapping wider in one frame (log ratio 1.09) on the pursuit scenario; the lens now widens ahead of need, so the worst
change is 0.07 per frame with every target still inside the box.


`python -m unittest discover tests` runs without Blender, GPU or network: a stand-in job script makes the files each
job promises, ffmpeg does the real compositing and joining, and a fake gateway checks the OpenClaw request
(path, bearer token, model, session header) and that a "done" without files is rejected.
