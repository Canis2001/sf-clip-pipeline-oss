"""Cel-style effect sprites for the edit layer, drawn as RGBA PNG sequences (numpy + OpenCV, no render).

The anime trick: an explosion does not need a broken hull. The fireball is laid OVER the ship and hides it, then
thick smoke keeps billowing from the wound; under the smoke a charred patch and a few flickering embers sell that
it is really burning. Everything is 2D, so it costs nothing to render and is reused in every scene.

usage: python fx_sprites.py <kind> <out_dir> [--frames N] [--size 512] [--seed 1]
kinds: explosion | smoke
"""
import math
import os
import sys

import cv2
import numpy as np


def opt(name, default):
    return type(default)(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


KIND, OUT = sys.argv[1], sys.argv[2]
N = opt("--frames", {"explosion": 34, "impact": 10}.get(KIND, 96))
S = opt("--size", 512)
SS = 2  # supersample for clean cel edges
rng = np.random.default_rng(opt("--seed", 1))

# palette (sRGB, BGR order for OpenCV): cel bands
WHITE, YELLOW, ORANGE, RED = (235, 250, 255), (90, 225, 255), (40, 140, 255), (30, 60, 200)
SMOKE_HI, SMOKE_MID, SMOKE_LO, CHAR = (150, 145, 148), (95, 90, 95), (55, 50, 56), (18, 16, 18)


def canvas():
    return np.zeros((S * SS, S * SS, 4), np.float32)


def disc(img, c, r, col, a=1.0):
    """Filled circle into an RGBA float canvas (straight alpha), anti-aliased."""
    h, w = img.shape[:2]
    x0, y0 = max(0, int((c[0] - r) * SS) - 2), max(0, int((c[1] - r) * SS) - 2)
    x1, y1 = min(w, int((c[0] + r) * SS) + 3), min(h, int((c[1] + r) * SS) + 3)
    if x1 <= x0 or y1 <= y0 or a <= 0:
        return
    m = np.zeros((y1 - y0, x1 - x0), np.uint8)   # only the circle's box: full-canvas masks were ~50x slower
    cv2.circle(m, (int((c[0] * SS - x0) * 16), int((c[1] * SS - y0) * 16)), max(1, int(r * SS * 16)), 255, -1, cv2.LINE_AA, shift=4)
    k = (m.astype(np.float32) / 255 * a)[..., None]
    roi = img[y0:y1, x0:x1]
    roi[..., :3] = roi[..., :3] * (1 - k) + np.array(col, np.float32) * k
    roi[..., 3:] = roi[..., 3:] * (1 - k) + k


def puff(img, c, r, cols, light=(-0.35, -0.4), a=1.0):
    """One cel-shaded puff: dark base, mid body offset toward the light, small highlight."""
    lo, mid, hi = cols
    disc(img, c, r, lo, a)
    disc(img, (c[0] + light[0] * r * 0.25, c[1] + light[1] * r * 0.25), r * 0.82, mid, a)
    disc(img, (c[0] + light[0] * r * 0.55, c[1] + light[1] * r * 0.55), r * 0.42, hi, a)


def save(img, i):
    out = cv2.resize(img, (S, S), interpolation=cv2.INTER_AREA)
    bgra = np.dstack([np.clip(out[..., :3], 0, 255), np.clip(out[..., 3:] * 255, 0, 255)]).astype(np.uint8)
    cv2.imwrite(os.path.join(OUT, f"{i + 1:04d}.png"), bgra)


def ease(x):
    return 1 - (1 - min(max(x, 0.0), 1.0)) ** 3


def explosion():
    """Flash -> fireball that swallows the ship -> it cools into dark smoke from the outside in and thins away."""
    c0 = np.array([S / 2, S / 2])
    lobes = [(rng.uniform(0, 2 * math.pi), rng.uniform(0.25, 0.5), rng.uniform(0.45, 0.75)) for _ in range(9)]
    for i in range(N):
        t = i / (N - 1)
        img = canvas()
        if i < 2:  # flash frames: a hard white burst that hides everything
            disc(img, c0, S * (0.42 + 0.06 * i), WHITE)
            save(img, i)
            continue
        g = (0.22 + 0.78 * ease(t / 0.45)) * S * 0.46       # fireball radius (starts big: it must cover the hull at once)
        cool = min(max((t - 0.30) / 0.55, 0), 1)          # 0 hot ... 1 all smoke
        fade = 1 - min(max((t - 0.78) / 0.22, 0), 1)      # thin away at the end
        rise = np.array([0, -S * 0.08 * t])
        for ang, off, rr in lobes:                        # outer lobes: smoke first, then fire
            p = c0 + rise + np.array([math.cos(ang), math.sin(ang)]) * g * off
            r = g * rr
            puff(img, p, r, (SMOKE_LO, SMOKE_MID, SMOKE_HI), a=fade)
            if cool < 0.85:
                hot = 1 - cool
                disc(img, p, r * 0.9 * hot, RED, fade)
                disc(img, p, r * 0.7 * hot, ORANGE, fade)
        core = g * 0.75 * (1 - cool) ** 1.3               # core bands shrink as it cools
        if core > 1:
            disc(img, c0 + rise, core, ORANGE, fade)
            disc(img, c0 + rise, core * 0.72, YELLOW, fade)
            disc(img, c0 + rise, core * 0.40, WHITE, fade)
        save(img, i)


def smoke():
    """Billowing smoke from a wound (sprite centre), drifting up and back; a charred patch and embers under it.
    Loops: puffs are born on a fixed schedule, so the sequence can be repeated for long shots."""
    c0 = np.array([S * 0.64, S * 0.74])
    life = 40
    births = [(b, rng.uniform(-1, 1), rng.uniform(0.6, 1.5), rng.uniform(-0.12, 0.12, 2), rng.uniform(0, 6.3))
              for b in range(-life, N, 3) for _ in range(2)]                # clusters of two, uneven sizes
    for i in range(N):
        img = canvas()
        disc(img, c0 + [S * 0.02, S * 0.03], S * 0.10, CHAR, 0.85)          # charred hull around the wound
        for b, wob, sz, jit, ph in births:
            age = (i - b) % N if b < 0 else i - b
            if not (0 <= age < life):
                continue
            u = age / life
            p = c0 + np.array([S * (-0.26 * u + wob * 0.10 * u + 0.05 * math.sin(u * 5 + ph)), -S * (0.36 * u + 0.04 * math.sin(u * 4 + ph))]) + jit * S * u
            r = S * (0.05 + 0.13 * u ** 0.7) * sz
            a = min(1.0, age / 3) * (1 - u ** 2) * 0.95
            puff(img, p, r, (SMOKE_LO, SMOKE_MID, SMOKE_HI), a=a)
        fl = 0.55 + 0.45 * math.sin(i * 1.7) * math.sin(i * 0.63 + 1.1)       # flicker
        disc(img, c0, S * 0.045 * (0.8 + 0.4 * fl), RED, 0.9)
        disc(img, c0, S * 0.028 * (0.7 + 0.5 * fl), ORANGE, 0.95)
        for k in range(5):                                                    # embers
            ang = k * 1.26 + i * 0.05
            q = c0 + np.array([math.cos(ang), math.sin(ang) * 0.5]) * S * 0.07
            if (i + k * 3) % 7 < 4:
                disc(img, q, S * 0.008, YELLOW if k % 2 else ORANGE, 1.0)
        save(img, i)


def star(img, c, r_in, r_out, rays, col, rot=0.0, a=1.0):
    """A cel starburst: a filled star polygon."""
    pts = []
    for k in range(rays * 2):
        ang = rot + math.pi * k / rays
        r = r_out if k % 2 == 0 else r_in
        pts.append([(c[0] + math.cos(ang) * r) * SS, (c[1] + math.sin(ang) * r) * SS])
    m = np.zeros(img.shape[:2], np.uint8)
    cv2.fillPoly(m, [np.array(pts, np.int32)], 255, cv2.LINE_AA)
    k = (m.astype(np.float32) / 255 * a)[..., None]
    img[..., :3] = img[..., :3] * (1 - k) + np.array(col, np.float32) * k
    img[..., 3:] = img[..., 3:] * (1 - k) + k


def impact():
    """A hit that reads on screen: a white starburst with a hot core, then an orange ring that opens and fades.
    Short (N frames), so every hit is a beat of light."""
    c = (S / 2, S / 2)
    rot = rng.uniform(0, math.pi)
    for i in range(N):
        t = i / max(N - 1, 1)
        img = canvas()
        if t < 0.45:
            g = 1 - t / 0.45
            star(img, c, S * 0.07 * (0.6 + g), S * 0.46 * (0.5 + 0.5 * g), 7, YELLOW, rot, a=0.9)
            star(img, c, S * 0.05 * (0.6 + g), S * 0.34 * (0.5 + 0.5 * g), 7, WHITE, rot + 0.2)
            disc(img, c, S * 0.12 * (0.5 + g), WHITE)
        ring = S * (0.12 + 0.34 * ease(t))
        fade = max(0.0, 1 - t)
        disc(img, c, ring, ORANGE, a=0.85 * fade)
        hole = canvas()
        disc(hole, c, ring * 0.84, WHITE)
        img[..., 3:] *= (1 - hole[..., 3:])  # a ring, not a disc
        if t < 0.45:
            star(img, c, S * 0.05, S * 0.3 * (1 - t), 7, WHITE, rot + 0.2)
            disc(img, c, S * 0.1 * (1 - t / 0.45), WHITE)
        save(img, i)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    {"explosion": explosion, "smoke": smoke, "impact": impact}[KIND]()
    print("FX_SPRITES_DONE", KIND, N, OUT)
