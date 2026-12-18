"""Finishing in the merge layer: telops (on-screen text), cut-ins and screen effects, on the joined edit.

They live in clip.json -> "finish" (times in seconds on the final timeline), so changing a line of text or moving a
cut-in only re-runs the final edit job; no scene is rendered again.

  {"type": "telop",  "t": 1.0, "dur": 2.5, "text": "第一艦隊、接敵", "style": "caption|title|alert", "pos": "bottom|top|center"}
  {"type": "cutin",  "t": 4.0, "dur": 1.2, "src": "assets/cutin/captain.png", "from": "left|right", "text": "撃て！",
                     "color": "#2747ff", "tilt_deg": -6}
  {"type": "flash" | "shake" | "zoom_punch" | "impact" | "letterbox", "t": 6.2, "dur": 0.3, "strength": 1.0}

Telops are rendered with libass (an .ass file next to the edit, editable in Aegisub or any subtitle tool) so
Japanese text and fades look right; everything else is plain ffmpeg filters. The same items are written as markers
into the OTIO timeline so an OSS editor shows where they are.
"""
import os

STYLES = {  # name: (font size as % of height, primary, outline, bold, alignment default)
    "caption": (5.2, "&H00FFFFFF", "&H00202020", 0, "bottom"),
    "title": (9.0, "&H00FFFFFF", "&H00FF4727", 1, "center"),
    "alert": (6.5, "&H0000E0FF", "&H00000000", 1, "top"),
}
ALIGN = {"bottom": 2, "center": 5, "top": 8}
EFFECTS = ("flash", "shake", "zoom_punch", "impact", "letterbox")


def _ts(s):
    s = max(0.0, s)
    return f"{int(s // 3600)}:{int(s % 3600 // 60):02d}:{s % 60:05.2f}"


def ass(items, W, H, font="Noto Sans CJK JP"):
    lines = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "",
             "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
             "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
             "MarginR, MarginV, Encoding"]
    for name, (pct, prim, outl, bold, al) in STYLES.items():
        lines.append(f"Style: {name},{font},{round(H * pct / 100)},{prim},&H000000FF,{outl},&H80000000,{-1 if bold else 0},0,0,0,"
                     f"100,100,0,0,1,{max(2, round(H / 360))},0,{ALIGN[al]},40,40,{round(H * 0.06)},1")
    lines += ["", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for it in items:
        if it.get("type") != "telop":
            continue
        st = it.get("style", "caption") if it.get("style") in STYLES else "caption"
        pos = it.get("pos")
        tag = "{\\fad(180,180)" + (f"\\an{ALIGN[pos]}" if pos in ALIGN else "") + "}"
        text = str(it.get("text", "")).replace("\n", "\\N")
        lines.append(f"Dialogue: 0,{_ts(it['t'])},{_ts(it['t'] + it.get('dur', 2.0))},{st},,0,0,0,,{tag}{text}")
    return "\n".join(lines) + "\n"


def cjk_font():
    """A font file that has Japanese glyphs (drawtext needs a file): SFCP_FONT, else fontconfig, else Windows fonts."""
    import shutil
    import subprocess
    if os.environ.get("SFCP_FONT") and os.path.exists(os.environ["SFCP_FONT"]):
        return os.environ["SFCP_FONT"]
    if shutil.which("fc-match"):
        r = subprocess.run(["fc-match", "-f", "%{file}", "sans:lang=ja"], capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(r.stdout.strip()):
            return r.stdout.strip()
    win = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts")
    for f in ("BIZ-UDGothicB.ttc", "YuGothB.ttc", "meiryob.ttc", "msgothic.ttc"):
        if os.path.exists(os.path.join(win, f)):
            return os.path.join(win, f)
    return ""


def _esc(p):  # a path inside an ffmpeg filter argument
    return p.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def build(items, W, H, fps, run, src_label="[base]"):
    """-> (extra ffmpeg inputs, filter_complex text that ends in [fin], files written). Inputs are numbered from 1."""
    inputs, chain, cur, n = [], [], src_label, 0
    eff = [i for i in items if i.get("type") in EFFECTS]
    for k, it in enumerate(eff):
        a, d, s = float(it["t"]), float(it.get("dur", 0.3)), float(it.get("strength", 1.0))
        on = f"between(t,{a:.3f},{a + d:.3f})"
        u = f"((t-{a:.3f})/{d:.3f})"  # 0..1 inside the effect
        nxt = f"[e{k}]"
        if it["type"] == "flash":
            chain.append(f"{cur}eq=brightness='{0.6 * s:.2f}*{on}*(1-{u})':eval=frame{nxt}")
        elif it["type"] == "shake":
            amp = round(H * 0.012 * s)
            chain.append(f"{cur}pad=iw+{2 * amp}:ih+{2 * amp}:{amp}:{amp},crop={W}:{H}:"
                         f"'{amp}+{amp}*sin(t*83)*{on}':'{amp}+{amp}*cos(t*71)*{on}'{nxt}")
        elif it["type"] == "zoom_punch":
            z = f"(1+{0.12 * s:.3f}*{on}*(1-{u}))"
            chain.append(f"{cur}scale=w='trunc(iw*{z}/2)*2':h='trunc(ih*{z}/2)*2':eval=frame,crop={W}:{H}{nxt}")
        elif it["type"] == "impact":  # a few inverted frames, the classic anime hit frame
            chain.append(f"{cur}split[i{k}a][i{k}b];[i{k}b]negate,hue=s=0[i{k}n];[i{k}a][i{k}n]overlay=enable='{on}'{nxt}")
        elif it["type"] == "letterbox":
            bh = round(H * 0.11 * s)
            chain.append(f"{cur}drawbox=0:0:iw:{bh}:black:t=fill:enable='{on}',drawbox=0:ih-{bh}:iw:{bh}:black:t=fill:enable='{on}'{nxt}")
        cur = nxt
    for k, it in enumerate(i for i in items if i.get("type") == "cutin"):
        a, d = float(it["t"]), float(it.get("dur", 1.2))
        src = it.get("src", "")
        path = src if os.path.isabs(src) else os.path.join(run, src)
        bh, bw = round(H * 0.36), W + round(W * 0.2)
        col = it.get("color", "#2747ff").lstrip("#")
        n += 1
        band = f"color=c=0x{col}@0.92:s={bw}x{bh}:r={fps}:d={a + d + 1:.3f},format=rgba"
        if os.path.exists(path):
            inputs += ["-loop", "1", "-t", f"{a + d + 1:.3f}", "-i", path]
            chain.append(f"[{n}:v]scale=-2:{bh - round(bh * 0.08)},format=rgba[ci{k}];{band}[cb{k}];"
                         f"[cb{k}][ci{k}]overlay=x='{'W-w-' if it.get('from') == 'right' else ''}{round(W * 0.18)}':y=(H-h)/2[cc{k}]")
        else:  # no picture yet: the band alone (with the text) still reads as a cut-in
            chain.append(f"{band}[cc{k}]")
            n -= 1
        if it.get("text"):
            ff = cjk_font()
            font = f"fontfile='{_esc(ff)}':" if ff else ""  # (nested f-strings need Python 3.12; keep 3.10 working)
            chain.append(f"[cc{k}]drawtext=text='{_esc(str(it['text']))}':{font}fontcolor=white:fontsize={round(bh * 0.3)}:"
                         f"x={'w*0.22' if it.get('from') == 'right' else 'w-tw-w*0.22'}:y=(h-th)/2:borderw=3:bordercolor=black@0.6[ct{k}]")
        ang = f"{float(it.get('tilt_deg', -6)) * 3.14159 / 180:.4f}"
        chain.append(f"[{'ct' if it.get('text') else 'cc'}{k}]rotate={ang}:c=none:ow=rotw({ang}):oh=roth({ang})[cr{k}]")
        slide = 0.22
        if it.get("from") == "right":
            x = f"if(lt(t,{a + slide:.3f}),W-(W-(W-w)/2)*(t-{a:.3f})/{slide},if(gt(t,{a + d - slide:.3f}),(W-w)/2-(W)*(t-{a + d - slide:.3f})/{slide},(W-w)/2))"
        else:
            x = f"if(lt(t,{a + slide:.3f}),-w+(w+(W-w)/2)*(t-{a:.3f})/{slide},if(gt(t,{a + d - slide:.3f}),(W-w)/2+W*(t-{a + d - slide:.3f})/{slide},(W-w)/2))"
        chain.append(f"{cur}[cr{k}]overlay=x='{x}':y=(H-h)/2:enable='between(t,{a:.3f},{a + d:.3f})':eof_action=pass[k{k}]")
        cur = f"[k{k}]"
    written = []
    if any(i.get("type") == "telop" for i in items):
        ap = os.path.join(run, "edit", "telops.ass")
        os.makedirs(os.path.dirname(ap), exist_ok=True)
        with open(ap, "w", encoding="utf-8") as f:
            f.write(ass(items, W, H))
        written.append(ap)
        chain.append(f"{cur}subtitles=filename='{_esc(os.path.abspath(ap))}'[fin]")
    else:
        chain.append(f"{cur}null[fin]")
    return inputs, ";".join(chain), written


def markers(items, fps):
    """OTIO markers for every finishing item (so an editor shows them on the timeline)."""
    out = []
    for it in items:
        name = it.get("text") or it["type"]
        out.append({"OTIO_SCHEMA": "Marker.2", "name": f"{it['type']}: {name}"[:60], "color": "PURPLE" if it["type"] == "telop" else "ORANGE",
                    "metadata": {"sfcp": it}, "comment": "",
                    "marked_range": {"OTIO_SCHEMA": "TimeRange.1", "start_time": {"OTIO_SCHEMA": "RationalTime.1", "rate": float(fps), "value": round(it["t"] * fps)},
                                     "duration": {"OTIO_SCHEMA": "RationalTime.1", "rate": float(fps), "value": round(it.get("dur", 1) * fps)}}})
    return out
