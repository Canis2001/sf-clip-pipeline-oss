"""Render plan: every render decision is made here, before the render layer, from rules and measured speeds.

Decided per scene and written to runs/<run>/render_plan.json (and into each render job's args):
  engine / ink    cel -> EEVEE with GPU ink (inverted hull); Freestyle only if asked AND the budget allows
                  realistic -> Cycles on OptiX with the fast settings of config/render_presets.json (real_*)
  preset          the render preset that carries samples, bounces, denoiser, clamp, simplify
  executor        this PC or Colab, by estimated wall time; EEVEE / ink lines never go to Colab (no display there:
                  EEVEE and Freestyle fall back to the CPU, measured ~60 s a frame on 2026-12-20)
  resolution      render size and the AI upscale factor that reaches the final size (render <= 1080p, upscale after)
  budget          seconds per frame the GPU check (harness/gpucheck.py) holds the render to
  checks          the gates that run before and after (qa pre, gpu probe, qa post, frame time, grade drift)

Speeds come from config/render_speed.local.json, which the GPU probe and the post-render frame-time check update,
so the plan follows what this machine and Colab actually did, not a guess.
"""
import json
import os
import time

from .core import REPO

SPEED_FILE = os.path.join(REPO, "config", "render_speed.local.json")
# first guesses at 960x540, seconds per frame (replaced by measurements as soon as there are any)
SEED = {"cel/hull/local": 1.5, "cel/freestyle/local": 20.0, "cel/hull/colab": 60.0, "cel/freestyle/colab": 60.0,
        "real/-/local": 20.0, "real/-/colab": 12.0}
COLAB_OVERHEAD_S = 15 * 60   # ask for a runtime, upload, unpack, download (measured 10-20 min on 2026-12-20)


def speeds():
    s = dict(SEED)
    try:
        s.update(json.load(open(SPEED_FILE, encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return s


def record_speed(key, spf, px=960 * 540):
    """Store a measured seconds-per-frame (normalised to 960x540), averaged with what was there."""
    s = {}
    try:
        s = json.load(open(SPEED_FILE, encoding="utf-8"))
    except (OSError, ValueError):
        pass
    v = spf * (960 * 540) / max(1, px)
    s[key] = round(v if key not in s else 0.5 * (s[key] + v), 3)
    s["_updated"] = time.strftime("%Y-%m-%d %H:%M")
    os.makedirs(os.path.dirname(SPEED_FILE), exist_ok=True)
    json.dump(s, open(SPEED_FILE, "w", encoding="utf-8"), indent=1)


def key_of(style, ink, executor):
    return f"{'real' if style == 'realistic' else 'cel'}/{ink if style != 'realistic' else '-'}/{executor}"


def decide(sid, style, frames, render_res, final_res, look, cfg_h, preset):
    """-> dict with every render setting for one scene, and the reason for each choice."""
    sp = speeds()
    px = render_res[0] * render_res[1]
    scale = px / (960 * 540)
    why = []
    real = style == "realistic"
    ink = "-" if real else (look.get("ink") or "hull")
    if ink == "freestyle":
        est = sp[key_of(style, "freestyle", "local")] * scale
        if est > cfg_h.get("gpu_check", {}).get("cel_s_per_frame", 4.0) * scale:
            why.append(f"ink: freestyle asked but measured {est:.1f} s/frame (CPU): GPU ink instead")
            ink = "hull"
    if not real:
        why.append("ink: drawn on the GPU (inverted hull)" if ink == "hull" else "ink: freestyle (CPU)")
    # executor by estimated wall time
    opts = {}
    for ex in ("local", "colab"):
        if ex == "colab" and not real:
            continue  # EEVEE / ink on Colab = CPU
        if ex == "colab" and not cfg_h.get("colab_enabled", True):
            continue
        spf = sp[key_of(style, ink, ex)] * scale
        opts[ex] = frames * spf + (COLAB_OVERHEAD_S if ex == "colab" else 0)
    forced = cfg_h.get("route_cycles_to") if real else None
    ex = forced if forced in opts and cfg_h.get("route_force") else min(opts, key=opts.get)
    why.append("executor: " + ", ".join(f"{k} ~{v / 60:.1f} min" for k, v in opts.items()) + f" -> {ex}")
    if not real:
        why.append("Colab not used: EEVEE and ink lines run on the CPU there")
    # resolution: render at most 1080p, reach the final size with one AI upscale of the finished comp
    up = max(1, round(max(final_res[0] / render_res[0], final_res[1] / render_res[1])))
    why.append(f"resolution: render {render_res[0]}x{render_res[1]}, AI upscale x{up} to {final_res[0]}x{final_res[1]}")
    if real:
        preset = preset or "real_final"
        why.append(f"preset {preset}: OptiX, adaptive 0.02, OIDN albedo+normal, clamp 8, bounces 8/3/4/6, no caustics, simplify")
    else:
        preset = preset or "cel_final"
    gc = cfg_h.get("gpu_check")  # a dict of budgets, or false to switch the probe off (run.py reads it as a flag)
    budget = ((gc if isinstance(gc, dict) else {}).get("real_s_per_frame" if real else "cel_s_per_frame", 60.0 if real else 4.0)) * max(0.25, scale)
    return {"scene": sid, "style": style, "engine": "CYCLES/OPTIX" if real else "EEVEE", "ink": ink, "preset": preset,
            "executor": ex, "render_res": list(render_res), "upscale": up, "budget_s_per_frame": round(budget, 2),
            "est_minutes": round(opts[ex] / 60, 1), "frames": frames,
            "checks": ["qa pre (units, spacing, camera, jitter, planet)", "gpu probe: 2 frames, s/frame + GPU busy",
                       "qa post (frames, speckle, crushed, blobs, flicker)", "frame time", "grade drift"],
            "why": why}


def write(run, plans):
    tot = sum(p["est_minutes"] for p in plans)
    json.dump({"version": 1, "made": time.strftime("%Y-%m-%d %H:%M"), "est_minutes_total": round(tot, 1), "scenes": plans},
              open(os.path.join(run, "render_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return tot
