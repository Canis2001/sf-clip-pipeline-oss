# pair.py out.jpg cut_id f1,f2,.. [dir]  -> ref(top)/ours(bottom) at same seconds
import cv2,sys,json,numpy as np
ROOT='D:/ai_tmp/fleet_fable';T=json.load(open(ROOT+'/scene_table.json',encoding='utf-8'))
out,cid=sys.argv[1],sys.argv[2];fs=[int(x) for x in sys.argv[3].split(',')];d=sys.argv[4] if len(sys.argv)>4 else ROOT+'/out/'+cid
cut=[c for c in T['cuts'] if c['id']==cid][0]
cap=cv2.VideoCapture('D:/ai_tmp/ref_fleet/fleet_ref_bench.mp4');fps=cap.get(cv2.CAP_PROP_FPS);cols=[]
for f in fs:
    t=cut['t0']+f/T['fps'];cap.set(cv2.CAP_PROP_POS_FRAMES,int(round(t*fps)));ok,r=cap.read()
    r=cv2.resize(r,(640,272));o=cv2.imread('%s/f_%04d.png'%(d,f))
    o=cv2.resize(o,(640,272),interpolation=cv2.INTER_AREA) if o is not None else np.zeros_like(r)
    cv2.putText(r,"ref %.2f"%t,(6,18),cv2.FONT_HERSHEY_SIMPLEX,0.5,(0,255,255),1,cv2.LINE_AA);cv2.putText(o,"ours",(6,18),cv2.FONT_HERSHEY_SIMPLEX,0.5,(0,255,0),1,cv2.LINE_AA)
    cols.append(np.vstack([r,o]))
n=len(cols);per=3
rows=[np.hstack(cols[i:i+per]+[np.zeros_like(cols[0])]*(per-len(cols[i:i+per]))) for i in range(0,n,per)]
cv2.imwrite(out,np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,88])
