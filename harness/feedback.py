"""Critique memory: record every "this is bad" with what it was about, grow it into a small wiki of the person's
taste in the background, learn their shorthand, and hand the result to the director before every proposal.

Workspace files (harness.workspace.home()):
  feedback.jsonl      one structured record per remark: text, target, aspect, polarity, time
  glossary.json       the person's shorthand: phrase -> meaning (+ examples)
  wiki/index.md       taste pages, one per aspect (wiki/<aspect>.md), rebuilt by `update_wiki`
The wiki is rebuilt by rules (offline), or by an LLM mount (Gemini API / OpenClaw) when one is configured.
"""
import datetime
import json
import os
import re

from .core import load_json, save_json
from .workspace import home

# aspect -> words that point at it (Japanese and English; lower-cased match)
ASPECTS = {
    "theme": ["背景", "ダーク", "暗い", "明るい", "黒", "白", "dark", "light", "background"],
    "style_feel": ["ださ", "ダサ", "ゴミ", "先進", "クール", "かっこ", "今どき", "aiっぽ", "aiアプリ", "古い", "安っぽ", "洗練", "cool", "ugly", "cheap"],
    "layout": ["配置", "レイアウト", "余白", "並び", "狭い", "詰ま", "大き", "小さ", "layout", "spacing"],
    "typography": ["文字", "フォント", "字", "読みにく", "font", "type"],
    "color": ["色", "配色", "青", "赤", "黄", "color", "colour"],
    "camera": ["カメラ", "視点", "構図", "寄", "引", "アングル", "望遠", "広角", "camera", "angle", "framing"],
    "motion": ["動き", "速", "遅", "追", "旋回", "ワープ", "motion", "speed"],
    "mech_design": ["艦", "メカ", "形", "デザイン", "船体", "立ち絵", "ship", "hull", "mech"],
    "fx": ["爆発", "ビーム", "エフェクト", "光", "煙", "破片", "explosion", "beam", "fx"],
    "workflow": ["遅い", "手間", "面倒", "勝手", "確認", "待", "slow"],
}
NEG = ["ださ", "ダサ", "ゴミ", "嫌", "いや", "違う", "微妙", "だめ", "ダメ", "不可", "ない", "やめ", "悪い", "古い", "安っぽ", "ugly", "bad", "no "]
POS = ["いいね", "良い", "よい", "好き", "最高", "かっこいい", "クール", "それで", "ok", "おｋ", "good", "nice"]


def _p(name):
    return os.path.join(home(), name)


def classify(text):
    t = text.lower()
    aspects = [a for a, ws in ASPECTS.items() if any(w.lower() in t for w in ws)] or ["general"]
    neg = sum(w.lower() in t for w in NEG)
    pos = sum(w.lower() in t for w in POS)
    polarity = "negative" if neg > pos else "positive" if pos > neg else "neutral"
    return aspects, polarity


def record(text, target="", context=None):
    """Store one remark. target says what it was about (e.g. 'ui:explore', 'run:demo', 'node:n6', 'asset:ship_spec:x')."""
    aspects, pol = classify(text)
    rec = {"t": datetime.datetime.now().isoformat(timespec="seconds"), "text": text.strip(), "target": target,
           "aspects": aspects, "polarity": pol, "context": context or {}, "meaning": interpret(text)}
    os.makedirs(home(), exist_ok=True)
    with open(_p("feedback.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def records():
    p = _p("feedback.jsonl")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


# ---- the person's shorthand ---------------------------------------------------------------------------
def glossary():
    p = _p("glossary.json")
    return load_json(p) if os.path.exists(p) else {}


def teach(phrase, meaning, example=""):
    g = glossary()
    e = g.get(phrase, {"meaning": meaning, "examples": []})
    e["meaning"] = meaning
    if example and example not in e["examples"]:
        e["examples"] = (e["examples"] + [example])[-5:]
    g[phrase] = e
    save_json(_p("glossary.json"), g)
    return e


def interpret(text):
    """The shorthand phrases found in the text, with what this person means by them."""
    return {ph: e["meaning"] for ph, e in glossary().items() if ph and ph in text}


# ---- the wiki ------------------------------------------------------------------------------------------
ASPECT_TITLE = {"theme": "背景と明るさ", "style_feel": "全体の印象", "layout": "配置と余白", "typography": "文字", "color": "色",
                "camera": "カメラと構図", "motion": "動き", "mech_design": "メカのデザイン", "fx": "エフェクト",
                "workflow": "進め方", "general": "その他"}


def _rule_pages(recs):
    pages = {}
    for a in ASPECT_TITLE:
        rs = [r for r in recs if a in r["aspects"]]
        if not rs:
            continue
        neg = [r for r in rs if r["polarity"] == "negative"]
        pos = [r for r in rs if r["polarity"] == "positive"]
        lines = [f"# {ASPECT_TITLE[a]}", ""]
        if neg:
            lines += ["## 避けること（ダメ出し）"] + [f"- 「{r['text']}」（{r['target'] or '全般'}、{r['t'][:10]}）" for r in neg[-12:]] + [""]
        if pos:
            lines += ["## 好きなこと"] + [f"- 「{r['text']}」（{r['target'] or '全般'}）" for r in pos[-12:]] + [""]
        other = [r for r in rs if r["polarity"] == "neutral"]
        if other:
            lines += ["## そのほかの指示"] + [f"- 「{r['text']}」" for r in other[-8:]] + [""]
        pages[a] = "\n".join(lines)
    return pages


WIKI_REQUEST = """You maintain a short wiki of one person's taste for an SF clip tool. From the remarks below
(each with what it was about and whether it was a complaint), write one page per aspect in Japanese:
a few concrete rules ("明るい背景にする。暗い背景は使わない。") and, under them, the remarks that support each rule.
Newer remarks override older ones. Reply with ONE ```json block: {{"pages": {{"<aspect>": "<markdown page>", ...}}}}
Aspects: {aspects}

Remarks (oldest first):
{remarks}

The person's shorthand:
{glossary}
"""


def update_wiki(cfg_h=None, fetch=None):
    """Rebuild wiki/ from all remarks. Uses the configured LLM mount when there is one, else the rule pages."""
    recs = records()
    pages = _rule_pages(recs)
    how = "rules"
    if cfg_h and recs:
        from .providers import pick
        from .core import extract_json
        prov = pick(cfg_h, "plan", cfg_h.get("wiki_writer") or cfg_h.get("planner"), fetch=fetch)
        try:
            reply = prov.complete(WIKI_REQUEST.format(
                aspects=", ".join(ASPECT_TITLE), glossary=json.dumps(glossary(), ensure_ascii=False),
                remarks="\n".join(f"- [{r['polarity']}] ({', '.join(r['aspects'])}; {r['target']}) {r['text']}" for r in recs[-200:])),
                session="sfcp:wiki") if prov else None
            if reply:
                pages.update({k: v for k, v in extract_json(reply).get("pages", {}).items() if isinstance(v, str)})
                how = prov.name
        except Exception as e:  # the rule pages stand if the LLM is unreachable
            how = f"rules ({type(e).__name__})"
    from .taste import prefs, rules_text
    rt = rules_text(prefs(recs))
    if rt:  # the measurable rules the harness enforces (harness/taste.py), first in the index
        pages = {"rules": rt.replace("## ", "# "), **pages}
    d = _p("wiki")
    os.makedirs(d, exist_ok=True)
    for a, text in pages.items():
        with open(os.path.join(d, f"{re.sub(r'[^a-z_]', '', a) or 'general'}.md"), "w", encoding="utf-8") as f:
            f.write(text.rstrip() + "\n")
    index = ["# 好みの wiki", "", f"自動更新（{how}）。ダメ出し {sum(r['polarity'] == 'negative' for r in recs)} 件、全 {len(recs)} 件から。", ""]
    index += [f"- [{ASPECT_TITLE.get(a, '守る規則' if a == 'rules' else a)}]({a}.md)" for a in pages]
    with open(os.path.join(d, "index.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(index) + "\n")
    return {"pages": sorted(pages), "by": how, "remarks": len(recs)}


def director_brief(max_chars=2500):
    """What the director reads before proposing anything: the latest complaints per aspect, likes, shorthand."""
    recs = records()
    if not recs and not glossary():
        return ""
    out = ["## この人の好み（ダメ出しの記録から。同じダメ出しを繰り返させないこと）"]
    for a, title in ASPECT_TITLE.items():
        neg = [r["text"] for r in recs if a in r["aspects"] and r["polarity"] == "negative"][-4:]
        pos = [r["text"] for r in recs if a in r["aspects"] and r["polarity"] == "positive"][-3:]
        if neg or pos:
            out.append(f"- {title}: " + ("避ける「" + "」「".join(neg) + "」 " if neg else "") + ("好き「" + "」「".join(pos) + "」" if pos else ""))
    from .taste import prefs, rules_text
    rt = rules_text(prefs(recs))
    if rt:
        out.append(rt)
    g = glossary()
    if g:
        out.append("## この人の言い回し")
        out += [f"- 「{k}」= {v['meaning']}" for k, v in list(g.items())[:30]]
    text = "\n".join(out)
    return text[:max_chars]
