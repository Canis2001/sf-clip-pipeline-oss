# one-off edit for try v02 (kept as the record of what changed)
import json, os
os.chdir('D:/ai_tmp/fleet_fable')
p = 'scripts/post.py'; s = open(p, encoding='utf-8').read()
s = s.replace("exr_v2/cut05_expl_%04d.exr", "exr_v2_alpha/cut05_expl_%04d.exr").replace("exr_fg/cut05_expl_%04d.exr", "exr_fg_v2_zip/cut05_expl_%04d.exr")
s = s.replace('''    if not os.path.exists(p): return None
    return exr(p)''', '''    if not os.path.exists(p): return None
    a = exr(p)
    L = a[..., :3].max(2, keepdims=True)          # plates are raw scene-linear (peaks >1000): compress the range, keep hue
    a[..., :3] *= 1.0 / (1.0 + L / PLATE_LW)
    return a''')
s = s.replace("_plate_cache = {}", "_plate_cache = {}\nPLATE_LW = T.get('plate_lw', 6.0)")
s = s.replace('''            n = min(n, 91)''', '''            if 'cycle' in x:
                a_, b_ = x['cycle']; m = (n - 1) % (2 * (b_ - a_)); n = a_ + (m if m <= b_ - a_ else 2 * (b_ - a_) - m)
            n = min(n, 91)''')
s = s.replace('''    draw_fx(img, t, f, pf, ('flash', 'sparks', 'explosion'))
    draw_fx(img, t, f, pf, ('explosion_fg',))
    fgp = '%s/fg_%04d.exr' % (SRC, f)
    if os.path.exists(fgp):
        over(img, exr(fgp))
    glow(img)''', '''    draw_fx(img, t, f, pf, ('flash', 'sparks'))
    glow(img)                                   # glare only on ships/beams/flashes; plates carry their own
    draw_fx(img, t, f, pf, ('explosion',))
    draw_fx(img, t, f, pf, ('explosion_fg',))
    fgp = '%s/fg_%04d.exr' % (SRC, f)
    if os.path.exists(fgp):
        over(img, exr(fgp))''')
open(p, 'w', encoding='utf-8').write(s)
p = 'scripts/build_cut.py'; s = open(p, encoding='utf-8').read()
s = s.replace("band = nt.nodes.new('ShaderNodeMapRange')\n", "band = nt.nodes.new('ShaderNodeMapRange'); band.interpolation_type = 'SMOOTHERSTEP'\n")
s = s.replace("vr.color_ramp.elements[0].color = (0.25, 0.25, 0.25, 1)", "vr.color_ramp.elements[0].color = (0.45, 0.45, 0.45, 1)")
s = s.replace("vr.color_ramp.elements[1].position = 0.07", "vr.color_ramp.elements[1].position = 0.12")
open(p, 'w', encoding='utf-8').write(s)

T = json.load(open('scene_table.json', encoding='utf-8')); C = {c['id']: c for c in T['cuts']}
T['plate_lw'] = 6.0
c = C['c12']; c['sun'] = [0.8, 0.45, 0.4]; c['sun_power'] = 4.0
fl = c['ships'][0]; fl['scale'] = 2.5
for k in fl['keys']:
    if k[0] <= 3.0: k[3] = round(k[3] * 1.15, 3)
c = C['c45']; c['sun'] = [-0.8, 0.5, 0.3]
c['ships'][0]['keys'] = [[5.4, 0.47, 0.56, 0.42, -0.75, 0.02, 0.65, -6], [6.4, 0.46, 0.55, 0.43, -0.75, 0.02, 0.65, -8]]
sk = [[6.2, 0.55], [6.9, 0.85], [7.6, 0.95], [10.5, 1.05]]
c['fx'] = [
    {"type": "sparks", "at": "tgt:c", "t0": 5.4, "t1": 6.3, "n": 8, "r": 0.09},
    {"type": "flash", "at": [0.46, 0.55], "t0": 5.5, "t1": 6.7, "r0": 0.015, "r1": 0.07, "peak": 0.5, "rise": 0.7},
    {"type": "explosion", "at": [0.46, 0.55], "t0": 6.15, "frame0": 1, "gain": 0.7, "scale_keys": sk},
    {"type": "explosion_fg", "at": [0.46, 0.55], "t0": 6.15, "frame0": 1, "gain": 0.5, "scale_keys": sk}]
c = C['c6']; c['sun'] = [-0.85, 0.45, 0.25]
c['ships'] = [
    {"name": "yA", "asset": "YELLOW", "keys": [[10.48, 0.30, 0.27, 0.36, 1, -0.2, 0.3, 14], [11.88, 0.37, 0.20, 0.40, 1, -0.2, 0.3, 16]]},
    {"name": "yB", "asset": "YELLOW", "keys": [[10.48, 0.40, 0.54, 0.46, 1, -0.04, 0.4, 6], [11.88, 0.47, 0.58, 0.52, 1, -0.04, 0.4, 8]]},
    {"name": "yC", "asset": "YELLOW", "keys": [[10.48, 0.93, 0.50, 0.95, 0.55, 0.2, -0.8, -15], [11.88, 1.0, 0.48, 1.05, 0.55, 0.2, -0.8, -17]]}]
c = C['c7']; c['sun'] = [-0.7, 0.6, 0.35]


def fire(at, t0, a, b, fr):
    return {"type": "explosion", "at": at, "t0": t0, "frame0": fr, "cycle": [a, b], "gain": 0.8, "speed": 1.0}


c['fx'] = [
    dict(fire("hit:stbd", 12.2, 30, 60, 30), scale_keys=[[12.2, 0.08], [12.8, 0.25], [13.3, 0.4], [16.82, 0.3]]),
    dict(fire("hit:eng", 12.6, 36, 64, 36), flip=True, scale_keys=[[12.6, 0.1], [13.0, 0.45], [16.82, 0.35]]),
    {"type": "sparks", "at": "hit:stbd", "t0": 12.2, "t1": 16.82, "n": 8, "r": 0.08},
    {"type": "explosion", "at": [0.55, 0.62], "t0": 13.4, "frame0": 1, "speed": 2.0, "gain": 0.9, "scale_keys": [[13.4, 0.6], [14.0, 1.7], [15.2, 2.0]], "fade": [14.3, 15.2]},
    {"type": "explosion_fg", "at": [0.55, 0.62], "t0": 13.4, "frame0": 1, "speed": 1.5, "gain": 0.5, "scale_keys": [[13.4, 0.6], [14.0, 1.7], [15.2, 2.0]], "fade": [15.0, 16.0]},
    {"type": "flash", "at": [0.62, 0.5], "t0": 13.75, "t1": 14.7, "r0": 0.2, "r1": 0.5, "peak": 0.25, "rise": 0.3}]
c = C['c8']; c['sun'] = [-0.8, 0.5, 0.3]
c['sky'] = {"neb_dir": [0.42, 1, -0.03], "neb_from": 0.93, "neb_gain": 1.6, "neb_col": [0.04, 0.3, 0.7], "neb_scale": 3.0, "star_gain": 1.2}
c['ships'][0]['keys'] = [[16.82, 0.53, 0.25, 0.17, -0.6, 0.2, 0.7, 25], [19.0, 0.53, 0.33, 0.17, -0.6, 0.2, 0.7, 28], [20.6, 0.52, 0.34, 0.17, -0.6, 0.2, 0.7, 30]]
c['fx'] = [dict(fire("wreck:port", 16.82, 40, 70, 40), scale=0.05, gain=0.7)]
json.dump(T, open('scene_table.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('patched')
