# run.py [cut ids...] [--force] [--stride n] : stale cuts are re-rendered in parallel, post always re-done if stale, then assembled
import json,sys,os,hashlib,subprocess,time
ROOT='D:/ai_tmp/fleet_fable';B=r'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
T=json.load(open(ROOT+'/scene_table.json',encoding='utf-8'))
args=[a for a in sys.argv[1:] if not a.startswith('--')];force='--force' in sys.argv
POST_KEYS={'beams','fx','shake','glow','exposure','dim','sat','label','lift'}
G={k:v for k,v in T.items() if k!='cuts'}
def h(o,extra):return hashlib.md5((json.dumps(o,sort_keys=True)+extra).encode()).hexdigest()
src=lambda f:open(ROOT+'/scripts/'+f,encoding='utf-8').read()
NO=0x08000000
procs=[];todo_post=[]
for c in T['cuts']:
    if args and c['id'] not in args: continue
    w=ROOT+'/work/'+c['id'];os.makedirs(w,exist_ok=True)
    rh=h({k:v for k,v in c.items() if k not in POST_KEYS},json.dumps({k:G[k] for k in ('fps','res','fov','samples','emit_gain') if k in G})+src('build_cut.py'))
    ph=h(c,json.dumps(G,sort_keys=True)+src('post.py')+rh)
    def rd(n):
        p=w+'/'+n;return open(p).read() if os.path.exists(p) else ''
    if not c.get('plate') and (force or rd('render.hash')!=rh):
        log=open(w+'/render.log','w')
        procs.append((c['id'],rh,subprocess.Popen([B,'-b','--factory-startup','-P',ROOT+'/scripts/build_cut.py','--',c['id']],stdout=log,stderr=subprocess.STDOUT,creationflags=NO)))
        todo_post.append((c['id'],ph))
    elif force or rd('post.hash')!=ph: todo_post.append((c['id'],ph))
    else: print('fresh',c['id'])
t0=time.time()
for cid,rh,p in procs:
    rc=p.wait();ok='DONE' in open(ROOT+'/work/'+cid+'/render.log',errors='ignore').read()
    print('render',cid,'ok' if ok else 'FAILED rc=%s'%rc,round(time.time()-t0,1),'s')
    if ok: open(ROOT+'/work/'+cid+'/render.hash','w').write(rh)
pp=[(cid,ph,subprocess.Popen([sys.executable,ROOT+'/scripts/post.py',cid],creationflags=NO)) for cid,ph in todo_post]
for cid,ph,p in pp:
    if p.wait()==0: open(ROOT+'/work/'+cid+'/post.hash','w').write(ph);print('post',cid,'ok')
    else: print('post',cid,'FAILED')
print('total',round(time.time()-t0,1),'s')
