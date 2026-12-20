# v07b: c8 near ships higher in frame (like the reference), nebula smaller; c6 near ship smaller, glint weaker
import json, os
os.chdir('D:/ai_tmp/fleet_fable')
T = json.load(open('scene_table.json', encoding='utf-8')); C = {c['id']: c for c in T['cuts']}
c = C['c8']
c['sky']['neb_from'] = 0.985; c['sky']['neb_dir'] = [0.25, 1, 0.0]
up = {17.5: 0.10, 17.8: 0.14, 18.1: 0.12, 18.5: 0.07, 19.0: 0.03}
for i in (1, 2):
    for k in c['ships'][i]['keys']:
        if k[0] in up: k[2] = round(k[2] - up[k[0]], 3)
c = C['c6']
c['ships'][2]['keys'] = [[10.48, 1.03, 0.52, 1.45, -0.45, -0.1, 0.9, -8], [11.88, 1.09, 0.50, 1.6, -0.45, -0.1, 0.9, -10]]
c['planet']['glint_gain'] = 1.2
json.dump(T, open('scene_table.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('patched')
