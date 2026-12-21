#!/usr/bin/env python3
"""Unified Hollywood delivery wrapper: grade -> low-end audio -> dual MP4 mux -> ffprobe -> 16-tile sheet."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def _nowin() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def deliver(
    raw_dir: str,
    out_dir: str,
    fps: int = 24,
    duration: float | None = None,
    grade: bool = True,
    audio: bool = True,
    name: str = "hollywood",
    audio_preset: str = "orbital_battle",
    extract_cuts: int = 0,
) -> dict:
    raw_p = Path(raw_dir)
    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)
    frames = sorted(p for p in raw_p.iterdir() if p.suffix.lower() == ".png")
    if not frames:
        raise FileNotFoundError(f"No PNG frames found in {raw_dir}")

    dur = float(duration) if duration is not None else len(frames) / float(fps)
    seq_dir = out_p / "_seq"
    if seq_dir.exists():
        shutil.rmtree(seq_dir)
    seq_dir.mkdir(parents=True, exist_ok=True)

    if grade:
        from step4_fx import hollywood_grade

        graded_dir = out_p / "_graded"
        if graded_dir.exists():
            shutil.rmtree(graded_dir)
        hollywood_grade.process_dir(str(raw_p), str(graded_dir))
        src_frames = sorted(p for p in graded_dir.iterdir() if p.suffix.lower() == ".png")
    else:
        src_frames = frames

    for idx, fp in enumerate(src_frames):
        shutil.copy2(fp, seq_dir / f"f{idx:04d}.png")

    audio_stats = None
    wav_path = out_p / "battle_mix.wav"
    if audio:
        from harness import audio_synth

        audio_stats = audio_synth.generate_mix(str(wav_path), duration=dur, preset=audio_preset)

    mp4_full = out_p / f"{name}.mp4"
    mp4_muted = out_p / f"{name}_muted.mp4"

    cmd_full = [
        "ffmpeg", "-y", "-framerate", str(fps), "-start_number", "0",
        "-i", str(seq_dir / "f%04d.png"),
    ]
    if audio and wav_path.is_file():
        cmd_full += ["-i", str(wav_path), "-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd_full += [
        "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(mp4_full),
    ]
    subprocess.run(cmd_full, check=True, capture_output=True, text=True, creationflags=_nowin())

    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp4_full), "-c:v", "copy", "-an", "-movflags", "+faststart", str(mp4_muted)],
        check=True, capture_output=True, text=True, creationflags=_nowin(),
    )

    probes = {}
    for p in (mp4_full, mp4_muted):
        pr = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,duration:format=duration,size",
             "-of", "json", str(p)],
            check=True, capture_output=True, text=True, creationflags=_nowin(),
        )
        probes[p.name] = json.loads(pr.stdout or "{}")

    sheet = out_p / "final_timeline_16.jpg"
    tile_fps = max(0.05, 16.0 / max(dur, 0.5))
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_full),
         "-vf", f"fps={tile_fps:.4f},scale=480:-1,tile=4x4:padding=4:margin=4:color=black",
         "-frames:v", "1", str(sheet)],
        check=True, capture_output=True, text=True, creationflags=_nowin(),
    )

    cut_frames = []
    if extract_cuts > 0:
        cut_dur = dur / float(extract_cuts)
        for ci in range(extract_cuts):
            ts = max(0.0, min(dur - 0.1, (ci + 0.55) * cut_dur))
            cpath = out_p / f"final_C{ci + 1:02d}.png"
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(mp4_full),
                 "-frames:v", "1", str(cpath)],
                check=True, capture_output=True, text=True, creationflags=_nowin(),
            )
            cut_frames.append(str(cpath))

    manifest = {
        "schema": "sfcp.hollywood_deliver.v1",
        "name": name,
        "frames": len(src_frames),
        "fps": fps,
        "duration_s": round(dur, 3),
        "graded": grade,
        "audio_preset": audio_preset if audio else None,
        "audio": audio_stats,
        "outputs": {
            "master_mp4": str(mp4_full),
            "muted_mp4": str(mp4_muted),
            "timeline_16": str(sheet),
            "cut_frames": cut_frames,
            "wav": str(wav_path) if audio and wav_path.is_file() else None,
        },
        "ffprobe": probes,
    }
    mf_path = out_p / "deliver_manifest.json"
    mf_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main() -> int:
    ap = argparse.ArgumentParser(description="Hollywood finishing & dual MP4 delivery")
    ap.add_argument("--raw-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--duration", type=float, default=None)
    ap.add_argument("--no-grade", action="store_true")
    ap.add_argument("--no-audio", action="store_true")
    ap.add_argument("--name", default="hollywood")
    ap.add_argument("--preset", default="orbital_battle")
    ap.add_argument("--extract-cuts", type=int, default=0)
    args = ap.parse_args()
    mf = deliver(
        raw_dir=args.raw_dir,
        out_dir=args.out_dir,
        fps=args.fps,
        duration=args.duration,
        grade=not args.no_grade,
        audio=not args.no_audio,
        name=args.name,
        audio_preset=args.preset,
        extract_cuts=args.extract_cuts,
    )
    print(json.dumps(mf, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
