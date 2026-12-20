"""Stage D: composite each scene's layers, then join the scenes with open-source tools.

ffmpeg does the pixels (layer overlay, additive effects, scaling, concat). The cut list is also written as an
OpenTimelineIO file (edit/timeline.otio) so it can be opened and refined in an OSS editor that imports OTIO
(Kdenlive; or any OTIO-aware tool), instead of locking the edit inside this script.
"""
import glob
import os
import pathlib
import re
import shutil
import subprocess

from .core import REPO, load_json, save_json


def _recipe(run):
    return load_json(os.path.join(run, "comp_recipe.json"))


def fill_gaps(folder):
    """A frame missing inside a sequence is one the occlusion plan did not render (it is covered by the edit layer):
    the frame before stands in for it. Returns how many were filled."""
    import shutil
    files = sorted(glob.glob(os.path.join(folder, "*.png")))
    nums = {}
    for f in files:
        m = re.match(r"^(.*?)(\d+)\.png$", os.path.basename(f))
        if m:
            nums[int(m.group(2))] = (m.group(1), len(m.group(2)), f)
    if not nums:
        return 0
    lo, hi = min(nums), max(nums)
    filled = 0
    for k in range(lo + 1, hi + 1):
        if k not in nums:
            pre, wd, src = nums[k - 1]
            dst = os.path.join(folder, f"{pre}{k:0{wd}d}.png")
            shutil.copyfile(src, dst)
            nums[k] = (pre, wd, dst)
            filled += 1
    return filled


def seq_input(folder, fps):
    """ffmpeg input args for a numbered PNG sequence (Blender writes 0001.png ...; glob is not available on Windows)."""
    fill_gaps(folder)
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
    """Layers bottom to top (normal / over / add), then the edit-layer effects (stock clips added at screen points)."""
    rec = _recipe(run)
    sc = next(s for s in rec["scenes"] if s["id"] == job["scene"])
    fps = rec["fps"]
    out = os.path.join(run, sc["comp"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    args, chain = [], []
    for i, src in enumerate(sc["sources"]):
        args += seq_input(os.path.join(run, src["frames"]), fps)
    gain = max([rec["fx_colors"].get(t, {}).get("gain", 1.0) for t in sc.get("fx", [])] or [1.0])
    cur = "[0:v]"
    for i, src in enumerate(sc["sources"][1:], 1):
        if src["blend"] == "add":  # effects on black: add light (gain per effect type)
            chain.append(f"[{i}:v]format=gbrp,colorchannelmixer=rr={gain}:gg={gain}:bb={gain}[f{i}];{cur}format=gbrp[b{i}];[b{i}][f{i}]blend=all_mode=addition[c{i}]")
        else:  # ships carry alpha and already hold out the rendered effects
            chain.append(f"{cur}[{i}:v]overlay=format=auto[c{i}]")
        cur = f"[c{i}]"
    W, H = probe_size(os.path.join(run, sc["sources"][0]["frames"]))
    hz = make_haze(run, W, H, tools, log)  # background glow measured from the reference (harness/palette.py)
    if hz:
        args += ["-loop", "1", "-i", hz]
        chain.append(f"{cur}format=gbrp[hb];[{len(sc['sources'])}:v]format=gbrp[hz];[hb][hz]blend=all_mode=lighten[hzo]")
        cur = "[hzo]"
    n_in = len(sc["sources"]) + (1 if hz else 0)
    layer_dir = os.path.join(REPO, "assets", "fx", "scene_layers", job["scene"])  # a finished full-frame RGBA layer for this scene
    own_layer = bool(glob.glob(os.path.join(layer_dir, "*.png")))
    if own_layer:  # e.g. the cut-5 simulated explosion: same camera as the shot, composited over the render
        args += ["-framerate", str(fps), "-i", os.path.join(layer_dir, "%04d.png")]
        chain.append(f"[{n_in}:v]format=rgba,scale={W}:{H}[xl];{cur}[xl]overlay=0:0:eof_action=pass[xlo]")
        cur = "[xlo]"
        n_in += 1
    evs = sc.get("overlay_fx", [])
    if not rec.get("sprite_fx", False):
        # 2D cel sprites (8-point stars, rings, stacked puffs) on top of a render that already has its fireball,
        # volume smoke and shield hits: they doubled every effect, sat at the wrong ship (S4: the star on the
        # shooter) and read as cheap (2026-12-20 review). The 3D effects are the effects; recipe "sprite_fx": true
        # brings the sprites back for a render without them.
        real = os.path.join(REPO, "assets", "fx", "explosion_real")
        boom = [e for e in evs if e.get("type") == "explosion" and e.get("blend") == "over"]
        evs = [e for e in evs if e.get("blend") != "over" and e.get("type") not in ("impact", "explosion", "smoke", "shockwave")]
        if boom and not own_layer and glob.glob(os.path.join(real, "*.png")) and rec.get("explosion", "real") == "real":
            # the simulated explosion (step6_finish/explosion_sim.py): fire and smoke laid over the dying ship, plus
            # an added halo of light the size of the frame's glow in the reference (white-hot core, red-orange bloom)
            nfr = len(glob.glob(os.path.join(real, "*.png")))
            for e in boom:
                sz = min(1.6, max(0.5, e["size"] * 2.0))
                evs.append(dict(e, type="explosion_real", src="assets/fx/explosion_real", dur=round(nfr / fps, 3), size=round(sz, 4)))
    allev = [e for e in evs if _stock(run, e, rec, tools, log)]  # may downgrade over -> add
    ev = [e for e in allev if e.get("blend") != "over"]
    over = sorted([e for e in allev if e.get("blend") == "over"], key=lambda e: e["type"] != "smoke")  # smoke under fire
    if ev:  # one black layer holding every stock effect at its time and place, then added on top
        dur = sc["frames"] / fps
        chain.append(f"color=c=black:s={W}x{H}:r={fps}:d={dur:.3f}[ov0]")
        for k, e in enumerate(ev):
            j = n_in + k
            args += ["-i", os.path.join(run, e["src"])]
            px = max(2, int(e["size"] * W) // 2 * 2)
            chain.append(f"[{j}:v]scale={px}:{px},setpts=PTS-STARTPTS+{e['t']}/TB[e{k}];"
                         f"[ov{k}][e{k}]overlay=x={e['x'] * W - px / 2:.1f}:y={e['y'] * H - px / 2:.1f}:eof_action=pass:"
                         f"enable='between(t,{e['t']},{e['t'] + e['dur']})'[ov{k + 1}]")
        chain.append(f"{cur}format=gbrp[base];[ov{len(ev)}]format=gbrp[ovf];[base][ovf]blend=all_mode=addition[cx]")
        cur = "[cx]"
    n_over = n_in + len(ev)
    for k, e in enumerate(over):  # occluding sprites (RGBA PNG sequences) laid over the picture, following the hit point
        j = n_over + k
        loop = ["-stream_loop", "-1"] if e["type"] == "smoke" else []
        args += [*loop, "-framerate", str(fps), "-i", os.path.join(run, e["src"], "%04d.png")]
        px = max(2, int(e["size"] * W) // 2 * 2)
        tr = e.get("track") or [[e["t"], e["x"], e["y"], 0]]
        x_ = _lerp_expr([(p[0], p[1] * W - px / 2) for p in tr])
        ay = ANCHOR_Y.get(e["type"], 0.5)  # where the hit point sits in the sprite (smoke pours from low in it)
        y_ = _lerp_expr([(p[0], p[2] * H - px * ay) for p in tr])
        tint = ",colorchannelmixer=gg=0.78:bb=0.5" if e["type"] == "explosion_real" else ""  # fire reads orange, not yellow
        chain.append(f"[{j}:v]format=rgba{tint},scale={px}:{px},setpts=PTS-STARTPTS+{e['t']}/TB[o{k}];"
                     f"{cur}[o{k}]overlay=x='{x_}':y='{y_}':eval=frame:eof_action=pass:"
                     f"enable='between(t,{e['t']},{e['t'] + e['dur']})'[w{k}]")
        cur = f"[w{k}]"
    chain.append(f"{cur}format=yuv420p[v]")
    rc = _ff(tools, [*args, "-filter_complex", ";".join(chain), "-map", "[v]", "-frames:v", str(sc["frames"]), *ENC, out], log)
    return f"{'+'.join(s['layer'] for s in sc['sources'])} + {len(ev) + len(over)} edit-layer effects (exit {rc})"


def make_haze(run, W, H, tools, log=print):
    """A soft cloudy glow in the reference's haze colour, as one still the size of the frame; laid under nothing,
    blended with 'lighten' so it only lifts what is darker than it (empty space, night side). None when the palette
    asks for no haze."""
    from . import palette as PAL
    pal = PAL.load(run)
    hz = (pal or {}).get("haze") or {}
    k = float(hz.get("strength", 0))
    if k <= 0.01 or not hz.get("rgb"):
        return None
    r, g, b = [min(255, v * (0.6 + 2.5 * k)) / 255 for v in hz["rgb"]]
    out = os.path.join(run, "look", f"haze_{W}x{H}_{k:.3f}.png")
    if os.path.isfile(out):
        return out
    os.makedirs(os.path.dirname(out), exist_ok=True)
    vf = (f"format=gray,noise=alls=100:allf=u,scale={W}:{H}:flags=bicubic,gblur=sigma={max(4, W // 24)},"
          f"eq=contrast=2.2,format=rgb24,colorchannelmixer=rr={r * 1.6:.3f}:rg=0:rb=0:gr=0:gg={g * 1.6:.3f}:gb=0:br=0:bg=0:bb={b * 1.6:.3f}")
    rc = _ff(tools, ["-f", "lavfi", "-i", f"color=c=gray:s=24x14", "-vf", vf, "-frames:v", "1", out], log)
    return out if rc == 0 and os.path.isfile(out) else None


def probe_size(folder):
    """Width and height of the first PNG of a sequence (reads the PNG header, no dependency)."""
    f = sorted(glob.glob(os.path.join(folder, "*.png")))[0]
    with open(f, "rb") as fh:
        head = fh.read(24)
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def _hex(c):
    c = c.lstrip("#")
    return [int(c[i:i + 2], 16) for i in (0, 2, 4)]


def make_stock(path, kind, colors, tools, size=256, fps=24, dur=1.2, log=print):
    """Procedural stand-in for a stock effect: white core + colored glow (explosion, flash, warp) or an expanding ring
    (shockwave), on black so it is added. Replace assets/fx/<type>.mp4 with real footage any time."""
    core, glow = _hex(colors.get("core", "#ffffff")), _hex(colors.get("glow", "#ff8a2a"))
    d2 = "((X-W/2)*(X-W/2)+(Y-H/2)*(Y-H/2))"
    R = f"(W*0.06+W*0.42*T/{dur})"
    if kind == "shockwave":
        shape = f"exp(-pow(sqrt{d2}-{R},2)/(2*pow(W*0.02,2)))*(1-T/{dur})"
        glow_shape = shape
    else:
        shape = f"exp(-{d2}/(2*pow({R}*0.35,2)))*exp(-3*T/{dur})"
        glow_shape = f"exp(-{d2}/(2*pow({R}*0.8,2)))*exp(-2.5*T/{dur})"
    ch = [f"min(255,{core[i]}*{shape}+{glow[i]}*{glow_shape})" for i in range(3)]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return _ff(tools, ["-f", "lavfi", "-i", f"color=c=black:s={size}x{size}:r={fps}:d={dur}",
                       "-vf", f"format=gbrp,geq=r='{ch[0]}':g='{ch[1]}':b='{ch[2]}',format=yuv420p", *ENC, path], log)


def _lerp_expr(pts):
    """ffmpeg expression in t: piecewise-linear through (t, v) points, held before the first and after the last."""
    pts = sorted(pts)
    if len(pts) == 1:
        return f"{pts[0][1]:.1f}"
    expr = f"{pts[-1][1]:.1f}"
    for (t0, v0), (t1, v1) in reversed(list(zip(pts, pts[1:]))):
        dt = max(t1 - t0, 1e-3)
        expr = f"if(lt(t,{t1:.3f}),{v0:.1f}+({v1 - v0:.1f})*(t-{t0:.3f})/{dt:.3f},{expr})"
    return f"if(lt(t,{pts[0][0]:.3f}),{pts[0][1]:.1f},{expr})"


ANCHOR_Y = {"smoke": 0.62, "explosion": 0.62, "impact": 0.5}


def make_sprites(path, kind, tools, fps=24, log=print):
    """Cel sprites (step6_finish/fx_sprites.py) as an RGBA PNG sequence, made once per run."""
    env = dict(os.environ)
    if tools.get("pylib"):
        env["PYTHONPATH"] = tools["pylib"] + os.pathsep + env.get("PYTHONPATH", "")
    cmd = [tools["python"], os.path.join(REPO, "step6_finish", "fx_sprites.py"), kind, path]
    fit = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(path)))), "look", "fx_fit.json")
    if os.path.isfile(fit):  # colours / smoke fitted to an AI re-render target (harness/target_loop.py)
        cmd += ["--fit", fit]
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    log(f"[fx] sprites {kind}: exit {r.returncode} {r.stdout.strip()[-120:]} {r.stderr.strip()[-300:]}")
    return r.returncode


def _stock(run, e, rec, tools, log):
    p = os.path.join(run, e["src"])
    if e.get("blend") == "over":
        if not glob.glob(os.path.join(p, "*.png")):
            shared = os.path.join(REPO, e["src"])
            if glob.glob(os.path.join(shared, "*.png")):
                shutil.copytree(shared, p, dirs_exist_ok=True)
            else:
                make_sprites(p, e["type"], tools, fps=rec["fps"], log=log)
        if glob.glob(os.path.join(p, "*.png")):
            return True
        log(f"[fx] no {e['type']} sprites (needs numpy + OpenCV in tools.python / pylib): added glow stand-in instead")
        e.update(blend="add", src=f"assets/fx/{e['type']}.mp4")
        p = os.path.join(run, e["src"])
    if not os.path.exists(p):
        shared = os.path.join(REPO, e["src"])  # a library in the repo (assets/fx/) wins over the stand-in
        if os.path.exists(shared):
            return shutil.copy(shared, p) if os.makedirs(os.path.dirname(p), exist_ok=True) is None else True
        make_stock(p, e["type"], rec["fx_colors"].get(e["type"], {}), tools, dur=e["dur"], fps=rec["fps"], log=log)
    return os.path.exists(p)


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


def gentle_curve(spec, max_slope=1.8, mix=0.5):
    """A tone curve fitted on one render can be a cliff (green 0.643->0.498, 0.655->0.843: slope 29) and turned the
    2026-12-20 edit green and magenta. Keep it monotonic, half way to identity, and never steeper than max_slope."""
    pts = sorted((float(a), float(b)) for a, b in (p.split("/") for p in spec.split()))
    pts = [(x, x + mix * (y - x)) for x, y in pts]
    out = [pts[0]]
    for x, y in pts[1:]:
        px, py = out[-1]
        y = max(py, min(y, py + max_slope * (x - px)))
        out.append((x, y))
    return " ".join(f"{x:.3f}/{y:.3f}" for x, y in out)


def mean_curve(specs, n=17):
    """The average of several ffmpeg curve specs, sampled at n points."""
    def at(spec, x):
        pts = sorted((float(a), float(b)) for a, b in (p.split("/") for p in spec.split()))
        if x <= pts[0][0]:
            return pts[0][1]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x <= x1:
                return y0 + (y1 - y0) * (x - x0) / max(x1 - x0, 1e-9)
        return pts[-1][1]
    xs = [i / (n - 1) for i in range(n)]
    return " ".join(f"{x:.3f}/{sum(at(s, x) for s in specs) / len(specs):.3f}" for x in xs)


def hud_layers(run, rec, W, H, tools, log=print):
    """One RGBA PNG sequence per scene from its pose sheet; [] when any scene has no sheet (no half-HUD edits)."""
    out = []
    env = dict(os.environ)
    if tools.get("pylib"):
        env["PYTHONPATH"] = tools["pylib"] + os.pathsep + env.get("PYTHONPATH", "")
    for sc in rec["scenes"]:
        sid = sc["id"]
        ps = os.path.join(run, "scenes", sid, "poses.json")
        if not os.path.isfile(ps):
            log(f"[hud] {sid}: no pose sheet, HUD skipped for the edit")
            return []
        d = os.path.join(run, "look", "hud", sid)
        if os.path.isdir(d):
            shutil.rmtree(d)
        r = subprocess.run([tools["python"], os.path.join(REPO, "step6_finish", "hud.py"), ps,
                            os.path.join(run, "scenes", sid, "shotlist.json"), d, str(W), str(H)],
                           capture_output=True, text=True, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode:
            log(f"[hud] {sid}: failed {r.stderr.strip()[-300:]}")
            return []
        out.append((d, sc["frames"]))
    log(f"[hud] {len(out)} scenes")
    return out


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
    items = rec.get("finish", [])
    fc = ";".join(parts) + ";" + "".join(f"[v{i}]" for i in range(len(clips))) + f"concat=n={len(clips)}:v=1:a=0"
    k = float(rec["edit"].get("grade", {}).get("contrast", 1.0))
    from . import palette as PAL
    tone = ((PAL.load(run) or {}).get("tone") or {}).get("curves")
    if tone:  # per-channel histogram match onto the reference (harness/palette.py); replaces the contrast gain
        tone = {c: gentle_curve(tone[c]) for c in ("r", "g", "b")}
        if rec["edit"].get("grade", {}).get("hue", "keep") == "keep":
            # the reference's tone (contrast, black level) without its colour cast: one curve for all three
            # channels, the mean of the fitted ones. The per-channel match painted the grey planet red-brown.
            tone = {c: mean_curve([tone["r"], tone["g"], tone["b"]]) for c in ("r", "g", "b")}
        fc += f",curves=r='{tone['r']}':g='{tone['g']}':b='{tone['b']}'"
    elif abs(k - 1.0) > 0.01:  # contrast gain about the picture's own dark level: space stays black, lit parts spread
        fc += f",lutyuv=y='clip((val-16)*{k:.3f}+16\\,16\\,235)'"  # stretch from black up: eq pivots at mid grey and darkens a dark frame
    huds = hud_layers(run, rec, W, H, tools, log) if rec["edit"].get("hud", "off") == "on" else []  # off unless the plan asks: the benchmark reference has no UI
    if huds:  # analysis-UI layer pinned to the pose sheet (step6_finish/hud.py), on top of the grade
        n_in = len(clips)
        fc += "[graded];"
        for k, (hdir, nfr) in enumerate(huds):
            args += ["-framerate", str(fps), "-i", os.path.join(hdir, "%04d.png")]
            fc += (f"[{n_in + k}:v]format=rgba,scale={W}:{H},trim=end_frame={nfr},setpts=PTS-STARTPTS,"
                   f"tpad=stop_mode=add:stop={nfr}:color=black@0,trim=end_frame={nfr}[h{k}];")
        fc += "".join(f"[h{k}]" for k in range(len(huds))) + f"concat=n={len(huds)}:v=1:a=0[hud];[graded][hud]overlay=format=auto"
        if items:
            raise RuntimeError("hud with finishing items: input numbering not supported yet")
    out = "[out]"
    if items:  # telops, cut-ins and screen effects on the joined picture (harness/finish.py)
        from . import finish
        extra, fin, _ = finish.build(items, W, H, fps, run, "[base]")
        n0 = len(clips)
        fin = re.sub(r"\[(\d+):v\]", lambda m: f"[{int(m.group(1)) - 1 + n0}:v]", fin)  # cut-in inputs come after the scenes
        args += extra
        fc += "[base];" + fin
        out = "[fin]"
    else:
        fc += "[out]"
    final = os.path.join(run, rec["edit"]["final"])
    os.makedirs(os.path.dirname(final), exist_ok=True)
    rc = _ff(tools, [*args, "-filter_complex", fc, "-map", out, *ENC, final], log)
    tl = otio_timeline(os.path.basename(os.path.abspath(run)), fps, clips)
    if items:
        from .finish import markers
        tl["tracks"]["children"][0]["markers"] = markers(items, fps)
    save_json(os.path.join(run, rec["edit"]["timeline"]), tl)
    snd = ""
    if rc == 0 and rec["edit"].get("audio", "on") != "off":  # sound on every effect's frame, mastered (harness/audio.py)
        try:
            from . import audio
            snd = " + sound " + os.path.relpath(audio.build(run, tools, log=log), run)
        except Exception as e:  # noqa: BLE001  the picture stands without sound; say so
            snd = f" (sound failed: {e})"
            log(f"[audio] failed: {e}")
    return f"{len(clips)} scenes + {len(items)} finishing items -> {rec['edit']['final']} (exit {rc}) + {rec['edit']['timeline']}{snd}"
