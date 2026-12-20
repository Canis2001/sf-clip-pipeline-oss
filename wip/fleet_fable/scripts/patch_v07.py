# v07: newest explosion layers (burning hull pieces), c8 nebula as a soft glow, stronger rim light and emission,
#      builder root/codec from env (so the same script runs on Colab), PC runner limited to one Blender at a time
import json, os
os.chdir('D:/ai_tmp/fleet_fable')
p = 'scripts/build_cut.py'; s = open(p, encoding='utf-8').read()
s = s.replace("ROOT = 'D:/ai_tmp/fleet_fable'", "ROOT = os.environ.get('FLEET_ROOT', 'D:/ai_tmp/fleet_fable')")
s = s.replace("sc.render.image_settings.exr_codec = 'ZIP'", "sc.render.image_settings.exr_codec = os.environ.get('FLEET_CODEC', 'ZIP')")
s = s.replace("for a, v in (('use_shadows', True), ('use_raytracing', False)):", "for a, v in (('use_shadows', True), ('use_raytracing', bool(T.get('raytracing', False)))):")
open(p, 'w', encoding='utf-8').write(s)
p = 'scripts/post.py'; s = open(p, encoding='utf-8').read()
s = s.replace("exr_hull/cut05_expl_%04d.exr", "exr_hull_v2/cut05_expl_%04d.exr").replace("exr_fg_v2_zip/cut05_expl_%04d.exr", "exr_fg_v3_zip/cut05_expl_%04d.exr")
open(p, 'w', encoding='utf-8').write(s)
p = 'scripts/run.py'; s = open(p, encoding='utf-8').read()
s = s.replace('''        procs.append((c['id'],rh,subprocess.Popen([B,'-b','--factory-startup','-P',ROOT+'/scripts/build_cut.py','--',c['id']],stdout=log,stderr=subprocess.STDOUT,creationflags=NO)))''',
              '''        pr=subprocess.Popen([B,'-b','--factory-startup','-P',ROOT+'/scripts/build_cut.py','--',c['id']],stdout=log,stderr=subprocess.STDOUT,creationflags=NO)
        pr.wait()   # PC rule: one Blender at a time
        procs.append((c['id'],rh,pr))''')
open(p, 'w', encoding='utf-8').write(s)
T = json.load(open('scene_table.json', encoding='utf-8')); C = {c['id']: c for c in T['cuts']}
T['emit_gain'] = 2.5; T['raytracing'] = True
for c in T['cuts']:
    if 'ships' in c:
        c['rim_power'] = 1.6; c['sun_power'] = 5.5
c = C['c8']
c['sky'] = {"neb_dir": [0.25, 1, 0.02], "neb_from": 0.975, "neb_gain": 0.55, "neb_pow": 4.0, "neb_col": [0.04, 0.3, 0.7], "neb_scale": 4.0, "neb_lo": 0.0, "neb_hi": 1.0, "star_gain": 1.2}
for cid, g in (('c12', 0.3), ('c45', 0.35), ('c7', 0.25), ('c6', 0.6)):
    C[cid]['sky']['neb_gain'] = g
json.dump(T, open('scene_table.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('patched')
