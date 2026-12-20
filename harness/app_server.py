"""The harness as one local app: python -m harness app [--runs runs] [--port 8770]   (listens on 127.0.0.1 only)

Pages (harness/app_ui.html):
  接続        API keys (saved to the OS keychain, never to the repo), connection tests, and the permission switch per
              service: nothing that spends money or GPU time is called until the person turns that service on.
  制作        runs: start one (the explore page), then decompose -> rough -> lock -> style -> result, each a button.
              Also a "try" box that sends one prompt to text / image / video (Gemini Omni or Flow by hand).
  ランタイム   Colab GPU sessions the harness started, live ones, and "release all".
Long steps run as background tasks (a subprocess of `python -m harness ...`); the page polls their log.
"""
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import grants, keys, runtimes
from .core import REPO, load_config, load_json

UI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_ui.html")
NAME_OK = re.compile(r"^[\w\-.@]{1,64}$")

# What the 接続 page shows: one card per outside service.
CARDS = [
    {"id": "web", "name": "画像と動画（Web・無料）", "grant": [],
     "what": "画像は AI Studio、動画は Flow を、いつものブラウザで開いて作ります。プロンプトはコピー済みで渡し、できたファイルは"
             "ダウンロードフォルダ（AI Studio はドライブ同期フォルダも）から自動で取り込みます。キーも課金も要りません。",
     "get_key": "https://aistudio.google.com/prompts/new_chat"},
    {"id": "openclaw", "name": "OpenClaw（Gemini Ultra の利用枠）", "key": "openclaw", "grant": ["openclaw"],
     "what": "計画や分解の文章は、OpenClaw が Google AI Ultra のサインインで使っている Gemini に頼みます。API キーの課金は使いません。"
             "PC のゲートウェイ（127.0.0.1:18789）につなぎます。トークンは任意です。", "get_key": "", "optional": True},
    {"id": "colab", "name": "Google Colab（GPU）", "grant": ["colab"],
     "what": "L4 などの GPU で描画・AI拡大。colab CLI に Google でサインインすると使えます（Windows は WSL の中）。",
     "get_key": "https://github.com/googlecolab/google-colab-cli"},
    {"id": "gemini", "name": "Gemini API キー（任意・課金）", "key": "gemini", "grant": ["plan", "image", "video"],
     "what": "なくても動きます。API で画像・動画を作りたいときだけ使います。無料枠のキーでは画像・動画の上限が0のモデルがあります。",
     "get_key": "https://aistudio.google.com/apikey", "optional": True},
]


def recommend_text(ids):
    """The text model to suggest: the stable "-latest" flash alias first (on the PC, 2026-12-20, gemini-flash-latest answered
    while a newer preview id timed out), then a plain flash, then anything."""
    for want in ("gemini-flash-latest", "gemini-flash-lite-latest"):
        if want in ids:
            return want
    plain = [m for m in ids if "flash" in m and not any(w in m for w in ("lite", "preview", "exp", "thinking"))]
    return (plain or ids or [""])[-1]


class Tasks:
    """Background subprocesses with a log file each; the page polls /api/tasks."""

    def __init__(self, logdir, config=None):
        self.logdir, self.items, self.lock, self.config = logdir, {}, threading.Lock(), config
        os.makedirs(logdir, exist_ok=True)

    def start(self, label, argv=None, fn=None):
        tid = time.strftime("%H%M%S") + f"-{len(self.items)}"
        logf = os.path.join(self.logdir, f"{tid}.log")
        rec = {"id": tid, "label": label, "state": "running", "log": logf, "t0": time.time(), "result": None}
        with self.lock:
            self.items[tid] = rec

        def work():
            try:
                if argv:
                    env = dict(os.environ, PYTHONIOENCODING="utf-8", **({"SFCP_CONFIG": self.config} if self.config else {}))
                    with open(logf, "w", encoding="utf-8") as f:
                        rc = subprocess.run(argv, stdout=f, stderr=subprocess.STDOUT, cwd=REPO, env=env,
                                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode
                    rec["state"] = "done" if rc == 0 else f"failed (exit {rc})"
                else:
                    rec["result"] = fn()
                    with open(logf, "w", encoding="utf-8") as f:
                        f.write(json.dumps(rec["result"], ensure_ascii=False, indent=1))
                    rec["state"] = "done"
            except Exception as e:  # the page shows why
                with open(logf, "a", encoding="utf-8") as f:
                    f.write(f"\n{type(e).__name__}: {e}\n")
                rec["state"] = f"failed: {type(e).__name__}: {e}"[:300]
        threading.Thread(target=work, daemon=True).start()
        return rec

    def list(self):
        out = []
        for r in sorted(self.items.values(), key=lambda r: -r["t0"])[:20]:
            try:
                with open(r["log"], encoding="utf-8", errors="replace") as f:
                    tail = f.read()[-1500:]
            except OSError:
                tail = ""
            out.append({k: r[k] for k in ("id", "label", "state", "result")} | {"tail": tail, "secs": int(time.time() - r["t0"]),
                                                                                 "handoff": r.get("handoff")})
        return out


def run_stage(run):
    """Where a run is in the pipeline, from the files it has."""
    j = lambda *p: os.path.exists(os.path.join(run, *p))
    final = None
    if j("comp_recipe.json"):
        try:
            f = os.path.join(run, load_json(os.path.join(run, "comp_recipe.json"))["edit"]["final"])
            final = f if os.path.exists(f) else None
        except (KeyError, ValueError, OSError):
            pass
    done = failed = total = 0
    if j("jobs.json"):
        total = len(load_json(os.path.join(run, "jobs.json"))["jobs"])
        if j("run_state.json"):
            for s in load_json(os.path.join(run, "run_state.json"))["jobs"].values():
                done += s.get("status") == "done"
                failed += s.get("status") == "failed"
    stage = ("finished" if final else "locked" if j("rough_lock.json") else "decomposed" if total
             else "clip" if j("clip.json") else "explore" if j("explore.json") else "new")
    return {"name": os.path.basename(run), "stage": stage, "jobs": total, "done": done, "failed": failed, "final": final}


def make_handler(app):
    class H(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            b = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b)

        def log_message(self, *a):
            pass

        def _local_only(self):
            # a page on another site must not drive this app: same-origin requests only
            origin = self.headers.get("Origin")
            host = self.headers.get("Host", "")
            return (not origin or origin.split("//", 1)[-1] == host) and host.split(":")[0] in ("127.0.0.1", "localhost")

        def do_GET(self):
            path, _, qs = self.path.partition("?")
            if not self._local_only():
                return self._send(403, {"error": "local only"})
            if path in ("/", "/index.html"):
                return self._send(200, open(UI, "rb").read(), "text/html; charset=utf-8")
            if path == "/api/overview":
                return self._send(200, app.overview())
            if path == "/api/tasks":
                return self._send(200, app.tasks.list())
            if path == "/file":  # previews of outputs, only from inside the runs folder
                from urllib.parse import parse_qs
                p = os.path.realpath(parse_qs(qs).get("p", [""])[0])
                root = os.path.realpath(app.runs)
                if not p.startswith(root + os.sep) or not os.path.isfile(p):
                    return self._send(404, {"error": "not found"})
                ext = os.path.splitext(p)[1].lower()
                ctype = {".png": "image/png", ".jpg": "image/jpeg", ".mp4": "video/mp4", ".md": "text/plain; charset=utf-8",
                         ".json": "application/json", ".svg": "image/svg+xml"}.get(ext, "application/octet-stream")
                with open(p, "rb") as f:
                    return self._send(200, f.read(), ctype)
            return self._send(404, {"error": "not found"})

        def do_POST(self):
            if not self._local_only():
                return self._send(403, {"error": "local only"})
            try:
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n) or b"{}")
                return self._send(200, app.route(self.path, body))
            except Exception as e:  # shown in the page instead of a dead button
                return self._send(400, {"error": f"{type(e).__name__}: {e}"})
    return H


class App:
    def __init__(self, runs, config=None):
        self.runs = os.path.abspath(runs)
        os.makedirs(self.runs, exist_ok=True)
        self.config = config
        self.tasks = Tasks(os.path.join(grants.home(), "app_logs"), config)
        self.explorers = {}  # run -> url

    def cfg(self):
        return load_config(self.config)

    # ---------- read ----------
    def overview(self):
        from .providers import settings, table
        tools, h = self.cfg()
        cards = []
        for c in CARDS:
            k = c.get("key")
            cards.append({**c, "key_where": keys.where(k) if k else None,
                          "grants": [g for g in grants.table() if g["service"] in c["grant"]]})
        runs = [run_stage(os.path.join(self.runs, d)) for d in sorted(os.listdir(self.runs))
                if os.path.isdir(os.path.join(self.runs, d)) and not d.startswith("_")]
        return {"cards": cards, "mounts": table(h), "settings": settings(), "planner": h.get("planner"),
                "runs": runs, "runs_dir": self.runs, "open_runtimes": runtimes.open_sessions(),
                "runtime_history": runtimes.history(30)[::-1], "colab_gpu": h.get("colab", {}).get("gpu", "L4"),
                "colab_session": tools.get("colab_session", "cgi")}

    # ---------- write ----------
    def route(self, path, b):
        if path == "/api/key":
            if b.get("name") not in ("gemini", "openclaw") and not NAME_OK.match(b.get("name", "")):
                raise ValueError("bad key name")
            return {"saved_to": keys.store(b["name"], b["value"])}
        if path == "/api/key_delete":
            keys.delete(b["name"])
            return {"ok": True}
        if path == "/api/grant":
            return grants.set_allowed(b["service"], bool(b["on"]))
        if path == "/api/test":
            return self.test(b["id"])
        if path == "/api/models":
            return self.save_models(b)
        if path == "/api/use":  # which mount plans / draws / films, nothing else
            from .providers import save_settings, settings
            st = settings()
            for k in ("planner", "image", "video"):
                if k in b:
                    if b[k]:
                        st[k] = b[k]
                    else:
                        st.pop(k, None)
            save_settings(st)
            return st
        if path == "/api/colab/start":
            s = b.get("session") or self.cfg()[0]["colab_session"]
            return self.tasks.start(f"Colab {b.get('gpu', 'L4')} を起動", fn=lambda: dict(zip(("rc", "out"), runtimes.colab_start(s, b.get("gpu", "L4")))))
        if path == "/api/colab/stop":
            return self.tasks.start(f"Colab {b['session']} を停止", fn=lambda: dict(zip(("rc", "out"), runtimes.colab_stop(b["session"]))))
        if path == "/api/colab/release_all":
            return self.tasks.start("Colab をすべて解放", fn=runtimes.release_all)
        if path == "/api/run/new":
            name = b.get("name") or time.strftime("run_%m%d_%H%M")
            if not NAME_OK.match(name):
                raise ValueError("名前は英数字・-_.@ だけにしてください")
            os.makedirs(os.path.join(self.runs, name), exist_ok=True)
            return self.explore(name)
        if path == "/api/explore":
            return self.explore(b["run"])
        if path == "/api/step":
            return self.step(b["run"], b["step"])
        if path == "/api/try":
            return self.try_one(b["kind"], b["prompt"], b.get("mount"))
        raise KeyError(path)

    def _run(self, name):
        if not NAME_OK.match(name or ""):
            raise ValueError("bad run name")
        p = os.path.join(self.runs, name)
        if not os.path.isdir(p):
            raise FileNotFoundError(name)
        return p

    def explore(self, name):
        run = self._run(name)
        if run not in self.explorers:
            from .explore_server import make_handler as explore_handler
            srv = ThreadingHTTPServer(("127.0.0.1", 0), explore_handler(run, self.cfg()[1]))
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            self.explorers[run] = f"http://127.0.0.1:{srv.server_port}/"
        return {"url": self.explorers[run]}

    STEPS = {"decompose": ["decompose"], "rough": ["run", "--phase", "rough"], "lock": ["lock"],
             "style": ["run", "--phase", "style"], "dry": ["run", "--dry-run"]}

    def step(self, name, step):
        run = self._run(name)
        if step not in self.STEPS:
            raise KeyError(step)
        argv = [sys.executable, "-m", "harness", self.STEPS[step][0], run] + self.STEPS[step][1:]
        return self.tasks.start(f"{name}: {step}", argv=argv)

    def test(self, cid):
        from .providers import GeminiAPI, mounts
        _, h = self.cfg()
        if cid == "gemini":
            if not keys.get("gemini"):
                return {"ok": False, "say": "キーがまだありません"}
            ms = GeminiAPI("gemini", {}, h).list_models()
            pick = lambda f: sorted(m for m, meth in ms if f(m, meth))
            text = pick(lambda m, a: "generateContent" in a and not any(w in m for w in ("image", "embed", "tts", "audio", "omni")))
            return {"ok": True, "say": f"キーは有効です（使えるモデル {len(ms)} 個）",
                    "text": text[-40:], "image": pick(lambda m, a: "image" in m or "banana" in m),
                    "video": pick(lambda m, a: "omni" in m or m.startswith("veo") or "predictLongRunning" in a),
                    "recommended": {"text": recommend_text(text)}}
        if cid == "colab":
            st = runtimes.colab_status(self.cfg()[0].get("colab_cli", ""))
            say = ("colab CLI がありません。`pip install google-colab-cli`（Windows は WSL の中で）" if not st["installed"]
                   else "サインイン済みです" if st["signed_in"] else "サインインが必要です。ターミナルで `colab sessions` を1回実行すると Google のログイン画面が開きます")
            return {"ok": st["signed_in"], "say": say, **st}
        if cid == "web":
            from . import webhandoff
            from .providers import settings
            dirs, drive = webhandoff.watch_dirs(settings(), self.cfg()[0].get("aistudio_drive_dir", ""))
            where = "、".join(dirs) or "なし"
            say = f"取り込み先: {where}" + (f"。AI Studio のドライブ同期: {drive}" if drive else "。AI Studio のドライブ同期フォルダは見つかりません（ダウンロードで取り込みます）")
            return {"ok": bool(dirs or drive), "say": say, "dirs": dirs, "drive": drive}
        if cid == "openclaw":
            url = h["openclaw"]["url"].rstrip("/")
            try:
                with urllib.request.urlopen(url + "/", timeout=5) as r:
                    return {"ok": True, "say": f"ゲートウェイに届きました（HTTP {r.status}）"}
            except Exception as e:
                code = getattr(e, "code", None)
                if code:
                    return {"ok": True, "say": f"ゲートウェイに届きました（HTTP {code}）"}
                return {"ok": False, "say": f"{url} に届きません: {e}"}
        raise KeyError(cid)

    def save_models(self, b):
        """Model choices from the 接続 page -> SFCP_HOME/settings.json mounts, and which mount plans / draws / films."""
        from .providers import save_settings, settings
        st = settings()
        ms = [m for m in st.get("mounts", []) if m["name"] not in ("gemini", "nano-banana")]
        if b.get("text"):
            ms.append({"name": "gemini", "provider": "gemini_api", "model": b["text"]})
        if b.get("image"):
            ms.append({"name": "nano-banana", "provider": "nano_banana_api", "model": b["image"]})
        st["mounts"] = ms
        if b.get("video"):
            st.setdefault("mount_opts", {})["video"] = {"model": b["video"]}
        for k in ("planner", "image", "video"):
            if k in b.get("use", {}):
                st[k] = b["use"][k]
        save_settings(st)
        return st

    def try_one(self, kind, prompt, mount=None):
        from .providers import pick
        _, h = self.cfg()
        out_dir = os.path.join(self.runs, "_try")
        os.makedirs(out_dir, exist_ok=True)
        stamp = time.strftime("%m%d_%H%M%S")
        cap = {"text": "plan", "image": "image", "video": "video"}[kind]
        m = pick(h, cap, mount or (h.get("planner") if cap == "plan" else h.get(cap)))
        if m is None:
            raise RuntimeError(f"no mount can do {kind}")

        web = getattr(m, "web", None)
        if web:
            from . import webhandoff
            from .providers import settings
            out = os.path.join(out_dir, f"{'img' if web == 'image' else 'vid'}_{stamp}{'.png' if web == 'image' else '.mp4'}")
            hand = webhandoff.request(web, prompt, out)
            dirs, drive = webhandoff.watch_dirs(settings(), self.cfg()[0].get("aistudio_drive_dir", ""))
            since = time.time()
            box = {}

            def wait():
                got = webhandoff.wait_for(web, out, since, dirs, drive)
                while "rec" not in box:  # the task record is returned a moment after the thread starts
                    time.sleep(0.05)
                box["rec"]["label"] = f"{hand['site']} から取り込みました"
                return {"mount": m.name, "file": got}
            rec = box["rec"] = self.tasks.start(f"{hand['site']} で作るのを待っています", fn=wait)
            rec["handoff"] = hand
            return rec

        def go():
            if kind == "text":
                return {"mount": m.name, "text": m.complete(prompt)}
            if kind == "image":
                p = m.generate_image(prompt, os.path.join(out_dir, f"img_{stamp}.png"))
            else:
                p = m.generate_video(prompt, os.path.join(out_dir, f"vid_{stamp}.mp4"))
            return {"mount": m.name, "file": p}
        return self.tasks.start(f"試す: {kind}（{m.name}）", fn=go)


def serve(runs="runs", port=8770, open_browser=True, config=None):
    app = App(runs, config)
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    url = f"http://127.0.0.1:{srv.server_port}/"
    print(f"SF clip harness app: {url}  (Ctrl+C to stop; runs in {app.runs}; keys/permissions in {grants.home()})")
    if open_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return srv
