"""Heavy, low-frequency cinematic audio mix for fleet_fable v09.

Replaces the cheesy 1980s Atari high-pitch 'pew-pew' laser sweep from sfcp-fleet's
beam.wav (explicit user & coordinator directive #44) with cinema-weight low-frequency SFX:
  - rumble_bed: deep sub-bass orbital engine drone + brown-noise space hum (30-140 Hz)
  - cannon:     heavy muffled naval railgun/plasma thud (sub punch 135->38 Hz + filtered crack, ZERO pew-pew!)
  - impact:     metallic hull crunch + low-mid kinetic thump
  - explosion:  massive deep rolling shockwave (layered lowpass brown noise + sub boom 58->22 Hz)
  - aftershock: deep secondary low-end rumble + filtered high electrical crackle (c45 lightning)
  - swell:      deep subtle low-pass cut transition swell

Note: public OSS preview `fleet_fable_final_v09_480p.mp4` is strictly MUTED (-an).
"""
import argparse
import json
import os
import shutil
import subprocess

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DEFAULT_ROOT = os.environ.get("FLEET_ROOT", "D:/ai_tmp/fleet_fable")
SR = 48000


def find_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    cand = os.environ.get("FFMPEG_EXE", "")
    if cand and os.path.exists(cand):
        return cand
    raise FileNotFoundError("ffmpeg not found")


def make_heavy_sfx_kit(ff, sfx_dir, length):
    os.makedirs(sfx_dir, exist_ok=True)
    specs = {
        # Deep ominous orbital engine rumble (low-passed brown noise + 34/51 Hz sub drone)
        "bed": (
            f"anoisesrc=c=brown:a=0.42:d={length + 1.0:.2f}:r={SR}",
            "lowpass=f=135,highpass=f=24,volume=1.55,aecho=0.7:0.6:80:0.35,afade=t=in:d=0.9",
            length + 1.0,
        ),
        # Heavy muffled capital cannon thud (deep sub drop + brief low-mid punch, NO pitch-sweep laser!)
        "cannon": (
            f"aevalsrc='0.95*sin(2*PI*(128*t-165*t*t)*exp(-2.8*t))*exp(-6.2*t)+0.45*sin(2*PI*46*t)*exp(-5.0*t)+0.28*(random(0)-0.5)*exp(-18*t)':s={SR}:d=0.58",
            "lowpass=f=680,highpass=f=26,acompressor=threshold=-14dB:ratio=4,volume=1.35",
            0.58,
        ),
        # Heavy hull kinetic crunch / shield thump
        "impact": (
            f"anoisesrc=c=brown:a=0.95:d=0.48:r={SR}",
            "lowpass=f=920,highpass=f=35,afade=t=in:d=0.006,afade=t=out:st=0.04:d=0.44,volume=1.25",
            0.48,
        ),
        # Massive deep rolling space explosion shockwave
        "explosion": (
            f"anoisesrc=c=brown:a=1.0:d=3.6:r={SR}",
            "lowpass=f=390,highpass=f=22,afade=t=in:d=0.015,afade=t=out:st=0.35:d=3.25,aecho=0.7:0.5:110|240:0.35|0.22,volume=3.1",
            3.6,
        ),
        # Deep chest-hitting sub-bass shockwave boom
        "sub_boom": (
            f"aevalsrc='1.0*sin(2*PI*(62-17*t)*t)*exp(-2.4*t)+0.5*(random(0)-0.5)*exp(-7*t)':s={SR}:d=1.8",
            "lowpass=f=180,highpass=f=20,volume=1.75",
            1.8,
        ),
        # Subtle filtered electrical arc crackle (for c45 blue lightning)
        "crackle": (
            f"anoisesrc=c=white:a=0.32:d=1.2:r={SR}",
            "bandpass=f=2600:w=1600,tremolo=f=19:d=0.9,afade=t=in:d=0.08,afade=t=out:st=0.3:d=0.9,volume=0.38",
            1.2,
        ),
        # Deep muffled transition swell
        "swell": (
            f"anoisesrc=c=brown:a=0.65:d=0.72:r={SR}",
            "lowpass=f=280,highpass=f=28,afade=t=in:d=0.38,afade=t=out:st=0.38:d=0.34,volume=0.85",
            0.72,
        ),
    }
    for name, (src, flt, dur) in specs.items():
        out = os.path.join(sfx_dir, f"{name}.wav")
        cmd = [ff, "-y", "-loglevel", "error", "-f", "lavfi", "-i", src, "-af", flt, "-t", f"{dur:.3f}", "-ac", "2", "-ar", str(SR), out]
        r = subprocess.run(cmd, capture_output=True, text=True, creationflags=NOWIN)
        if r.returncode != 0:
            raise RuntimeError(f"heavy sfx '{name}' failed: {r.stderr[-400:]}")
    return sfx_dir


def build_cues(table):
    cues = []
    cuts = table["cuts"]
    length = float(cuts[-1]["t1"]) - float(cuts[0]["t0"])
    t_base = float(cuts[0]["t0"])

    for idx, c in enumerate(cuts):
        t0 = float(c["t0"]) - t_base
        t1 = float(c["t1"]) - t_base
        if idx > 0:
            cues.append([round(max(0.0, t0 - 0.30), 3), "swell", 0.55, f"cut:{c['id']}"])
        if c["id"] == "c3" and c.get("plate"):
            for st in (t0 + 0.16, t0 + 0.52, t0 + 0.90, t0 + 1.22):
                if st < t1:
                    cues.append([round(st, 3), "cannon", 0.85, "turret:salvo"])
                    cues.append([round(min(length - 0.05, st + 0.18), 3), "impact", 0.48, "turret:thud"])
        for bi, b in enumerate(c.get("beams", [])):
            bt0 = float(b["t0"]) - t_base
            bt1 = float(b["t1"]) - t_base
            cues.append([round(bt0, 3), "cannon", 0.68, f"{c['id']}:cannon{bi}"])
            if b.get("hit", True):
                cues.append([round(min(bt1, bt0 + 0.14), 3), "impact", 0.62, f"{c['id']}:hit{bi}"])
        for xi, x in enumerate(c.get("fx", [])):
            xt0 = float(x["t0"]) - t_base
            if x.get("type") == "explosion":
                sc = float(x.get("scale", 0.6))
                if "scale_keys" in x:
                    sc = max(float(k[1]) for k in x["scale_keys"])
                if "cycle" in x:
                    cues.append([round(xt0, 3), "impact", 0.58, f"{c['id']}:fire{xi}"])
                elif sc >= 0.7:
                    cues.append([round(xt0, 3), "explosion", 1.15, f"{c['id']}:expl{xi}"])
                    cues.append([round(xt0, 3), "sub_boom", 1.10, f"{c['id']}:sub{xi}"])
                    if c["id"] == "c45" and xt0 + 1.65 < t1:
                        cues.append([round(xt0 + 1.65, 3), "crackle", 0.62, "c45:arc"])
                        cues.append([round(xt0 + 2.15, 3), "sub_boom", 0.68, "c45:aftershock"])
            elif x.get("type") == "flash" and float(x.get("peak", 0)) >= 0.35:
                cues.append([round(xt0, 3), "sub_boom", 0.50, f"{c['id']}:flash{xi}"])

    cues.sort(key=lambda r: r[0])
    return cues, round(length, 3)


def mix_audio(root, tag):
    table = json.load(open(os.path.join(root, "scene_table.json"), encoding="utf-8"))
    cues, length = build_cues(table)
    ff = find_ffmpeg()
    sfx_dir = os.path.join(root, "work", f"sfx_heavy_{tag}")
    make_heavy_sfx_kit(ff, sfx_dir, length)

    os.makedirs(os.path.join(root, "out"), exist_ok=True)
    cue_path = os.path.join(root, "work", f"cues_{tag}.json")
    with open(cue_path, "w", encoding="utf-8") as f:
        json.dump({"kit": "heavy_lowfreq_v09", "length_s": length, "cues": cues}, f, indent=2)

    bed = os.path.join(sfx_dir, "bed.wav")
    ins = ["-i", bed]
    flt = [f"[0]volume=0.95,atrim=0:{length:.3f},afade=t=out:st={max(0.0, length - 1.4):.3f}:d=1.4[b]"]
    labels = ["[b]"]
    for k, (t, s, g, _src) in enumerate(cues):
        if t < 0 or t >= length:
            continue
        ins += ["-i", os.path.join(sfx_dir, f"{s}.wav")]
        ms = int(round(t * 1000))
        flt.append(f"[{len(labels)}]adelay={ms}|{ms},volume={g}[c{k}]")
        labels.append(f"[c{k}]")

    flt.append(
        "".join(labels)
        + f"amix=inputs={len(labels)}:normalize=0:dropout_transition=0,"
        + f"atrim=0:{length:.3f},"
        + "lowpass=f=6500,loudnorm=I=-14:TP=-1:LRA=12[m]"
    )
    out_wav = os.path.join(root, "out", f"mix_{tag}.wav")
    cmd = [ff, "-y", "-loglevel", "error", *ins, "-filter_complex", ";".join(flt), "-map", "[m]", "-ar", str(SR), "-ac", "2", out_wav]
    r = subprocess.run(cmd, capture_output=True, text=True, creationflags=NOWIN)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg heavy audio mix failed: {r.stderr[-600:]}")
    print(f"HEAVY AUDIO OK: {len(cues)} cues, {length:.3f}s -> {out_wav}")
    return out_wav


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tag", default="v09", nargs="?")
    ap.add_argument("--root", default=DEFAULT_ROOT)
    args = ap.parse_args()
    mix_audio(args.root, args.tag)


if __name__ == "__main__":
    main()
