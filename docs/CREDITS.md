# Credits and third-party software

This project glues existing tools together; it does not vendor or modify them. Check each project's own licence/terms before redistribution.

| Project | Role here | Licence / terms |
|---|---|---|
| [Blender](https://www.blender.org/) | modelling, animation, Workbench/EEVEE/Cycles rendering, Freestyle lines, bundled Python and FFmpeg | GPL (see blender.org/about/license) |
| [OpenClaw](https://openclaw.ai/) | runtime for the AI director agent (optional; any shell agent works) | see upstream |
| [Google Colab CLI](https://github.com/googlecolab/google-colab-cli) (`google-colab-cli` on PyPI) | provisions GPU runtimes, runs, uploads and downloads (`tools/colab_cgi.sh`). Its bundled **`colab-operator`** agent skill can be given to the director instead of writing new Colab instructions | see upstream; Colab usage is subject to Google's terms |
| [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) | `RealESRGAN_x2plus` / `x4plus` weights, downloaded at run time from the project's GitHub releases | BSD-3-Clause |
| [spandrel](https://github.com/chaiNNer-org/spandrel) | loads super-resolution weights without basicsr | MIT |
| [PyTorch](https://pytorch.org/) | inference on the Colab GPU | BSD-style |
| [OpenCV](https://opencv.org/), [NumPy](https://numpy.org/), [SciPy](https://scipy.org/) | tracking prototype, contact sheets, upscaler I/O | Apache-2.0 / BSD |
| [FFmpeg](https://ffmpeg.org/) | encoding on Colab (Blender's bundled FFmpeg on Windows) | LGPL/GPL |
| Google AI Studio — Nano Banana image model | design sheets and still backgrounds, generated in the web UI | Google's terms; you are responsible for generated content |
| [Google Flow](https://labs.google/flow/) | optional AI video for people / hero seconds | Google's terms |
| [FilmCraft](https://github.com/storytold/filmcraft) | suggested free, open-source editor for the final cut | see upstream |
| [NullClaw](https://github.com/nullclaw/nullclaw) | suggested agent runtime: the harness is mounted into it as an MCP server (`python -m harness nullclaw`); used as an external program, no code copied | MIT |
| [Model Context Protocol](https://modelcontextprotocol.io/) and [MCP Apps](https://github.com/modelcontextprotocol/ext-apps) (SEP-1865) | `harness/mcp_server.py` implements the protocol and an MCP Apps view (`ui://`, `text/html;profile=mcp-app`) from the specs; no SDK code copied | specs: Apache-2.0 / MIT (see upstream) |
| [Google Antigravity](https://antigravity.google/) plugins | `plugin/` follows its plugin layout and the `com.google.antigravity/ui` file entrypoint for the `.sfclip` viewer | Google's terms |
| [opencode](https://opencode.ai/), [Gemini CLI](https://github.com/google-gemini/gemini-cli), [Codex CLI](https://github.com/openai/codex), Claude Code, Qwen Code | optional `cli` mounts: run as installed programs with their own logins | see each upstream |
| [blender-mcp](https://github.com/ahujasid/blender-mcp) | optional: drive Blender interactively from a chat assistant during look-dev | see upstream |

## Prior art worth knowing

- The `colab-operator` skill in the Colab CLI repo is the reference for how an agent should run Colab jobs; `tools/colab_cgi.sh` only adds retries and a fixed job layout.
- `colab run` (ephemeral job runner in the Colab CLI) can replace `new/send/start/get/stop` for one-shot renders; see the roadmap in ARCHITECTURE.md.

## Reference films (studied, not included)

The benchmark clips copy the motion, camera, framing and timing of two fan films. Neither film, nor any frame of them, is in this repository; ship designs are original.

- *Star Wreck: In the Pirkinning* (Energia Productions) - fleet benchmark, about 1:09:09-1:09:30.
- *The Defense of Taratoga* (Brussell Studios) - second copy, `wip/copy_8JKikIU1wto/`.

## Assets in this repository

The `.blend` files under `assets/` and `wip/` and the images and videos under `docs/progress/` were made for this project with Blender (procedural nodes and scripts, no downloaded models or textures) and are released under the same licence as the code.
