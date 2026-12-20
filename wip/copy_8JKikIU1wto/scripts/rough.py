"""棒と円のラフを描き、参考のコマと同じ秒で並べる。
使い方: python -I rough.py <out_dir>
参考コマは ref_8JKikIU1wto/sheets のコマ一覧から切り出す(SHEETS の時刻表と位置で引く)。
"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import CUTS

REF = r"D:\ai_tmp\ref_8JKikIU1wto\sheets"
SHEETS = {  # sheet 番号: (縮尺, 16 コマの時刻)
    1: (1.0, [1, 4, 7, 9, 11, 12, 15, 20, 25, 30, 35, 40, 42, 45, 47, 50]),
    2: (1.0, [13.5, 17, 22, 27, 32, 38, 41.5, 43.5, 48.5, 51, 53, 54, 56, 58.5, 61, 63]),
    3: (1.0, [65, 68, 71, 74, 77, 80, 84, 88, 91, 94, 97, 100, 104, 107, 109, 113]),
    4: (1.0, [116, 119, 122, 124, 126, 130, 135, 140, 145, 150, 155, 160, 163, 165, 170, 174]),
    5: (1.0, [176, 179, 182, 186, 190, 194, 198, 202, 205, 209, 212, 216, 219, 222, 225, 229]),
    6: (1.0, [231, 233.2, 234, 235, 236.5, 239, 242, 245, 247, 248.2, 249, 250, 251, 252, 254, 256]),
    7: (0.7, [18, 19, 20, 21, 21.5, 22.5, 23, 23.5, 24, 24.5, 25, 26, 126.5, 128, 132, 137]),
    8: (0.7, [69, 72, 73, 75, 76.4, 78, 79, 81, 82, 83, 85, 86, 87, 89, 90.5, 92.5]),
    9: (0.7, [2, 3, 3.5, 5, 6, 8, 9.2, 10, 43, 46, 47.5, 48.1, 63.4, 64, 79.8, 80.3]),
}
W, H = 256, 144


def ref_thumb(t):
    for k, (s, ts) in SHEETS.items():
        for i, tt in enumerate(ts):
            if abs(tt - t) < 1e-6:
                im = Image.open(os.path.join(REF, f"sheet_{k}.jpg"))
                x, y = (i % 4) * 256 * s, (i // 4) * 192 * s
                return im.crop((int(x), int(y), int(x + 256 * s), int(y + 144 * s))).resize((W, H))
    return None


def v(a): return np.array(a, dtype=float)
def nrm(a): return a / max(np.linalg.norm(a), 1e-9)


def lerp_keys(keys, t):
    """keys: [[t, pos, (look, lens)]...] 区間内は smoothstep で補間"""
    if t <= keys[0][0]: return keys[0]
    if t >= keys[-1][0]: return keys[-1]
    for a, b in zip(keys, keys[1:]):
        if a[0] <= t <= b[0]:
            u = (t - a[0]) / (b[0] - a[0]); u = u * u * (3 - 2 * u)
            out = [t]
            for x, y in zip(a[1:], b[1:]):
                out.append(list(v(x) * (1 - u) + v(y) * u) if isinstance(x, list) else x * (1 - u) + y * u)
            return out


class Cut:
    def __init__(self, c): self.c = c
    def pos(self, name, t):
        a = self.c["actors"][name]
        p = self.c.get("paths", {}).get(name)
        if p: return v(lerp_keys(p["keys"], t)[1])
        return v(a.get("pos", [0, 0, 0]))
    def heading(self, name, t):
        a = self.c["actors"][name]
        if a.get("heading"): return nrm(v(a["heading"]))
        d = self.pos(name, t + 0.1) - self.pos(name, t - 0.1)
        return nrm(d) if np.linalg.norm(d) > 1e-6 else v([0, 1, 0])
    def resolve(self, x, t): return self.pos(x, t) if isinstance(x, str) else v(x)
    def camera(self, t):
        cam = self.c["camera"]
        if cam["type"] == "fixed": return v(cam["pos"]), v(cam["look_at"]), cam["lens"]
        if cam["type"] == "keys":
            k = lerp_keys(cam["keys"], t); return v(k[1]), v(k[2]), k[3]
        if cam["type"] == "chase":
            tp = self.pos(cam["target"], t); f = self.heading(cam["target"], t)
            s = nrm(np.cross(f, [0, 0, 1])); u = np.cross(s, f); o = cam["offset"]; lo = cam.get("look_at_offset", [0, 0, 0])
            return tp + s * o[0] + f * o[1] + u * o[2], tp + s * lo[0] + f * lo[1] + u * lo[2], cam["lens"]


def basis(cp, la):
    f = nrm(la - cp); r = nrm(np.cross(f, [0, 0, 1])); u = np.cross(r, f); return f, r, u


def proj(cp, B, lens, p, w, h):
    f, r, u = B; d = p - cp; z = d @ f
    if z <= 1: return None
    fp = lens / 36.0 * w
    return (w / 2 + (d @ r) / z * fp, h / 2 - (d @ u) / z * fp, z, fp)


def clip_seg(cp, B, a, b, near=2.0):
    f = B[0]; za = (a - cp) @ f; zb = (b - cp) @ f
    if za < near and zb < near: return None
    if za < near: a = a + (b - a) * ((near - za) / (zb - za))
    if zb < near: b = b + (a - b) * ((near - zb) / (za - zb))
    return a, b


def render(c, t, w=W, h=H):
    cut = Cut(c); cp, la, lens = cut.camera(t); B = basis(cp, la); f, r, u = B
    img = np.zeros((h, w, 3), np.uint8); img[:] = (8, 10, 16)
    if c.get("fill") is not None:
        col = c["fill"] if t > c.get("fill_white_until", -1) else [0.97, 0.98, 1]
        img[:] = [int(x * 255) for x in col]
    fp = lens / 36.0 * w
    # 円: 惑星と球はレイで塗る
    ys, xs = np.mgrid[0:h, 0:w]
    dirs = (f[None, None] + ((xs - w / 2) / fp)[..., None] * r + (-(ys - h / 2) / fp)[..., None] * u)
    dirs /= np.linalg.norm(dirs, axis=2, keepdims=True)
    for name, a in c["actors"].items():
        if a["shape"] not in ("planet", "sphere"): continue
        if a.get("until") and t > a["until"]: continue
        C = cut.pos(name, t); Rr = a["size"]; oc = cp - C
        b = dirs @ oc; disc = b * b - (oc @ oc - Rr * Rr)
        hit = (disc > 0) & ((-b - np.sqrt(np.maximum(disc, 0))) > 0)
        col = np.array(a.get("color", [0.5, 0.5, 0.5])) * 255
        img[hit] = (img[hit] * 0.2 + col * 0.8).astype(np.uint8)
    im = Image.fromarray(img); dr = ImageDraw.Draw(im)
    if c.get("streaks"):
        import random; rnd = random.Random(int(t * 10)); col = tuple(int(x * 255) for x in c["streaks"])
        for _ in range(40):
            ang = rnd.uniform(0, 6.283); r0 = rnd.uniform(10, 60); r1 = r0 + rnd.uniform(30, 160)
            dr.line([(w / 2 + r0 * math.cos(ang), h / 2 + r0 * math.sin(ang) * 0.6), (w / 2 + r1 * math.cos(ang), h / 2 + r1 * math.sin(ang) * 0.6)], fill=col, width=1)
    # 棒: 艦
    for name, a in c["actors"].items():
        if a["shape"] != "ship": continue
        if a.get("after") and t < a["after"]: continue
        p = cut.pos(name, t); hd = cut.heading(name, t); L = a["size"]
        seg = clip_seg(cp, B, p - hd * L / 2, p + hd * L / 2)
        if seg is None: continue
        q0 = proj(cp, B, lens, seg[0], w, h); q1 = proj(cp, B, lens, seg[1], w, h)
        if q1 is None or q0 is None: continue
        col = tuple(int(x * 255) for x in a["color"])
        wd = max(1, int(L * a.get("thick", 0.08) / min(q0[2], q1[2]) * fp * 0.6))
        dr.line([q0[:2], q1[:2]], fill=col, width=min(wd, 90))
        dr.ellipse([q1[0] - 2, q1[1] - 2, q1[0] + 2, q1[1] + 2], fill=(255, 255, 255))
        if a.get("side") != "enemy":  # 青いエンジン
            dr.ellipse([q0[0] - 3, q0[1] - 3, q0[0] + 3, q0[1] + 3], fill=(90, 170, 255))
    for name, a in c["actors"].items():  # 破片: 点
        if a["shape"] != "debris": continue
        import random as _r; rr = _r.Random(7); C = cut.pos(name, t)
        for _ in range(a["count"]):
            q = proj(cp, B, lens, C + v([rr.gauss(0, 1), rr.gauss(0, 1), rr.gauss(0, 0.4)]) * a["size"] / 2, w, h)
            if q: dr.point(q[:2], fill=(200, 200, 210))
    # 射撃: 線(弾の先端が from→to へ進む)
    for fi in c.get("fire", []):
        if not (fi["t"] <= t <= fi["t"] + fi["dur"]): continue
        a0 = cut.resolve(fi["from"], t); a1 = cut.resolve(fi["to"], t); k = (t - fi["t"]) / fi["dur"]
        col = tuple(int(x * 255) for x in fi["color"])
        for j in range(fi.get("n", 1)):
            off = v([0, 0, (j - (fi.get("n", 1) - 1) / 2) * 60])
            seg = clip_seg(cp, B, a0 + off, (a1 if fi.get("beam") else a0 + (a1 - a0) * k) + off)
            if seg is None: continue
            pa, pb = proj(cp, B, lens, seg[0], w, h), proj(cp, B, lens, seg[1], w, h)
            if pa and pb: dr.line([pa[:2], pb[:2]], fill=col, width=fi.get("width", 1))
    return im


def main(out):
    os.makedirs(out, exist_ok=True)
    try: font = ImageFont.truetype("C:/Windows/Fonts/meiryo.ttc", 13)
    except Exception: font = ImageFont.load_default()
    rows = []
    for c in CUTS:
        json.dump({k: c[k] for k in c if k != "cmp"}, open(os.path.join(out, f"{c['id']}.json"), "w"), indent=1)
        for t in c["cmp"]:
            rt = ref_thumb(t); rows.append((c["id"], t, rt, render(c, t)))
    per = 3
    cols = 2  # 1 行に (参考|ラフ) を 2 組
    n = len(rows); rh = H + 20
    sheet = Image.new("RGB", (cols * (2 * W + 16), math.ceil(n / cols) * rh), (30, 30, 30))
    d = ImageDraw.Draw(sheet)
    for i, (cid, t, rt, rf) in enumerate(rows):
        x = (i % cols) * (2 * W + 16); y = (i // cols) * rh
        if rt: sheet.paste(rt, (x, y + 18))
        sheet.paste(rf, (x + W, y + 18))
        d.text((x + 2, y + 1), f"{cid}  {t:g}s  参考 | ラフ", fill=(255, 230, 0), font=font)
    sheet.save(os.path.join(out, "compare_all.png"))
    print(len(rows), "frames ->", os.path.join(out, "compare_all.png"))


if __name__ == "__main__":
    main(sys.argv[1])
