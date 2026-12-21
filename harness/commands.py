"""Command templates: job kind -> argv. Override any of them in sfcp.config.json -> harness.commands.

Placeholders: {blender} {python} {repo} {run} {work} plus the job's args and the paths resolved below.
A kind whose script does not exist yet is reported as "not implemented" instead of failing halfway.
"""
import os

from .core import REPO

TEMPLATES = {
    "asset.base": ["{blender}", "-b", "--factory-startup", "-P", "{repo}/step1_models/build_models.py", "--", "{work}", "--no-render"],
    "asset.build": ["{blender}", "-b", "--factory-startup", "-P", "{repo}/step1_models/build_from_spec.py", "--",
                    "{spec}", "{work}", "--as", "{as_name}", "--into", "{models}"],
    # a ship modelled elsewhere (e.g. OpenClaw from the AI Studio blueprints): clip.json assets.<actor>.blend
    "asset.build.blend": ["{blender}", "-b", "--factory-startup", "-P", "{repo}/step1_models/import_blend.py", "--",
                          "{blend}", "{work}", "--as", "{as_name}", "--into", "{models}"],
    # 12 azimuths x 5 elevations, one RGBA atlas per damage state + meta.json (step1_models/render_impostor.py)
    "asset.impostor": ["{blender}", "-b", "{models}", "-P", "{repo}/step1_models/render_impostor.py", "--", "{work}",
                       "--as", "{as_name}", "--views", "12", "5"],
    "motion.block": ["{blender}", "-b", "-P", "{repo}/stage1_motion/scene_from_shotlist.py", "--", "{shotlist}", "{work}", "--no-render"],
    "scene.merge": ["{blender}", "-b", "{blocking}", "-P", "{repo}/step3_merge/merge.py", "--", "{models}", "{work}", "--save-only",
                    "--res", "{rw}", "{rh}"],
    "scene.fx": ["{blender}", "-b", "{merged}", "-P", "{repo}/step4_fx/effects.py", "--", "{work}", "--save-only", "--res", "{rw}", "{rh}"],
    "render.beauty": ["{blender}", "-b", "{fx}", "-t", "{threads}", "-P", "{repo}/step4_fx/anime_look.py", "--", "{work}",
                      "--frames", "{fa}", "{fb}", "--res", "{rw}", "{rh}", "--line", "{line}", "--ink", "{ink}", "--preset", "{preset}", "--hide", "{hide_s}", "--skip-frames", "{skip_s}",
                      "--planet", "{planet}", "--planet-json", "{planet_json}"],
    "render.beauty.realistic": ["{blender}", "-b", "{merged}", "-t", "{threads}", "-P", "{repo}/step4_fx/effects.py", "--", "{work}",
                                "--frames", "{fa}", "{fb}", "--res", "{rw}", "{rh}", "--preset", "{preset}"],
    # contract only: --layer bg|ships|fx -> RGBA PNGs in {work}/frames (ships hold out the fx, fx on black)
    "render.layer": ["{blender}", "-b", "{fx}", "-t", "{threads}", "-P", "{repo}/step4_fx/render_layer.py", "--", "{work}", "--layer", "{layer}", "--fx-types", "{fx_types}",
                     "--frames", "{fa}", "{fb}", "--res", "{rw}", "{rh}", "--preset", "{preset}", "--hide", "{hide_s}", "--skip-frames", "{skip_s}"],
    # what the edit-layer sprites hide (harness/occlusion.py) -> work/<S>/occlusion.json
    "scene.occlusion": ["{python}", "{repo}/harness/occlusion.py", "{run}", "{scene_id}"],
    "upscale": ["{python}", "{repo}/step5_upscale/upscale.py", "{src_frames}", "{work}", "--scale", "{scale}"],
    # Colab-unified AI3D & Hollywood finishing stages
    "ai3d.blockout": ["{python}", "-m", "step1_ai3d.runner", "--spec", "{spec}", "--stage", "blockout", "--out-root", "{work}"],
    "ai3d.detail": ["{python}", "-m", "step1_ai3d.runner", "--spec", "{spec}", "--stage", "detail", "--out-root", "{work}"],
    "ai3d.mesh": ["{python}", "-m", "step1_ai3d.runner", "--spec", "{spec}", "--stage", "mesh", "--out-root", "{work}"],
    "ai3d.clean": ["{python}", "-m", "step1_ai3d.runner", "--spec", "{spec}", "--stage", "clean", "--out-root", "{work}"],
    "ai3d.pipeline": ["{python}", "-m", "step1_ai3d.runner", "--spec", "{spec}", "--stage", "all", "--out-root", "{work}"],
    "render.hollywood": ["{python}", "-m", "step4_fx.hollywood_deliver", "--raw-dir", "{src_frames}", "--out-dir", "{work}", "--fps", "{fps}"],
}
BUILTIN = {"comp.scene", "edit.timeline", "rough.trajectory", "frames.join"}  # done in-process (harness.merge / harness.styles)


def work_dir(run, job):
    """Folder a job writes into: the parent of its first output (a frames/ output writes into its parent)."""
    return os.path.join(run, os.path.dirname(job["outputs"][0]))


def context(run, job, tools, scene_of=None):
    a = dict(job.get("args", {}))
    sid = job.get("scene")
    w = os.path.join(run, "work", sid) if sid else None
    fr = a.pop("frames", [1, 1])
    res = a.pop("res", [0, 0])
    spec = a.get("spec")
    if spec and not os.path.isabs(spec):
        cand = [os.path.join(run, spec), os.path.join(REPO, spec)]
        spec = next((c for c in cand if os.path.exists(c)), cand[-1])
    ctx = {**{k: v for k, v in a.items() if not isinstance(v, (list, dict))},
           "blender": tools["blender"], "python": tools["python"], "repo": REPO, "run": os.path.abspath(run),
           "work": os.path.abspath(work_dir(run, job)), "models": os.path.abspath(os.path.join(run, "work/assets/models.blend")),
           "fa": fr[0], "fb": fr[1], "rw": res[0], "rh": res[1], "spec": spec or "",
           "preset": a.get("preset", ""), "threads": a.get("threads", 0), "hide_s": a.get("hide_s") or "-", "skip_s": a.get("skip_s") or "-",
           "fx_types": ",".join(job.get("args", {}).get("fx_render") or []) or "none",
           "planet": a.get("planet") or "toon",
           "planet_json": os.path.abspath(os.path.join(run, a["planet_json"])) if a.get("planet_json") else "-"}
    if a.get("shotlist"):
        ctx["shotlist"] = os.path.abspath(os.path.join(run, a["shotlist"]))
    if w:
        ctx.update(blocking=os.path.abspath(f"{w}/motion/stage1_blocking.blend"), merged=os.path.abspath(f"{w}/merge/merged.blend"),
                   fx=os.path.abspath(f"{w}/fx/fx.blend"))
    if a.get("src"):
        ctx["src"] = os.path.abspath(os.path.join(run, a["src"]))
        ctx["src_frames"] = os.path.abspath(os.path.join(work_dir(run, job), "in"))  # LocalExecutor extracts src here
    return ctx


def template_for(job, overrides):
    kind = job["kind"]
    if kind == "asset.build" and job.get("args", {}).get("blend"):
        kind = "asset.build.blend"
    if kind == "render.beauty" and job.get("args", {}).get("style") == "realistic":
        kind = "render.beauty.realistic"
    return kind, overrides.get(kind) or TEMPLATES.get(kind)


def build(run, job, tools, overrides=None):
    """-> (argv, missing_script or None)"""
    kind, tpl = template_for(job, overrides or {})
    if tpl is None:
        return None, f"no command template for {kind}"
    ctx = context(run, job, tools)
    argv = [str(t).format(**ctx) for t in tpl]
    if argv and os.path.basename(argv[0]).lower().startswith("blender") and "--python-exit-code" not in argv:
        # Blender exits 0 after a Python traceback: the fx stage failed silently and the render used a stale scene
        argv[1:1] = ["--python-exit-code", "1"]
    missing = next((x for x in argv if x.endswith(".py") and x.startswith(REPO) and not os.path.exists(x)), None)
    return argv, (f"not implemented yet: {os.path.relpath(missing, REPO)}" if missing else None)
