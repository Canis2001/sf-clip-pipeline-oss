# Receive a file POSTed from a browser page on this PC (127.0.0.1 only) and save it under <out_dir>.
# Used to bring generated media (Flow / AI Studio) out of the Chrome that runs as another Windows user.
# usage: python recv_media.py <out_dir> [port]   then in the page: fetch('http://127.0.0.1:8765/<name>', {method:'POST', body: blob})
import sys, os, http.server
OUT = os.path.abspath(sys.argv[1]); PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8765
os.makedirs(OUT, exist_ok=True)
class H(http.server.BaseHTTPRequestHandler):
    def cors(self):
        self.send_header("Access-Control-Allow-Origin", self.headers.get("Origin") or "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Private-Network", "true")
    def do_OPTIONS(self):
        self.send_response(204); self.cors(); self.end_headers()
    def do_POST(self):
        name = os.path.basename(self.path.split("?")[0]) or "upload.bin"
        n = int(self.headers.get("Content-Length", 0)); data = self.rfile.read(n)
        with open(os.path.join(OUT, name), "wb") as f: f.write(data)
        print("RECV", name, len(data), flush=True)
        self.send_response(200); self.cors(); self.end_headers(); self.wfile.write(f"OK {len(data)}".encode())
http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
