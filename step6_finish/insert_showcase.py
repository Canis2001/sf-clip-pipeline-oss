# 見せ場カットの差し込み: CGの通し映像(コマ画像)の [a, b] を、Flow などで作った見せ場の動画に置き換える。
# Flow の動画は最初/最後のコマを CG の a / b コマに固定して作るので、前後がそのままつながる（尺は伸びる＝スローモーション）。
# usage: python insert_showcase.py <cg_frames_dir> <showcase.mp4> <a> <b> <out_frames_dir> [--fps 24]
#   出力の解像度は CG のコマに合わせる。色と質感は後で step6_finish/cinematic.py を全体にかけて揃える。
import sys, os, glob, shutil, cv2
cg, show, a, b, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
os.makedirs(out, exist_ok=True)
files = sorted(glob.glob(os.path.join(cg, "*.png")))
h, w = cv2.imread(files[0]).shape[:2]
n = 0
def put(im):
    global n; n += 1; cv2.imwrite(os.path.join(out, "%04d.png" % n), im)
for f in files:                                     # CG before the insert
    if int(os.path.splitext(os.path.basename(f))[0]) < a: n += 1; shutil.copy(f, os.path.join(out, "%04d.png" % n))
cap = cv2.VideoCapture(show); k = 0
while True:                                        # the showcase clip, fitted to the CG frame size
    ok, im = cap.read()
    if not ok: break
    put(cv2.resize(im, (w, h), interpolation=cv2.INTER_LANCZOS4)); k += 1
for f in files:                                     # CG after the insert
    if int(os.path.splitext(os.path.basename(f))[0]) > b: n += 1; shutil.copy(f, os.path.join(out, "%04d.png" % n))
print("INSERT_DONE", "showcase frames", k, "total", n, out)
