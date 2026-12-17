# Architecture

## Idea in one picture

```mermaid
flowchart TB
  subgraph Once["Made once, reused everywhere"]
    P[Procedural models<br/>script + seed] --> L[(assets/registry.json)]
    I[Still images<br/>AI Studio web, one per asset] --> L
  end
  subgraph PerScene["Per scene (cheap, repeatable)"]
    BR[Brief] --> DIR[AI director] --> SL[shotlist.json]
    SL --> VAL[validate] --> BLK[Blocking<br/>Workbench preview]
    BLK -->|framing_report.json<br/>review_contact.jpg| DIR
  end
  subgraph Render["Render (GPU, local or Colab)"]
    BLK --> MRG[Merge] --> FX[Effects + look] --> UP[AI upscale]
  end
  L --> MRG
  L --> FX
  FLOW[AI video: people / hero seconds<br/>CG start+end frames as reference] --> ED
  UP --> ED[Edit in a free NLE] --> CLIP[Clip]
```

Cost model: per-scene work is JSON + Blender scripts (no generation). Generation happens only in the *Once* box
and in the optional AI-video box. Per-frame AI is only the upscaler, which runs on a rented GPU, not on paid tokens.

## Stages and data contracts

| Stage | Input | Output | Notes |
|---|---|---|---|
| 1 Assets | `assets/registry.json` | `models.blend` (`*_hero`, `*_engine_glow`), `sheet_*.png/jpg`; image files under `assets/images/` | ships are rebuilt from `lib/hero_lib.py` builders with fixed seeds; `--greebles` lowers detail for the toon look |
| 2 Motion | `shotlist.json` ([schema](../schemas/shotlist.schema.json)) | `stage1_blocking.blend`, `motion_log.json`, `framing_report.json`, `review.mp4`, `review_contact.jpg` | proxies: ships = box+cone, planets = spheres; cuts are hard (LINEAR keys) |
| 3 Merge | `stage1_blocking.blend`, `models.blend` | `merged.blend` | hero meshes are parented to the proxies, so motion is never re-solved |
| 4 Effects / look | `merged.blend` | `fx.blend`, `frames/*.png` | damage appears only after the hit, shields only while hit; `anime_look.py` swaps materials for toon shaders + Freestyle lines, EEVEE |
| 5 Upscale | `frames/*.png` | `upscaled.mp4` (16-bit PNG intermediates) | refuses to run without torch+GPU unless `--allow-classic` |
| 6 Edit | mp4 clips | final clip | insert AI-video shots here |

All Blender stages are plain `blender -b [file.blend] -P script.py -- args`, print a `STAGE_DONE`-style marker line, and write
only inside their `-Out` folder, which makes them safe for an agent to run and easy to resume.

## Where things run

| Machine | Why |
|---|---|
| Local PC | fast iteration: validate, blocking, single stills, EEVEE toon render |
| Colab GPU (`tools/colab_cgi.sh` → `tools/colab_remote_job.sh`) | Cycles frames and AI upscaling. Only the code and the shot list are uploaded (kilobytes); the remote job rebuilds every asset deterministically, so no `.blend` files are transferred |
| Web UIs | still images (AI Studio), optional AI video (Flow) |

## Running the director as a separate OS user

Agents are often run under their own OS account. Keep the repo in a folder that account can read, and let `pipeline.ps1`
use Blender's bundled Python (readable by every user) with the extra libraries in `pylib/` — this is the default.

## Roadmap

The detailed plan (Japanese) is in [DESIGN.ja.md](DESIGN.ja.md).

- [ ] Hull models written as Blender Python by Gemini from design sheets + blueprint (render, compare, revise); TRELLIS.2 (MIT) image-to-3D only as an optional reference for curved shapes.
- [ ] Part library with sockets + ship blueprints (JSON) assembled by Geometry Nodes.
- [ ] Texture-driven surface detail from CC0 materials (ambientCG, Poly Haven) plus one generated tile per pattern.

- [ ] Cast-agnostic stages 3–4: map actors → hero assets via `registry.json` (`proxy` field) instead of the fixed `yellow`/`blue` names.
- [ ] State variants in the ledger (intact / damaged / wreck) switched by shot-list events.
- [ ] Optional image layers from the ledger (background panorama, planet albedo, explosion sprites) wired into merge/effects.
- [ ] `colab run` one-shot mode instead of `new/send/start/get/stop`.
- [ ] Cross-platform entry point (Python) alongside `pipeline.ps1`.
- [ ] Shot-list "events" (hit, shield, debris) as first-class data instead of being derived inside `effects.py`.
