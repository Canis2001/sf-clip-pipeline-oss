# v06: 1920x816, soft nebula falloff, c8/c12 sizes, c6 nebula, grain + vignette, smaller hit flares
import json, os
os.chdir('D:/ai_tmp/fleet_fable')
p = 'scripts/build_cut.py'; s = open(p, encoding='utf-8').read()
s = s.replace("    nt.links.new(nr.outputs[0], nm.inputs[1]); nt.links.new(band.outputs[0], nm.inputs[2])",
              "    bmx = nt.nodes.new('ShaderNodeMath'); bmx.operation = 'MAXIMUM'; bmx.inputs[1].default_value = 0\n"
              "    bpw = nt.nodes.new('ShaderNodeMath'); bpw.operation = 'POWER'; bpw.inputs[1].default_value = sky.get('neb_pow', 1.0)\n"
              "    nt.links.new(band.outputs[0], bmx.inputs[0]); nt.links.new(bmx.outputs[0], bpw.inputs[0])\n"
              "    nt.links.new(nr.outputs[0], nm.inputs[1]); nt.links.new(bpw.outputs[0], nm.inputs[2])")
open(p, 'w', encoding='utf-8').write(s)
p = 'scripts/post.py'; s = open(p, encoding='utf-8').read()
s = s.replace("    y = shake(y, t, f)\n", '''    y = shake(y, t, f)
    hh, ww = y.shape[:2]                           # vignette + fine grain
    if 'VIG' not in globals():
        gy, gx = np.mgrid[0:hh, 0:ww].astype(np.float32)
        globals()['VIG'] = (1 - 0.28 * (((gx / ww - 0.5) * 2) ** 2 + ((gy / hh - 0.5) * 2) ** 2) ** 1.2)[..., None].clip(0.55, 1)
    y = y * VIG
    rs = np.random.RandomState(int(rnd(CUT, f) * 1e9)); y = np.clip(y + rs.normal(0, T.get('grain', 0.012), (hh, ww, 1)).astype(np.float32), 0, 1)
''')
s = s.replace("np.array([12, 8, 4], np.float32) * fl)", "np.array([7, 4.5, 2], np.float32) * fl)")
s = s.replace("b.get('hit_r', 0.012) * W", "b.get('hit_r', 0.008) * W")
open(p, 'w', encoding='utf-8').write(s)
T = json.load(open('scene_table.json', encoding='utf-8')); C = {c['id']: c for c in T['cuts']}
T['res'] = [1920, 816]; T['samples'] = 24
c = C['c12']
for k in c['ships'][0]['keys']:
    if 1.0 <= k[0] <= 3.0: k[3] = round(k[3] * 0.85, 3)
c['sky'] = {"neb_dir": [-0.45, 1, 0.05], "neb_from": 0.9, "neb_gain": 0.5, "neb_pow": 2.0, "neb_lo": 0.25, "neb_hi": 0.9, "neb_col": [0.05, 0.1, 0.5]}
c = C['c6']
c['sky'] = {"neb_dir": [-0.3, 1, 0.05], "neb_from": 0.88, "neb_gain": 0.9, "neb_pow": 2.0, "neb_lo": 0.2, "neb_hi": 0.9, "neb_col": [0.07, 0.08, 0.5]}
c['planet']['col0'] = [0.07, 0.07, 0.03]; c['planet']['col1'] = [0.36, 0.35, 0.17]
c['planet']['keys'] = [[10.48, 0.45, 0.64, 0.45], [11.88, 0.50, 0.70, 0.48]]
c = C['c45']
c['sky'] = {"neb_dir": [-0.3, 1, -0.06], "neb_from": 0.93, "neb_gain": 0.6, "neb_pow": 2.0, "neb_lo": 0.2, "neb_hi": 0.9, "star_gain": 3.0}
c = C['c7']
c['sky'] = {"neb_dir": [0.2, 1, 0.02], "neb_from": 0.95, "neb_gain": 0.4, "neb_pow": 2.0, "neb_lo": 0.2, "neb_hi": 0.9, "star_gain": 1.5}
c = C['c8']
c['sky'] = {"neb_dir": [0.25, 1, 0.02], "neb_from": 0.985, "neb_gain": 1.3, "neb_pow": 3.0, "neb_col": [0.04, 0.3, 0.7], "neb_scale": 4.0, "neb_lo": 0.0, "neb_hi": 1.0, "star_gain": 1.2}
sz = {17.8: (0.95, 1.05), 18.1: (0.75, 0.85), 18.5: (0.5, 0.6), 19.0: (0.33, 0.4), 19.6: (0.25, 0.29), 20.6: (0.19, 0.22)}
for i in (1, 2):
    for k in c['ships'][i]['keys']:
        if k[0] in sz: k[3] = sz[k[0]][i - 1]
json.dump(T, open('scene_table.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('patched')
