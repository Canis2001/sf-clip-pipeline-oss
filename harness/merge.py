"""Stage D: composite each scene's layers, then join the scenes with open-source tools.

ffmpeg does the pixels (layer overlay, additive effects, scaling, concat). The cut list is also written as an
OpenTimelineIO file (edit/timeline.otio) so it can be opened and refined in an OSS editor that imports OTIO
(Kdenlive; or any OTIO-aware tool), instead of locking the edit inside this script.
"""
import glob
import os
import pathlib
import re
import subprocess

from .core import load_json, save_json


def _recipe(run):
    return load_json(os.path.join(run, "comp_recipe.json"))


def seq_input(folder, fps):
    """ffmpeg input args for a numbered PNG sequence (Blender writes 0001.png ...; glob is not available on Windows)."""
    files = sorted(glob.glob(os.path.join(folder, "*.png")))
    if not files:
        raise FileNotFoundError(f"no PNG frames in {folder}")
    m = re.match(r"^(.*?)(\d+)\.png$", os.path.basename(files[0]))
    prefix, num = m.group(1), m.group(2)
    return ["-framerate", str(fps), "-start_number", str(int(num)), "-i", os.path.join(folder, f"{prefix}%0{len(num)}d.png")]


def _ff(tools, args, log):
    cmd = [tools["ffmpeg"], "-y", "-loglevel", "error", *args]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        log("ffmpeg failed: " + " ".join(cmd) + "\n" + r.stderr[-1500:])
    return r.returncode


ENC = ["-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p"]


def comp_scene(run, job, tools, log=print):
    rec = _recipe(run)
    sc = next(s for s in rec["scenes"] if s["id"] == job["scene"])
    fps = rec["fps"]
    out = os.path.join(run, sc["comp"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    src = sc["sources"]
    if len(src) == 1:
        rc = _ff(tools, [*seq_input(os.path.join(run, src[0]["frames"]), fps), *ENC, out], log)
        return f"encoded {src[0]['layer']} (exit {rc})"
    # layered: background, ships over it (ships carry alpha and already hold out the effects), effects added on top
    by = {s["layer"]: s for s in src}
    args, n = [], 0
    for name in ("bg", "ships", "fx"):
        args += seq_input(os.path.join(run, by[name]["frames"]), fps)
    gain = max([rec["fx_colors"].get(t, {}).get("gain", 1.0) for t in sc.get("fx", [])] or [1.0])
    fc = (f"[0:v][1:v]overlay=format=auto[a];[2:v]format=gbrp,colorchannelmixer=rr={gain}:gg={gain}:bb={gain}[f];"
          f"[a]format=gbrp[b];[b][f]blend=all_mode=addition,format=yuv420p[v]")
    rc = _ff(tools, [*args, "-filter_complex", fc, "-map", "[v]", *ENC, out], log)
    return f"composited bg+ships+fx gain {gain} (exit {rc})"


def otio_timeline(name, fps, clips):
    """Plain OpenTimelineIO JSON (no dependency). clips: [(name, path, frames)]"""
    def rt(v):
        return {"OTIO_SCHEMA": "RationalTime.1", "rate": float(fps), "value": float(v)}

    def tr(start, dur):
        return {"OTIO_SCHEMA": "TimeRange.1", "start_time": rt(start), "duration": rt(dur)}

    children = [{
        "OTIO_SCHEMA": "Clip.2", "name": n, "metadata": {}, "enabled": True, "effects": [], "markers": [],
        "source_range": tr(0, f), "active_media_reference_key": "DEFAULT_MEDIA",
        "media_references": {"DEFAULT_MEDIA": {"OTIO_SCHEMA": "ExternalReference.1", "name": n, "metadata": {},
                                               "available_range": tr(0, f), "available_image_bounds": None,
                                               "target_url": pathlib.Path(os.path.abspath(p)).as_uri()}},
    } for n, p, f in clips]
    track = {"OTIO_SCHEMA": "Track.1", "name": "V1", "kind": "Video", "metadata": {}, "enabled": True,
             "effects": [], "markers": [], "source_range": None, "children": children}
    stack = {"OTIO_SCHEMA": "Stack.1", "name": "tracks", "metadata": {}, "enabled": True,
             "effects": [], "markers": [], "source_range": None, "children": [track]}
    return {"OTIO_SCHEMA": "Timeline.1", "name": name, "metadata": {"generator": "sfcp harness"},
            "global_start_time": None, "tracks": stack}


def edit_timeline(run, job, tools, log=print):
    rec = _recipe(run)
    fps, (W, H) = rec["fps"], rec["final_res"]
    fade = rec["edit"].get("fade_s", 0.5)
    clips, args, parts = [], [], []
    for i, sc in enumerate(rec["scenes"]):
        p = os.path.join(run, sc["final"])
        if not os.path.exists(p):
            p = os.path.join(run, sc["comp"])  # upscale skipped or not done: use the composite
        clips.append((sc["id"], p, sc["frames"]))
        args += ["-i", p]
        f = f"[{i}:v]scale={W}:{H}:flags=lanczos,setsar=1,fps={fps}"
        if sc.get("transition") == "fade":
            d = sc["frames"] / fps
            f += f",fade=t=in:st=0:d={fade},fade=t=out:st={max(0, d - fade):.3f}:d={fade}"
        parts.append(f + f"[v{i}]")
    fc = ";".join(parts) + ";" + "".join(f"[v{i}]" for i in range(len(clips))) + f"concat=n={len(clips)}:v=1:a=0[out]"
    final = os.path.join(run, rec["edit"]["final"])
    os.makedirs(os.path.dirname(final), exist_ok=True)
    rc = _ff(tools, [*args, "-filter_complex", fc, "-map", "[out]", *ENC, final], log)
    save_json(os.path.join(run, rec["edit"]["timeline"]), otio_timeline(os.path.basename(os.path.abspath(run)), fps, clips))
    return f"{len(clips)} scenes -> {rec['edit']['final']} (exit {rc}) + {rec['edit']['timeline']}"
