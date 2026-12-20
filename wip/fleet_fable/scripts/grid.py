import cv2,sys,numpy as np
# grid.py video out.jpg cols t1 t2 ...  : frames with 10x10 grid
v,out,cols=sys.argv[1],sys.argv[2],int(sys.argv[3]); ts=[float(x) for x in sys.argv[4:]]
cap=cv2.VideoCapture(v);fps=cap.get(cv2.CAP_PROP_FPS);tiles=[]
for t in ts:
    cap.set(cv2.CAP_PROP_POS_FRAMES,int(round(t*fps)));ok,f=cap.read()
    f=cv2.resize(f,(940,400),interpolation=cv2.INTER_CUBIC)
    for i in range(1,10):
        c=(90,90,90) if i!=5 else (0,160,0)
        cv2.line(f,(i*94,0),(i*94,400),c,1);cv2.line(f,(0,i*40),(940,i*40),c,1)
        cv2.putText(f,str(i),(i*94+2,10),cv2.FONT_HERSHEY_SIMPLEX,0.3,(0,255,0),1);cv2.putText(f,str(i),(2,i*40-2),cv2.FONT_HERSHEY_SIMPLEX,0.3,(0,255,0),1)
    cv2.putText(f,"%.2f"%t,(8,30),cv2.FONT_HERSHEY_SIMPLEX,0.7,(0,255,255),2)
    tiles.append(f)
while len(tiles)%cols:tiles.append(np.zeros_like(tiles[0]))
cv2.imwrite(out,np.vstack([np.hstack(tiles[i:i+cols]) for i in range(0,len(tiles),cols)]),[cv2.IMWRITE_JPEG_QUALITY,90])
