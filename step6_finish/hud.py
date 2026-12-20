# Analysis-UI VFX layer: every frame of a scene as an RGBA PNG laid over the composite.
# Everything is anchored to the pose sheet (scenes/<sid>/poses.json): the brackets sit on the ship that is there in
# that very frame, so the UI never slides off its target. Nothing is tracked from pixels.
#   ship bracket    corner brackets sized to the ship on screen; friendly (yellow side) amber, hostile cyan-white
#   tag             leader line + designation + range (km) + closing speed, drawn for the 3 nearest ships
#   lock            while a ship is fired on: a rotating reticle, "LOCK" and the shooter's designation
#   frame           thin corner frame, scene / frame counter, a slow scan line
# usage: python hud.py <poses.json> <shotlist.json> <out_dir> <W> <H> [--fire-only]
import json
import math
import os
import sys

import cv2
import numpy as np

AMBER = (255, 190, 70)   # RGB
CYAN = (120, 230, 255)
RED = (255, 90, 70)
WHITE = (235, 245, 255)


def rgba(c, a=255):
    return (c[2], c[1], c[0], a)  # OpenCV draws BGRA


U = 1.0  # 1 at 540 lines; set from the output height so text and lines keep their size on screen


def bracket(img, x, y, r, col, t=None):
    t = t or max(1, round(U))
    k = max(4, int(r * 0.45))
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = int(x + sx * r), int(y + sy * r)
            cv2.line(img, (cx, cy), (cx - sx * k, cy), col, t, cv2.LINE_AA)
            cv2.line(img, (cx, cy), (cx, cy - sy * k), col, t, cv2.LINE_AA)


def text(img, s, x, y, col, scale=0.38, t=None):
    scale *= U
    t = t or max(1, round(U * 0.9))
    cv2.putText(img, s, (int(x), int(y)), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0, 160), t + 2, cv2.LINE_AA)
    cv2.putText(img, s, (int(x), int(y)), cv2.FONT_HERSHEY_SIMPLEX, scale, col, t, cv2.LINE_AA)


def main():
    a = sys.argv[1:]
    ps = json.load(open(a[0], encoding="utf-8"))
    sl = json.load(open(a[1], encoding="utf-8"))
    out = a[2]
    W, H = int(a[3]), int(a[4])
    global U
    U = H / 540
    os.makedirs(out, exist_ok=True)
    pw, ph = ps["render_px"]
    sx, sy = W / pw, H / ph
    fps = ps["fps"]
    fires = sl.get("fire", [])
    sid = os.path.basename(os.path.dirname(a[1]))
    names = {}
    for n in sorted(sl["actors"]):
        side = "Y" if n.startswith("yellow") else ("B" if n.startswith("blue") else "")
        if side:
            names[n] = f"{side}-{len([m for m in names if m.startswith(n[:4])]) + 1:02d}"
    prev = {}
    for fr in ps["frames"]:
        img = np.zeros((H, W, 4), np.uint8)
        t, f = fr["t"], fr["f"]
        cam = fr["camera"]["pos"]
        # ---- frame furniture
        c = rgba(WHITE, 150)
        m = int(0.03 * H)
        for (x0, y0, dx, dy) in ((m, m, 1, 1), (W - m, m, -1, 1), (m, H - m, 1, -1), (W - m, H - m, -1, -1)):
            cv2.line(img, (x0, y0), (x0 + dx * 2 * m, y0), c, 1, cv2.LINE_AA)
            cv2.line(img, (x0, y0), (x0, y0 + dy * 2 * m), c, 1, cv2.LINE_AA)
        text(img, f"TAC/{sid}  F{f:04d}  T+{t:05.2f}", m + 4 * U, m + 14 * U, rgba(WHITE, 190), 0.36)
        text(img, f"LENS {fr['camera']['lens']:.0f}MM", W - m - 92 * U, m + 14 * U, rgba(WHITE, 160), 0.34)
        yscan = int((t * 0.35 % 1.0) * H)
        cv2.line(img, (0, yscan), (W, yscan), rgba(CYAN, 38), 1)
        # ---- ships
        locked = {}
        for e in fires:
            if e["t"] - 0.25 <= t < e["t"] + e.get("dur", 0.35) + 0.3:
                locked[e["to"]] = e["from"]
        vis = []
        for n, q in fr["screen"].items():
            if n not in names:
                continue
            x, y = q["x"] * sx, q["y"] * sy
            if not (0 <= x < W and 0 <= y < H):
                continue
            p = fr["actors"][n]["pos"]
            d = math.dist(p, cam)
            vis.append((d, n, x, y, q["h"]))
        vis.sort()
        for k, (d, n, x, y, h) in enumerate(vis):
            r = max(7 * U, min(0.18 * H, 0.5 * h * H))
            col = AMBER if n.startswith("yellow") else CYAN
            if n in locked:
                col = RED
            bracket(img, x, y, r, rgba(col, 220))
            if k < 3 or n in locked:
                v = 0.0
                if n in prev:
                    v = (math.dist(prev[n], fr["actors"][n]["pos"])) * fps
                lx, ly = x + r + 10 * U, y - r - 8 * U
                cv2.line(img, (int(x + r * 0.7), int(y - r * 0.7)), (int(lx), int(ly + 4)), rgba(col, 170), 1, cv2.LINE_AA)
                text(img, names[n], lx + 2, ly, rgba(col, 230), 0.38)
                text(img, f"{d / 1000:4.1f}KM  {v:4.0f}M/S", lx + 2, ly + 13 * U, rgba(WHITE, 170), 0.32)
            if n in locked:
                ang = t * 220
                rr = r * 1.6
                for s in range(4):
                    a0 = ang + s * 90
                    cv2.ellipse(img, (int(x), int(y)), (int(rr), int(rr)), 0, a0, a0 + 50, rgba(RED, 230), max(1, round(1.5 * U)), cv2.LINE_AA)
                text(img, f"LOCK  {names.get(locked[n], '')}", x - rr, y + rr + 14 * U, rgba(RED, 235), 0.38)
        for n in names:
            if n in fr["actors"]:
                prev[n] = fr["actors"][n]["pos"]
        cv2.imwrite(os.path.join(out, f"{f:04d}.png"), img)
    print("HUD_DONE", len(ps["frames"]), out)


if __name__ == "__main__":
    main()
