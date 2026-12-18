"""Per-user workspace: the asset library that grows with every clip, and the taste profile learned from picks.

Location: SFCP_HOME, else ~/.sfcp (outside the repo, so nothing personal is ever committed).
  library/library.json   one entry per asset: id, kind, name, tags, files, source run, uses, liked
  library/<kind>/<id>/   the asset's files (ship spec, shot list, effect clip, look, ...)
  profile.json           what this person tends to pick: refinement kinds, answers, liked mech notes
No secrets live here; keys come from harness.secrets.
"""
import datetime
import json
import os
import re
import shutil

from .core import load_json, save_json, slug

KINDS = {"ship_spec", "shotlist", "fx_clip", "look", "style_pack", "storyboard", "render", "reference"}


def home():
    return os.environ.get("SFCP_HOME") or os.path.join(os.path.expanduser("~"), ".sfcp")


def _lib_dir():
    return os.path.join(home(), "library")


def _index_path():
    return os.path.join(_lib_dir(), "library.json")


def library():
    p = _index_path()
    return load_json(p) if os.path.exists(p) else {"version": 1, "items": {}}


def _save_lib(lib):
    save_json(_index_path(), lib)


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def add(kind, name, files=None, tags=(), data=None, source="", note=""):
    """Copy files (or write data as JSON) into the library. Same kind+name replaces the older version."""
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {sorted(KINDS)}")
    lib = library()
    aid = f"{kind}:{slug(name)}"
    d = os.path.join(_lib_dir(), kind, slug(name))
    os.makedirs(d, exist_ok=True)
    stored = []
    for f in files or []:
        dst = os.path.join(d, os.path.basename(f))
        if os.path.abspath(f) != os.path.abspath(dst):
            shutil.copy2(f, dst)
        stored.append(os.path.relpath(dst, _lib_dir()).replace("\\", "/"))
    if data is not None:
        dst = os.path.join(d, "data.json")
        save_json(dst, data)
        stored.append(os.path.relpath(dst, _lib_dir()).replace("\\", "/"))
    old = lib["items"].get(aid, {})
    lib["items"][aid] = {"id": aid, "kind": kind, "name": name, "tags": sorted(set(tags) | set(old.get("tags", []))),
                         "files": stored or old.get("files", []), "source": source or old.get("source", ""), "note": note or old.get("note", ""),
                         "created": old.get("created", _now()), "updated": _now(), "uses": old.get("uses", 0), "liked": old.get("liked", 0)}
    _save_lib(lib)
    return lib["items"][aid]


def search(query="", kind=None, limit=20):
    """Words match name, tags and note; liked and often-used assets rank first."""
    words = [w for w in re.split(r"\s+", query.lower()) if w]
    out = []
    for it in library()["items"].values():
        if kind and it["kind"] != kind:
            continue
        text = " ".join([it["name"], it.get("note", "")] + it["tags"]).lower()
        hit = sum(w in text for w in words) if words else 1
        if hit:
            out.append((hit, it.get("liked", 0), it.get("uses", 0), it))
    out.sort(key=lambda x: (-x[0], -x[1], -x[2], x[3]["id"]))
    return [x[3] for x in out[:limit]]


def path_of(item, i=0):
    return os.path.join(_lib_dir(), item["files"][i])


def mark_used(aid, liked=False):
    lib = library()
    if aid in lib["items"]:
        lib["items"][aid]["uses"] += 1
        lib["items"][aid]["liked"] += int(liked)
        _save_lib(lib)


def harvest(run):
    """After a clip: keep what can be reused next time (ship specs, the decided shot lists, effect clips, likes)."""
    added = []
    clip_p = os.path.join(run, "clip.json")
    if os.path.exists(clip_p):
        clip = load_json(clip_p)
        name = clip.get("title") or os.path.basename(os.path.abspath(run))
        for sc in clip.get("scenes", []):
            tags = ["scene"] + sc.get("fx", []) + [r for r in sc.get("roles", {}).values()]
            added.append(add("shotlist", f"{name} {sc['id']}", data=sc["shotlist"], tags=tags, source=run, note=sc.get("summary", "")))
        for actor, a in clip.get("assets", {}).items():
            spec = a.get("spec")
            for base in (run, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))):
                p = os.path.join(base, spec) if spec else None
                if p and os.path.exists(p):
                    added.append(add("ship_spec", a.get("as", actor), files=[p], tags=["ship", actor], source=run))
                    break
    fx_dir = os.path.join(run, "assets", "fx")
    if os.path.isdir(fx_dir):
        for f in sorted(os.listdir(fx_dir)):
            if f.endswith(".mp4"):
                added.append(add("fx_clip", os.path.splitext(f)[0], files=[os.path.join(fx_dir, f)], tags=["fx", os.path.splitext(f)[0]], source=run))
    ex = os.path.join(run, "explore.json")
    if os.path.exists(ex):
        st = load_json(ex)
        for lk in st.get("likes", []):
            if lk.get("note"):
                added.append(add("reference", f"liked {lk['actor']} {lk['note'][:30]}", data=lk, tags=["liked", lk["actor"]], source=run, note=lk["note"]))
        learn_from_explore(st)
    sb = os.path.join(run, "storyboard.svg")
    if os.path.exists(sb):
        added.append(add("storyboard", os.path.basename(os.path.abspath(run)), files=[sb], tags=["storyboard"], source=run))
    return added


# ---- taste profile ------------------------------------------------------------------------------------
def _profile_path():
    return os.path.join(home(), "profile.json")


def profile():
    p = _profile_path()
    return load_json(p) if os.path.exists(p) else {"version": 1, "picked_kinds": {}, "answers": {}, "liked_notes": [], "runs": 0}


def learn_from_explore(st):
    """Count which kinds of change this person keeps choosing, their usual answers, and what mechs they liked."""
    pr = profile()
    for nid in st.get("picked", []):
        n = st["nodes"].get(nid, {})
        if n.get("source") == "auto":
            pr["picked_kinds"][n["label"]] = pr["picked_kinds"].get(n["label"], 0) + 1
    for q, a in st.get("answers", {}).items():
        pr["answers"].setdefault(q, {})
        pr["answers"][q][a] = pr["answers"][q].get(a, 0) + 1
    for lk in st.get("likes", []):
        if lk.get("note") and lk["note"] not in pr["liked_notes"]:
            pr["liked_notes"].append(lk["note"])
    pr["liked_notes"] = pr["liked_notes"][-50:]
    pr["runs"] += 1
    save_json(_profile_path(), pr)
    return pr


def preferred_answers():
    """Most frequent answer per question (used to pre-select in the explorer)."""
    return {q: max(c, key=c.get) for q, c in profile().get("answers", {}).items() if c}


def rank_mutations(labels):
    """Order refinement kinds by how often this person picked them; unknown kinds keep their order after."""
    pk = profile().get("picked_kinds", {})
    return sorted(labels, key=lambda l: -pk.get(l, 0))


def summary():
    lib = library()["items"]
    kinds = {}
    for it in lib.values():
        kinds[it["kind"]] = kinds.get(it["kind"], 0) + 1
    pr = profile()
    top = sorted(pr["picked_kinds"].items(), key=lambda x: -x[1])[:3]
    return {"home": home(), "assets": kinds, "favorite_changes": [k for k, _ in top], "liked_notes": pr["liked_notes"][-5:],
            "usual_answers": preferred_answers()}


def dumps():
    return json.dumps(summary(), ensure_ascii=False, indent=1)
