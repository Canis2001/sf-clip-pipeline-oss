"""Standalone procedural Hollywood low-end sound design synthesizer.

Generalized from the orbital battle production pipeline (zero machine paths, pure NumPy + stdlib).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import wave

import numpy as np

SR = 48000


def fft_lowpass(x: np.ndarray, cutoff_hz: float, order: int = 4, sr: int = SR) -> np.ndarray:
    n = len(x)
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
        resp = 1.0 / np.sqrt(1.0 + (freqs / max(cutoff_hz, 1.0)) ** (2 * order))
    return np.fft.irfft(np.fft.rfft(x) * resp, n=n)


def fft_bandpass(x: np.ndarray, low_hz: float, high_hz: float, order: int = 3, sr: int = SR) -> np.ndarray:
    n = len(x)
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
        hp = 1.0 / np.sqrt(1.0 + (max(low_hz, 1.0) / np.maximum(freqs, 1e-6)) ** (2 * order))
        lp = 1.0 / np.sqrt(1.0 + (freqs / max(high_hz, 1.0)) ** (2 * order))
    hp[0] = 0.0
    return np.fft.irfft(np.fft.rfft(x) * (hp * lp), n=n)


def colored_noise(rng: np.random.Generator, n: int, alpha: float, sr: int = SR) -> np.ndarray:
    spec = np.fft.rfft(rng.standard_normal(n))
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    scale = np.ones_like(freqs)
    scale[1:] = 1.0 / (freqs[1:] ** (alpha / 2.0))
    scale[0] = 0.0
    out = np.fft.irfft(spec * scale, n=n)
    std = float(np.std(out))
    return out / std if std > 1e-12 else out


def pan_stereo(mono: np.ndarray, pan) -> np.ndarray:
    angle = (np.clip(pan, -1.0, 1.0) + 1.0) * (math.pi / 4.0)
    out = np.empty((len(mono), 2), dtype=np.float64)
    out[:, 0] = mono * np.cos(angle)
    out[:, 1] = mono * np.sin(angle)
    return out


def env_smooth(n: int, attack_s: float, release_s: float, sr: int = SR) -> np.ndarray:
    env = np.ones(n, dtype=np.float64)
    a_n = min(n, max(1, int(round(attack_s * sr))))
    r_n = min(n, max(1, int(round(release_s * sr))))
    if a_n > 1:
        env[:a_n] = 0.5 * (1.0 - np.cos(np.pi * np.linspace(0.0, 1.0, a_n)))
    if r_n > 1:
        env[-r_n:] *= 0.5 * (1.0 + np.cos(np.pi * np.linspace(0.0, 1.0, r_n)))
    return env


def _place(mix: np.ndarray, seg: np.ndarray, start_s: float, sr: int = SR) -> None:
    idx0 = int(round(start_s * sr))
    if idx0 >= len(mix):
        return
    src_start = max(0, -idx0)
    dst_start = max(0, idx0)
    count = min(len(seg) - src_start, len(mix) - dst_start)
    if count > 0:
        mix[dst_start : dst_start + count] += seg[src_start : src_start + count]


def _soft_sat(x: np.ndarray, drive: float = 1.5) -> np.ndarray:
    return np.tanh(x * drive) / math.tanh(drive)


def _saw(phase: np.ndarray) -> np.ndarray:
    return 2.0 * ((phase / (2.0 * np.pi)) % 1.0) - 1.0


def _build_orbital_battle(duration: float, rng: np.random.Generator, sr: int = SR) -> np.ndarray:
    n_total = max(1, int(round(duration * sr)))
    mix = np.zeros((n_total, 2), dtype=np.float64)
    scale_t = duration / 18.0

    # Ambient sub-bass engine bed across full duration
    t = np.arange(n_total, dtype=np.float64) / sr
    f1 = 44.0 + 5.5 * np.sin(2.0 * np.pi * 0.31 * t)
    f2 = 54.0 + 6.5 * np.sin(2.0 * np.pi * 0.19 * t + 1.1)
    ph1 = 2.0 * np.pi * np.cumsum(f1) / sr
    ph2 = 2.0 * np.pi * np.cumsum(f2) / sr
    rumble_l = fft_bandpass(colored_noise(rng, n_total, 2.0, sr), 34.0, 72.0, 3, sr)
    rumble_r = fft_bandpass(colored_noise(rng, n_total, 2.0, sr), 34.0, 72.0, 3, sr)
    drone_env = env_smooth(n_total, min(0.75, duration * 0.2), min(0.5, duration * 0.2), sr)
    mix += np.column_stack([
        (0.55 * np.sin(ph1) + 0.35 * np.sin(ph2 + 0.3) + 0.45 * rumble_l) * drone_env * 0.36,
        (0.55 * np.sin(ph1 + 0.4) + 0.35 * np.sin(ph2 - 0.2) + 0.45 * rumble_r) * drone_env * 0.36,
    ])

    # Low brass chord swell (~0..27% of clip)
    n_ch = max(1, int(round(min(duration, 4.9 * scale_t) * sr)))
    t_ch = np.arange(n_ch, dtype=np.float64) / sr
    chord = np.zeros((n_ch, 2), dtype=np.float64)
    for f0, w in ((36.71, 0.45), (55.0, 0.38), (87.31, 0.30)):
        for cents, p in ((-11.0, -0.45), (0.0, 0.0), (11.0, 0.45)):
            freq = f0 * (2.0 ** (cents / 1200.0))
            ph = 2.0 * np.pi * np.cumsum(freq * (1.0 + 0.002 * np.sin(2.0 * np.pi * 0.45 * t_ch))) / sr
            chord += pan_stereo(_saw(ph) * w / 3.0, p)
    chord[:, 0] = fft_lowpass(chord[:, 0], 260.0, 4, sr)
    chord[:, 1] = fft_lowpass(chord[:, 1], 260.0, 4, sr)
    _place(mix, chord * env_smooth(n_ch, min(0.4, n_ch / sr * 0.3), min(0.8, n_ch / sr * 0.3), sr)[:, None] * 0.46, 0.0, sr)

    # Shield impacts (~29%..40%)
    for rel_t, pan in ((5.2, -0.25), (5.9, 0.18), (6.5, -0.12)):
        ts = rel_t * scale_t
        if ts >= duration:
            continue
        n_b = max(1, int(round(min(0.58, duration - ts) * sr)))
        tb = np.arange(n_b, dtype=np.float64) / sr
        f_drop = 34.0 + 106.0 * np.exp(-tb / 0.042)
        sub = np.sin(2.0 * np.pi * np.cumsum(f_drop) / sr) * np.exp(-tb / 0.16)
        punch = fft_bandpass(colored_noise(rng, n_b, 2.0, sr), 38.0, 210.0, 3, sr) * np.exp(-tb / 0.065)
        body = fft_lowpass(_soft_sat(sub * 0.85 + punch * 0.55, 1.8), 260.0, 4, sr)
        _place(mix, pan_stereo(body * env_smooth(n_b, 0.004, 0.08, sr) * 0.90, pan), ts, sr)

    # Sweeping energy beam (~51%..69%)
    t_beam = 9.2 * scale_t
    if t_beam < duration:
        dur_b = min(3.25 * scale_t, duration - t_beam)
        nb = max(1, int(round(dur_b * sr)))
        tb = np.arange(nb, dtype=np.float64) / sr
        fb = 112.0 + 18.0 * np.sin(2.0 * np.pi * 0.55 * tb)
        phb = 2.0 * np.pi * np.cumsum(fb) / sr
        beam = fft_bandpass(0.60 * np.sin(phb) + 0.40 * np.sin(1.5 * phb + 0.3) + 0.22 * _saw(phb), 85.0, 280.0, 3, sr)
        beam *= env_smooth(nb, min(0.18, dur_b * 0.2), min(0.25, dur_b * 0.2), sr)
        _place(mix, pan_stereo(beam * 0.72, np.linspace(-0.68, 0.68, nb)), t_beam, sr)

    # Climax shockwave detonation (~75%)
    t_det = 13.6 * scale_t
    if t_det < duration:
        dur_s = min(1.6 * scale_t, duration - t_det)
        ns = max(1, int(round(dur_s * sr)))
        ts = np.arange(ns, dtype=np.float64) / sr
        fs = 28.0 + 60.0 * np.exp(-ts / 0.09)
        shock_sub = np.sin(2.0 * np.pi * np.cumsum(fs) / sr) * np.exp(-ts / 0.55)
        shock_slam = fft_bandpass(colored_noise(rng, ns, 2.0, sr), 28.0, 175.0, 3, sr) * np.exp(-ts / 0.28)
        shock = fft_lowpass(_soft_sat(shock_sub * 0.95 + shock_slam * 0.85, 1.9), 220.0, 4, sr)
        _place(mix, pan_stereo(shock * env_smooth(ns, 0.004, min(0.35, dur_s * 0.4), sr) * 1.15, 0.0), t_det, sr)

        # Rolling fireball roar
        dur_r = min(4.1 * scale_t, duration - t_det)
        nr = max(1, int(round(dur_r * sr)))
        tr = np.arange(nr, dtype=np.float64) / sr
        rl = fft_bandpass(colored_noise(rng, nr, 2.0, sr), 30.0, 230.0, 3, sr)
        rr = fft_bandpass(colored_noise(rng, nr, 2.0, sr), 30.0, 230.0, 3, sr)
        env_r = env_smooth(nr, min(0.08, dur_r * 0.15), min(1.15, dur_r * 0.35), sr) * np.exp(-tr / max(0.5, 2.6 * scale_t))
        _place(mix, np.column_stack([rl * env_r, rr * env_r]) * 0.72, t_det, sr)

    return mix


def _build_orbital_siege_60s(duration: float, rng: np.random.Generator, sr: int = SR) -> np.ndarray:
    """10-cut 60.0s low-end orbital siege sound design (>95% energy below 500 Hz)."""
    n_total = max(1, int(round(duration * sr)))
    mix = np.zeros((n_total, 2), dtype=np.float64)
    sc = duration / 60.0

    # Continuous deep orbital engine bed (30-68 Hz)
    t = np.arange(n_total, dtype=np.float64) / sr
    f1 = 38.0 + 4.5 * np.sin(2.0 * np.pi * 0.14 * t)
    f2 = 48.0 + 5.5 * np.sin(2.0 * np.pi * 0.09 * t + 0.9)
    ph1 = 2.0 * np.pi * np.cumsum(f1) / sr
    ph2 = 2.0 * np.pi * np.cumsum(f2) / sr
    bed_l = fft_bandpass(colored_noise(rng, n_total, 2.0, sr), 28.0, 68.0, 3, sr)
    bed_r = fft_bandpass(colored_noise(rng, n_total, 2.0, sr), 28.0, 68.0, 3, sr)
    bed_env = env_smooth(n_total, min(1.0, duration * 0.15), min(1.2, duration * 0.15), sr)
    mix += np.column_stack([
        (0.50 * np.sin(ph1) + 0.30 * np.sin(ph2 + 0.4) + 0.45 * bed_l) * bed_env * 0.28,
        (0.50 * np.sin(ph1 + 0.35) + 0.30 * np.sin(ph2 - 0.25) + 0.45 * bed_r) * bed_env * 0.28,
    ])

    def _add_chord(start_s: float, dur_s: float, freqs, gain: float, cutoff: float = 240.0):
        ts = start_s * sc
        if ts >= duration:
            return
        nc = max(1, int(round(min(dur_s * sc, duration - ts) * sr)))
        tc = np.arange(nc, dtype=np.float64) / sr
        ch = np.zeros((nc, 2), dtype=np.float64)
        for f0, w in freqs:
            for cents, p in ((-10.0, -0.45), (0.0, 0.0), (10.0, 0.45)):
                freq = f0 * (2.0 ** (cents / 1200.0))
                ph = 2.0 * np.pi * np.cumsum(freq * (1.0 + 0.002 * np.sin(2.0 * np.pi * 0.38 * tc))) / sr
                ch += pan_stereo(_saw(ph) * w / 3.0, p)
        ch[:, 0] = fft_lowpass(ch[:, 0], cutoff, 4, sr)
        ch[:, 1] = fft_lowpass(ch[:, 1], cutoff, 4, sr)
        _place(mix, ch * env_smooth(nc, min(0.8, nc / sr * 0.3), min(1.1, nc / sr * 0.35), sr)[:, None] * gain, ts, sr)

    def _add_thud(start_s: float, f_hi: float, f_lo: float, dur_s: float, pan: float, gain: float, cutoff: float = 260.0):
        ts = start_s * sc
        if ts >= duration:
            return
        nb = max(1, int(round(min(dur_s, duration - ts) * sr)))
        tb = np.arange(nb, dtype=np.float64) / sr
        fd = f_lo + (f_hi - f_lo) * np.exp(-tb / max(0.02, dur_s * 0.08))
        sub = np.sin(2.0 * np.pi * np.cumsum(fd) / sr) * np.exp(-tb / max(0.05, dur_s * 0.32))
        punch = fft_bandpass(colored_noise(rng, nb, 2.0, sr), 32.0, min(280.0, cutoff), 3, sr) * np.exp(-tb / max(0.03, dur_s * 0.16))
        body = fft_lowpass(_soft_sat(sub * 0.85 + punch * 0.60, 1.8), cutoff, 4, sr)
        _place(mix, pan_stereo(body * env_smooth(nb, 0.004, min(0.18, dur_s * 0.25), sr) * gain, pan), ts, sr)

    def _add_whoosh(start_s: float, dur_s: float, p0: float, p1: float, f_top: float, f_bot: float, gain: float):
        ts = start_s * sc
        if ts >= duration:
            return
        nf = max(1, int(round(min(dur_s * sc, duration - ts) * sr)))
        tf = np.arange(nf, dtype=np.float64) / sr
        tr = tf - (nf / sr) * 0.5
        dop = 0.5 - 0.5 * np.tanh(tr / max(0.12, (nf / sr) * 0.18))
        freq = f_bot + (f_top - f_bot) * dop
        ph = 2.0 * np.pi * np.cumsum(freq) / sr
        tone = fft_lowpass(0.55 * np.sin(ph) + 0.30 * np.sin(ph * 1.018) + 0.20 * np.sin(2.0 * ph), 320.0, 4, sr)
        air = fft_bandpass(colored_noise(rng, nf, 1.5, sr), 70.0, 380.0, 3, sr)
        env = np.exp(-0.5 * (tr / max(0.18, (nf / sr) * 0.26)) ** 2) * env_smooth(nf, min(0.18, nf / sr * 0.2), min(0.22, nf / sr * 0.25), sr)
        _place(mix, pan_stereo((tone * 0.60 + air * 0.42) * env * gain, np.linspace(p0, p1, nf)), ts, sr)

    def _add_beam(start_s: float, dur_s: float, base_hz: float, p0: float, p1: float, gain: float):
        ts = start_s * sc
        if ts >= duration:
            return
        nb = max(1, int(round(min(dur_s * sc, duration - ts) * sr)))
        tb = np.arange(nb, dtype=np.float64) / sr
        fb = base_hz + 14.0 * np.sin(2.0 * np.pi * 0.48 * tb) + 5.0 * np.sin(2.0 * np.pi * 3.1 * tb)
        ph = 2.0 * np.pi * np.cumsum(fb) / sr
        beam = fft_bandpass(0.60 * np.sin(ph) + 0.42 * np.sin(1.5 * ph + 0.3) + 0.24 * _saw(ph), 75.0, 290.0, 3, sr)
        beam *= env_smooth(nb, min(0.18, nb / sr * 0.15), min(0.28, nb / sr * 0.2), sr)
        _place(mix, pan_stereo(beam * gain, np.linspace(p0, p1, nb)), ts, sr)

    # C01 (0-6s): Orbital arrival low brass swell
    _add_chord(0.2, 6.2, ((36.71, 0.48), (55.0, 0.40), (73.42, 0.28)), 0.48, 240.0)
    # C02 (6-12s): Viper raider scramble whooshes
    for st, p0, p1 in ((6.4, -0.85, 0.78), (7.6, 0.85, -0.72), (8.9, -0.75, 0.85), (10.1, 0.72, -0.82)):
        _add_whoosh(st, 1.9, p0, p1, 165.0, 72.0, 0.56)
    # C03 (12-18s): Point-defense flak bursts
    for i, st in enumerate((12.3, 12.9, 13.5, 14.1, 14.7, 15.3, 16.0, 16.7, 17.3)):
        _add_thud(st, 135.0, 40.0, 0.45, -0.45 + 0.11 * i, 0.56, 290.0)
    # C04 (18-24s): Heavy siege broadside & localized hex shield impacts
    for st, pan in ((18.5, -0.25), (19.6, 0.22), (20.7, -0.10), (21.6, 0.16)):
        _add_thud(st, 142.0, 34.0, 0.62, pan, 0.82, 260.0)
        _add_thud(st + 0.28, 196.0, 64.0, 0.72, -pan * 0.8, 0.46, 360.0)
    _add_beam(21.4, 2.5, 58.0, -0.25, 0.25, 0.52)
    # C05 (24-30s): Trench dive & escort flank rumble
    _add_whoosh(24.2, 3.2, -0.82, 0.85, 150.0, 66.0, 0.64)
    _add_whoosh(26.6, 3.0, 0.80, -0.82, 142.0, 62.0, 0.60)
    # C06 (30-36s): Over-the-saucer counter-fire beam + triple torpedoes
    _add_beam(30.3, 4.4, 110.0, -0.68, 0.68, 0.70)
    for st, pan in ((32.1, -0.22), (33.0, 0.0), (33.9, 0.24)):
        _add_thud(st, 118.0, 36.0, 0.58, pan, 0.78, 300.0)
    # C07 (36-42s): Sequential turret detonation booms
    for st, pan, g in ((36.5, -0.30, 0.74), (37.7, 0.24, 0.82), (39.0, -0.12, 0.90), (40.4, 0.16, 0.96)):
        _add_thud(st, 96.0, 30.0, 0.82, pan, g, 250.0)
    # C08 (42-48s): Final converging dual-beam reactor overload swell
    _add_beam(42.2, 5.4, 96.0, -0.50, 0.50, 0.62)
    _add_beam(42.6, 5.0, 144.0, 0.50, -0.50, 0.42)
    _add_chord(43.0, 5.0, ((41.20, 0.40), (61.74, 0.34), (92.50, 0.24)), 0.46, 260.0)
    # C09 (48-54s): Catastrophic hull breach detonation + rolling fireball + flyby
    _add_thud(48.1, 88.0, 26.0, 1.9, 0.0, 1.15, 220.0)
    t_roar = 48.2 * sc
    if t_roar < duration:
        nr = max(1, int(round(min(5.6 * sc, duration - t_roar) * sr)))
        tr = np.arange(nr, dtype=np.float64) / sr
        rl = fft_bandpass(colored_noise(rng, nr, 2.0, sr), 28.0, 215.0, 3, sr)
        rr = fft_bandpass(colored_noise(rng, nr, 2.0, sr), 28.0, 215.0, 3, sr)
        er = env_smooth(nr, min(0.10, nr / sr * 0.15), min(1.4, nr / sr * 0.35), sr) * np.exp(-tr / max(0.8, 3.2 * sc))
        _place(mix, np.column_stack([rl * er, rr * er]) * 0.72, t_roar, sr)
    _add_whoosh(49.8, 3.6, 0.88, -0.88, 154.0, 74.0, 0.66)
    # C10 (54-60s): Victory pull-back over planet dawn (warm low resolve)
    _add_chord(53.6, 6.4, ((36.71, 0.46), (55.0, 0.38), (73.42, 0.30)), 0.42, 230.0)
    return mix


def measure_true_peak_4x(stereo: np.ndarray) -> float:
    n = len(stereo)
    n4 = n * 4
    peak = 0.0
    for ch in range(2):
        spec = np.fft.rfft(stereo[:, ch])
        spec_pad = np.zeros(n4 // 2 + 1, dtype=spec.dtype)
        spec_pad[: len(spec)] = spec * 4.0
        up = np.fft.irfft(spec_pad, n=n4)
        peak = max(peak, float(np.max(np.abs(up))))
    return peak


def compute_band_energies(stereo: np.ndarray, sr: int = SR) -> dict[str, float]:
    bands = [
        ("0-80 Hz", 0.0, 80.0),
        ("80-250 Hz", 80.0, 250.0),
        ("250-500 Hz", 250.0, 500.0),
        ("500-2000 Hz", 500.0, 2000.0),
        ("2000-24000 Hz", 2000.0, float(sr // 2)),
    ]
    freqs = np.fft.rfftfreq(len(stereo), d=1.0 / sr)
    power = np.abs(np.fft.rfft(stereo[:, 0])) ** 2 + np.abs(np.fft.rfft(stereo[:, 1])) ** 2
    total = float(np.sum(power))
    out: dict[str, float] = {}
    for label, flo, fhi in bands:
        mask = (freqs >= flo) & (freqs <= fhi if fhi >= sr // 2 else freqs < fhi)
        out[label] = 100.0 * float(np.sum(power[mask])) / total if total > 0 else 0.0
    return out


def generate_mix(
    out_path: str,
    duration: float = 18.0,
    seed: int = 42,
    preset: str = "orbital_battle",
    target_peak_dbtp: float = -1.2,
    sr: int = SR,
) -> dict:
    """Synthesize a stereo 16-bit PCM WAV mix and return measured loudness/FFT metrics."""
    rng = np.random.default_rng(seed)
    if preset == "orbital_battle":
        mix = _build_orbital_battle(float(duration), rng, sr=sr)
    elif preset == "orbital_siege_60s":
        mix = _build_orbital_siege_60s(float(duration), rng, sr=sr)
    else:
        raise ValueError(f"Unsupported audio preset: {preset}")

    fade_n = min(len(mix), max(1, int(round(min(0.3, duration * 0.15) * sr))))
    mix[-fade_n:] *= (0.5 * (1.0 + np.cos(np.pi * np.linspace(0.0, 1.0, fade_n))))[:, None]
    mix -= np.mean(mix, axis=0, keepdims=True)

    raw_tp = measure_true_peak_4x(mix)
    if raw_tp > 1e-12:
        mix *= (10.0 ** (target_peak_dbtp / 20.0)) / raw_tp

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    pcm = np.clip(np.round(mix * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())

    final_tp = measure_true_peak_4x(mix)
    final_dbtp = 20.0 * math.log10(max(final_tp, 1e-12))
    rms = float(np.sqrt(np.mean(mix ** 2)))
    rms_dbfs = 20.0 * math.log10(max(rms, 1e-12))
    bands = compute_band_energies(mix, sr=sr)
    sub_500 = bands["0-80 Hz"] + bands["80-250 Hz"] + bands["250-500 Hz"]
    return {
        "out_path": out_path,
        "duration_s": float(duration),
        "sample_rate": sr,
        "channels": 2,
        "frames": int(len(mix)),
        "bytes": int(os.path.getsize(out_path)),
        "rms_dbfs": round(rms_dbfs, 2),
        "true_peak_dbtp": round(final_dbtp, 2),
        "sub_500hz_pct": round(sub_500, 2),
        "bands": {k: round(v, 2) for k, v in bands.items()},
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Procedural Hollywood low-end audio mix generator")
    ap.add_argument("--out", required=True, help="Output WAV path")
    ap.add_argument("--duration", type=float, default=18.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--preset", default="orbital_battle")
    ap.add_argument("--peak-dbtp", type=float, default=-1.2)
    args = ap.parse_args()
    stats = generate_mix(args.out, duration=args.duration, seed=args.seed, preset=args.preset, target_peak_dbtp=args.peak_dbtp)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
