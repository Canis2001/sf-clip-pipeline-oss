#!/usr/bin/env python3
"""Fast NumPy/PIL Hollywood finishing pass (anamorphic flare streaks, 4-point star flare, CA, vignette, grain).

Uses Pillow for fast PNG I/O when installed, falling back to pure-NumPy Paeth PNG decoding.
"""
from __future__ import annotations

import argparse
import os
import struct
import zlib

import numpy as np


def _paeth(a, b, c):
    p = a + b - c
    pa = np.abs(p - a)
    pb = np.abs(p - b)
    pc = np.abs(p - c)
    return np.where((pa <= pb) & (pa <= pc), a, np.where(pb <= pc, b, c))


def read_png_float(path: str) -> np.ndarray:
    try:
        from PIL import Image  # type: ignore

        return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32) / 255.0
    except ImportError:
        pass
    with open(path, "rb") as f:
        if f.read(8) != b"\x89PNG\r\n\x1a\n":
            raise ValueError(f"Not a PNG: {path}")
        idat = bytearray()
        w = h = bit_depth = color_type = 0
        while True:
            raw_len = f.read(4)
            if len(raw_len) < 4:
                break
            length = struct.unpack(">I", raw_len)[0]
            ctype = f.read(4)
            data = f.read(length)
            f.read(4)
            if ctype == b"IHDR":
                w, h, bit_depth, color_type, _, _, _ = struct.unpack(">IIBBBBB", data)
            elif ctype == b"IDAT":
                idat.extend(data)
            elif ctype == b"IEND":
                break
    channels = {2: 3, 6: 4, 0: 1, 4: 2}[color_type]
    bpp = channels * (bit_depth // 8)
    raw = zlib.decompress(bytes(idat))
    stride = w * bpp
    arr = np.frombuffer(raw, dtype=np.uint8).reshape((h, stride + 1))
    filters = arr[:, 0]
    payload = arr[:, 1:].astype(np.int32)
    out = np.zeros((h, stride), dtype=np.int32)
    for y in range(h):
        ft = filters[y]
        row = payload[y]
        prev = out[y - 1] if y > 0 else np.zeros(stride, dtype=np.int32)
        if ft == 0:
            out[y] = row
        elif ft == 1:
            out[y] = (np.cumsum(row.reshape(w, bpp), axis=0) & 0xFF).ravel()
        elif ft == 2:
            out[y] = (row + prev) & 0xFF
        elif ft == 3:
            r2, p2 = row.reshape(w, bpp), prev.reshape(w, bpp)
            o2 = np.zeros((w, bpp), dtype=np.int32)
            o2[0] = (r2[0] + (p2[0] >> 1)) & 0xFF
            for x in range(1, w):
                o2[x] = (r2[x] + ((o2[x - 1] + p2[x]) >> 1)) & 0xFF
            out[y] = o2.ravel()
        elif ft == 4:
            r2, p2 = row.reshape(w, bpp), prev.reshape(w, bpp)
            o2 = np.zeros((w, bpp), dtype=np.int32)
            o2[0] = (r2[0] + p2[0]) & 0xFF
            for x in range(1, w):
                o2[x] = (r2[x] + _paeth(o2[x - 1], p2[x], p2[x - 1])) & 0xFF
            out[y] = o2.ravel()
    if bit_depth == 16:
        img = out.astype(np.uint8).view(">u2").reshape((h, w, channels)).astype(np.float32) / 65535.0
    else:
        img = out.astype(np.uint8).reshape((h, w, channels)).astype(np.float32) / 255.0
    if channels == 4:
        img = img[:, :, :3]
    elif channels == 1:
        img = np.repeat(img, 3, axis=2)
    return img


def write_png_float(path: str, img_rgb: np.ndarray) -> None:
    img_u8 = np.clip(img_rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    try:
        from PIL import Image  # type: ignore

        Image.fromarray(img_u8, mode="RGB").save(path, compress_level=3)
        return
    except ImportError:
        pass
    h, w, _ = img_u8.shape
    raw_rows = np.concatenate([np.zeros((h, 1), dtype=np.uint8), img_u8.reshape((h, w * 3))], axis=1)
    compressed = zlib.compress(raw_rows.tobytes(), level=6)

    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", ihdr))
        f.write(chunk(b"IDAT", compressed))
        f.write(chunk(b"IEND", b""))


def horizontal_streak_fft(mask_2d: np.ndarray, sigma_x: float = 95.0) -> np.ndarray:
    _, w = mask_2d.shape
    freqs = np.fft.rfftfreq(w)
    kernel = 1.0 / (1.0 + (2.0 * np.pi * freqs * sigma_x) ** 2)
    spec = np.fft.rfft(mask_2d, axis=1)
    return np.fft.irfft(spec * kernel[None, :], n=w, axis=1).astype(np.float32)


_STAR_KERNEL_CACHE: dict[tuple[int, int], np.ndarray] = {}


def optical_star_flare(warm_mask: np.ndarray) -> np.ndarray:
    h, w = warm_mask.shape
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.rfftfreq(w)[None, :]
    blur_k = np.exp(-2.0 * (np.pi ** 2) * (14.0 ** 2) * (fx ** 2 + fy ** 2)).astype(np.float32)
    local_bg = np.fft.irfft2(np.fft.rfft2(warm_mask) * blur_k, s=(h, w)).astype(np.float32)
    compact_peaks = np.clip(warm_mask - local_bg * 0.92, 0.0, 1.0) ** 1.6
    key = (h, w)
    if key not in _STAR_KERNEL_CACHE:
        yy = np.fft.fftfreq(h) * h
        xx = np.fft.fftfreq(w) * w
        dx, dy = xx[None, :], yy[:, None]
        ang = np.deg2rad(38.0)
        ca, sa = np.cos(ang), np.sin(ang)
        ray1 = np.exp(-(np.abs(dx * sa - dy * ca) ** 2) / (2.0 * 0.85 ** 2)) * np.exp(-np.abs(dx * ca + dy * sa) / 32.0)
        ray2 = np.exp(-(np.abs(dx * (-sa) - dy * ca) ** 2) / (2.0 * 0.85 ** 2)) * np.exp(-np.abs(dx * ca + dy * (-sa)) / 32.0)
        kernel = np.maximum(ray1, ray2).astype(np.float32)
        kernel /= max(1.0, float(kernel.sum()) * 0.06)
        _STAR_KERNEL_CACHE[key] = np.fft.rfft2(kernel)
    return np.clip(np.fft.irfft2(np.fft.rfft2(compact_peaks) * _STAR_KERNEL_CACHE[key], s=(h, w)), 0.0, 2.0).astype(np.float32)


def radial_ca(img: np.ndarray, strength: float = 0.0012) -> np.ndarray:
    h, w, _ = img.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = (w - 1) * 0.5, (h - 1) * 0.5
    dx, dy = xx - cx, yy - cy

    def sample(ch: int, scale: float) -> np.ndarray:
        sx = np.clip(np.round(cx + dx * scale).astype(np.int32), 0, w - 1)
        sy = np.clip(np.round(cy + dy * scale).astype(np.int32), 0, h - 1)
        return img[sy, sx, ch]

    out = img.copy()
    out[:, :, 0] = sample(0, 1.0 + strength)
    out[:, :, 2] = sample(2, 1.0 - strength)
    return out


def grade_image(img: np.ndarray, seed: int = 42, grain_sigma: float = 0.008) -> np.ndarray:
    h, w, _ = img.shape
    luma = 0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2]
    hot = np.clip((luma - 0.78) / 0.22, 0.0, 1.0) ** 1.6
    cool_w = np.clip((img[:, :, 2] - img[:, :, 0]) * 1.8 + 0.35, 0.0, 1.0)
    warm_w = np.clip((img[:, :, 0] - img[:, :, 2]) * 1.8 + 0.25, 0.0, 1.0)
    cool_s = horizontal_streak_fft(hot * cool_w, sigma_x=w * 0.085)
    warm_s = horizontal_streak_fft(hot * warm_w, sigma_x=w * 0.075)
    for arr in (cool_s, warm_s):
        arr[1:-1] = 0.25 * arr[:-2] + 0.5 * arr[1:-1] + 0.25 * arr[2:]
    flare = np.zeros_like(img)
    flare[:, :, 0] += cool_s * 0.14 + warm_s * 0.42
    flare[:, :, 1] += cool_s * 0.34 + warm_s * 0.22
    flare[:, :, 2] += cool_s * 0.55 + warm_s * 0.05
    warm_pt = np.clip((luma - 0.88) / 0.12, 0.0, 1.0) * np.clip((img[:, :, 0] - img[:, :, 2]) * 2.2 + 0.25, 0.0, 1.0)
    star = optical_star_flare(warm_pt)
    flare[:, :, 0] += star * 0.85
    flare[:, :, 1] += star * 0.62
    flare[:, :, 2] += star * 0.26
    img = radial_ca(img + flare * 0.42, strength=0.0012)
    knee = 0.85
    above = np.maximum(img - knee, 0.0)
    img = np.where(img > knee, knee + (above / (1.0 + above * 2.2)) * (1.0 - knee), img)
    yy, xx = np.linspace(-1.0, 1.0, h)[:, None], np.linspace(-1.0, 1.0, w)[None, :]
    vig = 1.0 - 0.24 * np.clip(((xx * 0.95) ** 2 + (yy * 1.05) ** 2) * 0.55, 0.0, 1.0)
    img = img * vig[:, :, None]
    rng = np.random.default_rng(seed)
    grain = rng.normal(0.0, grain_sigma, size=(h, w, 1)).astype(np.float32)
    return np.clip(img + grain, 0.0, 1.0)


def process_dir(input_dir: str, output_dir: str, seed_base: int = 100) -> int:
    os.makedirs(output_dir, exist_ok=True)
    files = sorted(f for f in os.listdir(input_dir) if f.lower().endswith(".png"))
    for idx, fn in enumerate(files):
        img = read_png_float(os.path.join(input_dir, fn))
        write_png_float(os.path.join(output_dir, fn), grade_image(img, seed=seed_base + idx))
    return len(files)


def main() -> int:
    ap = argparse.ArgumentParser(description="Fast PIL/NumPy Hollywood finishing pass")
    ap.add_argument("--input", required=True, help="Input PNG file or directory")
    ap.add_argument("--output", required=True, help="Output PNG file or directory")
    args = ap.parse_args()
    if os.path.isdir(args.input):
        n = process_dir(args.input, args.output)
        print(f"Graded {n} frames -> {args.output}")
    else:
        write_png_float(args.output, grade_image(read_png_float(args.input), seed=100))
        print(f"Graded {args.input} -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
