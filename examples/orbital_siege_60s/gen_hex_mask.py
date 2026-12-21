import os, struct, zlib
import numpy as np

W, H = 2048, 1024
Nx, Ny = 48, 28
s_x = 2.0 / Nx
s_y = 1.0 / Ny

u = (np.arange(W, dtype=np.float32) + 0.5) / W * 2.0
v = (np.arange(H, dtype=np.float32) + 0.5) / H
uu, vv = np.meshgrid(u, v)

px = uu / s_x
py = vv / s_y
iso_x = px
iso_y = py * (np.sqrt(3.0) * 0.5)

d1 = np.full((H, W), 1e9, dtype=np.float32)
d2 = np.full((H, W), 1e9, dtype=np.float32)

rx_a = np.round(px)
ry_a = 2.0 * np.round(py * 0.5)
rx_b = np.round(px - 0.5) + 0.5
ry_b = 2.0 * np.round((py - 1.0) * 0.5) + 1.0

for dx in (-1.0, 0.0, 1.0):
    for dy in (-2.0, 0.0, 2.0):
        cx = rx_a + dx
        cy = (ry_a + dy) * (np.sqrt(3.0) * 0.5)
        dist = np.hypot(iso_x - cx, iso_y - cy)
        mask1 = dist < d1
        d2 = np.where(mask1, d1, np.minimum(d2, dist))
        d1 = np.where(mask1, dist, d1)

        cx = rx_b + dx
        cy = (ry_b + dy) * (np.sqrt(3.0) * 0.5)
        dist = np.hypot(iso_x - cx, iso_y - cy)
        mask1 = dist < d1
        d2 = np.where(mask1, d1, np.minimum(d2, dist))
        d1 = np.where(mask1, dist, d1)

edge_dist = (d2 - d1) * 0.5
hex_edge = np.clip(1.0 - (edge_dist - 0.022) / 0.022, 0.0, 1.0)
hex_glow = np.clip(1.0 - edge_dist / 0.14, 0.0, 1.0) ** 2.5 * 0.25
val = np.clip(hex_edge + hex_glow, 0.0, 1.0)

img_u8 = np.clip(val * 255.0 + 0.5, 0, 255).astype(np.uint8)
rgb = np.repeat(img_u8[:, :, None], 3, axis=2)

import sys
out_path = "hex_shield_mask.png"
if "--out" in sys.argv:
    out_path = sys.argv[sys.argv.index("--out") + 1]
os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
raw_rows = np.concatenate([np.zeros((H, 1), dtype=np.uint8), rgb.reshape((H, W * 3))], axis=1)
comp = zlib.compress(raw_rows.tobytes(), level=6)
def chunk(ct, d):
    return struct.pack(">I", len(d)) + ct + d + struct.pack(">I", zlib.crc32(ct + d) & 0xFFFFFFFF)
ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
with open(out_path, "wb") as f:
    f.write(b"\x89PNG\r\n\x1a\n")
    f.write(chunk(b"IHDR", ihdr))
    f.write(chunk(b"IDAT", comp))
    f.write(chunk(b"IEND", b""))
print("WROTE HEX MASK:", out_path, os.path.getsize(out_path))
