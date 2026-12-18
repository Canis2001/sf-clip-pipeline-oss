"""Browser UI for stage A0: python -m harness explore <run_dir> [--port 8765]   (listens on 127.0.0.1 only)"""
import json
import os
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import explore, refs

UI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "explore_ui.html")


def make_handler(run, cfg_h):
    class H(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            b = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def log_message(self, *a):
            pass

        def do_GET(self):
            self.path = self.path.split("?", 1)[0]
            if self.path in ("/", "/index.html"):
                return self._send(200, open(UI, "rb").read(), "text/html; charset=utf-8")
            if self.path == "/api/state":
                from . import workspace
                st = explore.load(run) or {"questions": explore.QUESTIONS, "nodes": {}}
                return self._send(200, {**st, "usual": workspace.preferred_answers()})
            if self.path.startswith(("/frame/", "/map/")):
                from .sketch import frame_doc, map_doc
                parts = self.path.removesuffix(".svg").split("/")[1:]
                st = explore.load(run)
                if not st or parts[1] not in st["nodes"]:
                    return self._send(404, {"error": "no such node"})
                sl = st["nodes"][parts[1]]["shotlist"]
                if parts[0] == "map":
                    return self._send(200, map_doc(sl), "image/svg+xml")
                i = int(parts[2]) if len(parts) > 2 else 0
                return self._send(200, frame_doc(sl, min(i, len(sl["shots"]) - 1)), "image/svg+xml")
            if self.path.startswith("/svg/"):
                nid = self.path[5:].removesuffix(".svg")
                st = explore.load(run)
                if not st or nid not in st["nodes"]:
                    return self._send(404, {"error": "no such node"})
                return self._send(200, explore.svg(run, nid), "image/svg+xml")
            return self._send(404, {"error": "not found"})

        def do_POST(self):
            try:
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n) or b"{}")
                return self._send(200, self.route(body))
            except Exception as e:  # show the reason in the page instead of a dead button
                return self._send(400, {"error": f"{type(e).__name__}: {e}"})

        def route(self, b):
            p = self.path
            if p == "/api/start":
                return explore.start(run, b.get("prompt", ""), b.get("answers", {}))
            if p == "/api/pick":
                return explore.pick(run, b["node"])
            if p == "/api/ai_request":
                text = explore.ai_request(run, b["node"], b.get("note", ""))
                from .providers import pick
                prov = pick(cfg_h, "plan", cfg_h.get("planner"))
                reply = prov.complete(text, session=f"sfcp:{os.path.basename(os.path.abspath(run))}:explore") if prov else None
                if reply is not None:  # Gemini API or the OpenClaw director answered directly
                    added, bad = explore.ai_ingest(run, b["node"], reply)
                    return {"mode": prov.kind, "added": added, "bad": bad, "state": explore.load(run)}
                return {"mode": "manual", "request": text}
            if p == "/api/ai_reply":
                added, bad = explore.ai_ingest(run, b["node"], b["reply"])
                return {"added": added, "bad": bad, "state": explore.load(run)}
            if p == "/api/like":
                return explore.like(run, b["node"], b["actor"], b.get("note", ""))
            if p == "/api/refs":
                res, errors = refs.search(b["query"])
                return {"results": res, "errors": errors}
            if p == "/api/feedback":
                from . import feedback
                rec = feedback.record(b["text"], target=b.get("target", "ui:explore"), context=b.get("context"))
                return {"record": rec, "wiki": feedback.update_wiki(None)}
            if p == "/api/profile":
                from . import workspace
                return workspace.summary()
            if p == "/api/finalize":
                clip, req = explore.finalize(run, b["node"])
                from . import workspace
                workspace.harvest(run)  # keep the decided shot list, likes and storyboard for next time
                return {"clip": os.path.join(run, "clip.json"), "render_request": req, "next": f"python -m harness decompose {run}"}
            raise KeyError(p)
    return H


def serve(run, cfg_h, port=8765, open_browser=True):
    os.makedirs(run, exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(run, cfg_h))
    url = f"http://127.0.0.1:{srv.server_port}/"
    print(f"explorer: {url}  (Ctrl+C to stop; state in {explore.path_of(run)})")
    if open_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return srv
