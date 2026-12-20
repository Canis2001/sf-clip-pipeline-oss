# assemble.py <tag> : out/final_<tag>.mp4 (ours), out/compare_<tag>.mp4 (ref top / ours bottom), out/sheet_<tag>.jpg
import json,sys,os,subprocess,cv2,numpy as np
ROOT='D:/ai_tmp/fleet_fable';T=json.load(open(ROOT+'/scene_table.json',encoding='utf-8'));tag=sys.argv[1];FPS=T['fps']
W,H=T.get('out_res',T['res'])
frames=[]
for c in T['cuts']:
    n=int(round((c['t1']-c['t0'])*FPS))
    frames+=[('%s/out/%s/f_%04d.png'%(ROOT,c['id'],i),c['t0']+i/FPS,c['id']) for i in range(n)]
cap=cv2.VideoCapture('D:/ai_tmp/ref_fleet/fleet_ref_bench.mp4');rfps=cap.get(cv2.CAP_PROP_FPS);rn=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
ref=[]
while True:
    ok,f=cap.read()
    if not ok:break
    ref.append(f)
def ff(path,w,h):
    return subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','%dx%d'%(w,h),'-r',str(FPS),'-i','-','-c:v','libx264','-crf','16','-pix_fmt','yuv420p',path],stdin=subprocess.PIPE,creationflags=0x08000000)
CW,CH=960,408
p1=ff('%s/out/final_%s.mp4'%(ROOT,tag),W,H);p2=ff('%s/out/compare_%s.mp4'%(ROOT,tag),CW,CH*2)
tiles=[];last=-1
step=float(sys.argv[2]) if len(sys.argv)>2 else 0.6
for path,t,cid in frames:
    o=cv2.imread(path)
    if o is None:o=np.zeros((H,W,3),np.uint8)
    p1.stdin.write(o.tobytes())
    r=cv2.resize(ref[min(int(round(t*rfps)),len(ref)-1)],(CW,CH),interpolation=cv2.INTER_CUBIC)
    o2=cv2.resize(o,(CW,CH),interpolation=cv2.INTER_AREA)
    cv2.putText(r,'ref %.2fs'%t,(8,22),cv2.FONT_HERSHEY_SIMPLEX,0.6,(0,255,255),1,cv2.LINE_AA)
    cv2.putText(o2,'ours %s %s'%(tag,cid),(8,22),cv2.FONT_HERSHEY_SIMPLEX,0.6,(0,255,0),1,cv2.LINE_AA)
    pair=np.vstack([r,o2]);p2.stdin.write(pair.tobytes())
    if int(t/step)!=last:
        last=int(t/step);tiles.append(cv2.resize(pair,(480,408),interpolation=cv2.INTER_AREA))
for p in (p1,p2):p.stdin.close();p.wait()
cols=6
while len(tiles)%cols:tiles.append(np.zeros_like(tiles[0]))
cv2.imwrite('%s/out/sheet_%s.jpg'%(ROOT,tag),np.vstack([np.hstack(tiles[i:i+cols]) for i in range(0,len(tiles),cols)]),[cv2.IMWRITE_JPEG_QUALITY,85])
print('assembled',len(frames))
