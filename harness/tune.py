"""The tuning companion: say what is wrong in your own words; the director turns it into a small patch of clip.json,
shows what will be redone (and what is kept), applies it, and keeps every step undoable.

Why: today a clip comes from a person's skill + a GPU, or from video AI that costs per try and is slow to steer.
Here a remark ("テロップ小さい", "S1の惑星もっと左") becomes a precise change to settings, and only the jobs whose
inputs changed are redone (run.fingerprints), so steering costs seconds, not a new generation.

  python -m harness tune runs/x "テロップをもっと大きく"        # ask the planner mount for a patch, apply, preview
  python -m harness tune runs/x --reply reply.txt              # manual mount: paste tune_request.md to an AI, save its answer
  python -m harness tune runs/x --undo                         # back to the previous clip.json
"""
import json
import os
import shutil

from .core import extract_json, load_json, save_json

REQUEST = """You are the director's assistant for an SF clip. The person said:

  "{remark}"

Change as little of clip.json as possible to answer that remark. Reply with one ```json block:
{{"say": "<one sentence to the person, in their language: what you changed>",
  "patch": [{{"op": "set" | "remove" | "append", "path": "<slash path, e.g. scenes/0/shotlist/actors/planet1/pos/0 or finish/0/text>", "value": <json>}}]}}

Rules: keep ids and timing of untouched scenes; finishing (telops, cut-ins, flash, shake...) goes in "finish";
the look goes in look.style_pack or look.*; motion and positions go in scenes/N/shotlist. Designs stay original.
{brief}
Current clip.json:
```json
{clip}
```
"""


def _walk(doc, parts):
    cur = doc
    for p in parts[:-1]:
        cur = cur[int(p)] if isinstance(cur, list) else cur.setdefault(p, {})
    return cur, parts[-1]


def apply_patch(clip, patch):
    doc = json.loads(json.dumps(clip))
    for op in patch:
        parts = [p for p in str(op["path"]).strip("/").split("/") if p != ""]
        parent, key = _walk(doc, parts)
        if isinstance(parent, list):
            key = int(key) if key != "-" else len(parent)
        if op["op"] == "set":
            if isinstance(parent, list) and key == len(parent):
                parent.append(op["value"])
            else:
                parent[key] = op["value"]
        elif op["op"] == "remove":
            del parent[key]
        elif op["op"] == "append":
            tgt = parent[key] if not isinstance(parent, list) else parent[key]
            tgt.append(op["value"])
        else:
            raise ValueError(f"unknown op {op['op']}")
    return doc


def request(run, remark):
    from .feedback import director_brief
    clip = load_json(os.path.join(run, "clip.json"))
    text = REQUEST.format(remark=remark.strip(), brief=director_brief() or "", clip=json.dumps(clip, ensure_ascii=False, indent=1))
    with open(os.path.join(run, "tune_request.md"), "w", encoding="utf-8") as f:
        f.write(text)
    return text


def preview(run, cfg_h):
    """Which jobs the next run will redo (inputs changed or not done) and which it keeps."""
    from .run import fingerprints
    jobs = {j["id"]: j for j in load_json(os.path.join(run, "jobs.json"))["jobs"]}
    sp = os.path.join(run, "run_state.json")
    st = load_json(sp)["jobs"] if os.path.exists(sp) else {}
    fp = fingerprints(run, jobs)
    redo = [i for i in jobs if st.get(i, {}).get("status") != "done" or st[i].get("fp", fp[i]) != fp[i]]
    return {"redo": redo, "keep": [i for i in jobs if i not in redo]}


def accept(run, reply, cfg_h, remark=""):
    from .decompose import decompose
    from .plan import validate_clip
    data = extract_json(reply)
    cp = os.path.join(run, "clip.json")
    clip = load_json(cp)
    new = apply_patch(clip, data.get("patch", []))
    problems = validate_clip(new)
    if problems:
        raise ValueError("the patch makes clip.json invalid: " + "; ".join(problems))
    hist = os.path.join(run, "history")
    os.makedirs(hist, exist_ok=True)
    n = len([f for f in os.listdir(hist) if f.startswith("clip.")]) + 1
    shutil.copy2(cp, os.path.join(hist, f"clip.{n:03d}.json"))
    save_json(cp, new)
    with open(os.path.join(hist, "log.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"n": n, "remark": remark, "say": data.get("say", ""), "patch": data.get("patch", [])}, ensure_ascii=False) + "\n")
    decompose(run, new, cfg_h)
    return {"say": data.get("say", ""), "patch": data.get("patch", []), **preview(run, cfg_h)}


def tune(run, remark, cfg_h, reply_text=None, fetch=None):
    from .feedback import record
    from .providers import pick
    if remark:
        record(remark, f"run:{os.path.basename(os.path.abspath(run))}")
    if reply_text is None:
        text = request(run, remark)
        prov = pick(cfg_h, "plan", cfg_h.get("planner"), fetch)
        reply_text = prov.complete(text, session=f"sfcp:{os.path.basename(os.path.abspath(run))}:tune") if prov else None
        if reply_text is None:
            return {"manual": os.path.join(run, "tune_request.md")}
    return accept(run, reply_text, cfg_h, remark)


def undo(run, cfg_h):
    from .decompose import decompose
    hist = os.path.join(run, "history")
    snaps = sorted(f for f in os.listdir(hist) if f.startswith("clip.")) if os.path.isdir(hist) else []
    if not snaps:
        raise RuntimeError("nothing to undo")
    src = os.path.join(hist, snaps[-1])
    shutil.copy2(src, os.path.join(run, "clip.json"))
    os.remove(src)
    decompose(run, load_json(os.path.join(run, "clip.json")), cfg_h)
    return preview(run, cfg_h)
