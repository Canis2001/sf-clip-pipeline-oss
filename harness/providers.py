"""Mount points: every outside service is a provider with the same small interface, so it can be added,
swapped or removed in config without touching the stages.

Capabilities:
  plan    text in -> text out (planning, refinement variants)      gemini_api, gemini_web (manual), openclaw,
                                                                    openai_compat (any vendor or proxy), cli (nullclaw,
                                                                    opencode, gemini, codex, claude, qwen), web_via_agent
  image   prompt (+ guide image) -> image file                     nano_banana_api, nano_banana_web (manual)
  video   prompt (+ first frame) -> mp4                            gemini_video (Gemini Omni / Veo, the models behind
                                                                    Google Flow), flow_web (manual: make it in Flow)
  run     a harness job                                            local, colab, openclaw   (see executors.py)
  search  reference models with licenses                          refs

Config (sfcp.config.json -> harness.mounts), one entry per mounted provider:
  {"name": "gemini", "provider": "gemini_api", "model": "<model id from AI Studio>"}
  {"name": "director", "provider": "openclaw", "agent": "main"}
  {"name": "mine", "provider": "my_pkg.my_module:MyProvider", ...}     # third-party plugin, same interface
`harness.planner` / `harness.image` name the mount to use for that capability.
"""
import base64
import importlib
import json
import os
import urllib.error
import urllib.request

from . import grants, keys


class Provider:
    kind = "base"
    caps = ()
    key = None  # name in harness.keys, if the service needs a key
    grant = None  # service in harness.grants that must be allowed before a paid call

    def need_grant(self):
        if self.grant:
            grants.need(self.grant)

    def __init__(self, name, opts, cfg_h, fetch=None):
        self.name, self.opts, self.cfg, self._fetch = name, opts, cfg_h, fetch

    def status(self):
        if self.key and not keys.get(self.key):
            return f"needs key '{self.key}' (python -m harness key set {self.key}, or env {keys.KEYS.get(self.key)})"
        return "ready"

    def post_json(self, url, body, headers, timeout=None):
        if self._fetch:
            return self._fetch(url, body, headers)
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.opts.get("timeout_s", 300)) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            raise ServiceError.from_http(e, self.name) from None


class ServiceError(RuntimeError):
    """An HTTP error with the service's own reason kept (quota, billing, model not found...), never just "HTTP Error 429"."""

    HINTS = {429: "回数や量の上限です。無料枠では画像・動画の上限が0のモデルがあります（AI Studio で課金を有効にすると使えます）",
             403: "このキーでは使えません（権限・課金・地域）", 404: "モデル名が見つかりません（接続テストの一覧から選び直してください）",
             400: "送った内容が受け付けられませんでした", 401: "キーが正しくありません"}

    @classmethod
    def from_http(cls, e, mount=""):
        try:
            raw = e.read().decode("utf-8", "replace")
        except Exception:
            raw = ""
        msg = raw
        try:
            err = json.loads(raw).get("error", {})
            msg = err.get("message") or raw
            for d in err.get("details") or []:  # quota violations name the limit (e.g. free tier, limit 0)
                for v in d.get("violations") or []:
                    q = v.get("quotaId") or v.get("quotaMetric")
                    if q and q not in msg:
                        msg += f" [{q}]"
        except (ValueError, AttributeError):
            pass
        hint = cls.HINTS.get(e.code, "")
        return cls(f"{mount}: HTTP {e.code}" + (f"。{hint}" if hint else "") + (f"\n{msg.strip()[:900]}" if msg.strip() else ""))


class ManualText(Provider):
    """Person-in-the-loop: the request is shown to paste into a web app (Gemini in AI Studio); the reply comes back by paste."""
    kind, caps = "gemini_web", ("plan",)

    def complete(self, text, **_):
        return None  # None = "show the request, wait for a pasted reply"


class GeminiAPI(Provider):
    """Gemini API generateContent. The model id is required in config (models change; copy it from AI Studio,
    or pick it from the list on the app's 接続 page)."""
    kind, caps, key, grant = "gemini_api", ("plan",), "gemini", "plan"
    MODELS = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000"

    def list_models(self):
        """Model ids this key can use (free call). [(id, methods)]"""
        req = urllib.request.Request(self.MODELS, headers={"x-goog-api-key": keys.get(self.key) or ""})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
        return [(m["name"].split("/", 1)[-1], m.get("supportedGenerationMethods") or m.get("supportedActions") or [])
                for m in data.get("models", [])]
    URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    def status(self):
        s = super().status()
        return s if s != "ready" else ("needs 'model' in its mount" if not self.opts.get("model") else "ready")

    def complete(self, text, **_):
        if self.status() != "ready":
            raise RuntimeError(f"mount '{self.name}': {self.status()}")
        self.need_grant()
        data = self.post_json(self.URL.format(model=self.opts["model"]), {"contents": [{"role": "user", "parts": [{"text": text}]}]},
                              {"x-goog-api-key": keys.get(self.key)})
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts)


class NanoBananaAPI(GeminiAPI):
    """Image generation through the same generateContent endpoint with an image model (Nano Banana family)."""
    kind, caps, grant = "nano_banana_api", ("image",), "image"

    def generate_image(self, prompt, out_png, guide_png=None):
        if self.status() != "ready":
            raise RuntimeError(f"mount '{self.name}': {self.status()}")
        self.need_grant()
        parts = [{"text": prompt}]
        if guide_png:
            with open(guide_png, "rb") as f:
                parts.append({"inline_data": {"mime_type": "image/png", "data": base64.b64encode(f.read()).decode()}})
        data = self.post_json(self.URL.format(model=self.opts["model"]), {"contents": [{"role": "user", "parts": parts}]},
                              {"x-goog-api-key": keys.get(self.key)})
        for p in data["candidates"][0]["content"]["parts"]:
            blob = p.get("inline_data") or p.get("inlineData")
            if blob:
                os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
                with open(out_png, "wb") as f:
                    f.write(base64.b64decode(blob["data"]))
                return out_png
        raise RuntimeError("no image in the reply")


class GeminiVideo(GeminiAPI):
    """Video generation with the Gemini API key: the Google video models that Flow is built on.
    Default model gemini-omni-1.1-flash (Interactions API, synchronous). A model id starting with "veo-" uses the older
    predictLongRunning endpoint and is polled. Docs: https://ai.google.dev/gemini-api/docs/omni , .../docs/veo
      {"name": "video", "provider": "gemini_video", "model": "gemini-omni-1.1-flash", "resolution": "720p"}"""
    kind, caps, grant = "gemini_video", ("video",), "video"
    DEFAULT_MODEL = "gemini-omni-1.1-flash"
    BASE = "https://generativelanguage.googleapis.com/v1beta"

    def model(self):
        return self.opts.get("model") or self.DEFAULT_MODEL

    def status(self):
        return Provider.status(self)

    def _get(self, url, timeout=600):
        req = urllib.request.Request(url, headers={"x-goog-api-key": keys.get(self.key)})
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            raise ServiceError.from_http(e, self.name) from None

    def _save(self, blob, out_mp4):
        os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
        with open(out_mp4, "wb") as f:
            f.write(blob)
        return out_mp4

    def generate_video(self, prompt, out_mp4, image_png=None, aspect="16:9", resolution=None, poll_s=10, timeout_s=1800):
        if self.status() != "ready":
            raise RuntimeError(f"mount '{self.name}': {self.status()}")
        self.need_grant()
        import time
        res = resolution or self.opts.get("resolution", "720p")
        img = None
        if image_png:
            with open(image_png, "rb") as f:
                img = base64.b64encode(f.read()).decode()
        hdr = {"x-goog-api-key": keys.get(self.key)}
        if self.model().startswith("veo-"):
            inst = {"prompt": prompt}
            if img:
                inst["image"] = {"bytesBase64Encoded": img, "mimeType": "image/png"}
            op = self.post_json(f"{self.BASE}/models/{self.model()}:predictLongRunning",
                                {"instances": [inst], "parameters": {"aspectRatio": aspect, "resolution": res}}, hdr)
            t0 = time.time()
            while not op.get("done"):
                if time.time() - t0 > timeout_s:
                    raise TimeoutError(f"video not ready after {timeout_s}s ({op.get('name')})")
                time.sleep(poll_s)
                with self._get(f"{self.BASE}/{op['name']}", 60) as r:
                    op = json.load(r)
            if op.get("error"):
                raise RuntimeError(f"video failed: {op['error']}")
            uri = op["response"]["generateVideoResponse"]["generatedSamples"][0]["video"]["uri"]
            with self._get(uri) as r:
                return self._save(r.read(), out_mp4)
        parts = [{"type": "text", "text": prompt}]
        if img:
            parts.append({"type": "image", "data": img, "mime_type": "image/png"})
        body = {"model": self.model(), "input": parts if img else prompt,
                "response_format": {"type": "video", "aspect_ratio": aspect, "resolution": res, "delivery": "uri"}}
        data = self.post_json(f"{self.BASE}/interactions", body, hdr, timeout=timeout_s)
        for step in data.get("steps", []):
            for c in step.get("content") or []:
                if c.get("type") != "video":
                    continue
                if c.get("data"):
                    return self._save(base64.b64decode(c["data"]), out_mp4)
                if c.get("uri"):
                    fid = c["uri"].rstrip("/").split("/files/")[-1]
                    t0 = time.time()
                    while True:  # a file URI becomes downloadable once ACTIVE
                        with self._get(f"{self.BASE}/files/{fid}", 60) as r:
                            st = json.load(r).get("state", "ACTIVE")
                        if st == "ACTIVE":
                            break
                        if st == "FAILED" or time.time() - t0 > timeout_s:
                            raise RuntimeError(f"video file {fid}: {st}")
                        time.sleep(poll_s)
                    with self._get(f"{self.BASE}/files/{fid}:download?alt=media") as r:
                        return self._save(r.read(), out_mp4)
        raise RuntimeError("no video in the reply: " + json.dumps(data)[:400])


class FlowWeb(Provider):
    """Make the shot in Google Flow (labs.google) in the person's own browser: free with their plan's credits, no API.
    Flow has no public API, so the harness opens it with the prompt ready and picks the downloaded mp4 up itself
    (harness/webhandoff.py)."""
    kind, caps = "flow_web", ("video",)
    web = "video"

    def status(self):
        return "ready (free: opens Flow, picks the downloaded mp4 up)"

    def generate_video(self, prompt, out_mp4, image_png=None, **_):
        from .webhandoff import request
        request("video", prompt, out_mp4, image_png)
        return None  # None = made by the person on the web; the app waits for the file


class NanoBananaWeb(Provider):
    """Nano Banana in AI Studio on the web (free): the harness opens it with the prompt ready and picks the image up from
    Downloads or from the AI Studio folder Google Drive syncs (harness/webhandoff.py). No key, no billing."""
    kind, caps = "nano_banana_web", ("image",)
    web = "image"

    def status(self):
        return "ready (free: opens AI Studio, picks the image up)"

    def generate_image(self, prompt, out_png, guide_png=None):
        from .webhandoff import request
        request("image", prompt, out_png, guide_png)
        return None


class OpenClaw(Provider):
    kind, caps, key, grant = "openclaw", ("plan", "run"), "openclaw", "openclaw"

    def status(self):
        return "ready" if keys.get(self.key) else "no gateway token (fine if the gateway has auth off on loopback)"

    def complete(self, text, session=None, **_):
        self.need_grant()
        from .executors import OpenClawClient
        c = dict(self.cfg["openclaw"], **{k: v for k, v in self.opts.items() if k in ("url", "agent", "timeout_s", "allow_remote")})
        return OpenClawClient(c).chat(text, agent=self.opts.get("agent") or c.get("director_agent"), session=session)


class OpenAICompat(Provider):
    """Any OpenAI-compatible Chat Completions endpoint: a proxy/gateway (LiteLLM, OpenRouter, OpenClaw, NullClaw...)
    or a vendor's compatible mode. One mount per endpoint; switch models and vendors in config only.
      {"name": "qwen", "provider": "openai_compat", "preset": "dashscope_intl", "model": "<model>", "key_env": "DASHSCOPE_API_KEY"}
      {"name": "proxy", "provider": "openai_compat", "base_url": "http://127.0.0.1:4000/v1", "model": "<model>", "key_env": "PROXY_KEY"}
    A plan with its own endpoint (for example a token or coding plan) takes base_url from that plan's docs or from the
    tool already set up for it (opencode keeps it in its config)."""
    kind, caps, grant = "openai_compat", ("plan",), "plan"
    PRESETS = {  # documented OpenAI-compatible base URLs
        "openai": "https://api.openai.com/v1",
        "openrouter": "https://openrouter.ai/api/v1",
        "anthropic": "https://api.anthropic.com/v1",
        "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
        "dashscope_intl": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        "dashscope_cn": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "deepseek": "https://api.deepseek.com/v1",
        "ollama": "http://127.0.0.1:11434/v1",
        "litellm": "http://127.0.0.1:4000/v1",
    }

    def base(self):
        return (os.environ.get(self.opts["base_url_env"]) if self.opts.get("base_url_env") else None) \
            or self.opts.get("base_url") or self.PRESETS.get(self.opts.get("preset", ""), "")

    def status(self):
        if not self.base():
            return "needs base_url or preset"
        if not self.opts.get("model"):
            return "needs 'model'"
        if self.opts.get("key_env") and not os.environ.get(self.opts["key_env"]) and not keys.get(self.name):
            return f"needs key (env {self.opts['key_env']} or `python -m harness key set {self.name}`)"
        return "ready"

    def complete(self, text, **_):
        if self.status() != "ready":
            raise RuntimeError(f"mount '{self.name}': {self.status()}")
        self.need_grant()
        k = (os.environ.get(self.opts["key_env"]) if self.opts.get("key_env") else None) or keys.get(self.name)
        hdr = {"Authorization": f"Bearer {k}"} if k else {}
        body = {"model": self.opts["model"], "messages": [{"role": "user", "content": text}]}
        data = self.post_json(self.base().rstrip("/") + "/chat/completions", body, hdr)
        return data["choices"][0]["message"]["content"]


class CLIAgent(Provider):
    """An AI CLI already installed and signed in on this machine, run once per request (no key handling here):
      {"name": "opencode", "provider": "cli", "preset": "opencode"}       # uses opencode's own provider setup
      {"name": "mine", "provider": "cli", "command": ["mytool", "ask", "{prompt}"]}
    The prompt goes in as an argument ({prompt}) or, with "stdin": true, on standard input.

    Coding CLIs answer as a developer assistant for the folder they run in. So by default the request is prefixed
    with a role for preset CLIs ("role": your own text, or "" for none) and the CLI runs in an empty scratch folder ("cwd" to
    override). "agent": "<name>" adds --agent <name> for CLIs that have named agents (opencode)."""
    kind, caps = "cli", ("plan",)
    ROLE = ("You are the planning assistant of a video-production harness, not a coding assistant. Do not read, "
            "write or run anything in any folder and do not use tools. Answer only with the text the request asks "
            "for, in the requested format.\n\n")
    AGENT_FLAG = {"opencode": "--agent"}
    PRESETS = {
        "nullclaw": ["nullclaw", "agent", "-m", "{prompt}"],
        "opencode": ["opencode", "run", "{prompt}"],
        "gemini": ["gemini", "-p", "{prompt}"],
        "codex": ["codex", "exec", "{prompt}"],
        "claude": ["claude", "-p", "{prompt}"],
        "qwen": ["qwen", "-p", "{prompt}"],
    }

    def argv(self):
        return list(self.opts.get("command") or self.PRESETS.get(self.opts.get("preset", ""), []))

    def status(self):
        import shutil
        a = self.argv()
        if not a:
            return "needs 'preset' or 'command'"
        return "ready" if shutil.which(a[0]) else f"`{a[0]}` not found on PATH"

    def complete(self, text, **_):
        import subprocess
        import tempfile
        a = self.argv()
        if self.opts.get("agent") and self.opts.get("preset") in self.AGENT_FLAG:
            a = a[:-1] + [self.AGENT_FLAG[self.opts["preset"]], self.opts["agent"]] + a[-1:]
        text = self.opts.get("role", self.ROLE if self.opts.get("preset") else "") + text  # presets are coding CLIs
        stdin = self.opts.get("stdin", False)
        argv = [x.replace("{prompt}", text) for x in a] if not stdin else a
        with tempfile.TemporaryDirectory(prefix="sfcp_cli_") as scratch:
            r = subprocess.run(argv, input=text if stdin else None, capture_output=True, text=True, encoding="utf-8",
                               timeout=self.opts.get("timeout_s", 900), cwd=self.opts.get("cwd") or scratch)
        if r.returncode:
            raise RuntimeError(f"{a[0]} exited {r.returncode}: {(r.stderr or r.stdout)[-400:]}")
        return r.stdout


class WebViaAgent(Provider):
    """Background use of a web app (AI Studio, Nano Banana web, ...) by an agent that has a browser tool (OpenClaw,
    NullClaw). Prefer an official API or CLI mount when one exists: automated use of a web UI may be restricted by
    that service's terms, so this is opt-in and the person stays responsible for the account it runs under.
      {"name": "aistudio-web", "provider": "web_via_agent", "agent_mount": "openclaw", "site": "https://aistudio.google.com"}"""
    kind, caps = "web_via_agent", ("plan",)

    def status(self):
        return "ready (opt-in; check the site's terms)" if self.opts.get("agent_mount") and self.opts.get("site") else "needs agent_mount and site"

    def complete(self, text, **kw):
        agent = mounts(self.cfg, self._fetch)[self.opts["agent_mount"]]
        task = (f"Use your browser, signed in as the user, to open {self.opts['site']}. Paste the request below into a new chat, "
                f"wait for the full answer, and reply with that answer only, unchanged.\n\n---\n{text}")
        return agent.complete(task, **kw)


class Refs(Provider):
    kind, caps = "refs", ("search",)

    def search(self, query):
        from . import refs
        return refs.search(query)


class Local(Provider):
    kind, caps = "local", ("run",)


class Colab(Provider):
    kind, caps, grant = "colab", ("run",), "colab"

    def status(self):
        from .runtimes import colab_argv
        if colab_argv() is None:
            return "colab CLI not found (pip install google-colab-cli; on Windows inside WSL)"
        if not grants.allowed("colab"):
            return "not allowed yet (app 接続, or `python -m harness grant colab on`)"
        return "ready (CLI found; sign-in is checked by the app's 接続テスト)"


class Hunyuan3DColabMesh(Provider):
    """Primary zero-API-fee Image-to-3D mesh generator running directly on Colab GPU."""
    kind, caps, grant = "hunyuan3d_colab", ("mesh",), "colab"

    def status(self):
        from .runtimes import colab_argv
        if colab_argv() is None:
            return "colab CLI not found (install google-colab-cli in WSL for Colab GPU mesh generation)"
        if not grants.allowed("colab"):
            return "not allowed yet (`python -m harness grant colab on`)"
        return "ready (runs Hunyuan3D-2 on Colab GPU with HF cache reuse)"


class TripoMesh(Provider):
    kind, caps, key = "tripo_mesh", ("mesh",), "tripo"


class VarcoMesh(Provider):
    kind, caps, key = "varco_mesh", ("mesh",), "varco"

    def status(self):
        s = super().status()
        if s != "ready":
            return s
        return "ready" if os.environ.get("VARCO_API_BASE_URL", "").strip() else "needs env VARCO_API_BASE_URL"


class MockMesh(Provider):
    kind, caps = "mock_mesh", ("mesh",)


BUILTIN = {c.kind: c for c in (ManualText, GeminiAPI, NanoBananaAPI, NanoBananaWeb, GeminiVideo, FlowWeb, OpenClaw, OpenAICompat, CLIAgent, WebViaAgent,
                                Refs, Local, Colab, Hunyuan3DColabMesh, TripoMesh, VarcoMesh, MockMesh)}
DEFAULT_MOUNTS = [{"name": "gemini-web", "provider": "gemini_web"}, {"name": "nano-banana-web", "provider": "nano_banana_web"},
                  {"name": "openclaw", "provider": "openclaw"}, {"name": "local", "provider": "local"},
                  {"name": "colab", "provider": "colab"}, {"name": "hunyuan3d-colab", "provider": "hunyuan3d_colab"},
                  {"name": "refs", "provider": "refs"},
                  {"name": "flow-web", "provider": "flow_web"}, {"name": "video", "provider": "gemini_video"}]
# Free routes come first: a capability without a chosen mount goes to the web app (AI Studio, Flow), not the paid API.


def settings():
    """Per-person settings the app writes (SFCP_HOME/settings.json): extra mounts and model choices. Not secrets."""
    try:
        with open(os.path.join(grants.home(), "settings.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_settings(d):
    p = os.path.join(grants.home(), "settings.json")
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)


def load_class(spec):
    if spec in BUILTIN:
        return BUILTIN[spec]
    mod, _, cls = spec.partition(":")  # third-party plugin "package.module:Class"
    return getattr(importlib.import_module(mod), cls)


def mounts(cfg_h, fetch=None):
    out = {}
    st = settings()
    listed = list(cfg_h.get("mounts") or DEFAULT_MOUNTS) + list(cfg_h.get("extra_mounts") or []) + list(st.get("mounts") or [])
    for m in listed:
        opts = {k: v for k, v in m.items() if k not in ("name", "provider")}
        opts.update((st.get("mount_opts") or {}).get(m["name"], {}))  # e.g. the model picked in the app
        out[m["name"]] = load_class(m["provider"])(m["name"], opts, cfg_h, fetch=fetch)
    return out


def pick(cfg_h, cap, name=None, fetch=None):
    """The mount for a capability: the named one, else the first mounted one that has it."""
    ms = mounts(cfg_h, fetch)
    if name and name in ms:
        return ms[name]
    if name in ("manual", None) and cap == "plan":
        name = None
    for m in ms.values():
        if cap in m.caps and (name is None or m.kind == name):
            return m
    return next((m for m in ms.values() if cap in m.caps), None)


def table(cfg_h):
    return [{"name": n, "provider": m.kind, "can": list(m.caps), "status": m.status()} for n, m in mounts(cfg_h).items()]
