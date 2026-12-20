"""参考 | ラフ | Blender を同じ秒で横に並べる。 usage: compose3.py bake.json blender_dir out.jpg"""
import json, os, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont
from rough import ref_thumb, render, W, H
from design import CUTS
bake = json.load(open(sys.argv[1])); bd = sys.argv[2]; cuts = {c["id"]: c for c in CUTS}
rows = []
for fr in bake:
    p = os.path.join(bd, "%s_%07.2f.png" % (fr["cut"], fr["t"]))
    if os.path.exists(p): rows.append((fr["cut"], fr["t"], ref_thumb(fr["t"]), render(cuts[fr["cut"]], fr["t"]), Image.open(p).convert("RGB").resize((W, H))))
font = ImageFont.truetype("C:/Windows/Fonts/meiryo.ttc", 13)
rh = H + 20; sheet = Image.new("RGB", (3 * W + 8, len(rows) * rh), (30, 30, 30)); d = ImageDraw.Draw(sheet)
for i, (cid, t, a, b, c) in enumerate(rows):
    y = i * rh
    for j, im in enumerate((a, b, c)):
        if im: sheet.paste(im, (j * (W + 4), y + 18))
    d.text((2, y + 1), f"{cid}  {t:g}s   参考 | ラフ | Blender", fill=(255, 230, 0), font=font)
sheet.save(sys.argv[3], quality=85); print(len(rows), "rows ->", sys.argv[3])
