"""Stage B: clip.json -> scene_plan.json + jobs.json + comp_recipe.json (direction layer).

Deterministic rules, so the same clip always gives the same jobs and a person can read why:
  role hero -> mesh, support -> proxy (mesh, fewer parts), crowd -> impostor, far -> image
  engine cycles -> render on Colab (route_cycles_to), eevee -> local GPU
  output.upscale > 1 -> an upscale job per scene (Colab by default)
"""
import math
import os

from .core import load_json, save_json, slug

MODE = {"hero": "mesh", "support": "proxy", "crowd": "impostor", "far": "image"}
FX_DEFAULT = {  # white core, colored outer glow, ring; per type so a beam and an explosion differ
    "beam": {"core": "#ffffff", "glow": "#58c8ff", "gain": 1.0},
    "explosion": {"core": "#fff6e0", "glow": "#ff8a2a", "gain": 1.0},
    "shockwave": {"core": "#ffffff", "glow": "#9fd8ff", "gain": 0.8},
    "warp": {"core": "#ffffff", "glow": "#b28cff", "gain": 0.9},
    "shield": {"core": "#e8fbff", "glow": "#43e0ff", "gain": 0.7},
    "flash": {"core": "#ffffff", "glow": "#fff0c0", "gain": 1.0},
}


# Which layer makes each effect. "render": drawn in Blender with the ships (it is hidden behind a ship or lights
# a ship). "edit": stock clip laid over the finished picture in the edit layer (screen-wide flash, reusable
# footage). "auto" (default) applies AUTO_STAGE per scene; the director can override per clip or per scene.
AUTO_STAGE = {"beam": "render", "shield": "render", "explosion": "edit",  # cel fireball laid over the ship
              "shockwave": "edit", "flash": "edit", "warp": "edit", "debris": "edit", "smoke": "edit"}
OVER = {"explosion": 2.2, "smoke": 1.3, "impact": 1.2}  # drawn OVER the picture (alpha); sprite size = this x the ship on screen
FX_DUR = {"impact": 0.45, "explosion": 1.4, "shockwave": 0.9, "flash": 0.35, "warp": 1.0, "debris": 1.5, "smoke": 2.5, "beam": 0.5, "shield": 0.6}


PLAIN_CAMERAS = ("chase", "orbit", "fixed", "dolly", "track", "over_shoulder", "follow", "detail")


def fx_stages(clip, sc, fx):
    out = {}
    for t in fx:
        st = sc.get("fx_stage", {}).get(t) or clip.get("look", {}).get("fx_stage", {}).get(t) or "auto"
        out[t] = AUTO_STAGE.get(t, "edit") if st == "auto" else st
    return out


def _cal(run):
    """Feedback settings from the last compare of this run (harness.compare.feedback)."""
    p = os.path.join(run, "reference", "calibration.json")
    try:
        return load_json(p) if os.path.exists(p) else {}
    except Exception:
        return {}


# share of an impact sprite's square that is white-hot at its brightest (step6_finish/fx_sprites.py impact(), measured)
IMPACT_CORE = 0.127
FLASH_SEEN = 0.006  # compare.measure counts a beat of light when >0.4% of the frame turns white; keep a margin


def hit_floor(rw, rh, ref_area=None):
    """Smallest impact sprite (share of the width) whose white core covers the reference's typical flash area, so a
    hit on a far, tiny ship still reads as a beat of light."""
    area = max(ref_area or 0.0, FLASH_SEEN)
    return min(0.5, math.sqrt(area / (IMPACT_CORE * rw / rh)))


def overlay_events(sl, types, rw, rh, scale=1.0, ref_area=None, muzzle=True):
    """Edit-layer effects as timed events at the hit point on screen (projected through the shot camera).
    Every shot also flashes at the gun that fired it when the gun is on screen (the target may be out of frame)."""
    from .sketch import Motion, add as vadd, project
    m = Motion(sl)
    ev = []
    fires = sl.get("fire", [])
    hits = {}
    for f in fires:
        hits[f["to"]] = hits.get(f["to"], 0) + 1
    victim = max(hits, key=hits.get) if hits else None  # the ship this scene is about; return fire never burns
    on_victim = [i for i, f in enumerate(fires) if f["to"] == victim]
    floor = hit_floor(rw, rh, ref_area)
    if muzzle:
        for f in fires:
            if f.get("from") not in sl["actors"] or f["t"] >= sl["duration_s"]:
                continue
            shot = next((s for s in sl["shots"] if s["start"] <= f["t"] < s["end"]), sl["shots"][-1])
            cp, la, lens = m.camera(shot, f["t"])
            q = project(cp, la, lens, m.pos(f["from"], f["t"]), rw, rh)
            if q and 0 <= q[0] <= rw and 0 <= q[1] <= rh:
                ev.append({"type": "impact", "t": round(f["t"], 3), "dur": FX_DUR.get("impact", 0.4), "x": round(q[0] / rw, 4),
                           "y": round(q[1] / rh, 4), "size": round(floor * 0.8, 4), "blend": "over",
                           "track": [[round(f["t"], 3), round(q[0] / rw, 4), round(q[1] / rh, 4), 0.0]],
                           "src": "assets/fx/impact_rgba", "to": f["from"], "muzzle": True})
    for fi, f in enumerate(fires):
        # every shot that lands reads on screen as a beat of light, whatever 3D effects the scene has
        hit = not any(f.get("miss") or [0, 0, 0]) if isinstance(f.get("miss"), list) else not f.get("miss")
        for t in list(types) + (["impact"] if hit and "impact" not in types else []):
            # the cheap anime explosion (step6_finish/fx_sprites.py): the fireball covers the ship on the last hit only;
            # smoke keeps pouring from the last two hits until the scene ends, hiding the damage (no broken hull to model)
            if t == "explosion" and (not on_victim or fi != on_victim[-1]):
                continue
            if t == "smoke" and fi not in on_victim[-2:]:
                continue
            if t not in ("explosion", "shockwave", "flash", "debris", "smoke", "impact"):
                continue
            th = f["t"] + 0.25  # beams take a moment to arrive
            if th >= sl["duration_s"]:
                continue
            shot = next((s for s in sl["shots"] if s["start"] <= th < s["end"]), sl["shots"][-1])
            cp, la, lens = m.camera(shot, th)
            q = project(cp, la, lens, vadd(m.pos(f["to"], th), f.get("miss", [0, 0, 0])), rw, rh)
            if not q or not (0 <= q[0] <= rw and 0 <= q[1] <= rh):
                continue
            if t in OVER:  # occluding sprite that follows the hit point (and the camera) for its whole life
                dur = round(sl["duration_s"] - th, 3) if t == "smoke" else FX_DUR.get(t, 1.0)
                tr = []
                for k in range(int(dur * 4) + 1):
                    tt = min(th + k / 4, sl["duration_s"] - 1e-3)
                    sh = next((s for s in sl["shots"] if s["start"] <= tt < s["end"]), sl["shots"][-1])
                    cp_, la_, ln_ = m.camera(sh, tt)
                    qq = project(cp_, la_, ln_, vadd(m.pos(f["to"], tt), f.get("miss", [0, 0, 0])), rw, rh)
                    if qq:
                        tr.append([round(tt, 3), round(qq[0] / rw, 4), round(qq[1] / rh, 4),
                                   round(sl["actors"][f["to"]]["size"] * qq[3] / qq[2] / rw, 4)])
                sizes = sorted(p[3] for p in tr) or [0.1]
                size = max(floor if t == "impact" else 0.1, min(0.9, sizes[len(sizes) // 2] * OVER[t] * scale))
                ev.append({"type": t, "t": round(th, 3), "dur": dur, "x": round(q[0] / rw, 4), "y": round(q[1] / rh, 4),
                           "size": round(size, 4), "blend": "over", "track": tr, "src": f"assets/fx/{t}_rgba", "to": f["to"]})
                continue
            size = 0.45 if t == "flash" else max(0.08, min(0.6, sl["actors"][f["to"]]["size"] * 1.5 * q[3] / q[2] / rw))
            ev.append({"type": t, "t": round(th, 3), "dur": FX_DUR.get(t, 1.0), "x": round(q[0] / rw, 4), "y": round(q[1] / rh, 4),
                       "size": round(size, 4), "src": f"assets/fx/{t}.mp4"})
    if "warp" in types:
        ev.append({"type": "warp", "t": 0.0, "dur": FX_DUR["warp"], "x": 0.5, "y": 0.5, "size": 1.0, "src": "assets/fx/warp.mp4"})
    return ev


def default_role(actor):
    return "far" if actor.get("shape") == "planet" else "support"


def scene_frames(sc, fps):
    return int(round(sc["shotlist"]["duration_s"] * fps))


def decompose(run, clip, cfg_h):
    from . import styles, taste as T
    clip, pack = styles.apply(clip)
    # the person's standing complaints, as defaults (what the clip says wins); off with harness.taste = false
    taste = T.prefs() if cfg_h.get("taste", True) else {}  # the look comes from a swappable style pack; the rough does not depend on it
    out = clip["output"]
    fps = out["fps"]
    W, H = out["resolution"]
    scale = out.get("render_scale", 0.5)
    rw, rh = max(16, int(W * scale) // 2 * 2), max(16, int(H * scale) // 2 * 2)
    up = out.get("upscale", 2)
    look = clip.get("look", {})
    layered = bool(look.get("layered", False))
    routing = cfg_h["routing"]
    assets = dict(clip.get("assets", {}))
    # reuse: a ship with no spec of its own gets the person's library spec of the same name, if there is one
    from . import workspace
    reused = {}
    for sc in clip["scenes"]:
        for a, v in sc["shotlist"]["actors"].items():
            if v.get("shape") != "ship" or a in assets or a in reused:
                continue
            hit = next((it for it in workspace.search(a, kind="ship_spec", limit=3) if a in it["tags"] or it["name"] == a), None)
            if hit:
                reused[a] = hit["id"]
                assets[a] = {"spec": workspace.path_of(hit), "as": hit["name"]}
                workspace.mark_used(hit["id"])

    plan = {"version": 1, "title": clip.get("title", ""), "taste_rules": [v["rule"] for v in taste.values()], "fps": fps, "render_res": [rw, rh], "final_res": [W, H],
            "layered": layered, "reused_assets": reused, "style_pack": pack["id"], "scenes": []}
    jobs = []

    def add(kind, jid, needs=(), outputs=(), scene=None, executor=None, **args):
        j = {"id": jid, "kind": kind, "scene": scene, "needs": list(needs), "outputs": list(outputs),
             "executor": executor or routing.get(kind, "local"), "phase": styles.phase_of(kind), "args": args}
        jobs.append(j)
        return jid

    # --- assets (shared by all scenes) ---------------------------------------------------------
    base = add("asset.base", "asset.base", outputs=["work/assets/models.blend"])
    last = base
    built = {}
    for actor, a in sorted(assets.items()):
        if a.get("spec"):
            last = add("asset.build", f"asset.build:{slug(actor)}", needs=[last], outputs=["work/assets/models.blend"],
                       actor=actor, spec=a["spec"], as_name=a.get("as", actor), states=a.get("states", ["intact", "damaged", "wreck"]),
                       **({"blend": a["blend"]} if a.get("blend") else {}))
            built[actor] = last
    models_ready = last
    impostors = {}

    # --- scenes ----------------------------------------------------------------------------------
    comp = {"version": 1, "fps": fps, "final_res": [W, H], "fx_colors": {**FX_DEFAULT, **look.get("fx_colors", {})},
            "scenes": [], "edit": {"timeline": "edit/timeline.otio", "final": "edit/final.mp4", "fade_s": 0.5,
                                   "grade": {"contrast": _cal(run).get("grade_contrast", 1.0)}}}
    comp_ids = []
    render_plans = []
    for ci, sc in enumerate(clip["scenes"]):
        sid = slug(sc["id"])
        sl = dict(sc["shotlist"])
        sl.setdefault("title", sc.get("summary", sid))
        sl["fps"], sl["resolution"] = fps, [rw, rh]
        from . import camera as K
        # camera preset: "classic" (default) re-cuts every scene in the style of the first cut (v4): long shots, both
        # ships in every frame, one lens per shot. "tension" = harness.camera.auto_cut. "manual" keeps the planner's shots.
        preset = sc.get("cutting") or look.get("camera") or T.value(taste, "camera.preset") or "classic"
        if preset == "auto":
            preset = "tension"
        if sl.get("shots") == "auto" and preset == "manual":
            preset = "classic"
        # a camera taken from a reference video (match / baked) is the point of that scene: never re-cut it
        if sl.get("cameras") and not sc.get("cutting"):  # the planner already wrote a rig: keep it
            preset = "manual"
        if isinstance(sl.get("shots"), list) and not sc.get("cutting") and any(
                isinstance(s.get("camera"), dict) and s["camera"].get("type") not in PLAIN_CAMERAS for s in sl["shots"]):
            preset = "manual"
        if preset in K.PRESETS:
            cut = K.PRESETS[preset](sl, **{**T.cutting(taste, preset), **sc.get("cutting_opts", {})})
            if isinstance(cut, dict):  # a camera rig: cameras + switch table
                sl.update(cut)
            else:
                sl["shots"] = cut
        # real units first: true ship lengths, spacing, a far planet (harness/world.py -> scenes/<S>/world.json)
        from . import world as WD
        from .core import REPO as _REPO
        for note in WD.world(sl, WD.lengths_of(clip, _REPO), sid, run):
            print(f"world {sid}: {note}")
        # the OpenClaw director's shot design for this scene (harness/director.py, look/director.json)
        from . import director as DR
        for note in DR.apply(sl, DR.load(run).get(sc["id"])):
            print(f"director {sid}: {note}")
        # move as much as the reference does (harness.compare wrote its numbers; harness.pace predicts from the rough)
        from . import pace as P
        tg, cal = P.targets_for(run, ci)
        if tg and look.get("pace", True):
            notes = P.beats(sl, tg.get("flashes_per_10s"), cal.get("flashes_per_10s", 1.0))
            if isinstance(sl.get("shots"), list):
                notes += P.frame_size(sl, tg.get("subject"), cal.get("subject", 1.0), fps)
                notes += P.backdrop(sl, tg.get("fill"), tg.get("subject"), fps, cal=cal.get("fill", 1.0))
                if tg.get("image_motion"):
                    sl, more = P.pace(sl, tg["image_motion"], cal.get("image_motion", 1.0), fps)
                    notes += more
            for note in notes:
                print(f"pace {sid}: {note}")
        # over_shoulder / follow / auto lens -> per-frame numbers, same for sketch and Blender; a ship that is not
        # filmed but crosses the lens is moved out of the way and the cameras are baked again (harness/qa.py)
        from . import qa as QA
        sl, more = QA.fix_clearance(sl, K.bake)
        for note in more:
            print(f"qa {sid}: {note}")
        sl_path = os.path.join(run, "scenes", sid, "shotlist.json")
        save_json(sl_path, sl)
        # every frame's coordinates fixed and checked before anything is built (harness/poses.py)
        from . import poses as PO
        pnotes = []
        ps = PO.write(run, sid, sl, notes=pnotes)
        if ps["shotlist"] is not sl:
            sl = ps["shotlist"]
            save_json(sl_path, sl)
        for note in pnotes:
            print(f"poses {sid}: {note}")
        for c in ps["checks"]:
            if not c["ok"]:
                print(f"poses {sid}: {'STOP' if c['level'] == 'stop' else 'warn'} {c['check']}: {c['detail']}")
        n = scene_frames(sc, fps)
        actors = sl["actors"]
        roles = {a: sc.get("roles", {}).get(a, default_role(v)) for a, v in actors.items()}
        states = {a: sc.get("states", {}).get(a, "intact") for a, v in actors.items() if v.get("shape") == "ship"}
        items = []
        for a, v in actors.items():
            mode = MODE[roles[a]]
            if sc.get("ai_enhance") and roles[a] == "hero" and clip.get("budget", {}).get("ai_generation", "hero_only") != "none":
                mode = "mesh+ai"
            items.append({"id": a, "shape": v.get("shape"), "role": roles[a], "mode": mode,
                          "state": states.get(a), "layer": "bg" if v.get("shape") == "planet" else "ships"})
            if mode == "impostor" and a not in impostors:
                impostors[a] = add("asset.impostor", f"asset.impostor:{slug(a)}", needs=[models_ready],
                                   outputs=[f"work/assets/impostors/{slug(a)}/meta.json"], actor=a,
                                   as_name=assets.get(a, {}).get("as", a), views=[12, 5],
                                   states=sorted({s for s in [states.get(a, "intact")]}))
        fx = sc.get("fx") or (["beam", "explosion"] if sl.get("fire") else [])
        stages = fx_stages(clip, sc, fx)
        fx_render = [t for t in fx if stages[t] == "render"]
        fx_edit = [t for t in fx if stages[t] == "edit"]
        engine = sc.get("engine", "eevee")
        layers = [{"id": "bg", "items": [i["id"] for i in items if i["layer"] == "bg"], "blend": "normal"},
                  {"id": "ships", "items": [i["id"] for i in items if i["layer"] == "ships"], "blend": "over", "holdout": True}]
        if fx_render:
            layers.append({"id": "fx", "types": fx_render, "blend": "add"})
        plan["scenes"].append({"id": sid, "summary": sc.get("summary", ""), "frames": n, "engine": engine,
                               "shotlist": f"scenes/{sid}/shotlist.json", "items": items, "layers": layers, "fx_stage": stages,
                               "transition": sc.get("transition", "cut")})

        w = f"work/{sid}"
        mot = add("motion.block", f"motion:{sid}", scene=sid, outputs=[f"{w}/motion/stage1_blocking.blend"],
                  shotlist=f"scenes/{sid}/shotlist.json", poses=f"scenes/{sid}/poses.json")
        traj = add("rough.trajectory", f"rough:{sid}", scene=sid, outputs=[f"{w}/rough/trajectory.json"],
                   shotlist=f"scenes/{sid}/shotlist.json")
        mer = add("scene.merge", f"merge:{sid}", needs=[mot, models_ready], scene=sid, outputs=[f"{w}/merge/merged.blend"],
                  res=[rw, rh])
        fxj = add("scene.fx", f"fx:{sid}", needs=[mer, traj] + [impostors[a] for a in impostors if a in actors], scene=sid,
                  outputs=[f"{w}/fx/fx.blend"], res=[rw, rh])
        rexec = cfg_h.get("route_cycles_to", "colab") if engine == "cycles" else None
        style = "realistic" if engine == "cycles" else look.get("style", "anime")
        preset = cfg_h.get("render_presets", {}).get(pack["id"]) or pack.get("render_preset", "")
        threads = max(1, (os.cpu_count() or 4) // max(1, int(cfg_h.get("limits", {}).get("local", 1))))
        cuts = []
        # split by cut only where several renders can really run at once (the PC); Colab is one GPU at a time
        if cfg_h.get("render_split", "cuts") == "cuts" and not rexec and isinstance(sl.get("shots"), list) and len(sl["shots"]) > 1:
            for k, shot in enumerate(sl["shots"]):
                a_, b_ = int(shot["start"] * fps) + 1, min(n, int(round(shot["end"] * fps)))
                if b_ >= a_:
                    cuts.append((f"C{k + 1}", a_, b_))

        # the edit-layer sprites first: what they will cover is left out of the 3D render (harness/occlude.py)
        ovfx = overlay_events(sl, fx_edit, rw, rh, scale=_cal(run).get("flash_scale", 1.0), ref_area=_cal(run).get("flash_area_ref"))
        from . import occlusion as OC
        occ_on = cfg_h.get("occlusion", {}).get("enabled", True) and isinstance(sl.get("shots"), list)
        occ = OC.compute(sl, ovfx, n, fps, rw, rh) if occ_on else None
        if occ:
            msg = OC.note(sid, occ, n)
            if msg:
                print(msg)
            plan.setdefault("occlusion", {})[sid] = occ["savings"]
        from . import palette as PAL   # planet colours measured from the reference; the hash makes a new palette redo renders
        pal = PAL.load(run)
        import hashlib as _hl, json as _js
        if pal:
            occ_extra = {"planet": "real", "planet_json": "look/palette.json",
                         "palette": _hl.sha256(_js.dumps(pal["planet"], sort_keys=True).encode()).hexdigest()[:12]}
        else:
            occ_extra = {}
        _pv = os.path.join(run, "look", "planet_views.json")   # photoreal stills per view (harness/planet_views.py)
        if os.path.isfile(_pv):
            _views = load_json(_pv).get("views", {})
            _st = sorted(os.path.join(run, v["still"]) for v in _views.values()
                         if v.get("method") == "still" and os.path.isfile(os.path.join(run, v.get("still", ""))))
            if _st:
                _h = _hl.sha256()
                for f in _st:
                    _h.update(open(f, "rb").read())
                occ_extra = {"planet": "still", "planet_json": "look/planet_views.json", "palette": _h.hexdigest()[:12]}
        occ_args = {**occ_extra, "hide": occ["hidden"] if occ else {}, "skip_frames": occ["all_ships_hidden"] if False else [],
                    "hide_s": OC.arg_string(occ["hidden"]) if occ else "-", "skip_s": "-"}
        occj = add("scene.occlusion", f"occl:{sid}", needs=[fxj], scene=sid, outputs=[f"{w}/occlusion.json"],
                   scene_id=sid) if occ_on else fxj

        from . import render_plan as RP
        rp = RP.decide(sid, style, n, [rw, rh], [W, H], look, cfg_h, preset)   # every render choice, before rendering
        render_plans.append(rp)
        rexec = None if rp["executor"] == "local" else rp["executor"]

        def render(kind, jid, frames_out, **args):
            """One job, or one per cut (run side by side within limits.local) plus a join into frames_out."""
            args.update(res=[rw, rh], style=style, fx_render=fx_render, style_pack=pack["id"], preset=rp["preset"], threads=threads,
                        ink=rp["ink"], **occ_args)
            if len(cuts) < 2:
                return add(kind, jid, needs=[occj], scene=sid, executor=rexec, outputs=[frames_out], frames=[1, n], **args)
            base = frames_out[: -len("/frames")]
            parts = [add(kind, f"{jid}#{c}", needs=[occj], scene=sid, executor=rexec, outputs=[f"{base}/parts/{c}/frames"],
                         frames=[a_, b_], **args) for c, a_, b_ in cuts]
            return add("frames.join", jid, needs=parts, scene=sid, outputs=[frames_out],
                       parts=[f"{base}/parts/{c}/frames" for c, _, _ in cuts])

        if layered:
            ren = [render("render.layer", f"render:{sid}:{L['id']}", f"{w}/layer_{L['id']}/frames", layer=L["id"])
                   for L in layers]
            sources = [{"layer": L["id"], "frames": f"{w}/layer_{L['id']}/frames", "blend": L["blend"]} for L in layers]
        else:
            ren = [render("render.beauty", f"render:{sid}", f"{w}/render/frames", line=look.get("line", 1.4))]
            sources = [{"layer": "beauty", "frames": f"{w}/render/frames", "blend": "normal"}]
        cj = add("comp.scene", f"comp:{sid}", needs=ren, scene=sid, outputs=[f"{w}/comp/comp.mp4"])
        final = f"{w}/comp/comp.mp4"
        last = cj
        if up > 1:  # composite first, then one AI upscale of the finished picture (cheaper than per layer)
            last = add("upscale", f"upscale:{sid}", needs=[cj], scene=sid, outputs=[f"{w}/up/upscaled.mp4"],
                       src=final, scale=up)
            final = f"{w}/up/upscaled.mp4"
        comp_ids.append(last)
        comp["scenes"].append({"id": sid, "frames": n, "sources": sources, "comp": f"{w}/comp/comp.mp4",
                               "final": final, "transition": sc.get("transition", "cut"), "fx": fx_render,
                               "overlay_fx": ovfx})
    RP.write(run, render_plans)
    comp["finish"] = clip.get("finish", [])  # telops / cut-ins / effects: merge layer only
    add("edit.timeline", "edit", needs=comp_ids, outputs=["edit/timeline.otio", "edit/final.mp4"], finish=comp["finish"])

    bundle = {"version": 1, "run": os.path.basename(os.path.abspath(run)), "jobs": jobs}
    save_json(os.path.join(run, "scene_plan.json"), plan)
    save_json(os.path.join(run, "jobs.json"), bundle)
    save_json(os.path.join(run, "comp_recipe.json"), comp)
    return plan, bundle, comp
