"""Stage A: prompt -> clip.json (decision layer).

The planner is a person-in-the-loop by default: we write plan_request.md, the user pastes it into
Gemini (AI Studio, Web), and the reply is read back with `plan --from reply.txt`. With planner=openclaw
the same request goes to the director agent over the OpenClaw gateway.
"""
import importlib.util
import os

from .core import REPO, extract_json, load_json, save_json

ROLES = {"hero", "support", "crowd", "far"}
STATES = {"intact", "damaged", "wreck"}
FX = {"beam", "explosion", "shockwave", "warp", "shield", "debris", "smoke", "flash"}
STAGES = {"render", "edit", "auto"}

REQUEST = """# Clip planning request

You are the decision layer of an SF clip pipeline. Turn the request below into ONE JSON object that
follows schemas/clip.schema.json. Rules:

1. Build with reusable assets, layers and coordinates / rotation / camera moves. AI generation only fills
   in people or showcase moments (`ai_enhance: true` on at most the key scene).
2. Split the clip into scenes of 3-12 s. Each scene has a shot list: actors (ship | planet, size in m),
   paths (keys or pursuit), fire events, shots with a camera (chase | orbit | fixed | track) that tile the
   scene with no gaps.
3. Per scene, decide `roles` (hero | support | crowd | far), damage `states` (intact | damaged | wreck),
   `fx` types and `engine` (eevee for the anime look, cycles only if it must be photoreal).
   Optionally `fx_stage` per effect: "render" (drawn with the ships: hidden behind them or lighting them),
   "edit" (stock clip laid over the finished picture), or "auto" (default rule).
4. Designs, names and logos are original. Do not copy an existing film, game or series.
5. Reply with the JSON only, in one ```json block.

## Request

{prompt}

## Output settings

fps {fps}, final resolution {w}x{h}, look: {style}

## Shot list format (excerpt of a valid scene)

```json
{example}
```
"""


def _shotlist_checker():
    spec = importlib.util.spec_from_file_location("validate_shotlist", os.path.join(REPO, "tools", "validate_shotlist.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.check


def validate_clip(clip):
    """Logic checks that the JSON schema cannot express. Returns a list of problems."""
    err = []
    for k in ("version", "title", "output", "scenes"):
        if k not in clip:
            err.append(f"missing '{k}'")
    if err:
        return err
    out = clip["output"]
    if not isinstance(out.get("fps"), int) or out["fps"] < 1:
        err.append("output.fps must be a positive integer")
    if not (isinstance(out.get("resolution"), list) and len(out["resolution"]) == 2):
        err.append("output.resolution must be [w, h]")
    check = _shotlist_checker()
    ids = set()
    for i, sc in enumerate(clip["scenes"]):
        sid = sc.get("id", f"#{i}")
        if sid in ids:
            err.append(f"scene {sid}: duplicate id")
        ids.add(sid)
        sl = sc.get("shotlist")
        if not isinstance(sl, dict):
            err.append(f"scene {sid}: shotlist missing")
            continue
        err += [f"scene {sid}: {e}" for e in check(sl)]
        actors = sl.get("actors", {})
        for a, r in sc.get("roles", {}).items():
            if a not in actors:
                err.append(f"scene {sid}: roles.{a} is not an actor")
            if r not in ROLES:
                err.append(f"scene {sid}: roles.{a}={r} (use {sorted(ROLES)})")
        for a, s in sc.get("states", {}).items():
            if a not in actors:
                err.append(f"scene {sid}: states.{a} is not an actor")
            if s not in STATES:
                err.append(f"scene {sid}: states.{a}={s}")
        for f in sc.get("fx", []):
            if f not in FX:
                err.append(f"scene {sid}: unknown fx '{f}'")
        for f, st in {**clip.get("look", {}).get("fx_stage", {}), **sc.get("fx_stage", {})}.items():
            if f not in FX or st not in STAGES:
                err.append(f"scene {sid}: fx_stage {f}={st} (effects {sorted(FX)}, stages {sorted(STAGES)})")
    for a, spec in clip.get("assets", {}).items():
        if spec.get("spec") and not _find(spec["spec"], clip.get("_dir", REPO)):
            err.append(f"assets.{a}: spec not found: {spec['spec']}")
    return err


def _find(p, base):
    for root in (base, REPO):
        q = p if os.path.isabs(p) else os.path.join(root, p)
        if os.path.exists(q):
            return os.path.abspath(q)
    return None


def write_request(run, prompt, fps=24, res=(1920, 1080), style="anime"):
    ex = load_json(os.path.join(REPO, "stage1_motion", "shotlist_example.json"))
    ex = {k: ex[k] for k in ("duration_s", "actors", "paths", "fire", "shots") if k in ex}
    import json
    text = REQUEST.format(prompt=prompt.strip(), fps=fps, w=res[0], h=res[1], style=style,
                          example=json.dumps(ex, ensure_ascii=False, indent=1)[:2500])
    from .feedback import director_brief
    brief = director_brief()
    if brief:
        text += "\n" + brief + "\n"
    os.makedirs(run, exist_ok=True)
    path = os.path.join(run, "plan_request.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path, text


def accept_reply(run, reply_text, prompt=""):
    clip = extract_json(reply_text)
    clip.setdefault("version", 1)
    if prompt and not clip.get("prompt"):
        clip["prompt"] = prompt
    clip["_dir"] = run
    err = validate_clip(clip)
    clip.pop("_dir", None)
    save_json(os.path.join(run, "clip.json"), clip)
    return clip, err


def plan(run, prompt, cfg_h, tools, fps=24, res=(1920, 1080), style="anime", reply_file=None, log=print):
    if reply_file:
        with open(reply_file, encoding="utf-8-sig") as f:
            return accept_reply(run, f.read(), prompt)
    path, text = write_request(run, prompt, fps, res, style)
    from .providers import pick
    prov = pick(cfg_h, "plan", cfg_h.get("planner"))
    reply = prov.complete(text, session=f"sfcp:{os.path.basename(os.path.abspath(run))}:plan") if prov else None
    if reply is not None:  # an API or agent answered; a manual mount returns None
        with open(os.path.join(run, "plan_reply.md"), "w", encoding="utf-8") as f:
            f.write(reply)
        return accept_reply(run, reply, prompt)
    log(f"Wrote {path}\nPaste it into Gemini (AI Studio, Web), save the reply as a text file, then run:\n"
        f"  python -m harness plan {run} --from <reply.txt>")
    return None, []
