# v03: plate edges feathered + hotter core, softer nebula, flagship belly view, c6 near ship, planet texture
import json, os
os.chdir('D:/ai_tmp/fleet_fable')
p = 'scripts/post.py'; s = open(p, encoding='utf-8').read()
s = s.replace('''    a[..., :3] *= 1.0 / (1.0 + L / PLATE_LW)
    return a''', '''    a[..., :3] *= 1.0 / (1.0 + L / PLATE_LW)
    h, w = a.shape[:2]                              # feather the plate border (baked glare reaches the frame edge)
    fx = np.clip(np.minimum(np.arange(w), w - 1 - np.arange(w)) / (0.14 * w), 0, 1)
    fy = np.clip(np.minimum(np.arange(h), h - 1 - np.arange(h)) / (0.14 * h), 0, 1)
    m = (fx * fx * (3 - 2 * fx))[None, :] * (fy * fy * (3 - 2 * fy))[:, None]
    a *= m[..., None].astype(np.float32)
    return a''')
s = s.replace("wpx = max(1, int(round(b.get('width', 0.0022) * W)))", "wpx = max(1, int(round(b.get('width', 0.0016) * W)))")
open(p, 'w', encoding='utf-8').write(s)
p = 'scripts/build_cut.py'; s = open(p, encoding='utf-8').read()
s = s.replace("nr.color_ramp.elements[0].position = 0.42;", "nr.color_ramp.elements[0].position = sky.get('neb_lo', 0.42);")
s = s.replace("nr.color_ramp.elements[1].position = 0.8;", "nr.color_ramp.elements[1].position = sky.get('neb_hi', 0.8);")
s = s.replace("v1.inputs['Scale'].default_value = P.get('vein_scale', 7.0)", "v1.inputs['Scale'].default_value = P.get('vein_scale', 16.0)")
s = s.replace("warp.inputs[0].default_value = 0.35", "warp.inputs[0].default_value = 0.8")
s = s.replace("vr.color_ramp.elements[0].color = (0.45, 0.45, 0.45, 1)", "vr.color_ramp.elements[0].color = (0.55, 0.55, 0.5, 1)")
s = s.replace("vr.color_ramp.elements[1].position = 0.12", "vr.color_ramp.elements[1].position = 0.2")
open(p, 'w', encoding='utf-8').write(s)

T = json.load(open('scene_table.json', encoding='utf-8')); C = {c['id']: c for c in T['cuts']}
T['plate_lw'] = 40.0
c = C['c12']
for k in c['ships'][0]['keys']:
    if k[0] <= 3.0: k[5] = round(0.45 + 0.1 * k[0] / 3.0, 2)
c['planet']['tex_scale'] = 2.2
c = C['c45']
c['ships'][0]['keys'] = [[5.4, 0.47, 0.56, 0.5, -0.75, 0.02, 0.65, -6], [6.4, 0.46, 0.55, 0.52, -0.75, 0.02, 0.65, -8]]
for x in c['fx']:
    if x['type'] == 'explosion': x['gain'] = 0.5
    if x['type'] == 'explosion_fg': x['gain'] = 0.3
c = C['c6']
c['ships'][2]['keys'] = [[10.48, 0.93, 0.50, 0.95, -0.55, 0.1, 0.85, -12], [11.88, 1.0, 0.48, 1.05, -0.55, 0.1, 0.85, -14]]
c['planet']['gain'] = 0.75
c = C['c7']
for x in c['fx']:
    if x['type'] == 'explosion': x['gain'] = 0.5
    if x['type'] == 'explosion_fg': x['gain'] = 0.3
c = C['c8']
c['sky'] = {"neb_dir": [0.42, 1, -0.03], "neb_from": 0.9, "neb_gain": 1.3, "neb_col": [0.04, 0.3, 0.7], "neb_scale": 1.5, "neb_lo": 0.15, "neb_hi": 1.0, "star_gain": 1.2}
c['fx'][0]['gain'] = 0.5
json.dump(T, open('scene_table.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('patched')
