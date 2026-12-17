# Turn a folder of rendered PNG frames into preview.mp4 + a contact sheet (one still per second) for review.
# usage: python frames_to_review.py <frames_dir> <out_prefix> [fps]
import cv2, glob, os, sys, numpy as np
src, prefix = sys.argv[1], sys.argv[2]; fps = float(sys.argv[3]) if len(sys.argv) > 3 else 24
files = sorted(glob.glob(os.path.join(src, "*.png")))
first = cv2.imread(files[0]); h, w = first.shape[:2]
vw = cv2.VideoWriter(prefix + ".mp4", cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
stills = []
for i, f in enumerate(files):
    im = cv2.imread(f); vw.write(im)
    if i % int(fps) == 0:
        s = cv2.resize(im, (320, int(320 * h / w)))
        cv2.putText(s, f"{i / fps:.0f}s  f{i + 1}", (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        stills.append(s)
vw.release()
cols = 4; rows = (len(stills) + cols - 1) // cols
blank = np.zeros_like(stills[0]); stills += [blank] * (rows * cols - len(stills))
sheet = np.vstack([np.hstack(stills[r * cols:(r + 1) * cols]) for r in range(rows)])
cv2.imwrite(prefix + "_contact.jpg", sheet)
print("REVIEW_DONE", prefix + ".mp4", prefix + "_contact.jpg", len(files), "frames")
