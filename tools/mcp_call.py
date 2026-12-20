"""Call one harness MCP tool exactly as an MCP client would (JSON-RPC tools/call) and save what it returns.
usage: python tools/mcp_call.py <tool> '<json args>' <out_prefix>
writes <out_prefix>.json (the text part) and <out_prefix>_<k>.png (the image parts)."""
import base64
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from harness import mcp_server  # noqa: E402

name, args, out = sys.argv[1], json.loads(open(sys.argv[2], encoding="utf-8-sig").read() if sys.argv[2].endswith(".json") else sys.argv[2]), sys.argv[3]
cfg = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sfcp.config.json")
r = mcp_server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}, cfg)
res = r.get("result") or r
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
k = 0
for c in res.get("content", []):
    if c["type"] == "text":
        open(out + ".json", "w", encoding="utf-8").write(c["text"])
        print(c["text"][:3000])
    elif c["type"] == "image":
        k += 1
        open(f"{out}_{k}.png", "wb").write(base64.b64decode(c["data"]))
print("IS_ERROR", res.get("isError"), "IMAGES", k)
