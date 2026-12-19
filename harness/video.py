"""Reference video -> what an agent needs to describe it: cuts, a contact sheet, one frame per cut, and (optionally)
per-cut 3D tracks of tagged objects through experimental/track. ffmpeg only, except tracking (OpenCV + SciPy).

Use only footage you have the rights to study; nothing from it is copied into the output, only motion and timing.
"""
import json
import os
import re
import subprocess
import sys

from .core import REPO, load_json, save_json


def _ff(tools):
    return tools.get("ffmpeg") or "ffmpeg"


def _ffprobe(tools):
    f = _ff(tools)
    return os.path.join(os.path.dirname(f), "ffprobe" + (".exe" if f.endswith(".exe") else "")) if os.path.dirname(f) else "ffprobe"


def probe(tools, path):
    r = subprocess.run([_ffprobe(tools), "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate:format=duration", "-of", "json", path], capture_output=True, text=True)
    d = json.loads(r.stdout or "{}")
    st = (d.get("streams") or [{}])[0]
    num, _, den = st.get("r_frame_rate", "24/1").partition("/")
    return {"width": st.get("width"), "height": st.get("height"), "fps": round(float(num) / float(den or 1), 3),
            "duration_s": round(float(d.get("format", {}).get("duration", 0)), 3)}


def cuts(tools, path, threshold=0.32, min_len=0.4):
    """Scene changes by ffmpeg's scene score -> [[start, end], ...] in seconds."""
    info = probe(tools, path)
    r = subprocess.run([_ff(tools), "-hide_banner", "-i", path, "-vf", f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"],
                       capture_output=True, text=True)
    ts = [float(m) for m in re.findall(r"pts_time:([0-9.]+)", r.stderr)]
    edges = [0.0]
    for t in ts:
        if t - edges[-1] >= min_len:
            edges.append(t)
    end = info["duration_s"]
    if end - edges[-1] < min_len and len(edges) > 1:
        edges.pop()
    edges.append(end)
    return [[round(a, 3), round(b, 3)] for a, b in zip(edges, edges[1:])]


def _thumb(tools, path, t, w=96, h=54):
    r = subprocess.run([_ff(tools), "-loglevel", "error", "-ss", f"{max(0.0, t):.3f}", "-i", path, "-frames:v", "1",
                        "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"], capture_output=True)
    return list(r.stdout)


def _corr(a, b):
    n = min(len(a), len(b))
    if n == 0:
        return 0.0
    ma, mb = sum(a[:n]) / n, sum(b[:n]) / n
    va = sum((x - ma) ** 2 for x in a[:n]); vb = sum((y - mb) ** 2 for y in b[:n])
    if va == 0 or vb == 0:
        return 0.0
    return sum((x - ma) * (y - mb) for x, y in zip(a[:n], b[:n])) / (va * vb) ** 0.5


def cut_times(tools, path, floor=0.06, k_med=8.0, iso_s=0.5, iso_k=2.0, same=0.15, min_len=0.4):
    """Cuts that hold for dark space shots and ignore flashes: a scene-score spike well above its neighbourhood
    (not a fixed threshold, which a mostly black starfield never reaches), alone in its half second (a flicker or a
    fireball spikes again and again), after which the picture is not the one from before (a flash goes away)."""
    r = subprocess.run([_ff(tools), "-hide_banner", "-i", path, "-vf",
                        "scale=320:-2,select='gte(scene,0)',metadata=print:key=lavfi.scene_score", "-f", "null", "-"],
                       capture_output=True, text=True)
    ts = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", r.stderr)]
    sc = list(zip(ts, [float(x) for x in re.findall(r"scene_score=([0-9.]+)", r.stderr)]))
    out = []
    for i, (t, s) in enumerate(sc):
        if s < floor or (out and t - out[-1] < min_len):
            continue
        near = sorted(x for (u, x) in sc if abs(u - t) <= 1.0 and u != t)
        if near and s < k_med * near[len(near) // 2]:
            continue
        rivals = [x for j, (u, x) in enumerate(sc) if abs(u - t) <= iso_s and abs(j - i) > 1]
        if rivals and s < iso_k * max(rivals):
            continue
        if _corr(_thumb(tools, path, t - 0.3), _thumb(tools, path, t + 0.3)) > same:
            continue
        out.append(round(t, 3))
    return out


def frame(tools, path, t, out, width=640):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run([_ff(tools), "-y", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1",
                    "-vf", f"scale={width}:-2", out], check=True)
    return out


def contact_sheet(tools, path, out, every_s=1.0, cols=6, width=240):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    info = probe(tools, path)
    n = max(1, int(info["duration_s"] / every_s))
    rows = (n + cols - 1) // cols
    from .finish import cjk_font, _esc
    ff = cjk_font()  # a font file, so drawtext never falls back to fontconfig (absent on Windows: ffmpeg crashes)
    font = f"fontfile='{_esc(ff)}':" if ff else ""
    stamp = f"drawtext=text='%{{pts\\:hms}}':{font}x=4:y=4:fontsize=14:fontcolor=white:box=1:boxcolor=black@0.5,"
    subprocess.run([_ff(tools), "-y", "-loglevel", "error", "-i", path, "-vf",
                    f"fps=1/{every_s},scale={width}:-2,{stamp}tile={cols}x{rows}", "-frames:v", "1", out], check=True)
    return out


def study(tools, path, run, threshold=0.32):
    """Probe + cuts + contact sheet + the first and middle frame of every cut -> run/reference/study.json."""
    ref = os.path.join(run, "reference")
    info = probe(tools, path)
    cl = cuts(tools, path, threshold)
    sheet = contact_sheet(tools, path, os.path.join(ref, "contact.png"))
    shots = []
    for i, (a, b) in enumerate(cl):
        f0 = frame(tools, path, a + 0.05, os.path.join(ref, f"cut{i + 1:02d}_first.png"))
        fm = frame(tools, path, (a + b) / 2, os.path.join(ref, f"cut{i + 1:02d}_mid.png"))
        shots.append({"cut": i + 1, "start": a, "end": b, "first_frame": os.path.relpath(f0, run), "mid_frame": os.path.relpath(fm, run)})
    out = {"source": os.path.abspath(path), "info": info, "cuts": shots, "contact_sheet": os.path.relpath(sheet, run)}
    save_json(os.path.join(ref, "study.json"), out)
    return out


def track_cut(tools, path, run, cut, tags, lens=35):
    """Tags (boxes in the cut's first frame, at the video's own size) -> 3D tracks for that cut (sfcp.tracks/1)."""
    st = load_json(os.path.join(run, "reference", "study.json"))
    c = st["cuts"][int(cut) - 1]
    d = os.path.join(run, "reference", f"cut{int(cut):02d}")
    fr = os.path.join(d, "frames")
    os.makedirs(fr, exist_ok=True)
    fps = st["info"]["fps"]
    subprocess.run([_ff(tools), "-y", "-loglevel", "error", "-ss", f"{c['start']:.3f}", "-to", f"{c['end']:.3f}", "-i", path,
                    os.path.join(fr, "%04d.png")], check=True)
    save_json(os.path.join(d, "tags.json"), tags)
    py = sys.executable  # OpenCV/SciPy live with the harness's own Python (or under pylib)
    env = dict(os.environ)
    if tools.get("pylib"):
        env["PYTHONPATH"] = tools["pylib"] + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    tdir = os.path.join(REPO, "experimental", "track")
    r1 = subprocess.run([py, os.path.join(tdir, "track.py"), fr, os.path.join(d, "tags.json"), os.path.join(d, "tracks2d.json"),
                         "--lens", str(lens), "--fps", str(fps)], capture_output=True, text=True, env=env)
    if r1.returncode:
        raise RuntimeError("tracking failed (needs opencv-python and scipy): " + (r1.stderr or r1.stdout)[-600:])
    r2 = subprocess.run([py, os.path.join(tdir, "lift3d.py"), os.path.join(d, "tracks2d.json"), os.path.join(d, "scene3d.json")],
                        capture_output=True, text=True, env=env)
    if r2.returncode:
        raise RuntimeError("3D lift failed: " + (r2.stderr or r2.stdout)[-600:])
    from .tracks import load, save
    tr = load(os.path.join(d, "scene3d.json"))
    save(os.path.join(d, "tracks.json"), tr)
    return {"cut": int(cut), "tracks": os.path.relpath(os.path.join(d, "tracks.json"), run), "objects": list(tr["objects"]),
            "frames": tr["frames"]}
