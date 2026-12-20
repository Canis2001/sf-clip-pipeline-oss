# 2D finish of one cut (v09):
#   main EXR -> tapered plasma/energy bolts -> explosion plates (HDR knee + full-canvas crimson halo)
#   -> fg ships -> directional anamorphic glare -> AgX/CDL grade -> subtle lens CA -> vignette + film grain -> PNG
import sys, json, os, math, hashlib
import numpy as np, cv2, OpenEXR

ROOT = os.environ.get('FLEET_ROOT', 'D:/ai_tmp/fleet_fable')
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


def over(dst, src):
    dst[..., :3] = src[..., :3] + dst[..., :3] * (1 - np.clip(src[..., 3:4], 0, 1))
    return dst


def rnd(*k):
    h = hashlib.md5(repr(k).encode()).digest()
    return int.from_bytes(h[:4], 'little') / 2**32


def flare_spike(img, x, y, r, col, angle_rad=0.0):
    """Directional cinematic muzzle/impact flash spike (NOT a generic round ball!)."""
    H, W = img.shape[:2]
    R = int(r * 4.5) + 4
    x0, x1, y0, y1 = int(max(0, x - R)), int(min(W, x + R)), int(max(0, y - R)), int(min(H, y + R))
    if x1 <= x0 or y1 <= y0: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx, dy = xx - x, yy - y
    ca, sa = math.cos(angle_rad), math.sin(angle_rad)
    # Hot tight core + elongated horizontal anamorphic streak + faint aligned beam flare
    rx = dx * ca + dy * sa
    ry = -dx * sa + dy * ca
    core = np.exp(-((dx * dx + dy * dy) / max(r * r * 0.42, 0.5)))
    horiz = np.exp(-((dx / max(r * 3.8, 1.0)) ** 2 + (dy / max(r * 0.28, 0.4)) ** 2)) * 0.52
    axis = np.exp(-((rx / max(r * 2.6, 1.0)) ** 2 + (ry / max(r * 0.35, 0.4)) ** 2)) * 0.35
    g = core + horiz + axis
    img[y0:y1, x0:x1, :3] += g[..., None] * np.array(col, np.float32)


def blob(img, x, y, r, col, power=2.0):
    H, W = img.shape[:2]
    R = int(r * 3) + 2
    x0, x1, y0, y1 = int(max(0, x - R)), int(min(W, x + R)), int(max(0, y - R)), int(min(H, y + R))
    if x1 <= x0 or y1 <= y0: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d2 = ((xx - x)**2 + (yy - y)**2) / max(r * r, 0.5)
    g = np.exp(-d2 ** (power / 2))
    img[y0:y1, x0:x1, :3] += g[..., None] * np.array(col, np.float32)


COLS = {
    'gold': ((18.0, 15.5, 11.0), (8.5, 4.2, 0.9)),   # (white-hot core, warm amber sheath)
    'blue': ((12.0, 18.0, 24.0), (2.2, 6.8, 16.0)),
    'white': ((20.0, 20.0, 20.0), (9.0, 9.5, 11.0)),
    'red': ((22.0, 12.0, 10.0), (14.0, 2.2, 0.8)),
    'green': ((14.0, 22.0, 15.0), (2.5, 12.0, 3.5)),
}


def resolve(pt, pf, W, H):
    if isinstance(pt, str):
        n, a = (pt.split(':') + ['c'])[:2]
        if n not in pf: return None
        u, v, z = pf[n][a]
        return (u * W, v * H)
    return (pt[0] * W, pt[1] * H)


def draw_tapered_bolt(dst_rgb, a, e, core_col, sheath_col, half_w_tail, half_w_head, seg_gain=1.0):
    """Draw a tapered plasma/energy bolt polygon: thin white-hot core + soft elongated directional glow."""
    dx, dy = e[0] - a[0], e[1] - a[1]
    L = math.hypot(dx, dy)
    if L < 1.5: return
    nx, ny = -dy / L, dx / L  # unit perpendicular
    H, W = dst_rgb.shape[:2]

    def poly_layer(w_tail, w_head, col, blur_sig=0.0):
        nonlocal dst_rgb
        pts = np.array([
            [a[0] + nx * w_tail, a[1] + ny * w_tail],
            [e[0] + nx * w_head, e[1] + ny * w_head],
            [e[0] - nx * w_head, e[1] - ny * w_head],
            [a[0] - nx * w_tail, a[1] - ny * w_tail],
        ], dtype=np.float32)
        lay = np.zeros((H, W, 3), np.float32)
        cv2.fillConvexPoly(lay, (pts * 16).astype(np.int32), tuple(float(c) * seg_gain for c in col), cv2.LINE_AA, 4)
        if blur_sig > 0:
            # Blur along bounding ROI for speed
            bx0 = int(max(0, pts[:, 0].min() - blur_sig * 3.5 - 4))
            bx1 = int(min(W, pts[:, 0].max() + blur_sig * 3.5 + 4))
            by0 = int(max(0, pts[:, 1].min() - blur_sig * 3.5 - 4))
            by1 = int(min(H, pts[:, 1].max() + blur_sig * 3.5 + 4))
            if bx1 > bx0 and by1 > by0:
                lay[by0:by1, bx0:bx1] = cv2.GaussianBlur(lay[by0:by1, bx0:bx1], (0, 0), blur_sig)
        dst_rgb += lay

    # Outer soft plasma sheath -> warm jacket -> razor-thin white-hot core
    poly_layer(half_w_tail * 2.0, half_w_head * 1.6, sheath_col * 0.34, blur_sig=max(1.6, half_w_head * 1.7))
    poly_layer(half_w_tail * 0.92, half_w_head * 0.78, sheath_col * 0.78, blur_sig=0.65)
    poly_layer(half_w_tail * 0.28, half_w_head * 0.36, core_col * 1.15, blur_sig=0.0)


def draw_beams(img, t, f, pf):
    H, W = img.shape[:2]
    for bi, b in enumerate(cut.get('beams', [])):
        if not (b['t0'] <= t < b['t1']): continue
        p0 = resolve(b['from'], pf, W, H); p1 = resolve(b['to'], pf, W, H)
        if p0 is None or p1 is None: continue
        core_c, sheath_c = COLS[b.get('color', 'gold')]
        g = float(b.get('gain', 1.0))
        core_c = np.array(core_c, np.float32) * g
        sheath_c = np.array(sheath_c, np.float32) * g
        age = t - b['t0']; left = b['t1'] - t
        k = min(1.0, age / 0.07)
        tail = 0.0 if left > 0.12 else 1.0 - left / 0.12
        ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        fl = 0.85 + 0.30 * rnd(CUT, bi, f)

        # Render as continuous tapered plasma beam with 2-3 high-speed traveling energy pulses (NO flat yellow stick!)
        w_base = float(b.get('width', 0.0014)) * W
        a = (p0[0] + (p1[0] - p0[0]) * tail, p0[1] + (p1[1] - p0[1]) * tail)
        e = (p0[0] + (p1[0] - p0[0]) * k, p0[1] + (p1[1] - p0[1]) * k)
        draw_tapered_bolt(img[..., :3], a, e, core_c, sheath_c, w_base * 0.55, w_base * 1.05, seg_gain=fl * 0.65)
        # Bright fast energy packet riding the beam
        pk = ((age * 4.5 + bi * 0.31) % 1.0)
        s0 = max(tail, pk - 0.16)
        s1 = min(k, pk + 0.06)
        if s1 > s0 + 0.01:
            pa = (p0[0] + (p1[0] - p0[0]) * s0, p0[1] + (p1[1] - p0[1]) * s0)
            pe = (p0[0] + (p1[0] - p0[0]) * s1, p0[1] + (p1[1] - p0[1]) * s1)
            draw_tapered_bolt(img[..., :3], pa, pe, core_c * 1.35, sheath_c * 1.15, w_base * 0.35, w_base * 1.25, seg_gain=fl)

        # Brief directional muzzle & impact flash spikes
        mz_env = max(0.32, 1.0 - age / 0.16)
        flare_spike(img, p0[0], p0[1], 0.0046 * W * mz_env, sheath_c * 0.9 * fl + core_c * 0.4, angle_rad=ang)
        if k >= 1.0 and b.get('hit', True) and 0 <= p1[0] < W and 0 <= p1[1] < H:
            imp_r = float(b.get('hit_r', 0.0075)) * W * (0.78 + 0.42 * rnd(CUT, bi, f, 'h'))
            flare_spike(img, p1[0], p1[1], imp_r, np.array([10.5, 6.2, 2.2], np.float32) * fl, angle_rad=ang + math.pi * 0.5)


PLATE_LW = float(T.get('plate_lw', 7.0))
PLATES = {
    'hull': 'D:/ai_tmp/cut05_explosion/exr_hull_v2/cut05_expl_%04d.exr',
    'arc': 'D:/ai_tmp/cut05_explosion/exr_arc/cut05_expl_%04d.exr',
    'v2': 'D:/ai_tmp/cut05_explosion/exr_v2_alpha/cut05_expl_%04d.exr',
    'fg': 'D:/ai_tmp/cut05_explosion/exr_fg_v3_zip/cut05_expl_%04d.exr',
}


def plate(kind, n, lw=None):
    p = PLATES[kind] % n
    if not os.path.exists(p): return None
    a = exr(p)
    k_lw = float(lw if lw is not None else PLATE_LW)
    L = a[..., :3].max(2, keepdims=True)
    a[..., :3] *= 1.0 / (1.0 + L / max(k_lw, 0.5))
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rx = (xx - 0.47 * w) / (0.45 * w)
    ry = (yy - 0.45 * h) / (0.43 * h)
    r = np.sqrt(rx * rx + ry * ry)
    m = np.clip((1.0 - r) / 0.38, 0, 1); m = m * m * (3 - 2 * m)
    a *= m[..., None].astype(np.float32)
    return a


def add_explosion_halo(full_rgb, ox, oy, sub_rgba, gain=0.45, tint=(1.0, 0.28, 0.08)):
    if gain <= 0: return
    H, W = full_rgb.shape[:2]
    sh, sw = sub_rgba.shape[:2]
    lum = np.maximum(sub_rgba[..., :3].max(2) - 0.28, 0.0)
    if float(lum.max()) < 1e-3: return
    dw, dh = max(8, W // 4), max(8, H // 4)
    buf = np.zeros((dh, dw), np.float32)
    x0, y0 = max(0, ox), max(0, oy)
    x1, y1 = min(W, ox + sw), min(H, oy + sh)
    if x1 <= x0 or y1 <= y0: return
    bx0, by0 = int(x0 * dw / W), int(y0 * dh / H)
    bx1, by1 = max(bx0 + 1, int(round(x1 * dw / W))), max(by0 + 1, int(round(y1 * dh / H)))
    bx1, by1 = min(dw, bx1), min(dh, by1)
    src_crop = lum[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
    buf[by0:by1, bx0:bx1] = cv2.resize(src_crop, (bx1 - bx0, by1 - by0), interpolation=cv2.INTER_AREA)
    sig_big = max(4.0, (sw / 4.0) * 0.16)
    sig_mid = max(2.0, (sw / 4.0) * 0.06)
    halo = cv2.GaussianBlur(buf, (0, 0), sigmaX=sig_big, sigmaY=sig_big, borderType=cv2.BORDER_CONSTANT) * 0.72
    halo += cv2.GaussianBlur(buf, (0, 0), sigmaX=sig_mid, sigmaY=sig_mid, borderType=cv2.BORDER_CONSTANT) * 0.45
    halo_full = cv2.resize(halo, (W, H), interpolation=cv2.INTER_LINEAR)
    full_rgb += halo_full[..., None] * (np.array(tint, np.float32) * float(gain))


def draw_fx(img, t, f, pf, kinds):
    H, W = img.shape[:2]
    for xi, x in enumerate(cut.get('fx', [])):
        if x['type'] not in kinds: continue
        at = resolve(x['at'], pf, W, H)
        if at is None: continue
        if x['type'] in ('explosion', 'explosion_fg'):
            n = int(round((t - x['t0']) * FPS * x.get('speed', 1.0))) + x.get('frame0', 1)
            if n < 1 or (t >= x.get('t1', 1e9)): continue
            if 'cycle' in x:
                a_, b_ = x['cycle']; m = (n - 1) % (2 * (b_ - a_)); n = a_ + (m if m <= b_ - a_ else 2 * (b_ - a_) - m)
            n = min(n, 91)
            p = None
            plw = x.get('plate_lw', PLATE_LW)
            for ln in x.get('layers', ['v2'] if x['type'] == 'explosion' else ['fg']):
                q = plate(ln, n, lw=plw)
                if q is None: continue
                q = q * float(x.get('gains', {}).get(ln, 1.0))
                if p is None:
                    p = q
                else:
                    al = np.clip(q[..., 3:4], 0, 1)
                    p = np.concatenate([q[..., :3] + p[..., :3] * (1 - al), q[..., 3:4] + p[..., 3:4] * (1 - al)], 2)
            if p is None: continue
            s = x.get('scale', 1.0)
            if 'scale_keys' in x:
                ks = x['scale_keys']; s = float(np.interp(t, [k[0] for k in ks], [k[1] for k in ks]))
            pw = max(4, int(W * s)); ph = max(4, int(pw * p.shape[0] / p.shape[1]))
            p = cv2.resize(p, (pw, ph), interpolation=cv2.INTER_LINEAR)
            if x.get('flip'): p = p[:, ::-1]
            if x.get('rot'):
                M = cv2.getRotationMatrix2D((0.47 * pw, 0.45 * ph), x['rot'], 1); p = cv2.warpAffine(p, M, (pw, ph))
            ax, ay = x.get('anchor', [0.47, 0.45])
            if x.get('flip'): ax = 1 - ax
            ox, oy = int(at[0] - ax * pw), int(at[1] - ay * ph)
            x0, y0, x1, y1 = max(0, ox), max(0, oy), min(W, ox + pw), min(H, oy + ph)
            if x1 <= x0 or y1 <= y0: continue
            sub = p[y0 - oy:y1 - oy, x0 - ox:x1 - ox] * float(x.get('gain', 1.0))
            fade = 1.0
            if 'fade' in x: fade = float(np.clip((x['fade'][1] - t) / (x['fade'][1] - x['fade'][0]), 0, 1))
            sub = sub * fade
            halo_g = float(x.get('halo_gain', 0.38 if x['type'] == 'explosion' else 0.12))
            if halo_g > 0:
                add_explosion_halo(img[..., :3], ox, oy, p * float(x.get('gain', 1.0)) * fade, gain=halo_g)
            over(img[y0:y1, x0:x1], sub)
        elif x['type'] == 'flash':
            if not (x['t0'] <= t < x['t1']): continue
            k = (t - x['t0']) / (x['t1'] - x['t0'])
            env = math.sin(min(1, k / x.get('rise', 0.5)) * math.pi / 2) if k < x.get('rise', 0.5) else 1 - (k - x.get('rise', 0.5)) / (1 - x.get('rise', 0.5))
            if x.get('hold'): env = min(1, k / x.get('rise', 0.5))
            r = (x['r0'] + (x['r1'] - x['r0']) * k) * W
            c = np.array(x.get('col', [36, 22, 10]), np.float32) * float(x.get('peak', 1.0)) * env
            flare_spike(img, at[0], at[1], r * 0.85, c * 0.8)
            blob(img, at[0], at[1], r * 2.6, c * 0.08 * np.array([1.0, 0.34, 0.14], np.float32), 1.5)
        elif x['type'] == 'sparks':
            if not (x['t0'] <= t < x['t1']): continue
            for i in range(x.get('n', 6)):
                ph_ = rnd(CUT, xi, i); life = 0.25 + 0.3 * rnd(CUT, xi, i, 'l')
                tt = ((t - x['t0']) / life + ph_) % 1.0
                ang = rnd(CUT, xi, i, int((t - x['t0']) / life + ph_)) * 6.283
                rr = x.get('r', 0.03) * W * rnd(CUT, xi, i, 'r', int((t - x['t0']) / life + ph_))
                flare_spike(img, at[0] + math.cos(ang) * rr, at[1] + math.sin(ang) * rr * 0.6,
                            0.0045 * W * (1 - tt) + 1.2, np.array([22, 13, 5], np.float32) * (1 - tt), angle_rad=ang)


def glow(img):
    g = cut.get('glow', T.get('glow', {}))
    thr = float(g.get('thr', 1.35))
    hi = np.maximum(img[..., :3] - thr, 0)
    hi = np.minimum(hi, 50)
    H, W = hi.shape[:2]
    small = cv2.resize(hi, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    acc = np.zeros_like(small)
    for sig, wgt in ((2, 0.48), (6, 0.32), (18, 0.20)):
        acc += cv2.GaussianBlur(small, (0, 0), sig * W / 1280) * wgt
    streak = cv2.GaussianBlur(small, (0, 0), sigmaX=46 * W / 1280, sigmaY=0.75) * float(g.get('streak', 0.22))
    acc = cv2.resize(acc + streak, (W, H), interpolation=cv2.INTER_LINEAR)
    img[..., :3] += acc * float(g.get('gain', 0.72))


def apply_cdl(rgb, cdl):
    slope = np.array(cdl.get('slope', [1.0, 1.0, 1.0]), np.float32)
    offset = np.array(cdl.get('offset', [0.0, 0.0, 0.0]), np.float32)
    power = np.array(cdl.get('power', [1.0, 1.0, 1.0]), np.float32)
    x = np.clip(rgb * slope + offset, 0.0, 1.0)
    return np.power(x, power)


def agx_filmic_tonemap(x):
    lum = (0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2])[..., None]
    hi_w = np.clip((lum - 1.1) / 5.5, 0.0, 0.68)
    x_desat = x * (1.0 - hi_w) + lum * hi_w
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    y = (x_desat * (a * x_desat + b)) / (x_desat * (c * x_desat + d) + e)
    return np.clip(y, 0.0, 1.0)


def chromatic_aberration(y, amount=0.0014):
    if amount <= 0: return y
    H, W = y.shape[:2]
    out = y.copy()
    for ch, sc in ((0, 1.0 + amount), (2, 1.0 - amount)):
        tx = (1.0 - sc) * W * 0.5
        ty = (1.0 - sc) * H * 0.5
        M = np.array([[sc, 0, tx], [0, sc, ty]], np.float32)
        out[..., ch] = cv2.warpAffine(y[..., ch], M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return out


def grade(img, t):
    cm = T.get('color_management', {})
    e = float(cut.get('exposure', T.get('exposure', 0.92)))
    if cut.get('dim'):
        e *= float(np.interp(t, [k[0] for k in cut['dim']], [k[1] for k in cut['dim']]))
    x = np.maximum(img[..., :3] * e, 0.0)
    if cm.get('tonemap', 'agx') == 'agx':
        y = agx_filmic_tonemap(x)
    else:
        k = 0.75
        y = np.clip(np.where(x <= k, x, k + (1 - k) * np.tanh((x - k) / (1 - k))), 0, 1)

    y = np.where(y <= 0.0031308, 12.92 * y, 1.055 * np.power(y, 1 / 2.4) - 0.055)
    g_cdl = cm.get('cdl')
    if g_cdl:
        y = apply_cdl(y, g_cdl)
    c_cdl = cut.get('cdl')
    if c_cdl:
        y = apply_cdl(y, c_cdl)

    sat = float(cut.get('sat', cm.get('sat', T.get('sat', 0.95))))
    if abs(sat - 1.0) > 1e-3:
        l = (0.2126 * y[..., 0] + 0.7152 * y[..., 1] + 0.0722 * y[..., 2])[..., None]
        y = np.clip(l + (y - l) * sat, 0, 1)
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
    M = np.array([[1.025, 0, dx - 0.0125 * W], [0, 1.025, dy - 0.0125 * H]], np.float32)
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
        y = cv2.resize(src[y0:y0 + ch], (OW, OH), interpolation=cv2.INTER_AREA).astype(np.float32)[..., ::-1] / 255.0
        p_cdl = cut.get('plate_cdl', {'slope': [0.95, 0.95, 1.01], 'offset': [0.0, 0.002, 0.006], 'power': [1.10, 1.08, 1.04]})
        y = apply_cdl(y, p_cdl)
        cv2.imwrite('%s/f_%04d.png' % (OUT, f), (np.clip(y, 0, 1)[..., ::-1] * 255 + 0.5).astype(np.uint8))
        continue
    img = exr('%s/main_%04d.exr' % (SRC, f))
    img = np.ascontiguousarray(img)
    draw_beams(img, t, f, pf)
    draw_fx(img, t, f, pf, ('flash', 'sparks'))
    glow(img)
    draw_fx(img, t, f, pf, ('explosion',))
    draw_fx(img, t, f, pf, ('explosion_fg',))
    fgp = '%s/fg_%04d.exr' % (SRC, f)
    if os.path.exists(fgp):
        over(img, exr(fgp))
    y = grade(img, t)
    y = chromatic_aberration(y, float(T.get('color_management', {}).get('aberration', 0.0014)))
    y = shake(y, t, f)
    hh, ww = y.shape[:2]
    if 'VIG' not in globals() or globals()['VIG'].shape[:2] != (hh, ww):
        gy, gx = np.mgrid[0:hh, 0:ww].astype(np.float32)
        globals()['VIG'] = (1 - 0.30 * (((gx / ww - 0.5) * 2) ** 2 + ((gy / hh - 0.5) * 2) ** 2) ** 1.2)[..., None].clip(0.50, 1)
    y = y * VIG
    rs = np.random.RandomState(int(rnd(CUT, f) * 1e9))
    y = np.clip(y + rs.normal(0, float(T.get('grain', 0.011)), (hh, ww, 1)).astype(np.float32), 0, 1)
    if (y.shape[1], y.shape[0]) != (OW, OH):
        y = cv2.resize(y, (OW, OH), interpolation=cv2.INTER_AREA)
    cv2.imwrite('%s/f_%04d.png' % (OUT, f), (y[..., ::-1] * 255 + 0.5).astype(np.uint8))
print('POST v09', CUT, len(frames))
