"""Find reference models for a mech the user liked, with the license next to every result.

Sources:
  Poly Haven   3D models, all CC0 (public API, no key)                  -> usable in Blender as is
  Civitai      image-model checkpoints / LoRAs (public API, no key)     -> license flags shown; they run in a
               Stable Diffusion / Flux setup (e.g. on Colab), NOT inside Nano Banana, which takes no LoRA:
               for Nano Banana, use their sample images only as direction, and keep the design original
  Sketchfab, BlenderKit   search links only (their APIs need accounts/keys)
Network is used only when this runs; tests pass a fake fetch.
"""
import json
import urllib.parse
import urllib.request

UA = {"User-Agent": "sfcp-harness/0.1"}


def _get(url, timeout=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.load(r)


def civitai(query, fetch=_get, limit=8):
    q = urllib.parse.urlencode({"query": query, "limit": limit, "nsfw": "false", "sort": "Most Downloaded"})
    data = fetch(f"https://civitai.com/api/v1/models?{q}&types=LORA&types=Checkpoint")
    out = []
    for m in data.get("items", []):
        com = m.get("allowCommercialUse")
        com = ", ".join(com) if isinstance(com, list) else (com or "")
        imgs = [i.get("url") for v in m.get("modelVersions", [])[:1] for i in v.get("images", [])[:1]]
        out.append({"source": "civitai", "name": m.get("name"), "type": m.get("type"),
                    "url": f"https://civitai.com/models/{m.get('id')}", "thumb": imgs[0] if imgs else None,
                    "license": {"commercial": com or "none", "derivatives": bool(m.get("allowDerivatives")),
                                "credit_required": not m.get("allowNoCredit", False)},
                    "use": "SD/Flux (Colab) only; for Nano Banana use as direction, not as the design"})
    return out


def polyhaven(query, fetch=_get, limit=8):
    data = fetch("https://api.polyhaven.com/assets?type=models")
    words = [w for w in query.lower().split() if w]
    hits = []
    for aid, a in data.items():
        text = " ".join([aid, a.get("name", "")] + a.get("tags", []) + a.get("categories", [])).lower()
        score = sum(w in text for w in words)
        if score:
            hits.append((score, aid, a))
    hits.sort(key=lambda h: (-h[0], h[1]))
    return [{"source": "polyhaven", "name": a.get("name", aid), "type": "3D model", "url": f"https://polyhaven.com/a/{aid}",
             "thumb": f"https://cdn.polyhaven.com/asset_img/thumbs/{aid}.png?height=160",
             "license": {"commercial": "CC0", "derivatives": True, "credit_required": False},
             "use": "Blender part / kitbash source"} for _, aid, a in hits[:limit]]


def links(query):
    q = urllib.parse.quote(query)
    return [{"source": "sketchfab", "name": f"Sketchfab: {query}", "type": "search",
             "url": f"https://sketchfab.com/search?q={q}&type=models&features=downloadable", "thumb": None,
             "license": {"commercial": "check each model (CC-BY / CC0 filters on the page)"}, "use": "3D model"},
            {"source": "blenderkit", "name": f"BlenderKit: {query}", "type": "search",
             "url": f"https://www.blenderkit.com/asset-gallery?query={q}", "thumb": None,
             "license": {"commercial": "royalty-free / CC0 per asset"}, "use": "Blender add-on assets"}]


def search(query, fetch=_get):
    """All sources; a source that fails (offline, rate limit) is reported, not fatal."""
    res, errors = [], []
    for name, fn in (("polyhaven", polyhaven), ("civitai", civitai)):
        try:
            res += fn(query, fetch=fetch)
        except Exception as e:  # network/HTTP/JSON errors from an outside service
            errors.append(f"{name}: {type(e).__name__}: {e}")
    return res + links(query), errors
