# 2D finish of one cut: main EXR -> beams -> explosion plates -> fg ships -> glow -> grade -> PNG
# python post.py <cut_id> [--frames a,b] [--src dir] [--out dir]
import sys, json, os, math, hashlib
import numpy as np, cv2, OpenEXR

ROOT = 'D:/ai_tmp/fleet_fable'
argv = sys.argv[1:]
CUT = argv[0]
T = json.load(open(ROOT + '/scene_table.json', encoding='utf-8'))
cut = [c for c in T['cuts'] if c['id'] == CUT][0]
FPS = T['fps']
SRC = ROOT + '/work/' + CUT
OUT = ROOT + '/out/' + CUT
if '--src' in argv: SRC = argv[argv.index('--src') + 1]
if '--out' in argv: OUT = argv[argv.index('--out') + 1]
os.makedirs(OUT, exist_ok=True)
N = int(round((cut['t1'] - cut['t0']) * FPS))
frames = list(range(N))
if '--frames' in argv: frames = [int(x) for x in argv[argv.index('--frames') + 1].split(',')]
OW, OH = T.get('out_res', T['res'])


def exr(p):
    a = OpenEXR.File(p).parts[0].channels
    if 'RGBA' in a: return a['RGBA'].pixels.astype(np.float32)
    if 'RGB' in a:
        rgb = a['RGB'].pixels.astype(np.float32)
        al = a['A'].pixels.astype(np.float32)[..., None] if 'A' in a else np.ones(rgb.shape[:2] + (1,), np.float32)
        return np.concatenate([rgb, al], 2)
    return np.stack([a[c].pixels.astype(np.float32) for c in 'RGBA'], 2)


def over(dst, src):  # premultiplied RGBA over RGB(A)
    dst[..., :3] = src[..., :3] + dst[..., :3] * (1 - np.clip(src[..., 3:4], 0, 1))
    return dst


def rnd(*k):
    h = hashlib.md5(repr(k).encode()).digest()
    return int.from_bytes(h[:4], 'little') / 2**32


def blob(img, x, y, r, col, power=2.0):
    """additive gaussian-ish flare at pixel x,y radius r"""
    H, W = img.shape[:2]
    R = int(r * 3) + 2
    x0, x1, y0, y1 = int(max(0, x - R)), int(min(W, x + R)), int(max(0, y - R)), int(min(H, y + R))
    if x1 <= x0 or y1 <= y0: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d2 = ((xx - x)**2 + (yy - y)**2) / (r * r)
    g = np.exp(-d2 ** (power / 2))
    img[y0:y1, x0:x1, :3] += g[..., None] * np.array(col, np.float32)


COLS = {'gold': (9.0, 5.5, 1.3), 'blue': (4.0, 12.0, 24.0), 'white': (20, 20, 20), 'red': (24, 5, 2), 'green': (5, 22, 6)}


def resolve(pt, pf, W, H):
    if isinstance(pt, str):
        n, a = (pt.split(':') + ['c'])[:2]
        if n not in pf: return None
        u, v, z = pf[n][a]
        return (u * W, v * H)
    return (pt[0] * W, pt[1] * H)


def draw_beams(img, t, f, pf):
    H, W = img.shape[:2]
    for bi, b in enumerate(cut.get('beams', [])):
        if not (b['t0'] <= t < b['t1']): continue
        p0 = resolve(b['from'], pf, W, H); p1 = resolve(b['to'], pf, W, H)
        if p0 is None or p1 is None: continue
        col = np.array(COLS[b.get('color', 'gold')], np.float32) * b.get('gain', 1.0)
        age = t - b['t0']; left = b['t1'] - t
        k = min(1.0, age / 0.08)                     # head travels out
        tail = 0.0 if left > 0.1 else 1 - left / 0.1  # tail catches up at the end
        a = (p0[0] + (p1[0] - p0[0]) * tail, p0[1] + (p1[1] - p0[1]) * tail)
        e = (p0[0] + (p1[0] - p0[0]) * k, p0[1] + (p1[1] - p0[1]) * k)
        fl = 0.8 + 0.4 * rnd(CUT, bi, f)
        wpx = max(1, int(round(b.get('width', 0.0022) * W)))
        lay = np.zeros((H, W, 3), np.float32)
        cv2.line(lay, (int(a[0] * 16), int(a[1] * 16)), (int(e[0] * 16), int(e[1] * 16)), tuple(float(c) for c in col * fl), wpx, cv2.LINE_AA, 4)
        # dashed pulse along the beam (reference beams look beaded)
        img[..., :3] += lay
        blob(img, p0[0], p0[1], 0.004 * W, col * 1.2 * fl)                 # muzzle
        if k >= 1 and b.get('hit', True) and 0 <= p1[0] < W and 0 <= p1[1] < H:
            blob(img, p1[0], p1[1], b.get('hit_r', 0.012) * W * (0.8 + 0.5 * rnd(CUT, bi, f, 'h')), np.array([12, 8, 4], np.float32) * fl)


_plate_cache = {}
PLATES = {'v2': 'D:/ai_tmp/cut05_explosion/exr_v2/cut05_expl_%04d.exr', 'fg': 'D:/ai_tmp/cut05_explosion/exr_fg/cut05_expl_%04d.exr'}


def plate(kind, n):
    p = PLATES[kind] % n
    if not os.path.exists(p): return None
    return exr(p)


def draw_fx(img, t, f, pf, kinds):
    H, W = img.shape[:2]
    for xi, x in enumerate(cut.get('fx', [])):
        if x['type'] not in kinds: continue
        at = resolve(x['at'], pf, W, H)
        if at is None: continue
        if x['type'] in ('explosion', 'explosion_fg'):
            n = int(round((t - x['t0']) * FPS * x.get('speed', 1.0))) + x.get('frame0', 1)
            if n < 1 or (t >= x.get('t1', 1e9)): continue
            n = min(n, 91)
            p = plate('v2' if x['type'] == 'explosion' else 'fg', n)
            if p is None: continue
            s = x.get('scale', 1.0)
            if 'scale_keys' in x:
                ks = x['scale_keys']; s = float(np.interp(t, [k[0] for k in ks], [k[1] for k in ks]))
            pw = int(W * s); ph = int(pw * p.shape[0] / p.shape[1])
            p = cv2.resize(p, (pw, ph), interpolation=cv2.INTER_LINEAR)
            if x.get('flip'): p = p[:, ::-1]
            if x.get('rot'):
                M = cv2.getRotationMatrix2D((0.47 * pw, 0.45 * ph), x['rot'], 1); p = cv2.warpAffine(p, M, (pw, ph))
            ax, ay = x.get('anchor', [0.47, 0.45])
            if x.get('flip'): ax = 1 - ax
            ox, oy = int(at[0] - ax * pw), int(at[1] - ay * ph)
            x0, y0, x1, y1 = max(0, ox), max(0, oy), min(W, ox + pw), min(H, oy + ph)
            if x1 <= x0 or y1 <= y0: continue
            sub = p[y0 - oy:y1 - oy, x0 - ox:x1 - ox] * x.get('gain', 1.0)
            fade = 1.0
            if 'fade' in x: fade = float(np.clip((x['fade'][1] - t) / (x['fade'][1] - x['fade'][0]), 0, 1))
            over(img[y0:y1, x0:x1], sub * fade)
        elif x['type'] == 'flash':
            if not (x['t0'] <= t < x['t1']): continue
            k = (t - x['t0']) / (x['t1'] - x['t0'])
            env = math.sin(min(1, k / x.get('rise', 0.5)) * math.pi / 2) if k < x.get('rise', 0.5) else 1 - (k - x.get('rise', 0.5)) / (1 - x.get('rise', 0.5))
            if x.get('hold'): env = min(1, k / x.get('rise', 0.5))
            r = (x['r0'] + (x['r1'] - x['r0']) * k) * W
            c = np.array(x.get('col', [40, 30, 20]), np.float32) * x.get('peak', 1.0) * env
            blob(img, at[0], at[1], r, c, 2.0)
            blob(img, at[0], at[1], r * 2.6, c * 0.06 * np.array([1, 0.45, 0.3], np.float32), 1.6)   # red halo
        elif x['type'] == 'sparks':
            if not (x['t0'] <= t < x['t1']): continue
            for i in range(x.get('n', 6)):
                ph_ = rnd(CUT, xi, i); life = 0.25 + 0.3 * rnd(CUT, xi, i, 'l')
                tt = ((t - x['t0']) / life + ph_) % 1.0
                ang = rnd(CUT, xi, i, int((t - x['t0']) / life + ph_)) * 6.283
                rr = x.get('r', 0.03) * W * rnd(CUT, xi, i, 'r', int((t - x['t0']) / life + ph_))
                blob(img, at[0] + math.cos(ang) * rr, at[1] + math.sin(ang) * rr * 0.6, 0.006 * W * (1 - tt) + 1, np.array([26, 18, 9], np.float32) * (1 - tt))


def glow(img):
    g = cut.get('glow', T.get('glow', {}))
    thr = g.get('thr', 1.0)
    hi = np.maximum(img[..., :3] - thr, 0)
    hi = np.minimum(hi, 60)
    H, W = hi.shape[:2]
    small = cv2.resize(hi, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    acc = np.zeros_like(small)
    for sig, wgt in ((2, 0.5), (6, 0.3), (18, 0.2)):
        acc += cv2.GaussianBlur(small, (0, 0), sig * W / 1280) * wgt
    streak = cv2.GaussianBlur(small, (0, 0), sigmaX=40 * W / 1280, sigmaY=0.8) * g.get('streak', 0.25)
    acc = cv2.resize(acc + streak, (W, H), interpolation=cv2.INTER_LINEAR)
    img[..., :3] += acc * g.get('gain', 0.9)


def grade(img, t):
    e = cut.get('exposure', T.get('exposure', 1.0))
    if cut.get('dim'): e *= float(np.interp(t, [k[0] for k in cut['dim']], [k[1] for k in cut['dim']]))
    x = np.maximum(img[..., :3] * e, 0)
    wp = 6.0
    y = x * (1 + x / (wp * wp)) / (1 + x)
    y = np.clip(y, 0, 1)
    lift = cut.get('lift', 0.0)
    y = np.where(y <= 0.0031308, 12.92 * y, 1.055 * np.power(y, 1 / 2.4) - 0.055)
    sat = cut.get('sat', T.get('sat', 1.0))
    if sat != 1.0:
        l = y.mean(2, keepdims=True); y = np.clip(l + (y - l) * sat, 0, 1)
    return y


def shake(y, t, f):
    sh = cut.get('shake')
    if not sh: return y
    amp = float(np.interp(t, [k[0] for k in sh], [k[1] for k in sh]))
    if amp <= 0: return y
    H, W = y.shape[:2]
    def n(seed):
        return sum(math.sin(t * w * 6.283 + rnd(CUT, seed, w) * 6.283) / (1 + i) for i, w in enumerate((2.3, 5.1, 9.7, 14.3)))
    dx, dy = n('x') * amp * W / 1280, n('y') * amp * W / 1280
    M = np.array([[1.03, 0, dx - 0.015 * W], [0, 1.03, dy - 0.015 * H]], np.float32)
    return cv2.warpAffine(y, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


proj = {}
if os.path.exists(SRC + '/proj.json'): proj = json.load(open(SRC + '/proj.json'))
PL = cut.get('plate')
for f in frames:
    t = cut['t0'] + f / FPS
    pf = proj.get(str(f), {})
    if PL:
        src = cv2.imread(PL['pattern'] % (PL.get('first', 1) + f))
        h, w = src.shape[:2]; ch = int(w * OH / OW); y0 = int((h - ch) * PL.get('vcenter', 0.5))
        y = cv2.resize(src[y0:y0 + ch], (OW, OH), interpolation=cv2.INTER_AREA)
        cv2.imwrite('%s/f_%04d.png' % (OUT, f), y); continue
    img = exr('%s/main_%04d.exr' % (SRC, f))
    img = np.ascontiguousarray(img)
    draw_beams(img, t, f, pf)
    draw_fx(img, t, f, pf, ('flash', 'sparks', 'explosion'))
    draw_fx(img, t, f, pf, ('explosion_fg',))
    fgp = '%s/fg_%04d.exr' % (SRC, f)
    if os.path.exists(fgp):
        over(img, exr(fgp))
    glow(img)
    y = grade(img, t)
    y = shake(y, t, f)
    if (y.shape[1], y.shape[0]) != (OW, OH):
        y = cv2.resize(y, (OW, OH), interpolation=cv2.INTER_AREA)
    cv2.imwrite('%s/f_%04d.png' % (OUT, f), (y[..., ::-1] * 255 + 0.5).astype(np.uint8))
print('POST', CUT, len(frames))
