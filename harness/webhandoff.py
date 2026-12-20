"""Free route for images and video: open the web app (AI Studio for Nano Banana images, Flow for video) in the person's
own browser with the prompt ready to paste, then pick the result up by itself when it lands on this PC.

No API key and no billing: the person makes the picture or clip in the web app they are already signed in to. Nothing
here drives the web page (automated use of a web UI can break the site's terms); the harness only opens it, hands over
the prompt, and watches where the result arrives:
  - the Downloads folder (a downloaded png/jpg/webp or mp4), and
  - for AI Studio, the "Google AI Studio" folder that Google Drive for desktop syncs: every chat is saved there as JSON
    with its images inside, so an image appears without downloading anything (see tools/aistudio_extract.py).
"""
import base64
import glob
import json
import os
import shutil
import time

SITES = {
    "image": {"name": "AI Studio", "url": "https://aistudio.google.com/prompts/new_chat",
              "how": "AI Studio で Nano Banana（画像モデル）を選び、プロンプトを貼って実行します。できた画像はダウンロードするか、"
                     "Google ドライブ同期があればそのままで取り込みます。"},
    "video": {"name": "Flow", "url": "https://labs.google/fx/tools/flow",
              "how": "Flow で新しいクリップを作り、プロンプトを貼って生成します。できた動画をダウンロードすると取り込みます。"},
}
EXT = {"image": (".png", ".jpg", ".jpeg", ".webp"), "video": (".mp4", ".mov", ".webm")}


def aistudio_drive_dir(configured=""):
    """The synced 'My Drive/Google AI Studio' folder, if this PC has one."""
    if configured and os.path.isdir(configured):
        return configured
    if os.environ.get("AISTUDIO_DRIVE_DIR") and os.path.isdir(os.environ["AISTUDIO_DRIVE_DIR"]):
        return os.environ["AISTUDIO_DRIVE_DIR"]
    home = os.path.expanduser("~")
    guesses = [os.path.join(f"{L}:\\", my, "Google AI Studio") for L in "GHIJ" for my in ("My Drive", "マイドライブ")]
    guesses += glob.glob(os.path.join(home, "Library", "CloudStorage", "GoogleDrive-*", "*", "Google AI Studio"))
    guesses += [os.path.join(home, "Google Drive", "My Drive", "Google AI Studio")]
    return next((g for g in guesses if os.path.isdir(g)), "")


def watch_dirs(settings=None, drive_dir=""):
    s = settings or {}
    dirs = list(s.get("watch_dirs") or [os.path.join(os.path.expanduser("~"), "Downloads")])
    return [d for d in dirs if os.path.isdir(d)], aistudio_drive_dir(s.get("aistudio_drive_dir") or drive_dir)


def request(kind, prompt, out_path, guide=None):
    """Write the hand-off note next to where the result will go; return what the page shows."""
    site = SITES[kind]
    note = os.path.splitext(out_path)[0] + ".web_request.md"
    os.makedirs(os.path.dirname(os.path.abspath(note)), exist_ok=True)
    with open(note, "w", encoding="utf-8") as f:
        f.write(f"# {site['name']} で作る\n\n1. 開く: {site['url']}\n2. {site['how']}\n"
                + (f"3. 最初のコマ／参考画像: {os.path.abspath(guide)}\n" if guide else "")
                + f"\n## プロンプト\n\n{prompt}\n\n## 保存先（自動で取り込みます）\n\n{os.path.abspath(out_path)}\n")
    return {"site": site["name"], "url": site["url"], "how": site["how"], "prompt": prompt, "request": note, "expect": out_path}


def _stable(path, wait=1.0):
    try:
        a = os.path.getsize(path)
        time.sleep(wait)
        return a > 0 and a == os.path.getsize(path) and not path.endswith((".crdownload", ".part", ".tmp"))
    except OSError:
        return False


def _from_aistudio_chat(path, seen):
    """The newest image embedded in an AI Studio chat JSON, as (bytes, ext), or None."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    found = None
    for c in d.get("chunkedPrompt", {}).get("chunks", []):
        for part in [c] + c.get("parts", []):
            inl = part.get("inlineImage") or part.get("inlineData")
            if inl and inl.get("data") and inl["data"][:200] not in seen and c.get("role") != "user":
                found = inl
    if not found:
        return None
    seen.add(found["data"][:200])
    return base64.b64decode(found["data"]), ".png" if "png" in found.get("mimeType", "") else ".jpg"


def find_new(kind, since, dirs, drive_dir="", seen=None):
    """A result that appeared after `since`: (source, ext, path-or-bytes) or None."""
    seen = set() if seen is None else seen
    for d in dirs:
        cands = [os.path.join(d, n) for n in os.listdir(d) if n.lower().endswith(EXT[kind])]
        cands = sorted((p for p in cands if os.path.getmtime(p) > since and p not in seen), key=os.path.getmtime)
        for p in reversed(cands):
            if _stable(p):
                seen.add(p)
                return ("file", os.path.splitext(p)[1].lower(), p)
    if kind == "image" and drive_dir:
        for p in sorted((os.path.join(drive_dir, n) for n in os.listdir(drive_dir)), key=os.path.getmtime, reverse=True):
            if os.path.getmtime(p) <= since:
                break
            got = _from_aistudio_chat(p, seen)
            if got:
                return ("aistudio", got[1], got[0])
    return None


def wait_for(kind, out_path, since, dirs, drive_dir="", timeout_s=1800, poll_s=2.0, stop=None):
    """Block until a new result shows up, copy it to out_path (extension from the source); return the path."""
    t0, seen = time.time(), set()
    while time.time() - t0 < timeout_s:
        if stop and stop():
            return None
        got = find_new(kind, since, dirs, drive_dir, seen)
        if got:
            src, ext, data = got
            out = os.path.splitext(out_path)[0] + ext
            os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
            if src == "file":
                shutil.copy2(data, out)
            else:
                with open(out, "wb") as f:
                    f.write(data)
            return out
        time.sleep(poll_s)
    raise TimeoutError(f"{timeout_s // 60}分待ちましたが、新しい{'画像' if kind == 'image' else '動画'}が届きませんでした")
