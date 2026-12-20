# v05: c8 ship sizes to the reference, nebula spot, c6 near ship, c12 flagship bigger and lit, round plate feather
import json, os
os.chdir('D:/ai_tmp/fleet_fable')
p = 'scripts/post.py'; s = open(p, encoding='utf-8').read()
a = s.index("    h, w = a.shape[:2]                              # feather"); b = s.index("    a *= m[..., None].astype(np.float32)")
s = s[:a] + '''    h, w = a.shape[:2]                              # round feather about the blast centre (no straight plate edges)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rx = np.where(xx < 0.47 * w, (0.47 * w - xx) / (0.47 * w), (xx - 0.47 * w) / (0.53 * w))
    ry = np.where(yy < 0.45 * h, (0.45 * h - yy) / (0.45 * h), (yy - 0.45 * h) / (0.55 * h))
    r = np.sqrt(rx * rx + ry * ry)
    m = np.clip((1.0 - r) / 0.3, 0, 1); m = m * m * (3 - 2 * m)
''' + s[b:]
open(p, 'w', encoding='utf-8').write(s)
T = json.load(open('scene_table.json', encoding='utf-8')); C = {c['id']: c for c in T['cuts']}
c = C['c12']; c['sun'] = [0.7, 0.05, 0.7]; c['sun_power'] = 4.5
for k in c['ships'][0]['keys']:
    if 1.0 <= k[0] <= 3.0: k[3] = round(k[3] * 1.3, 3)
c = C['c6']
c['ships'][2]['keys'] = [[10.48, 0.98, 0.50, 1.7, -0.45, -0.1, 0.9, -8], [11.88, 1.04, 0.48, 1.85, -0.45, -0.1, 0.9, -10]]
c = C['c8']
c['sky'] = {"neb_dir": [0.25, 1, 0.02], "neb_from": 0.99, "neb_gain": 0.7, "neb_col": [0.04, 0.3, 0.7], "neb_scale": 5.0, "neb_lo": 0.3, "neb_hi": 1.0, "star_gain": 1.2}
B = [0.55, 0.05, -0.85]
c['ships'][1]['keys'] = [[16.82, -0.15, 1.05, 1.9] + B + [-12], [17.2, 0.08, 0.88, 1.4] + B + [-12], [17.5, 0.14, 0.76, 1.05] + B + [-11], [17.8, 0.16, 0.63, 0.78] + B + [-10],
                         [18.1, 0.20, 0.52, 0.55] + B + [-9], [18.5, 0.24, 0.48, 0.40] + B + [-8], [19.0, 0.30, 0.42, 0.28] + B + [-7], [19.6, 0.33, 0.40, 0.22] + B + [-6], [20.6, 0.35, 0.41, 0.17] + B + [-5]]
B = [-0.45, 0.05, -0.9]
c['ships'][2]['keys'] = [[16.82, 1.25, 1.2, 2.1] + B + [10], [17.2, 1.02, 1.0, 1.6] + B + [10], [17.5, 0.88, 0.90, 1.2] + B + [9], [17.8, 0.83, 0.73, 0.9] + B + [8],
                         [18.1, 0.80, 0.58, 0.65] + B + [8], [18.5, 0.72, 0.51, 0.46] + B + [7], [19.0, 0.68, 0.45, 0.33] + B + [6], [19.6, 0.61, 0.43, 0.25] + B + [6], [20.6, 0.56, 0.44, 0.19] + B + [5]]
json.dump(T, open('scene_table.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('patched')
