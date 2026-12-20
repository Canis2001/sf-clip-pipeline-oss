# v04: 4 explosion layers (hull, fireball, sparks, arcs), Standard-like tone (white-hot cores), c8 nebula spot, c6 near ship
import json, os
os.chdir('D:/ai_tmp/fleet_fable')
p = 'scripts/post.py'; s = open(p, encoding='utf-8').read()
s = s.replace("PLATES = {'v2':", "PLATES = {'hull': 'D:/ai_tmp/cut05_explosion/exr_hull/cut05_expl_%04d.exr', 'arc': 'D:/ai_tmp/cut05_explosion/exr_arc/cut05_expl_%04d.exr', 'v2':")
s = s.replace('''            p = plate('v2' if x['type'] == 'explosion' else 'fg', n)
            if p is None: continue
''', '''            p = None
            for ln in x.get('layers', ['v2'] if x['type'] == 'explosion' else ['fg']):   # stacked bottom to top
                q = plate(ln, n)
                if q is None: continue
                q = q * x.get('gains', {}).get(ln, 1.0)
                p = q if p is None else over(p, q) if False else np.concatenate([q[..., :3] + p[..., :3] * (1 - np.clip(q[..., 3:4], 0, 1)), q[..., 3:4] + p[..., 3:4] * (1 - np.clip(q[..., 3:4], 0, 1))], 2)
            if p is None: continue
''')
s = s.replace('''    wp = 6.0
    y = x * (1 + x / (wp * wp)) / (1 + x)
    y = np.clip(y, 0, 1)''', '''    k = 0.75                                     # Standard-like: linear up to k, soft knee to 1 (fire cores go white)
    y = np.where(x <= k, x, k + (1 - k) * np.tanh((x - k) / (1 - k)))
    y = np.clip(y, 0, 1)''')
open(p, 'w', encoding='utf-8').write(s)

T = json.load(open('scene_table.json', encoding='utf-8')); C = {c['id']: c for c in T['cuts']}
T['plate_lw'] = 1.0e6
T['exposure'] = 0.8
ALL = ['hull', 'v2', 'fg', 'arc']
c = C['c45']
sk = [[6.15, 0.55], [6.9, 0.85], [7.6, 0.95], [10.5, 1.05]]
c['fx'] = [
    {"type": "sparks", "at": "tgt:c", "t0": 5.4, "t1": 6.3, "n": 8, "r": 0.09},
    {"type": "flash", "at": [0.46, 0.55], "t0": 5.5, "t1": 6.7, "r0": 0.015, "r1": 0.07, "peak": 0.5, "rise": 0.7},
    {"type": "explosion", "at": [0.46, 0.55], "t0": 6.15, "frame0": 1, "layers": ALL, "scale_keys": sk}]
c = C['c6']
c['ships'][2]['keys'] = [[10.48, 0.90, 0.50, 1.1, -0.8, 0.1, 0.5, -12], [11.88, 0.97, 0.48, 1.2, -0.8, 0.1, 0.5, -14]]
c = C['c7']


def fire(at, t0, a, b, fr):
    return {"type": "explosion", "at": at, "t0": t0, "frame0": fr, "cycle": [a, b], "layers": ["v2"], "speed": 1.0}


c['fx'] = [
    dict(fire("hit:stbd", 12.2, 34, 62, 34), scale_keys=[[12.2, 0.1], [12.8, 0.4], [13.3, 0.6], [16.82, 0.45]]),
    dict(fire("hit:eng", 12.6, 40, 66, 40), flip=True, scale_keys=[[12.6, 0.15], [13.0, 0.6], [16.82, 0.5]]),
    {"type": "sparks", "at": "hit:stbd", "t0": 12.2, "t1": 16.82, "n": 8, "r": 0.08},
    {"type": "explosion", "at": [0.55, 0.62], "t0": 13.4, "frame0": 1, "speed": 2.0, "layers": ["hull", "v2", "fg"], "scale_keys": [[13.4, 0.6], [14.0, 1.7], [15.2, 2.0]], "fade": [14.4, 15.3]},
    {"type": "flash", "at": [0.62, 0.5], "t0": 13.75, "t1": 14.7, "r0": 0.2, "r1": 0.5, "peak": 0.25, "rise": 0.3}]
c = C['c8']
c['sky'] = {"neb_dir": [0.255, 1, 0.03], "neb_from": 0.985, "neb_gain": 1.4, "neb_col": [0.04, 0.3, 0.7], "neb_scale": 6.0, "neb_lo": 0.2, "neb_hi": 0.95, "star_gain": 1.2}
c['fx'] = [dict(fire("wreck:port", 16.82, 44, 70, 44), scale=0.07)]
json.dump(T, open('scene_table.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('patched')
