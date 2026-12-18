"""Mount points: every outside service is a provider with the same small interface, so it can be added,
swapped or removed in config without touching the stages.

Capabilities:
  plan    text in -> text out (planning, refinement variants)      gemini_api, gemini_web (manual), openclaw,
                                                                    openai_compat (any vendor or proxy), cli (nullclaw,
                                                                    opencode, gemini, codex, claude, qwen), web_via_agent
  image   prompt (+ guide image) -> image file                     nano_banana_api, nano_banana_web (manual)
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
import urllib.request

from . import keys


class Provider:
    kind = "base"
    caps = ()
    key = None  # name in harness.keys, if the service needs a key

    def __init__(self, name, opts, cfg_h, fetch=None):
        self.name, self.opts, self.cfg, self._fetch = name, opts, cfg_h, fetch

    def status(self):
        if self.key and not keys.get(self.key):
            return f"needs key '{self.key}' (python -m harness key set {self.key}, or env {keys.KEYS.get(self.key)})"
        return "ready"

    def post_json(self, url, body, headers, timeout=300):
        if self._fetch:
            return self._fetch(url, body, headers)
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)


class ManualText(Provider):
    """Person-in-the-loop: the request is shown to paste into a web app (Gemini in AI Studio); the reply comes back by paste."""
    kind, caps = "gemini_web", ("plan",)

    def complete(self, text, **_):
        return None  # None = "show the request, wait for a pasted reply"


class GeminiAPI(Provider):
    """Gemini API generateContent. The model id is required in config (models change; copy it from AI Studio)."""
    kind, caps, key = "gemini_api", ("plan",), "gemini"
    URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    def status(self):
        s = super().status()
        return s if s != "ready" else ("needs 'model' in its mount" if not self.opts.get("model") else "ready")

    def complete(self, text, **_):
        if self.status() != "ready":
            raise RuntimeError(f"mount '{self.name}': {self.status()}")
        data = self.post_json(self.URL.format(model=self.opts["model"]), {"contents": [{"role": "user", "parts": [{"text": text}]}]},
                              {"x-goog-api-key": keys.get(self.key)})
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts)


class NanoBananaAPI(GeminiAPI):
    """Image generation through the same generateContent endpoint with an image model (Nano Banana family)."""
    kind, caps = "nano_banana_api", ("image",)

    def generate_image(self, prompt, out_png, guide_png=None):
        if self.status() != "ready":
            raise RuntimeError(f"mount '{self.name}': {self.status()}")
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


class NanoBananaWeb(Provider):
    kind, caps = "nano_banana_web", ("image",)

    def generate_image(self, prompt, out_png, guide_png=None):
        return None  # the request file is written; the person renders in AI Studio Web and tools/aistudio_extract.py pulls it back


class OpenClaw(Provider):
    kind, caps, key = "openclaw", ("plan", "run"), "openclaw"

    def status(self):
        return "ready" if keys.get(self.key) else "no gateway token (fine if the gateway has auth off on loopback)"

    def complete(self, text, session=None, **_):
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
    kind, caps = "openai_compat", ("plan",)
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
    kind, caps = "colab", ("run",)

    def status(self):
        return "ready (Linux/macOS, or WSL on Windows; needs `colab` CLI signed in)"


BUILTIN = {c.kind: c for c in (ManualText, GeminiAPI, NanoBananaAPI, NanoBananaWeb, OpenClaw, OpenAICompat, CLIAgent, WebViaAgent,
                                Refs, Local, Colab)}
DEFAULT_MOUNTS = [{"name": "gemini-web", "provider": "gemini_web"}, {"name": "nano-banana-web", "provider": "nano_banana_web"},
                  {"name": "openclaw", "provider": "openclaw"}, {"name": "local", "provider": "local"},
                  {"name": "colab", "provider": "colab"}, {"name": "refs", "provider": "refs"}]


def load_class(spec):
    if spec in BUILTIN:
        return BUILTIN[spec]
    mod, _, cls = spec.partition(":")  # third-party plugin "package.module:Class"
    return getattr(importlib.import_module(mod), cls)


def mounts(cfg_h, fetch=None):
    out = {}
    listed = list(cfg_h.get("mounts") or DEFAULT_MOUNTS) + list(cfg_h.get("extra_mounts") or [])
    for m in listed:
        opts = {k: v for k, v in m.items() if k not in ("name", "provider")}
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
