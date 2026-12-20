"""Dashboard + claim/report API of a run: python -m harness board <run_dir> [--port 8766]   (127.0.0.1 only)

GET  /                 board_ui.html
GET  /api/plan         production_plan.json (or the tasks of jobs.json when there is no plan yet)
GET  /api/state        run_state + gates + leases + the status each task shows
GET  /files/<path>     a file inside the run folder (evidence thumbnails, composition guides)
POST /api/claim        {agent, role, resources[], kinds[]}
POST /api/heartbeat    {task, agent}
POST /api/report       {task, agent, status, evidence[], actual_seconds, note}
POST /api/gate         {gate, action: lock|reopen, by: person|claude-on-behalf, quote, reason}
POST /api/replan       harness.plan_data.schedule(run) (501 until that module exists)
"""
import json
import mimetypes
import os
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

from . import board

UI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "board_ui.html")
MAX_BODY = 1 << 20


def preview_items(run):
    """(key, path) of the images worth looking at now, newest first: OpenClaw's folder, each scene's latest rendered
    frame, the comparison sheets. Only these files are served."""
    import glob
    out = []
    oc = os.path.join(os.environ.get("PUBLIC", os.path.join("C:\\", "Users", "Public")), "sfcp_director")
    shots = sorted(glob.glob(os.path.join(oc, "**", "*.png"), recursive=True), key=os.path.getmtime, reverse=True)
    out += [(f"openclaw/{os.path.relpath(f, oc)}", f) for f in shots if os.sep + "ref" + os.sep not in f][:12]
    for d in sorted(glob.glob(os.path.join(run, "work", "S*", "render", "frames"))):
        fs = sorted(glob.glob(os.path.join(d, "*.png")))
        if fs:
            sid = os.path.basename(os.path.dirname(os.path.dirname(d)))
            out.append((f"render/{sid}", fs[len(fs) // 2]))
    for f in sorted(glob.glob(os.path.join(run, "previews", "*.png")), key=os.path.getmtime, reverse=True)[:8]:
        out.append((f"sheet/{os.path.basename(f)}", f))
    return out


def previews_html(run):
    import html
    import time as _t
    cards = []
    for k, p in preview_items(run):
        when = _t.strftime("%m/%d %H:%M", _t.localtime(os.path.getmtime(p)))
        cards.append(f'<figure><a href="/preview/{html.escape(k)}" target="_blank"><img src="/preview/{html.escape(k)}?t={int(os.path.getmtime(p))}"></a>'
                     f'<figcaption>{html.escape(k)} <span>{when}</span></figcaption></figure>')
    return ('<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="30"><title>previews</title>'
            '<style>body{background:#111;color:#ddd;font:13px sans-serif;margin:12px}h1{font-size:16px}'
            'main{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:12px}'
            'figure{margin:0;background:#1b1b1b;padding:6px;border-radius:6px}img{width:100%;display:block}'
            'figcaption{padding-top:4px}span{color:#888;margin-left:6px}</style>'
            f'<h1>今の見た目（30秒ごとに更新）: OpenClawの制作物 / 各場面の最新フレーム / 比較シート</h1><main>{"".join(cards)}</main>')


def make_handler(run, cfg_h, port):
    root = os.path.realpath(run)
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}", "127.0.0.1", "localhost"}

    class H(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            b = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b)

        def log_message(self, *a):
            pass

        def _host_ok(self):  # a page on another site must not drive the board through DNS rebinding
            return (self.headers.get("Host") or "") in hosts

        def do_GET(self):
            if not self._host_ok():
                return self._send(403, {"error": "bad host"})
            path = self.path.split("?", 1)[0]
            try:
                if path in ("/", "/index.html"):
                    with open(UI, "rb") as f:
                        return self._send(200, f.read(), "text/html; charset=utf-8")
                if path == "/api/plan":
                    return self._send(200, board.view_plan(run))
                if path == "/api/state":
                    return self._send(200, board.view_state(run, cfg_h))
                if path == "/previews":  # what everything looks like right now: OpenClaw's work, latest frames
                    return self._send(200, previews_html(run).encode("utf-8"), "text/html; charset=utf-8")
                if path.startswith("/preview/"):
                    items = dict(preview_items(run))
                    p = items.get(unquote(path[len("/preview/"):]))
                    if not p:
                        return self._send(404, {"error": "not found"})
                    with open(p, "rb") as f:
                        return self._send(200, f.read(), mimetypes.guess_type(p)[0] or "image/png")
                if path.startswith("/files/"):
                    p = os.path.realpath(os.path.join(root, unquote(path[len("/files/"):])))
                    if not (p == root or p.startswith(root + os.sep)) or not os.path.isfile(p):
                        return self._send(404, {"error": "not found"})
                    with open(p, "rb") as f:
                        return self._send(200, f.read(), mimetypes.guess_type(p)[0] or "application/octet-stream")
            except Exception as e:
                return self._send(500, {"error": f"{type(e).__name__}: {e}"})
            return self._send(404, {"error": "not found"})

        def do_POST(self):
            if not self._host_ok():
                return self._send(403, {"error": "bad host"})
            if "application/json" not in (self.headers.get("Content-Type") or ""):  # no cross-site form posts
                return self._send(415, {"error": "send application/json"})
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                return self._send(413, {"error": "body too large"})
            try:
                a = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self._send(400, {"error": "bad json"})
            path = self.path.split("?", 1)[0]
            try:
                if path == "/api/claim":
                    return self._send(200, board.claim(run, a.get("agent"), a.get("role"), a.get("resources") or [],
                                                       a.get("kinds") or [], cfg_h))
                if path == "/api/heartbeat":
                    r = board.heartbeat(run, a.get("task"), a.get("agent"), cfg_h)
                    return self._send(200 if r.get("ok") else 409, r)
                if path == "/api/report":
                    r = board.report(run, a.get("task"), a.get("agent"), a.get("status"), a.get("evidence") or [],
                                     a.get("actual_seconds"), a.get("note") or "", cfg_h)
                    return self._send(200 if r.get("ok") else (422 if "status" in r else 400), r)
                if path == "/api/gate":
                    r = board.gate(run, a.get("gate"), a.get("action", "lock"), a.get("by", ""), a.get("quote", ""),
                                   a.get("reason", ""))
                    return self._send(200 if r.get("ok") else 403, r)
                if path == "/api/replan":
                    r = board.replan(run, cfg_h)
                    return self._send(501, {"error": "harness.plan_data.schedule is not there yet"}) if r is None else self._send(200, r)
            except Exception as e:
                return self._send(500, {"error": f"{type(e).__name__}: {e}"})
            return self._send(404, {"error": "not found"})
    return H


def make_server(run, cfg_h=None, port=None):
    cfg_h = board._cfg(cfg_h)
    port = int(port if port is not None else (cfg_h.get("board") or {}).get("port", 8766))
    srv = ThreadingHTTPServer(("127.0.0.1", port), None)
    srv.RequestHandlerClass = make_handler(run, cfg_h, srv.server_address[1])
    return srv


def serve(run, cfg_h=None, port=None, open_browser=True):
    srv = make_server(run, cfg_h, port)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"board: {url}  (run {os.path.abspath(run)}; Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
