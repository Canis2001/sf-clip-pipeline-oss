"""From remarks to rules the harness keeps: every complaint the person makes ("カメラが動いてない", "カットが多い",
"寄りすぎ") that maps to something measurable becomes a preference. Decompose applies the preferences as defaults
(anything the clip itself says wins), and `check(run)` measures a run against them, so the agent sees a broken
rule before the person has to say it again.

Preferences come from feedback.jsonl (harness.feedback.record): the newest remark on a key wins. `prefs()` returns
{key: {"value", "rule", "because"}}; `rules_text()` is the short list the director reads.
"""
import math
import os
import re

from .core import load_json

# (pattern on the remark, key, value, rule in plain words). Order matters only within one remark.
RULES = [
    (r"カメラ.*(動いて(い)?ない|動かない|止まって|固定)|(カメラ|かめら).*(移動|いどう).*な|static camera", "camera.moving", True,
     "カメラは毎カット実際に動かす（ズームだけで追わない）"),
    (r"カット.*(多|短|細か|せわし)|cuts? .*(too many|too short)", "camera.min_shot_s", 2.5,
     "1カットは2.5秒以上"),
    (r"(片方|1隻|一隻)しか|両方.*(映|入)|both ships", "camera.both_in_frame", True,
     "撃ち合いのカットは2隻とも画面に入れる"),
    (r"寄りすぎ|近すぎ|でかすぎ|too close", "camera.fit", 0.7,
     "被写体は画面の中央70%に収め、寄りすぎない"),
    (r"(艦|船|敵|味方).*(小さ|点|見えない)|too small|too far", "camera.fit", 0.9,
     "艦は小さくしすぎない（画面の中央90%まで使う）"),
    (r"ズーム.*(ぐらぐら|呼吸|多|うるさ)|画角.*(変わ|揺れ)|breathing", "camera.fixed_lens", True,
     "焦点距離は1カットの中で変えない"),
    (r"(初期|最初).*(良|よか|いい)|カメラワーク.*(悪|あっか)|v4", "camera.preset", "classic",
     "カメラは最初のカット（classic）の作り方を基準にする"),
    (r"爆発.*(しょぼ|地味|弱|小さ)", "fx.explosion_gain", 1.5, "爆発は大きく明るく"),
    (r"テロップ.*(大き|でか)", "finish.telop_scale", 0.8, "テロップは控えめな大きさ"),
    (r"テロップ.*(小さ|読めない)", "finish.telop_scale", 1.25, "テロップは読める大きさ"),
    (r"(ダーク|暗い).*(背景|UI|画面)|背景.*(暗|黒)", "ui.theme", "light", "画面（UI）は明るい背景"),
]


def prefs(recs=None):
    if recs is None:
        from .feedback import records
        recs = records()
    out = {}
    for r in recs:  # oldest first: a newer remark on the same key replaces the older one
        if r.get("polarity") == "positive" and not re.search(r"(初期|最初).*(良|よか|いい)", r["text"]):
            continue
        for pat, key, value, rule in RULES:
            if re.search(pat, r["text"], re.I):
                out[key] = {"value": value, "rule": rule, "because": r["text"], "t": r.get("t", "")}
    if out.get("camera.moving") or out.get("camera.both_in_frame") or out.get("camera.fixed_lens"):
        out.setdefault("camera.preset", {"value": "classic", "rule": "カメラは classic（動くカメラ、固定レンズ、2隻とも画面内）",
                                         "because": "（上の規則から）", "t": ""})
    return out


def rules_text(p=None):
    p = prefs() if p is None else p
    if not p:
        return ""
    return "## 守る規則（この人のダメ出しから。同じことを言わせない）\n" + "\n".join(
        f"- {v['rule']}（「{v['because']}」）" for v in p.values())


def value(p, key, default=None):
    return p[key]["value"] if key in p else default


def cutting(p, preset):
    """Preset options from the preferences (the scene's own cutting_opts win)."""
    o = {}
    if preset == "classic":
        if "camera.min_shot_s" in p:
            o["min_s"] = value(p, "camera.min_shot_s")
            o["max_s"] = max(4.5, o["min_s"] + 1.5)
        if "camera.fit" in p:
            o["fit"] = value(p, "camera.fit")
    elif preset == "tension" and "camera.min_shot_s" in p:
        o["short_s"] = value(p, "camera.min_shot_s")
        o["long_s"] = max(3.0, o["short_s"] + 1.0)
    return o


def check(run, p=None):
    """Measure a decomposed run against the preferences -> [{"rule", "scene", "shot", "found"}]."""
    from . import camera as K
    p = prefs() if p is None else p
    out = []
    plan = load_json(os.path.join(run, "scene_plan.json"))
    for sc in plan["scenes"]:
        path = os.path.join(run, "scenes", sc["id"], "shotlist.json")
        if not os.path.exists(path):
            continue
        sl = load_json(path)
        ships = [a for a, v in sl["actors"].items() if v.get("shape") == "ship"]
        # "in the frame": each ship's centre inside the central 90 % (the edge strip does not count)
        rep = K.report(sl, fit=0.9) if "camera.both_in_frame" in p else None
        for i, sh in enumerate(sl["shots"]):
            name = sh.get("name", f"#{i + 1}")
            c = sh["camera"] if isinstance(sh["camera"], dict) else {}
            fr = c.get("frames") or []
            last = i == len(sl["shots"]) - 1
            if "camera.min_shot_s" in p and sh["end"] - sh["start"] < value(p, "camera.min_shot_s") - 1e-3 and not last:
                out.append({"rule": p["camera.min_shot_s"]["rule"], "scene": sc["id"], "shot": name,
                            "found": f"{sh['end'] - sh['start']:.2f} 秒"})
            if fr and "camera.moving" in p:
                size = max([float(sl["actors"][a].get("size", 20)) for a in ships] or [20])
                moved = math.dist(fr[0]["pos"], fr[-1]["pos"])
                if c.get("from") != "match" and moved < 0.5 * size:
                    out.append({"rule": p["camera.moving"]["rule"], "scene": sc["id"], "shot": name,
                                "found": f"カメラの移動 {moved:.1f}（艦の大きさ {size:g}）"})
            if fr and "camera.fixed_lens" in p:
                ls = [f["lens"] for f in fr]
                if max(ls) > min(ls) * 1.05:
                    out.append({"rule": p["camera.fixed_lens"]["rule"], "scene": sc["id"], "shot": name,
                                "found": f"焦点距離 {min(ls):.0f}〜{max(ls):.0f} mm"})
            if rep and len(ships) > 1:
                # the two ships of the exchange: the fire near this shot (escorts and bystanders may leave the frame)
                fire = sl.get("fire", [])
                near = [f for f in fire if sh["start"] - 1.0 <= f["t"] <= sh["end"] + 1.0] or \
                    sorted(fire, key=lambda f: abs(f["t"] - (sh["start"] + sh["end"]) / 2))[:1]
                pair = {x for f in near for x in (f["from"], f["to"]) if x in ships} or set(ships)
                worst = min(rep[i]["inside"].get(a, 0) for a in pair)
                if worst < 0.75:
                    out.append({"rule": p["camera.both_in_frame"]["rule"], "scene": sc["id"], "shot": name,
                                "found": f"画面内にいるコマ {worst:.0%}"})
    return out
