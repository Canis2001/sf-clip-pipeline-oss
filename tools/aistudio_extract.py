# Pull generated images out of AI Studio chats that Google Drive for Desktop has synced to G:.
# AI Studio saves every chat as a JSON file in "My Drive/Google AI Studio"; images are embedded as base64.
# NOTE: AI Studio stops saving a chat to Drive once it grows past ~15 MB (about 2 images at 2K),
#       so make ONE design per chat.
# The synced folder is taken from --drive-dir DIR, else $AISTUDIO_DRIVE_DIR, else common Drive for desktop locations.
# usage: python -X utf8 aistudio_extract.py "<chat title>" <out_dir> [prefix]
#        python -X utf8 aistudio_extract.py --since "2026-12-17 20:40" <out_dir> [prefix]   (every chat modified since then)
import json, base64, os, sys, glob, datetime

args = sys.argv[1:]
def find_drive_dir():
    if "--drive-dir" in args:
        i = args.index("--drive-dir"); d = args[i + 1]; del args[i:i + 2]; return d
    if os.environ.get("AISTUDIO_DRIVE_DIR"): return os.environ["AISTUDIO_DRIVE_DIR"]
    home = os.path.expanduser("~")
    guesses = [os.path.join(f"{L}:\\", my, "Google AI Studio") for L in "GHIJ" for my in ("My Drive", "マイドライブ")]
    guesses += glob.glob(os.path.join(home, "Library", "CloudStorage", "GoogleDrive-*", "*", "Google AI Studio"))  # macOS
    guesses += [os.path.join(home, "Google Drive", "My Drive", "Google AI Studio")]
    for g in guesses:
        if os.path.isdir(g): return g
    sys.exit("AI Studio folder not found: pass --drive-dir or set AISTUDIO_DRIVE_DIR")
DRIVE_DIR = find_drive_dir()
if args[0] == "--since":
    since = datetime.datetime.strptime(args[1], "%Y-%m-%d %H:%M").timestamp()
    files = sorted((f for f in glob.glob(os.path.join(DRIVE_DIR, "*")) if os.path.getmtime(f) >= since), key=os.path.getmtime)
    out = args[2]; prefix = args[3] if len(args) > 3 else "sheet"
else:
    files = [os.path.join(DRIVE_DIR, args[0])]; out = args[1]; prefix = args[2] if len(args) > 2 else "sheet"
os.makedirs(out, exist_ok=True)
n, seen = 0, set()
for path in files:
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        print("SKIP", os.path.basename(path), e); continue
    prompt = ""
    for c in d.get("chunkedPrompt", {}).get("chunks", []):
        if c.get("role") == "user" and c.get("text"):
            prompt = c["text"]
        for part in [c] + c.get("parts", []):
            inl = part.get("inlineImage") or part.get("inlineData")
            if not (inl and inl.get("data")) or inl["data"][:200] in seen:
                continue
            seen.add(inl["data"][:200]); n += 1
            ext = "png" if "png" in inl.get("mimeType", "") else "jpg"
            fn = os.path.join(out, f"{prefix}_{n:02d}.{ext}")
            open(fn, "wb").write(base64.b64decode(inl["data"]))
            open(os.path.join(out, f"{prefix}_{n:02d}_prompt.txt"), "w", encoding="utf-8").write(
                "chat: " + os.path.basename(path) + "\n\n" + prompt)
            print(fn, os.path.getsize(fn), os.path.basename(path), "|", prompt[:60].replace("\n", " "))
print("EXTRACTED", n)
