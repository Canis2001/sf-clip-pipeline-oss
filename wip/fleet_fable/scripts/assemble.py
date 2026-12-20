# assemble.py <tag> [step_s] [--audio path.wav] :
#   out/final_<tag>.mp4        (ours, with muxed audio if provided or out/mix_<tag>.wav exists)
#   out/compare_<tag>.mp4      (internal ONLY: ref top / ours bottom)
#   out/sheet_<tag>.jpg        (internal ONLY: ref top / ours bottom)
#   out/preview_ours_<tag>.jpg (our-side-only contact sheet — NO reference frames!)
import json, sys, os, shutil, subprocess, cv2, numpy as np

NO = getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)
ROOT = os.environ.get('FLEET_ROOT', 'D:/ai_tmp/fleet_fable')
T = json.load(open(ROOT + '/scene_table.json', encoding='utf-8'))

pos_args = []
audio_path = None
i = 1
while i < len(sys.argv):
    if sys.argv[i] == '--audio' and i + 1 < len(sys.argv):
        audio_path = sys.argv[i + 1]
        i += 2
    else:
        pos_args.append(sys.argv[i])
        i += 1

tag = pos_args[0]
step = float(pos_args[1]) if len(pos_args) > 1 else 0.6
if audio_path is None:
    cand = '%s/out/mix_%s.wav' % (ROOT, tag)
    if os.path.isfile(cand):
        audio_path = cand

FPS = T['fps']
W, H = T.get('out_res', T['res'])
frames = []
for c in T['cuts']:
    n = int(round((c['t1'] - c['t0']) * FPS))
    frames += [('%s/out/%s/f_%04d.png' % (ROOT, c['id'], k), c['t0'] + k / FPS, c['id']) for k in range(n)]

ff_exe = shutil.which('ffmpeg') or os.environ.get('FFMPEG_EXE') or 'ffmpeg'

ref_path = os.environ.get('FLEET_REF_VIDEO', '')
has_ref = os.path.isfile(ref_path)
ref = []
rfps = 24.0
if has_ref:
    cap = cv2.VideoCapture(ref_path)
    rfps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        ref.append(fr)
    cap.release()


def ff_pipe(path, w, h):
    return subprocess.Popen(
        [ff_exe, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '%dx%d' % (w, h), '-r', str(FPS),
         '-i', '-', '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', path],
        stdin=subprocess.PIPE, creationflags=NO
    )


CW, CH = 960, 408
silent_mp4 = '%s/out/_silent_%s.mp4' % (ROOT, tag) if audio_path else '%s/out/final_%s.mp4' % (ROOT, tag)
final_mp4 = '%s/out/final_%s.mp4' % (ROOT, tag)
p1 = ff_pipe(silent_mp4, W, H)
p2 = ff_pipe('%s/out/compare_%s.mp4' % (ROOT, tag), CW, CH * 2) if has_ref else None

tiles_cmp = []
tiles_ours = []
last = -1
for path, t, cid in frames:
    o = cv2.imread(path)
    if o is None:
        o = np.zeros((H, W, 3), np.uint8)
    p1.stdin.write(o.tobytes())
    o_lbl = cv2.resize(o, (480, 204), interpolation=cv2.INTER_AREA)
    cv2.putText(o_lbl, '%s %s %.2fs' % (tag, cid, t), (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (120, 255, 160), 1, cv2.LINE_AA)
    if p2 is not None:
        r = cv2.resize(ref[min(int(round(t * rfps)), len(ref) - 1)], (CW, CH), interpolation=cv2.INTER_CUBIC)
        o2 = cv2.resize(o, (CW, CH), interpolation=cv2.INTER_AREA)
        cv2.putText(r, 'ref %.2fs' % t, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(o2, 'ours %s %s' % (tag, cid), (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 1, cv2.LINE_AA)
        pair = np.vstack([r, o2])
        p2.stdin.write(pair.tobytes())
    if int(t / step) != last:
        last = int(t / step)
        tiles_ours.append(o_lbl)
        if p2 is not None:
            tiles_cmp.append(cv2.resize(pair, (480, 408), interpolation=cv2.INTER_AREA))

p1.stdin.close(); p1.wait()
if p2 is not None:
    p2.stdin.close(); p2.wait()

# Mux audio track if present
if audio_path and os.path.isfile(audio_path):
    r = subprocess.run(
        [ff_exe, '-v', 'error', '-y', '-i', silent_mp4, '-i', audio_path,
         '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', final_mp4],
        capture_output=True, text=True, creationflags=NO
    )
    if r.returncode != 0:
        raise RuntimeError('ffmpeg mux failed: ' + r.stderr[-400:])
    os.remove(silent_mp4)
    print('muxed audio:', audio_path, '->', final_mp4)

cols = 6
if tiles_cmp:
    while len(tiles_cmp) % cols:
        tiles_cmp.append(np.zeros_like(tiles_cmp[0]))
    cv2.imwrite('%s/out/sheet_%s.jpg' % (ROOT, tag),
                np.vstack([np.hstack(tiles_cmp[k:k + cols]) for k in range(0, len(tiles_cmp), cols)]),
                [cv2.IMWRITE_JPEG_QUALITY, 86])

while len(tiles_ours) % cols:
    tiles_ours.append(np.zeros_like(tiles_ours[0]))
cv2.imwrite('%s/out/preview_ours_%s.jpg' % (ROOT, tag),
            np.vstack([np.hstack(tiles_ours[k:k + cols]) for k in range(0, len(tiles_ours), cols)]),
            [cv2.IMWRITE_JPEG_QUALITY, 88])

print('assembled', len(frames), 'audio=' + str(bool(audio_path)), 'preview_ours=%s/out/preview_ours_%s.jpg' % (ROOT, tag))
