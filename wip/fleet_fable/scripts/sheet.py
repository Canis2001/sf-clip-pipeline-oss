import cv2, sys, numpy as np
# usage: sheet.py video out.jpg t0 t1 step cols [width]
v,out,t0,t1,step,cols=sys.argv[1],sys.argv[2],float(sys.argv[3]),float(sys.argv[4]),float(sys.argv[5]),int(sys.argv[6])
w=int(sys.argv[7]) if len(sys.argv)>7 else 400
cap=cv2.VideoCapture(v); fps=cap.get(cv2.CAP_PROP_FPS)
tiles=[]; t=t0
while t<t1+1e-6:
    cap.set(cv2.CAP_PROP_POS_FRAMES,int(round(t*fps))); ok,f=cap.read()
    if not ok: break
    h=int(f.shape[0]*w/f.shape[1]); f=cv2.resize(f,(w,h),interpolation=cv2.INTER_AREA)
    cv2.putText(f,"%.2f"%t,(4,16),cv2.FONT_HERSHEY_SIMPLEX,0.5,(0,255,255),1,cv2.LINE_AA)
    tiles.append(f); t+=step
while len(tiles)%cols: tiles.append(np.zeros_like(tiles[0]))
rows=[np.hstack(tiles[i:i+cols]) for i in range(0,len(tiles),cols)]
cv2.imwrite(out,np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,88])
