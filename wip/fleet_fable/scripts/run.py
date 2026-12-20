# run.py [cut ids...] [--force] [--skip-precheck] :
# Runs precheck.py FIRST (aborts render on FAIL), renders stale cuts strictly 1 Blender at a time on PC,
# then runs post.py on stale cuts.
import json, sys, os, hashlib, subprocess, time

ROOT = os.environ.get('FLEET_ROOT', 'D:/ai_tmp/fleet_fable')
B = r'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
NO = getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)

args = [a for a in sys.argv[1:] if not a.startswith('--')]
force = '--force' in sys.argv
skip_pre = '--skip-precheck' in sys.argv

# Gate 0: pre-render numeric checker (abort on fail!)
if not skip_pre:
    pc_cmd = [sys.executable, ROOT + '/scripts/precheck.py']
    if args:
        pc_cmd += ['--cuts', ','.join(args)]
    pc = subprocess.run(pc_cmd, creationflags=NO)
    if pc.returncode != 0:
        print('ABORT: precheck.py FAILED. Fix scene_table.json before rendering.')
        sys.exit(pc.returncode)

T = json.load(open(ROOT + '/scene_table.json', encoding='utf-8'))
POST_KEYS = {'beams', 'fx', 'shake', 'glow', 'exposure', 'dim', 'sat', 'label', 'lift', 'cdl', 'plate_cdl'}
G = {k: v for k, v in T.items() if k != 'cuts'}


def h(o, extra):
    return hashlib.md5((json.dumps(o, sort_keys=True) + extra).encode()).hexdigest()


def src(f):
    return open(ROOT + '/scripts/' + f, encoding='utf-8').read()


t0 = time.time()
procs = []
todo_post = []
for c in T['cuts']:
    if args and c['id'] not in args:
        continue
    w = ROOT + '/work/' + c['id']
    os.makedirs(w, exist_ok=True)
    render_g = {k: G[k] for k in ('fps', 'res', 'fov', 'samples', 'emit_gain', 'raytracing', 'asset_paths') if k in G}
    rh = h({k: v for k, v in c.items() if k not in POST_KEYS}, json.dumps(render_g, sort_keys=True) + src('build_cut.py'))
    ph = h(c, json.dumps(G, sort_keys=True) + src('post.py') + rh)

    def rd(n):
        p = w + '/' + n
        return open(p).read() if os.path.exists(p) else ''

    if not c.get('plate') and (force or rd('render.hash') != rh):
        ct0 = time.time()
        with open(w + '/render.log', 'w', encoding='utf-8') as log:
            pr = subprocess.Popen(
                [B, '-b', '--factory-startup', '-P', ROOT + '/scripts/build_cut.py', '--', c['id']],
                stdout=log, stderr=subprocess.STDOUT, creationflags=NO
            )
            rc = pr.wait()  # PC rule: strictly ONE Blender process at a time
        ok = (rc == 0) and ('DONE' in open(w + '/render.log', errors='ignore').read())
        print('render', c['id'], 'ok' if ok else f'FAILED rc={rc}', round(time.time() - ct0, 1), 's')
        if ok:
            open(w + '/render.hash', 'w').write(rh)
            todo_post.append((c['id'], ph))
        else:
            sys.exit(1)
    elif force or rd('post.hash') != ph:
        todo_post.append((c['id'], ph))
    else:
        print('fresh', c['id'])

pp = [(cid, ph, subprocess.Popen([sys.executable, ROOT + '/scripts/post.py', cid], creationflags=NO)) for cid, ph in todo_post]
failed = False
for cid, ph, p in pp:
    if p.wait() == 0:
        open(ROOT + '/work/' + cid + '/post.hash', 'w').write(ph)
        print('post', cid, 'ok')
    else:
        print('post', cid, 'FAILED')
        failed = True
print('total', round(time.time() - t0, 1), 's')
sys.exit(1 if failed else 0)
