"""Apply a named render preset (config/render_presets.json) to the current Blender scene.

Used by lib/hero_lib.render_out when a stage script gets --preset <name> (several names: --preset cel_final,layer_rgba,
applied left to right). Keys that a Blender version does not have are skipped, so one file works across 4.x/5.x.
"""
import json
import os

import bpy

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def presets(path=None):
    p = path or os.environ.get("SFCP_RENDER_PRESETS") or os.path.join(REPO, "config", "render_presets.json")
    with open(p, encoding="utf-8") as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith("_")}


def _try(fn):
    try:
        fn()
        return True
    except (AttributeError, TypeError, ValueError, KeyError) as e:
        print("RENDER_PRESET_SKIP", e)
        return False


def apply(sc, names, extra=None):
    table = presets()
    for name in [n for n in names.split(",") if n]:
        P = dict(table[name])
        if extra:
            P.update(extra)
        r = sc.render
        if "engine" in P:
            for eng in ([P["engine"], "BLENDER_EEVEE"] if P["engine"].startswith("BLENDER_EEVEE") else [P["engine"]]):
                if _try(lambda e=eng: setattr(r, "engine", e)):
                    break
        if "resolution_percentage" in P:
            r.resolution_percentage = int(P["resolution_percentage"])
        if "eevee_samples" in P:
            _try(lambda: setattr(sc.eevee, "taa_render_samples", int(P["eevee_samples"])))
        if "cycles_samples" in P:
            _try(lambda: setattr(sc.cycles, "samples", int(P["cycles_samples"])))
        if "denoise" in P:
            _try(lambda: setattr(sc.cycles, "use_denoising", bool(P["denoise"])))
        if "adaptive" in P:
            _try(lambda: setattr(sc.cycles, "use_adaptive_sampling", bool(P["adaptive"])))
        if "max_bounces" in P:
            _try(lambda: setattr(sc.cycles, "max_bounces", int(P["max_bounces"])))
        if P.get("device") == "GPU":
            _try(lambda: setattr(sc.cycles, "device", "GPU"))
            # without the preference Cycles in background mode silently renders on the CPU: OptiX (RT cores), GPU only
            prefs = bpy.context.preferences.addons["cycles"].preferences
            for dev in ("OPTIX", "CUDA"):
                if _try(lambda d=dev: setattr(prefs, "compute_device_type", d)):
                    prefs.get_devices()
                    if any(d.type == dev for d in prefs.devices):
                        for d in prefs.devices:
                            d.use = d.type == dev
                        break
            print("RENDER_DEVICES", [(d.name, d.type, d.use) for d in prefs.devices])
        # Cycles speed without visible loss: stop sampling where the noise is gone, denoise with albedo + normal,
        # clamp fireflies, realistic bounce limits, no caustics, cap far-away detail
        C = sc.cycles
        for key, attr in (("adaptive_threshold", "adaptive_threshold"), ("clamp_indirect", "sample_clamp_indirect"),
                          ("diffuse_bounces", "diffuse_bounces"), ("glossy_bounces", "glossy_bounces"),
                          ("transmission_bounces", "transmission_bounces"), ("volume_bounces", "volume_bounces")):
            if key in P:
                _try(lambda a=attr, v=P[key]: setattr(C, a, v))
        if P.get("caustics") is False:
            _try(lambda: setattr(C, "caustics_reflective", False)); _try(lambda: setattr(C, "caustics_refractive", False))
        if "denoiser" in P:
            _try(lambda: setattr(C, "denoiser", P["denoiser"]))
            _try(lambda: setattr(C, "denoising_input_passes", P.get("denoise_passes", "RGB_ALBEDO_NORMAL")))
        if "simplify_subdiv" in P or "texture_limit" in P:
            r.use_simplify = True
            if "simplify_subdiv" in P:
                _try(lambda: setattr(r, "simplify_subdivision_render", int(P["simplify_subdiv"])))
            if "texture_limit" in P:
                _try(lambda: setattr(C, "texture_limit_render", str(P["texture_limit"])))
        if "view_transform" in P:
            _try(lambda: setattr(sc.view_settings, "view_transform", P["view_transform"]))
            _try(lambda: setattr(sc.view_settings, "look", P.get("look", "None")))
        if "motion_blur" in P:
            r.use_motion_blur = bool(P["motion_blur"])
            if "shutter" in P:
                r.motion_blur_shutter = float(P["shutter"])
        if "film_transparent" in P:
            r.film_transparent = bool(P["film_transparent"])
        if "persistent_data" in P:
            _try(lambda: setattr(r, "use_persistent_data", bool(P["persistent_data"])))
        im = r.image_settings
        im.file_format = "PNG"
        if "color_depth" in P:
            _try(lambda: setattr(im, "color_depth", str(P["color_depth"])))
        if "color_mode" in P:
            _try(lambda: setattr(im, "color_mode", P["color_mode"]))
        print("RENDER_PRESET", name, r.engine, r.resolution_percentage)
