"""Sound for the edit: every effect gets its sound at the frame it happens, then the mix is mastered.

Cue sheet (no guessing, read from what the harness already fixed):
  beam       every shot in scenes/<sid>/shotlist.json "fire" (time, shooter)          -> a falling zap
  impact     the same shot's end (dur 0.35 s)                                          -> a short crack
  explosion  the final hit each fx job logged ("FX_FINAL_HIT <frame>")                 -> a long blast + sub thump
  cut        every scene start after the first                                         -> a soft whoosh
  bed        a low drone under the whole edit
Scene offsets are the real lengths of the composited scene clips, so cues land on the picture.

All sounds are synthesised with ffmpeg's aevalsrc / anoisesrc (nothing downloaded, no licence questions).
Master: loudnorm to -14 LUFS integrated, -1 dBTP (streaming reference).
Writes runs/<run>/edit/cues.json, edit/mix.wav and edit/final_audio.mp4 (the picture untouched, audio added).
"""
import json
import os
import re
import subprocess

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SR = 48000

SOUNDS = {  # name: (ffmpeg source, filter, seconds)
    "beam": ("aevalsrc='0.6*sin(2*PI*(1400*t-1500*t*t))*exp(-5*t)+0.15*(random(0)-0.5)*exp(-9*t)':s=48000:d=0.45",
             "highpass=f=120,aecho=0.6:0.4:30:0.25", 0.45),
    "impact": ("anoisesrc=c=white:a=0.9:d=0.35:r=48000", "lowpass=f=2500,afade=t=out:st=0.02:d=0.33,volume=0.8", 0.35),
    "explosion": ("anoisesrc=c=brown:a=1.0:d=2.6:r=48000",
                  "lowpass=f=700,afade=t=in:d=0.02,afade=t=out:st=0.15:d=2.4,volume=2.2", 2.6),
    "thump": ("aevalsrc='0.9*sin(2*PI*(55-20*t)*t)*exp(-3.5*t)':s=48000:d=1.2", "volume=1.2", 1.2),
    "whoosh": ("anoisesrc=c=pink:a=0.6:d=0.5:r=48000", "bandpass=f=900:w=1.2,afade=t=in:d=0.3,afade=t=out:st=0.3:d=0.2,volume=0.5", 0.5),
}


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, creationflags=NOWIN)


def _dur(ffprobe, path):
    r = _run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path])
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def cues(run, tools=None):
    """[(time_s, sound, gain)] for the whole edit, plus the edit length."""
    from .core import load_config, load_json
    tools = tools or load_config()[0]
    ffprobe = tools.get("ffprobe") or os.path.join(os.path.dirname(tools["ffmpeg"]), "ffprobe" + os.path.splitext(tools["ffmpeg"])[1])
    recipe = load_json(os.path.join(run, "comp_recipe.json"))
    out, t0 = [], 0.0
    for k, sc in enumerate(recipe["scenes"]):
        sid = sc["id"]
        clip = next((os.path.join(run, "work", sid, "comp", f) for f in ("comp.mp4", f"{sid}.mp4", "scene.mp4")
                     if os.path.isfile(os.path.join(run, "work", sid, "comp", f))), None)
        sl = load_json(os.path.join(run, "scenes", sid, "shotlist.json"))
        d = (_dur(ffprobe, clip) if clip else None) or sl["duration_s"]
        if k:
            out.append((round(t0 - 0.15, 3), "whoosh", 0.5))
        for e in sl.get("fire", []):
            out.append((round(t0 + e["t"], 3), "beam", 0.55))
            out.append((round(t0 + e["t"] + e.get("dur", 0.35), 3), "impact", 0.45))
        log = os.path.join(run, "work", sid, "fx", "job.log")
        if os.path.isfile(log):
            for m in re.finditer(r"FX_FINAL_HIT (\d+)", open(log, encoding="utf-8", errors="replace").read()):
                tt = t0 + (int(m.group(1)) - 1) / sl.get("fps", 24)
                out += [(round(tt, 3), "explosion", 1.0), (round(tt, 3), "thump", 1.0)]
        t0 += d
    return sorted(out), t0


def build(run, tools=None, log=print):
    from .core import load_config
    tools = tools or load_config()[0]
    ff = tools["ffmpeg"]
    edit = os.path.join(run, "edit")
    sdir = os.path.join(edit, "sfx")
    os.makedirs(sdir, exist_ok=True)
    for name, (src, flt, d) in SOUNDS.items():
        p = os.path.join(sdir, name + ".wav")
        if not os.path.isfile(p):
            r = _run([ff, "-y", "-loglevel", "error", "-f", "lavfi", "-i", src, "-af", flt, "-t", str(d), "-ac", "2", "-ar", str(SR), p])
            if r.returncode:
                raise RuntimeError(f"sfx {name}: {r.stderr[-300:]}")
    cs, length = cues(run, tools)
    with open(os.path.join(edit, "cues.json"), "w", encoding="utf-8") as f:
        json.dump({"length_s": round(length, 3), "cues": cs}, f, indent=1)
    # bed: low drone for the whole edit
    bed = os.path.join(sdir, "bed.wav")
    _run([ff, "-y", "-loglevel", "error", "-f", "lavfi", "-i",
          f"aevalsrc='0.12*sin(2*PI*41*t)+0.08*sin(2*PI*61.5*t+sin(2*PI*0.1*t))':s={SR}:d={length + 1:.2f}",
          "-af", "lowpass=f=180,afade=t=in:d=1.5", "-ac", "2", bed])
    ins, flt = ["-i", bed], ["[0]volume=1.0[b]"]
    labels = ["[b]"]
    for k, (t, s, g) in enumerate(cs):
        if t < 0 or t > length:
            continue
        ins += ["-i", os.path.join(sdir, s + ".wav")]
        ms = int(t * 1000)
        flt.append(f"[{len(labels)}]adelay={ms}|{ms},volume={g}[c{k}]")
        labels.append(f"[c{k}]")
    flt.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0:dropout_transition=0,atrim=0:{length:.3f},"
               "loudnorm=I=-14:TP=-1:LRA=11[m]")
    mix = os.path.join(edit, "mix.wav")
    r = _run([ff, "-y", "-loglevel", "error", *ins, "-filter_complex", ";".join(flt), "-map", "[m]", "-ar", str(SR), mix])
    if r.returncode:
        raise RuntimeError("mix: " + r.stderr[-400:])
    final = os.path.join(edit, "final.mp4")
    out = os.path.join(edit, "final_audio.mp4")
    r = _run([ff, "-y", "-loglevel", "error", "-i", final, "-i", mix, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
              "-c:a", "aac", "-b:a", "192k", "-shortest", out])
    if r.returncode:
        raise RuntimeError("mux: " + r.stderr[-400:])
    log(f"audio: {len(cs)} cues over {length:.1f} s -> {os.path.relpath(out, run)}")
    return out


if __name__ == "__main__":
    import sys
    build(sys.argv[1])
