"""sfcp harness: prompt -> clip config -> layered jobs -> executors (local GPU / Colab / OpenClaw) -> OSS edit.

Stages (each reads and writes plain JSON files in one run folder, so any stage can be redone by hand):
  A0 explore   prompt + answers  -> stick-figure mocks, pick and refine in the browser -> clip.json
  A plan       prompt            -> clip.json
  B decompose  clip.json         -> scene_plan.json, jobs.json, comp_recipe.json, scenes/<S>/shotlist.json
  C run        jobs.json         -> work/<job>/..., run_state.json
  D merge      comp_recipe.json  -> edit/<S>.mp4, edit/timeline.otio, edit/final.mp4
See docs/HARNESS.md.
"""
__version__ = "0.1.0"
