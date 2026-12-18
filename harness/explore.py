"""Stage A0 (input layer): prompt -> a few core questions -> 2-3 stick-figure mocks -> pick -> refine -> clip.json.

Every candidate is a real shot list, drawn with harness.sketch as dots and lines, so what you pick is exactly what
stage 1 will build. New candidates come from two sources that can be mixed in one exploration:
  auto  deterministic variations of the picked node (closer, wider, from the front, more fire, ...): free, offline
  ai    Gemini (paste the request, paste the reply) or the OpenClaw director: for changes the rules cannot guess
State lives in <run>/explore.json; the browser UI (harness.explore_server) only calls the functions below.
"""
import copy
import json
import os
import random

from .core import REPO, extract_json, load_json, save_json
from .plan import _shotlist_checker
from .sketch import storyboard_svg

QUESTIONS = [
    {"id": "cast", "q": "主役は？", "options": ["1隻の主役艦", "主役と護衛の小艦隊", "艦隊どうしの戦い"]},
    {"id": "beat", "q": "見せ場は？", "options": ["追われて撃たれる", "撃ち合い", "発進して離脱"]},
    {"id": "view", "q": "どこから見せたい？", "options": ["主役のすぐ後ろ", "敵の側から", "引きの全景"]},
    {"id": "length", "q": "長さは？", "options": ["6秒", "10秒", "15秒"]},
]

BLUE, YELLOW, GREY = [0.2, 0.45, 1.0], [1.0, 0.8, 0.15], [0.6, 0.65, 0.7]


def _cameras(view, hero, enemy, dur):
    """Three shots that tile the clip; the first one follows the chosen point of view."""
    a, b = round(dur * 0.35, 2), round(dur * 0.7, 2)
    first = {"主役のすぐ後ろ": {"type": "chase", "target": hero, "offset": [15, -70, 18], "look_at": hero, "lens": 35},
             "敵の側から": {"type": "chase", "target": enemy, "offset": [-12, -60, 14], "look_at": [enemy, hero], "lens": 40},
             "引きの全景": {"type": "orbit", "target": hero, "radius": 420, "height": 120, "start_deg": 210, "deg_per_s": 6, "lens": 28}}[view]
    return [{"name": "C1 " + view, "start": 0, "end": a, "camera": first},
            {"name": "C2 回り込み", "start": a, "end": b, "camera": {"type": "orbit", "target": enemy, "radius": 170, "height": 40, "start_deg": 200, "deg_per_s": 18, "lens": 30}},
            {"name": "C3 正面から", "start": b, "end": dur, "camera": {"type": "chase", "target": hero, "offset": [-10, 120, 10], "look_at": [hero, enemy], "lens": 45}}]


def template(answers):
    """Answers -> a starting shot list (original cast: blue hero, yellow pursuer, grey escorts)."""
    dur = float(answers.get("length", "10秒").rstrip("秒") or 10)
    cast, beat, view = answers.get("cast", QUESTIONS[0]["options"][0]), answers.get("beat", "追われて撃たれる"), answers.get("view", "主役のすぐ後ろ")
    actors = {"blue": {"shape": "ship", "size": 30, "color": BLUE, "bank": 1.5},
              "yellow": {"shape": "ship", "size": 70, "color": YELLOW, "bank": 0.6},
              "planet1": {"shape": "planet", "size": 1800, "color": [0.35, 0.55, 0.9], "pos": [900, 2600, -500]}}
    step = 1400 / dur
    keys = [[-3, [0, -3 * step, 0]]] + [[round(t, 2), [60 * ((i % 3) - 1), round(step * t, 1), 30 * ((i % 2) * 2 - 1)]]
                                        for i, t in enumerate([dur * k / 5 for k in range(6)])] + [[dur + 3, [0, step * (dur + 3), 0]]]
    paths = {"blue": {"type": "keys", "keys": keys},
             "yellow": {"type": "pursuit", "target": "blue", "lag_s": 1.6, "offset": [0, 0, 25], "orbit": {"radius": 45, "period_s": 5, "phase_deg": 0}}}
    if cast != QUESTIONS[0]["options"][0]:
        n = 2 if cast == QUESTIONS[0]["options"][1] else 4
        for i in range(n):
            e = f"escort{i + 1}"
            actors[e] = {"shape": "ship", "size": 18, "color": GREY}
            paths[e] = {"type": "pursuit", "target": "blue", "lag_s": 0.6, "offset": [(-1) ** i * 35 * (1 + i // 2), -20 * (1 + i // 2), (-1) ** i * 8]}
        if n == 4:
            for i in range(3):
                e = f"enemy{i + 1}"
                actors[e] = {"shape": "ship", "size": 40, "color": [0.9, 0.55, 0.2]}
                paths[e] = {"type": "pursuit", "target": "yellow", "lag_s": 0.4, "offset": [(i - 1) * 60, -30, 15 * i]}
    if beat == "発進して離脱":
        paths["blue"]["keys"] = [[0, [700, 1800, -300]], [dur / 2, [400, 900, -50]], [dur, [0, 0, 80]], [dur + 3, [-200, -500, 120]]]
    fire = []
    if beat != "発進して離脱":
        shots = 4 if beat == "追われて撃たれる" else 6
        for k in range(shots):
            t = round(dur * (0.2 + 0.7 * k / shots), 2)
            fire.append({"t": t, "from": "yellow", "to": "blue", "miss": [12 - 6 * k, 0, 8 - 3 * k]})
            if beat == "撃ち合い" and k % 2:
                fire.append({"t": round(t + 0.3, 2), "from": "blue", "to": "yellow", "miss": [4, 0, -3]})
    return {"duration_s": dur, "actors": actors, "paths": paths, "fire": fire, "shots": _cameras(view, "blue", "yellow", dur)}


# ---- deterministic refinements ------------------------------------------------------------------------
def _cams(sl, typ=None):
    return [s["camera"] for s in sl["shots"] if typ is None or s["camera"]["type"] == typ]


def m_closer(sl):
    for c in _cams(sl, "chase"):
        c["offset"] = [round(v * 0.55, 1) for v in c.get("offset", [0, -60, 15])]
    for c in _cams(sl, "orbit"):
        c["radius"] = round(c["radius"] * 0.6, 1)
    return "もっと寄る", "カメラを主役に近づけ、艦を画面いっぱいに"


def m_wider(sl):
    for c in _cams(sl, "chase"):
        c["offset"] = [round(v * 1.8, 1) for v in c.get("offset", [0, -60, 15])]
    for c in _cams(sl, "orbit"):
        c["radius"] = round(c["radius"] * 1.7, 1)
    for c in _cams(sl):
        c["lens"] = max(18, c.get("lens", 35) - 8)
    return "もっと引く", "広角で周りの状況と位置関係を見せる"


def m_front(sl):
    for c in _cams(sl, "chase"):
        o = c.get("offset", [0, -60, 15])
        c["offset"] = [o[0], abs(o[1]) * 1.2, o[2]]
    return "正面から", "主役に向かってくる構図。迫力と顔が見える"


def m_side(sl):
    for c in _cams(sl, "chase"):
        o = c.get("offset", [0, -60, 15])
        c["offset"] = [abs(o[1]) * 0.9, 5, o[2] * 0.5]
    return "横から並走", "速度感が一番伝わる真横の並走"


def m_tele(sl):
    for c in _cams(sl):
        c["lens"] = min(135, c.get("lens", 35) * 2)
    for c in _cams(sl, "chase"):
        c["offset"] = [round(v * 2, 1) for v in c.get("offset", [0, -60, 15])]
    return "望遠で圧縮", "遠くから望遠で撮り、追手との距離を詰めて見せる"


def m_shake(sl):
    for c in _cams(sl):
        c["shake"] = round(c.get("shake", 0) + 0.8, 2)
    return "揺れで迫力", "手持ち風の揺れを足す"


def m_more_fire(sl):
    dur = sl["duration_s"]
    extra = [{"t": round(min(dur - 0.2, f["t"] + 0.45), 2), "from": f["from"], "to": f["to"], "miss": [-v for v in f.get("miss", [5, 0, 5])]}
             for f in sl.get("fire", [])]
    if not extra:
        extra = [{"t": round(dur * k / 5, 2), "from": "yellow", "to": "blue", "miss": [8, 0, 6]} for k in range(1, 5)] \
            if "yellow" in sl["actors"] and "blue" in sl["actors"] else []
    sl["fire"] = sorted(sl.get("fire", []) + extra, key=lambda f: f["t"])
    return "砲撃を増やす", "撃つ回数を倍にして密度を上げる"


def m_tight(sl):
    for p in sl.get("paths", {}).values():
        if p["type"] == "pursuit":
            p["lag_s"] = round(max(0.3, p.get("lag_s", 1) * 0.55), 2)
    return "追手を近づける", "追う側の遅れを縮めて、すぐ後ろに張り付かせる"


def m_split(sl):
    shots = sl["shots"]
    i = max(range(len(shots)), key=lambda k: shots[k]["end"] - shots[k]["start"])
    s = shots[i]
    mid = round((s["start"] + s["end"]) / 2, 2)
    tgt = s["camera"].get("target") if isinstance(s["camera"].get("target"), str) else next(iter(sl["actors"]))
    new = {"name": "切り返し", "start": mid, "end": s["end"],
           "camera": {"type": "orbit", "target": tgt, "radius": 140, "height": -30, "start_deg": 30, "deg_per_s": -22, "lens": 32}}
    s["end"] = mid
    shots.insert(i + 1, new)
    return "カットを細かく", "一番長いカットを2つに割り、下からの切り返しを入れる"


MUTATIONS = [m_closer, m_wider, m_front, m_side, m_tele, m_shake, m_more_fire, m_tight, m_split]


# ---- state ------------------------------------------------------------------------------------------
def path_of(run):
    return os.path.join(run, "explore.json")


def load(run):
    p = path_of(run)
    return load_json(p) if os.path.exists(p) else None


def _save(run, st):
    save_json(path_of(run), st)
    return st


def _add(st, parent, label, why, sl, source):
    nid = f"n{len(st['nodes']) + 1}"
    rnd = (st["nodes"][parent]["round"] + 1) if parent else 0
    st["nodes"][nid] = {"id": nid, "parent": parent, "round": rnd, "label": label, "why": why, "source": source, "shotlist": sl}
    return nid


def valid(sl):
    return _shotlist_checker()(sl) == []


def start(run, prompt, answers=None):
    """Root node from the answers, and three first candidates that differ in point of view."""
    answers = answers or {}
    st = {"version": 1, "prompt": prompt, "answers": answers, "questions": QUESTIONS, "nodes": {}, "picked": [], "likes": [], "refs": [], "final": None}
    root = _add(st, None, "出発点", "質問への答えから作った最初の形", template(answers), "template")
    st["picked"] = [root]
    for v in QUESTIONS[2]["options"]:
        sl = template({**answers, "view": v})
        _add(st, root, v, f"最初のカットを「{v}」にした案", sl, "template")
    # reuse: the person's own earlier scene that fits best joins as a fourth candidate
    from . import workspace
    q = " ".join([answers.get("beat", ""), answers.get("cast", ""), prompt])
    for it in workspace.search(q, kind="shotlist", limit=5) or workspace.search("", kind="shotlist", limit=1):
        try:
            sl = load_json(workspace.path_of(it))
        except (OSError, ValueError, IndexError):
            continue
        if valid(sl):
            _add(st, root, f"以前の「{it['name'][:16]}」", "自分のライブラリにある場面を土台にした案", sl, "library")
            st["nodes"][f"n{len(st['nodes'])}"]["asset"] = it["id"]
            break
    return _save(run, st)


def children(st, nid):
    return [n for n in st["nodes"].values() if n["parent"] == nid]


def pick(run, nid, k=3, seed=None):
    """Choose a node and grow k automatic variations of it (each one a different kind of change)."""
    st = load(run)
    if nid not in st["nodes"]:
        raise KeyError(nid)
    st["picked"].append(nid)
    rng = random.Random(seed if seed is not None else f"{nid}:{len(st['nodes'])}")
    used = {n["label"] for n in children(st, nid)}  # picking the same node again gives new kinds of change
    added = 0
    from . import workspace
    fav = workspace.profile().get("picked_kinds", {})
    order = rng.sample(MUTATIONS, len(MUTATIONS))
    labels = {m: m(copy.deepcopy(st["nodes"][nid]["shotlist"]))[0] for m in MUTATIONS}
    liked = sorted([m for m in order if fav.get(labels[m])], key=lambda m: -fav[labels[m]])[:2]  # this person's usual picks first
    for m in liked + [m for m in order if m not in liked]:
        if added >= k:
            break
        sl = copy.deepcopy(st["nodes"][nid]["shotlist"])
        label, why = m(sl)
        if label in used or sl == st["nodes"][nid]["shotlist"] or not valid(sl):
            continue
        new = _add(st, nid, label, why, sl, "auto")
        if m in liked:
            st["nodes"][new]["why"] += "（よく選ぶ方向）"
        used.add(label)
        added += 1
    return _save(run, st)


AI_REQUEST = """# Mock refinement request

The user is exploring an SF clip with stick-figure mocks. Here is the candidate they picked and what they said.
Return exactly 3 NEW variations of it as ONE ```json block:
{{"variants": [{{"label": "2-6 words", "why": "one sentence", "shotlist": {{...full shot list...}}}}, ...]}}

Rules: keep the same shot list format (actors ship|planet, paths keys|pursuit, fire, shots that tile 0..duration_s
with chase|orbit|fixed|dolly|track cameras). Make the three clearly different from each other. Original designs only.

## Original request
{prompt}

## User's note on this candidate
{note}

## Picked candidate ({label})
```json
{shotlist}
```
"""


def ai_request(run, nid, note=""):
    st = load(run)
    n = st["nodes"][nid]
    from . import feedback
    if note:  # every instruction is also a remark about this candidate
        feedback.record(note, target=f"node:{nid}", context={"label": n["label"], "run": os.path.basename(os.path.abspath(run))})
    text = AI_REQUEST.format(prompt=st["prompt"], note=note or "(none)", label=n["label"],
                             shotlist=json.dumps(n["shotlist"], ensure_ascii=False, indent=1))
    brief = feedback.director_brief()
    if brief:
        text += "\n" + brief + "\n"
    with open(os.path.join(run, f"explore_request_{nid}.md"), "w", encoding="utf-8") as f:
        f.write(text)
    return text


def ai_ingest(run, nid, reply):
    """Add the variants from a Gemini/agent reply as children of nid. Invalid ones are reported, not added."""
    st = load(run)
    data = extract_json(reply)
    added, bad = [], []
    for v in data.get("variants", [])[:6]:
        sl = v.get("shotlist") or {}
        errs = _shotlist_checker()(sl) if isinstance(sl, dict) else ["not an object"]
        if errs:
            bad.append(f"{v.get('label', '?')}: {errs[0]}")
            continue
        added.append(_add(st, nid, v.get("label", "AI案"), v.get("why", ""), sl, "ai"))
    _save(run, st)
    return added, bad


def like(run, nid, actor, note=""):
    st = load(run)
    st["likes"].append({"node": nid, "actor": actor, "note": note})
    return _save(run, st)


def svg(run, nid):
    return storyboard_svg(load(run)["nodes"][nid]["shotlist"])


RENDER_REQUEST = """# Nano Banana render request (AI Studio, Web)

Attach the storyboard frame image (exported from the explorer) as the composition guide, then send:

---
Render this exact composition as a finished frame of an original science-fiction anime: cel shading with clean
outlines, the planet more realistic. Keep every ship's position, size on screen, direction and the camera angle
from the attached sketch; dots are ships, the line from each dot is its nose, circles are planets, cyan lines are beams.
{likes}
Ships, logos and names must be original designs; do not imitate any existing film, game or series.
Shot: {shot}. Mood: {mood}.
---

Then save the image to the Google AI Studio folder; `pipeline.ps1 designs` (tools/aistudio_extract.py) pulls it back.
"""


def finalize(run, nid, fps=24, res=(1920, 1080), style="anime"):
    """Picked node -> clip.json (one scene; stages B-D as before), storyboard SVG and the Nano Banana request."""
    st = load(run)
    n = st["nodes"][nid]
    sl = copy.deepcopy(n["shotlist"])
    ships = [a for a, v in sl["actors"].items() if v.get("shape") == "ship"]
    liked = [lk["actor"] for lk in st["likes"] if lk["actor"] in sl["actors"]]
    hero = liked[0] if liked else (ships[0] if ships else None)
    roles = {a: ("hero" if a == hero else "crowd" if v.get("size", 0) < 25 else "support") for a, v in sl["actors"].items() if v.get("shape") == "ship"}
    clip = {"version": 1, "title": st["prompt"][:60] or "explored clip", "prompt": st["prompt"],
            "look": {"style": style, "line": 1.4, "layered": False},
            "output": {"fps": fps, "resolution": list(res), "render_scale": 0.5, "upscale": 2},
            "assets": {}, "scenes": [{"id": "S1", "summary": n["label"], "shotlist": sl, "roles": roles,
                                      "fx": ["beam", "explosion"] if sl.get("fire") else [], "engine": "eevee"}],
            "explored_from": nid}
    save_json(os.path.join(run, "clip.json"), clip)
    with open(os.path.join(run, "storyboard.svg"), "w", encoding="utf-8") as f:
        f.write(storyboard_svg(sl))
    likes = "\n".join(f"The ship '{lk['actor']}' should look like: {lk['note']}" for lk in st["likes"] if lk.get("note"))
    req = RENDER_REQUEST.format(likes=likes or "", shot=sl["shots"][0].get("name", ""), mood=st["answers"].get("beat", ""))
    with open(os.path.join(run, "render_request.md"), "w", encoding="utf-8") as f:
        f.write(req)
    st["final"] = nid
    _save(run, st)
    return clip, req
