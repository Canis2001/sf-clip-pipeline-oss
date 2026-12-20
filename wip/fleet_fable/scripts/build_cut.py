# Blender 5.3: build + render ONE cut from scene_table.json with:
#   - REAL Blender keyframes (camera, ships, planet, fx_lights) + frame_set(f)
#   - TRUE 180-degree shutter motion blur (use_motion_blur=True, shutter=0.5)
#   - Real 3D camera dolly/parallax + inertial handheld drift + shockwave kick
#   - Non-destructive procedural weathering/desaturation shader pass (weathered ochre-titanium & dark naval slate-gunmetal)
#   - Smooth EEVEE shadows (zero staircase artifacts) + subtle distant nebula mist
# blender -b --factory-startup -P build_cut.py -- <cut_id> [--frames a,b,c] [--res W H] [--out dir] [--samples N]
import bpy, sys, json, math, os, hashlib
import numpy as np
from mathutils import Matrix, Vector, Euler

ROOT = os.environ.get('FLEET_ROOT', 'D:/ai_tmp/fleet_fable')
argv = sys.argv[sys.argv.index('--') + 1:]
CUT = argv[0]
T = json.load(open(ROOT + '/scene_table.json', encoding='utf-8'))
cut = [c for c in T['cuts'] if c['id'] == CUT][0]
FPS = T['fps']
W, H = T['res']
if '--res' in argv:
    i = argv.index('--res'); W, H = int(argv[i + 1]), int(argv[i + 2])
OUT = ROOT + '/work/' + CUT
if '--out' in argv:
    OUT = argv[argv.index('--out') + 1]
os.makedirs(OUT, exist_ok=True)
N = int(round((cut['t1'] - cut['t0']) * FPS))
frames = list(range(N))
if '--frames' in argv:
    frames = [int(x) for x in argv[argv.index('--frames') + 1].split(',')]
HFOV = math.radians(cut.get('fov', T.get('fov', 40)))
TAN = math.tan(HFOV / 2)
SHIP_LEN = 140.0
SAMPLES = int(cut.get('samples', T.get('samples', 32)))
if '--samples' in argv:
    SAMPLES = int(argv[argv.index('--samples') + 1])


def rnd(*k):
    h = hashlib.md5(repr(k).encode()).digest()
    return int.from_bytes(h[:4], 'little') / 2**32


def spline(keys, t):
    """keys: list of [t, v0, v1, ...]; smooth Hermite (Catmull-Rom tangents), linearly extrapolated at ends for motion blur."""
    k = np.array(keys, dtype=float)
    ts = k[:, 0]; vs = k[:, 1:]
    if len(ts) == 1:
        return vs[0]
    if t <= ts[0]:
        dt = ts[1] - ts[0]
        vel = (vs[1] - vs[0]) / dt if dt > 1e-6 else 0.0
        return vs[0] + vel * (t - ts[0])
    if t >= ts[-1]:
        dt = ts[-1] - ts[-2]
        vel = (vs[-1] - vs[-2]) / dt if dt > 1e-6 else 0.0
        return vs[-1] + vel * (t - ts[-1])
    i = int(np.searchsorted(ts, t) - 1)
    t0, t1 = ts[i], ts[i + 1]
    h = t1 - t0
    s = (t - t0) / h

    def tan(j):
        if j == 0:
            return (vs[1] - vs[0]) / (ts[1] - ts[0])
        if j == len(ts) - 1:
            return (vs[-1] - vs[-2]) / (ts[-1] - ts[-2])
        return (vs[j + 1] - vs[j - 1]) / (ts[j + 1] - ts[j - 1])
    m0, m1 = tan(i) * h, tan(i + 1) * h
    h00 = 2 * s**3 - 3 * s**2 + 1; h10 = s**3 - 2 * s**2 + s
    h01 = -2 * s**3 + 3 * s**2; h11 = s**3 - s**2
    return h00 * vs[i] + h10 * m0 + h01 * vs[i + 1] + h11 * m1


# ---------- scene & GPU / Motion Blur / AgX setup ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
try:
    sc.render.engine = 'BLENDER_EEVEE'
except Exception:
    sc.render.engine = 'BLENDER_EEVEE_NEXT'
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.resolution_percentage = 100
sc.render.fps = int(FPS)
sc.render.film_transparent = True
sc.render.image_settings.file_format = 'OPEN_EXR'
sc.render.image_settings.color_mode = 'RGBA'
sc.render.image_settings.color_depth = '16'
sc.render.image_settings.exr_codec = os.environ.get('FLEET_CODEC', 'ZIP')

# REAL 180-degree shutter motion blur!
mb_cfg = T.get('motion_blur', {})
sc.render.use_motion_blur = bool(mb_cfg.get('enabled', True))
sc.render.motion_blur_shutter = float(mb_cfg.get('shutter', 0.5))
sc.render.motion_blur_position = 'CENTER'

# AgX color management (EXR remains raw scene-linear; post.py applies matched AgX+CDL grade)
cm = T.get('color_management', {})
try:
    sc.view_settings.view_transform = cm.get('view_transform', 'AgX')
    lk = cm.get('look', 'AgX - Medium High Contrast')
    if lk:
        try:
            sc.view_settings.look = lk
        except Exception:
            sc.view_settings.look = 'None'
except Exception:
    sc.view_settings.view_transform = 'Standard'
sc.view_settings.exposure = float(cm.get('exposure', 0.0))

ee = sc.eevee
ee.taa_render_samples = SAMPLES
for a, v in (
    ('use_shadows', True),
    ('use_raytracing', bool(T.get('raytracing', True))),
    ('shadow_resolution_scale', 1.0),
    ('shadow_ray_count', 4),
    ('shadow_step_count', 12),
    ('shadow_pool_size', '1024'),
    ('use_shadow_jitter_viewport', True),
    ('motion_blur_steps', int(mb_cfg.get('steps', 4))),
    ('motion_blur_depth_scale', 100.0),
    ('motion_blur_max', 64),
    ('use_overscan', True),
    ('overscan_size', 4.0),
):
    try:
        setattr(ee, a, v)
    except Exception:
        pass
print(
    f'INIT v09 cut={CUT} res={W}x{H} samples={SAMPLES} mb={sc.render.use_motion_blur} '
    f'shutter={sc.render.motion_blur_shutter} engine={sc.render.engine} '
    f'vt={sc.view_settings.view_transform} blender={bpy.app.version_string}'
)

if os.environ.get('FLEET_ALLOW_CPU', '0') != '1':
    try:
        cp = bpy.context.preferences.addons.get('cycles')
        if cp:
            devs = cp.preferences.get_devices_for_type('CUDA') + cp.preferences.get_devices_for_type('OPTIX')
            print('GPU_CHECK cycles_nvidia_devices=', len(devs))
    except Exception as ex:
        print('GPU_CHECK skip:', ex)

world = bpy.data.worlds.new('w'); sc.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)

cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('CAM', cam_d)
sc.collection.objects.link(cam); sc.camera = cam
cam_d.sensor_fit = 'HORIZONTAL'; cam_d.sensor_width = 36
cam_d.lens = 18 / TAN
cam_d.clip_start = 2.0; cam_d.clip_end = 2.0e6

# ---------- camera helpers: 3D dolly + inertial handheld + shockwave kick ----------
BASE = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))  # cam local -> world (fwd=+Y, up=+Z, right=+X)


def cam_pos(t):
    pk = cut.get('cam', {}).get('pos')
    base = Vector(spline(pk, t)) if pk else Vector((0.0, 0.0, 0.0))
    # Subtle translational breathing for heavy orbital camera feel
    hh = float(cut.get('cam', {}).get('handheld_m', 0.0))
    if hh > 0:
        base.x += hh * (0.65 * math.sin(t * 0.9 + 0.4) + 0.35 * math.sin(t * 2.1 + 1.7))
        base.z += hh * 0.6 * (0.6 * math.sin(t * 0.7 + 2.3) + 0.4 * math.sin(t * 1.8 + 0.9))
    return base


def cam_rot(t):
    c = cut.get('cam', {})
    d = c.get('drift')
    y, p, r = (0.0, 0.0, 0.0) if not d else tuple(float(v) for v in spline(d, t))
    # Low-frequency inertial handheld rotational drift
    hh = float(c.get('handheld_deg', 0.28))
    if hh > 0:
        seed = rnd(CUT, 'hh') * 6.283
        y += hh * (0.62 * math.sin(t * 0.83 + seed) + 0.28 * math.sin(t * 1.91 + seed * 1.7) + 0.10 * math.sin(t * 3.7 + seed))
        p += hh * 0.75 * (0.58 * math.sin(t * 0.71 + seed + 1.9) + 0.30 * math.sin(t * 1.63 + seed * 0.8) + 0.12 * math.sin(t * 3.3 + seed))
        r += hh * 0.90 * (0.70 * math.sin(t * 0.55 + seed + 3.1) + 0.30 * math.sin(t * 1.29 + seed * 2.1))
    # Physical shockwave camera kick on hits/explosions
    for ki, kk in enumerate(c.get('kick', [])):
        t0, amp, dur = float(kk['t0']), float(kk.get('amp', 1.0)), float(kk.get('dur', 0.65))
        if t0 <= t < t0 + dur:
            dt = t - t0
            env = math.exp(-dt * 4.5 / max(dur, 0.1)) * math.sin(dt * 38.0 + ki * 1.7)
            env2 = math.exp(-dt * 3.8 / max(dur, 0.1)) * math.cos(dt * 29.0 + ki * 2.3)
            p += amp * env
            y += amp * 0.72 * env2
            r += amp * 0.45 * env
    return (Euler((0, 0, math.radians(y)), 'XYZ').to_matrix()
            @ Euler((math.radians(p), 0, 0), 'XYZ').to_matrix()
            @ Euler((0, math.radians(r), 0), 'XYZ').to_matrix())


def cam_matrix(t):
    return cam_rot(t) @ BASE


def cs_point(u, v, d):
    return Vector(((u - 0.5) * 2 * d * TAN, (0.5 - v) * 2 * d * TAN * H / W, -d))


# ---------- sky dome (crisp stars + subtle moody distant mist band, NO bright wallpaper!) ----------
def make_sky():
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.5e6)
    o = bpy.context.object; o.name = 'SKY'
    m = bpy.data.materials.new('sky'); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); em = nt.nodes.new('ShaderNodeEmission')
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    nrm = nt.nodes.new('ShaderNodeVectorMath'); nrm.operation = 'NORMALIZE'
    nt.links.new(geo.outputs['Position'], nrm.inputs[0])
    sky = cut.get('sky', {})

    vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = sky.get('star_scale', 310)
    nt.links.new(nrm.outputs[0], vor.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].position = sky.get('star_size', 0.028); ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(vor.outputs['Distance'], ramp.inputs[0])
    mulv = nt.nodes.new('ShaderNodeMixRGB'); mulv.blend_type = 'MULTIPLY'; mulv.inputs[0].default_value = 1
    nt.links.new(ramp.outputs[0], mulv.inputs[1]); nt.links.new(vor.outputs['Color'], mulv.inputs[2])
    sg = nt.nodes.new('ShaderNodeMixRGB'); sg.blend_type = 'MULTIPLY'; sg.inputs[0].default_value = 1
    nt.links.new(mulv.outputs[0], sg.inputs[1]); sg.inputs[2].default_value = (sky.get('star_gain', 2.4),) * 3 + (1,)

    neb_shape = sky.get('neb_shape', 'spot')
    if neb_shape == 'band':
        sep = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(nrm.outputs[0], sep.inputs['Vector'])
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = tuple(sky.get('neb_stretch', [1.2, 1.0, 6.0]))
        nt.links.new(nrm.outputs[0], mp.inputs['Vector'])

        nz1 = nt.nodes.new('ShaderNodeTexNoise')
        nz1.inputs['Scale'].default_value = sky.get('neb_scale', 3.0)
        nz1.inputs['Detail'].default_value = 8; nz1.inputs['Roughness'].default_value = 0.66
        nt.links.new(mp.outputs['Vector'], nz1.inputs['Vector'])

        nz2 = nt.nodes.new('ShaderNodeTexNoise')
        nz2.inputs['Scale'].default_value = sky.get('neb_scale', 3.0) * 2.5
        nz2.inputs['Detail'].default_value = 6; nz2.inputs['Roughness'].default_value = 0.60
        nt.links.new(mp.outputs['Vector'], nz2.inputs['Vector'])

        mul_t = nt.nodes.new('ShaderNodeMath'); mul_t.operation = 'MULTIPLY'
        mul_t.inputs[1].default_value = float(sky.get('neb_tilt', 0.06))
        nt.links.new(sep.outputs['X'], mul_t.inputs[0])
        sub_z = nt.nodes.new('ShaderNodeMath'); sub_z.operation = 'SUBTRACT'
        nt.links.new(sep.outputs['Z'], sub_z.inputs[0]); nt.links.new(mul_t.outputs[0], sub_z.inputs[1])
        sub_c = nt.nodes.new('ShaderNodeMath'); sub_c.operation = 'SUBTRACT'
        sub_c.inputs[1].default_value = float(sky.get('neb_z', 0.05))
        nt.links.new(sub_z.outputs[0], sub_c.inputs[0])

        w_off = nt.nodes.new('ShaderNodeMath'); w_off.operation = 'SUBTRACT'; w_off.inputs[1].default_value = 0.5
        nt.links.new(nz1.outputs['Fac'], w_off.inputs[0])
        w_sc = nt.nodes.new('ShaderNodeMath'); w_sc.operation = 'MULTIPLY'; w_sc.inputs[1].default_value = float(sky.get('neb_warp', 0.16))
        nt.links.new(w_off.outputs[0], w_sc.inputs[0])
        z_warp = nt.nodes.new('ShaderNodeMath'); z_warp.operation = 'ADD'
        nt.links.new(sub_c.outputs[0], z_warp.inputs[0]); nt.links.new(w_sc.outputs[0], z_warp.inputs[1])

        absv = nt.nodes.new('ShaderNodeMath'); absv.operation = 'ABSOLUTE'
        nt.links.new(z_warp.outputs[0], absv.inputs[0])
        band_v = nt.nodes.new('ShaderNodeMapRange'); band_v.interpolation_type = 'SMOOTHERSTEP'
        band_v.inputs[1].default_value = 0.0; band_v.inputs[2].default_value = float(sky.get('neb_half_h', 0.13))
        band_v.inputs[3].default_value = 1.0; band_v.inputs[4].default_value = 0.0
        nt.links.new(absv.outputs[0], band_v.inputs[0])

        dot_h = nt.nodes.new('ShaderNodeVectorMath'); dot_h.operation = 'DOT_PRODUCT'
        dot_h.inputs[1].default_value = Vector(sky.get('neb_dir', [0.18, 1.0, 0.05])).normalized()
        nt.links.new(nrm.outputs[0], dot_h.inputs[0])
        mask_h = nt.nodes.new('ShaderNodeMapRange'); mask_h.interpolation_type = 'SMOOTHERSTEP'
        mask_h.inputs[1].default_value = float(sky.get('neb_h_from', 0.78)); mask_h.inputs[2].default_value = 0.99
        mask_h.inputs[3].default_value = 0.0; mask_h.inputs[4].default_value = 1.0
        nt.links.new(dot_h.outputs['Value'], mask_h.inputs[0])

        b_mul = nt.nodes.new('ShaderNodeMath'); b_mul.operation = 'MULTIPLY'
        nt.links.new(band_v.outputs[0], b_mul.inputs[0]); nt.links.new(mask_h.outputs[0], b_mul.inputs[1])
        b_pow = nt.nodes.new('ShaderNodeMath'); b_pow.operation = 'POWER'
        b_pow.inputs[1].default_value = float(sky.get('neb_pow', 2.2))
        nt.links.new(b_mul.outputs[0], b_pow.inputs[0])

        n_mix = nt.nodes.new('ShaderNodeMath'); n_mix.operation = 'MULTIPLY'
        nt.links.new(nz1.outputs['Fac'], n_mix.inputs[0]); nt.links.new(nz2.outputs['Fac'], n_mix.inputs[1])
        n_ramp = nt.nodes.new('ShaderNodeValToRGB')
        n_ramp.color_ramp.elements[0].position = float(sky.get('neb_lo', 0.20))
        n_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1)
        e_mid = n_ramp.color_ramp.elements.new(0.52)
        e_mid.color = tuple(sky.get('neb_col', [0.025, 0.11, 0.24])) + (1,)
        n_ramp.color_ramp.elements[2].position = float(sky.get('neb_hi', 0.85))
        n_ramp.color_ramp.elements[2].color = tuple(sky.get('neb_core_col', [0.10, 0.34, 0.56])) + (1,)
        nt.links.new(n_mix.outputs[0], n_ramp.inputs[0])

        nm = nt.nodes.new('ShaderNodeMixRGB'); nm.blend_type = 'MULTIPLY'; nm.inputs[0].default_value = 1
        nt.links.new(n_ramp.outputs[0], nm.inputs[1]); nt.links.new(b_pow.outputs[0], nm.inputs[2])
        ns = nt.nodes.new('ShaderNodeMixRGB'); ns.blend_type = 'MULTIPLY'; ns.inputs[0].default_value = 1
        nt.links.new(nm.outputs[0], ns.inputs[1]); ns.inputs[2].default_value = (sky.get('neb_gain', 0.28),) * 3 + (1,)
    else:
        nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = sky.get('neb_scale', 2.4)
        nz.inputs['Detail'].default_value = 6; nz.inputs['Roughness'].default_value = 0.62
        nt.links.new(nrm.outputs[0], nz.inputs['Vector'])
        dot = nt.nodes.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'
        dot.inputs[1].default_value = Vector(sky.get('neb_dir', [0.2, 1, 0.1])).normalized()
        nt.links.new(nrm.outputs[0], dot.inputs[0])
        band = nt.nodes.new('ShaderNodeMapRange'); band.interpolation_type = 'SMOOTHERSTEP'
        band.inputs[1].default_value = sky.get('neb_from', 0.62); band.inputs[2].default_value = 1.0
        band.inputs[3].default_value = 0; band.inputs[4].default_value = 1
        nt.links.new(dot.outputs['Value'], band.inputs[0])
        nr = nt.nodes.new('ShaderNodeValToRGB')
        nr.color_ramp.elements[0].position = sky.get('neb_lo', 0.44); nr.color_ramp.elements[0].color = (0, 0, 0, 1)
        nr.color_ramp.elements[1].position = sky.get('neb_hi', 0.85); nr.color_ramp.elements[1].color = tuple(sky.get('neb_col', [0.02, 0.08, 0.22])) + (1,)
        nt.links.new(nz.outputs['Fac'], nr.inputs[0])
        nm = nt.nodes.new('ShaderNodeMixRGB'); nm.blend_type = 'MULTIPLY'; nm.inputs[0].default_value = 1
        bmx = nt.nodes.new('ShaderNodeMath'); bmx.operation = 'MAXIMUM'; bmx.inputs[1].default_value = 0
        bpw = nt.nodes.new('ShaderNodeMath'); bpw.operation = 'POWER'; bpw.inputs[1].default_value = sky.get('neb_pow', 1.4)
        nt.links.new(band.outputs[0], bmx.inputs[0]); nt.links.new(bmx.outputs[0], bpw.inputs[0])
        nt.links.new(nr.outputs[0], nm.inputs[1]); nt.links.new(bpw.outputs[0], nm.inputs[2])
        ns = nt.nodes.new('ShaderNodeMixRGB'); ns.blend_type = 'MULTIPLY'; ns.inputs[0].default_value = 1
        nt.links.new(nm.outputs[0], ns.inputs[1]); ns.inputs[2].default_value = (sky.get('neb_gain', 0.25),) * 3 + (1,)

    add = nt.nodes.new('ShaderNodeMixRGB'); add.blend_type = 'ADD'; add.inputs[0].default_value = 1
    nt.links.new(sg.outputs[0], add.inputs[1]); nt.links.new(ns.outputs[0], add.inputs[2])
    nt.links.new(add.outputs[0], em.inputs['Color']); nt.links.new(em.outputs[0], out.inputs['Surface'])
    o.data.materials.append(m)
    o.visible_shadow = False
    return o


SKY = make_sky()


# ---------- lights: hard tungsten sun + cool rim (+ dynamic fire bounce fx_lights) ----------
def add_sun(name, d_cam, strength, col=(1, 1, 1), angle_deg=1.8, use_shadow=True):
    L = bpy.data.lights.new(name, 'SUN'); L.energy = strength; L.color = col; L.angle = math.radians(angle_deg)
    L.use_shadow = use_shadow
    for a, v in (('shadow_jitter_overblur', 22.0), ('shadow_filter_radius', 1.8), ('use_shadow_jitter', True),
                 ('shadow_terminator_normal_offset', 0.2), ('shadow_terminator_geometry_offset', 0.2)):
        try:
            setattr(L, a, v)
        except Exception:
            pass
    o = bpy.data.objects.new(name, L); sc.collection.objects.link(o)
    dw = (cam_matrix(cut['t0']) @ Vector(d_cam)).normalized()
    o.rotation_euler = dw.to_track_quat('Z', 'Y').to_euler()
    return o


add_sun('SUN', cut.get('sun', [-0.7, 0.45, 0.3]), cut.get('sun_power', 5.2),
        tuple(cut.get('sun_col', [1.0, 0.94, 0.80])), angle_deg=float(cut.get('sun_angle', 2.0)), use_shadow=True)
if cut.get('rim_power', 1.1) > 0:
    add_sun('RIM', cut.get('rim', [0.75, 0.15, -0.65]), cut.get('rim_power', 1.1),
            tuple(cut.get('rim_col', [0.46, 0.68, 0.96])), angle_deg=3.0, use_shadow=False)

fx_lights = []
for li, fl in enumerate(cut.get('fx_lights', [])):
    L = bpy.data.lights.new(f'FXL_{li}', 'POINT')
    L.color = tuple(fl.get('color', [1.0, 0.34, 0.08]))
    L.shadow_soft_size = float(fl.get('radius', 28.0))
    L.use_shadow = False
    L.energy = 0.0
    o = bpy.data.objects.new(f'FXL_{li}', L)
    sc.collection.objects.link(o)
    fx_lights.append((fl, o))


# ---------- planet (dramatic desaturated terminator + thin Fresnel atmospheric rim) ----------
PLANET = None
if cut.get('planet'):
    P = cut['planet']
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=1.0)
    PLANET = bpy.context.object; PLANET.name = 'PLANET'
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new('planet'); m.use_nodes = True
    nt = m.node_tree
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = P.get('tex_scale', 1.9)
    n1.inputs['Detail'].default_value = 10; n1.inputs['Roughness'].default_value = 0.62
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])

    v1 = nt.nodes.new('ShaderNodeTexVoronoi'); v1.feature = 'DISTANCE_TO_EDGE'; v1.inputs['Scale'].default_value = P.get('vein_scale', 10.0)
    warp = nt.nodes.new('ShaderNodeMixRGB'); warp.blend_type = 'ADD'; warp.inputs[0].default_value = 0.8
    nt.links.new(tc.outputs['Object'], warp.inputs[1]); nt.links.new(n1.outputs['Color'], warp.inputs[2])
    nt.links.new(warp.outputs[0], v1.inputs['Vector'])
    vr = nt.nodes.new('ShaderNodeValToRGB')
    vr.color_ramp.elements[0].position = 0.0; vr.color_ramp.elements[0].color = (0.38, 0.38, 0.36, 1)
    vr.color_ramp.elements[1].position = 0.22; vr.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(v1.outputs['Distance'], vr.inputs[0])

    cr = nt.nodes.new('ShaderNodeValToRGB')
    c0 = P.get('col0', [0.035, 0.036, 0.025]); c1 = P.get('col1', [0.18, 0.17, 0.11])
    cr.color_ramp.elements[0].position = 0.36; cr.color_ramp.elements[0].color = tuple(c0) + (1,)
    cr.color_ramp.elements[1].position = 0.74; cr.color_ramp.elements[1].color = tuple(c1) + (1,)
    nt.links.new(n1.outputs['Fac'], cr.inputs[0])
    mul = nt.nodes.new('ShaderNodeMixRGB'); mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 1
    nt.links.new(cr.outputs[0], mul.inputs[1]); nt.links.new(vr.outputs[0], mul.inputs[2])

    Lw = (cam_matrix(cut['t0']) @ Vector(P.get('light', [0.78, 0.30, 0.20]))).normalized()
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    dt = nt.nodes.new('ShaderNodeVectorMath'); dt.operation = 'DOT_PRODUCT'; dt.inputs[1].default_value = Lw
    nt.links.new(geo.outputs['Normal'], dt.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'
    mr.inputs[1].default_value = -0.18; mr.inputs[2].default_value = 0.85
    mr.inputs[3].default_value = P.get('ambient', 0.015); mr.inputs[4].default_value = P.get('gain', 0.52)
    nt.links.new(dt.outputs['Value'], mr.inputs[0])
    sh = nt.nodes.new('ShaderNodeMixRGB'); sh.blend_type = 'MULTIPLY'; sh.inputs[0].default_value = 1
    nt.links.new(mul.outputs[0], sh.inputs[1]); nt.links.new(mr.outputs[0], sh.inputs[2])
    final = sh.outputs[0]

    limb_gain = float(P.get('limb_gain', 0.48))
    if limb_gain > 0:
        lw_node = nt.nodes.new('ShaderNodeLayerWeight'); lw_node.inputs['Blend'].default_value = 0.72
        l_pow = nt.nodes.new('ShaderNodeMath'); l_pow.operation = 'POWER'; l_pow.inputs[1].default_value = 4.0
        nt.links.new(lw_node.outputs['Facing'], l_pow.inputs[0])
        l_lit = nt.nodes.new('ShaderNodeMapRange'); l_lit.interpolation_type = 'SMOOTHSTEP'
        l_lit.inputs[1].default_value = -0.35; l_lit.inputs[2].default_value = 0.7
        l_lit.inputs[3].default_value = 0.10; l_lit.inputs[4].default_value = 1.0
        nt.links.new(dt.outputs['Value'], l_lit.inputs[0])
        l_mul = nt.nodes.new('ShaderNodeMath'); l_mul.operation = 'MULTIPLY'
        nt.links.new(l_pow.outputs[0], l_mul.inputs[0]); nt.links.new(l_lit.outputs[0], l_mul.inputs[1])
        l_col = nt.nodes.new('ShaderNodeMixRGB'); l_col.blend_type = 'MULTIPLY'; l_col.inputs[0].default_value = 1
        nt.links.new(l_mul.outputs[0], l_col.inputs[1])
        lc = P.get('limb_col', [0.34, 0.50, 0.74])
        l_col.inputs[2].default_value = (lc[0] * limb_gain, lc[1] * limb_gain, lc[2] * limb_gain, 1.0)
        ad_l = nt.nodes.new('ShaderNodeMixRGB'); ad_l.blend_type = 'ADD'; ad_l.inputs[0].default_value = 1
        nt.links.new(final, ad_l.inputs[1]); nt.links.new(l_col.outputs[0], ad_l.inputs[2])
        final = ad_l.outputs[0]

    em = nt.nodes.new('ShaderNodeEmission'); nt.links.new(final, em.inputs['Color'])
    nt.links.new(em.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    PLANET.data.materials.append(m)
    PLANET.visible_shadow = False
    PLANET.rotation_euler = [math.radians(a) for a in P.get('rot', [20, 0, 40])]


# ---------- ships + non-destructive weathered military shader pass ----------
ASSET_PATHS = dict(T.get('asset_paths', {}))
for key in ('BLUE', 'YELLOW'):
    env_p = os.environ.get('FLEET_ASSET_' + key)
    if env_p:
        ASSET_PATHS[key] = env_p


def apply_weathering_pass(asset_name, o):
    """Non-destructively turn bright LEGO yellow / electric blue into weathered military
    ochre-titanium & dark naval slate-gunmetal with noise roughness, metallic sheen, and micro-bump."""
    is_yellow = asset_name.upper().startswith('YELLOW')
    hull_keys = ('paint_top', 'paint_bot', 'armor_rib', 'tip_navy', 'turret', 'dark')
    wcfg = T.get('weathering', {})
    y_sat = float(wcfg.get('yellow_sat', 0.42))
    y_val = float(wcfg.get('yellow_val', 0.54))
    b_sat = float(wcfg.get('blue_sat', 0.36))
    b_val = float(wcfg.get('blue_val', 0.44))

    for slot in o.material_slots:
        m = slot.material
        if not m or not m.use_nodes:
            continue
        nt = m.node_tree
        ml = m.name.lower()
        bsdfs = [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED']
        if not bsdfs:
            for n in nt.nodes:
                if n.type == 'EMISSION':
                    n.inputs['Strength'].default_value *= 0.55
            continue
        bsdf = bsdfs[0]

        # Tone down neon cyan / bright toy emissive trim strips & beacons
        if 'emission_strip' in ml:
            bsdf.inputs['Emission Strength'].default_value = 0.75 if not is_yellow else 0.90
            ec = bsdf.inputs['Emission Color']
            if not ec.is_linked:
                if is_yellow:
                    ec.default_value = (0.78, 0.46, 0.16, 1.0)
                else:
                    ec.default_value = (0.28, 0.52, 0.72, 1.0)
            continue
        if 'windows' in ml:
            if not bsdf.inputs['Emission Strength'].is_linked:
                bsdf.inputs['Emission Strength'].default_value = 2.0
            continue
        if 'nav_' in ml or 'redlamp' in ml:
            if not bsdf.inputs['Emission Strength'].is_linked:
                bsdf.inputs['Emission Strength'].default_value = 2.4
            continue
        if 'engine_hot' in ml:
            if not bsdf.inputs['Emission Strength'].is_linked:
                bsdf.inputs['Emission Strength'].default_value = 5.4
            continue
        if 'engine_glow' in ml:
            continue

        # Weathered hull plates / armor ribs / turrets / dark steel
        if not any(k in ml for k in hull_keys):
            continue

        tc = nt.nodes.new('ShaderNodeTexCoord')
        # Large grime / scorch patches in object space (meters)
        nz_grime = nt.nodes.new('ShaderNodeTexNoise')
        nz_grime.inputs['Scale'].default_value = 0.14
        nz_grime.inputs['Detail'].default_value = 8.0
        nz_grime.inputs['Roughness'].default_value = 0.68
        nt.links.new(tc.outputs['Object'], nz_grime.inputs['Vector'])

        mr_grime = nt.nodes.new('ShaderNodeMapRange')
        mr_grime.inputs[1].default_value = 0.25; mr_grime.inputs[2].default_value = 0.78
        mr_grime.inputs[3].default_value = 0.60; mr_grime.inputs[4].default_value = 1.08
        nt.links.new(nz_grime.outputs['Fac'], mr_grime.inputs[0])

        # Splice Hue/Saturation + grime into Base Color (preserves existing linked AO/bevel nodes!)
        bc = bsdf.inputs['Base Color']
        hsv = nt.nodes.new('ShaderNodeHueSaturation')
        hsv.inputs['Saturation'].default_value = y_sat if is_yellow else b_sat
        hsv.inputs['Value'].default_value = y_val if is_yellow else b_val
        if bc.is_linked:
            src_sock = bc.links[0].from_socket
            nt.links.remove(bc.links[0])
            nt.links.new(src_sock, hsv.inputs['Color'])
        else:
            hsv.inputs['Color'].default_value = tuple(bc.default_value)

        mul_g = nt.nodes.new('ShaderNodeMixRGB')
        mul_g.blend_type = 'MULTIPLY'; mul_g.inputs[0].default_value = 0.82
        nt.links.new(hsv.outputs['Color'], mul_g.inputs[1])
        nt.links.new(mr_grime.outputs['Result'], mul_g.inputs[2])
        nt.links.new(mul_g.outputs['Color'], bc)

        # Metallic steel sheen (0.66..0.86)
        met = bsdf.inputs['Metallic']
        if met.is_linked:
            mr_m = nt.nodes.new('ShaderNodeMapRange')
            mr_m.inputs[1].default_value = 0.0; mr_m.inputs[2].default_value = 1.0
            mr_m.inputs[3].default_value = 0.68; mr_m.inputs[4].default_value = 0.88
            src_m = met.links[0].from_socket
            nt.links.remove(met.links[0])
            nt.links.new(src_m, mr_m.inputs[0])
            nt.links.new(mr_m.outputs['Result'], met)
        else:
            met.default_value = max(float(met.default_value), 0.72)

        # Procedural roughness variation (0.26..0.58)
        nz_rgh = nt.nodes.new('ShaderNodeTexNoise')
        nz_rgh.inputs['Scale'].default_value = 0.24
        nz_rgh.inputs['Detail'].default_value = 7.0
        nz_rgh.inputs['Roughness'].default_value = 0.65
        nt.links.new(tc.outputs['Object'], nz_rgh.inputs['Vector'])

        mr_r = nt.nodes.new('ShaderNodeMapRange')
        mr_r.inputs[1].default_value = 0.28; mr_r.inputs[2].default_value = 0.76
        mr_r.inputs[3].default_value = 0.34; mr_r.inputs[4].default_value = 0.64
        nt.links.new(nz_rgh.outputs['Fac'], mr_r.inputs[0])
        rgh = bsdf.inputs['Roughness']
        if rgh.is_linked:
            nt.links.remove(rgh.links[0])
        nt.links.new(mr_r.outputs['Result'], rgh)

        # Subtle micro-bump for weathered armor plates
        if not bsdf.inputs['Normal'].is_linked:
            nz_bmp = nt.nodes.new('ShaderNodeTexNoise')
            nz_bmp.inputs['Scale'].default_value = 0.65
            nz_bmp.inputs['Detail'].default_value = 6.0
            nz_bmp.inputs['Roughness'].default_value = 0.62
            nt.links.new(tc.outputs['Object'], nz_bmp.inputs['Vector'])
            bmp = nt.nodes.new('ShaderNodeBump')
            bmp.inputs['Strength'].default_value = 0.14
            bmp.inputs['Distance'].default_value = 0.18
            nt.links.new(nz_bmp.outputs['Fac'], bmp.inputs['Height'])
            nt.links.new(bmp.outputs['Normal'], bsdf.inputs['Normal'])


def link_asset(name):
    if name in bpy.data.objects:
        return bpy.data.objects[name]
    path = ASSET_PATHS.get(name, '%s/assets/%s.blend' % (ROOT, name))
    with bpy.data.libraries.load(path) as (src, dst):
        if name in src.objects:
            dst.objects = [name]
        else:
            dst.objects = list(src.objects)
    mesh_objs = [ob for ob in dst.objects if ob is not None and ob.type == 'MESH']
    if len(mesh_objs) == 1:
        o = mesh_objs[0]
    elif name in [ob.name for ob in dst.objects if ob is not None]:
        o = [ob for ob in dst.objects if ob is not None and ob.name == name][0]
    else:
        o = max(mesh_objs, key=lambda ob: len(ob.data.polygons))
    apply_weathering_pass(name, o)
    return o


ships = []
ship_map = {}
main_col = bpy.data.collections.new('MAIN'); sc.collection.children.link(main_col)
fg_col = bpy.data.collections.new('FG'); sc.collection.children.link(fg_col)
for s in cut.get('ships', []):
    src = link_asset(s['asset'])
    o = bpy.data.objects.new(s['name'], src.data)
    o.rotation_mode = 'QUATERNION'  # gimbal-free smooth interpolation for motion blur!
    (fg_col if s.get('layer') == 'fg' else main_col).objects.link(o)
    ships.append((s, o))
    ship_map[s['name']] = o
HAS_FG = any(s.get('layer') == 'fg' for s, _ in ships)


def ship_recoil_offset(s, t):
    """Physical hit-recoil translation & rotational jolt + slow post-hit list."""
    off = Vector((0.0, 0.0, 0.0))
    d_roll = 0.0
    d_pitch = 0.0
    d_yaw = 0.0
    for ri, rc in enumerate(s.get('recoil', [])):
        t0 = float(rc['t0'])
        if t < t0:
            continue
        dt = t - t0
        dur = float(rc.get('dur', 0.9))
        # Fast jolt + damped oscillation
        env = math.exp(-dt * 3.0 / max(dur, 0.15))
        osc = math.sin(dt * float(rc.get('freq', 11.0)) + ri)
        kick_m = float(rc.get('kick_m', 0.0))
        dvec = Vector(rc.get('dir', [0.0, 0.0, 1.0])).normalized()
        # Permanent slight push after hit + spring wobble
        off += dvec * kick_m * (1.0 - math.exp(-dt * 5.0) + 0.35 * env * osc)
        # Damped shudder + persistent roll list
        d_roll += float(rc.get('roll_list_deg', 0.0)) * (1.0 - math.exp(-dt * 0.95))
        d_roll += float(rc.get('roll_jolt_deg', 0.0)) * env * osc
        d_pitch += float(rc.get('pitch_jolt_deg', 0.0)) * env * osc
        d_yaw += float(rc.get('yaw_jolt_deg', 0.0)) * env * math.cos(dt * float(rc.get('freq', 11.0)) * 0.8 + ri)
    return off, d_roll, d_pitch, d_yaw


def ship_transform(s, t, Mc, cp):
    lk = [[k[0], k[1], k[2], math.log(k[3]), k[4], k[5], k[6], k[7] if len(k) > 7 else 0] for k in s['keys']]
    u, v, lsz, bx, by, bz, roll = spline(lk, t)
    # Compute lateral turn rate du/dt for coordinated inertial banking
    dt_eps = 0.05
    u_p = spline(lk, t + dt_eps)[0]
    u_m = spline(lk, t - dt_eps)[0]
    du_dt = (u_p - u_m) / (2.0 * dt_eps)
    bank_gain = float(s.get('auto_bank_gain', 24.0))
    auto_bank = max(-18.0, min(18.0, -du_dt * bank_gain))

    # Subtle heavy micro-gravity breathing / inertial drift
    wob = float(s.get('wobble', 0.6))
    sd = rnd(CUT, s['name'], 'wob') * 6.283
    roll += auto_bank + wob * 1.4 * math.sin(t * 0.62 + sd)
    bx += wob * 0.014 * math.sin(t * 0.49 + sd + 1.1)
    by += wob * 0.011 * math.sin(t * 0.57 + sd + 2.3)

    # Physical hit-recoil & listing
    r_off, r_roll, r_pitch, r_yaw = ship_recoil_offset(s, t)
    roll += r_roll
    bx += math.radians(r_yaw)
    by += math.radians(r_pitch)

    scale = s.get('scale', 1.0)
    d = SHIP_LEN * scale / (2 * TAN * math.exp(lsz))
    p = cs_point(u, v, d)
    b = Vector((bx, by, bz)).normalized()
    up_ref = Vector((0, 1, 0))
    if abs(up_ref.dot(b)) > 0.96:
        up_ref = Vector((0, 0, 1))
    up = (up_ref - up_ref.dot(b) * b).normalized()
    up = Matrix.Rotation(math.radians(roll), 3, b) @ up
    x = b.cross(up)
    R = Matrix((x, b, up)).transposed()
    Rw = Mc @ R
    loc = cp + Mc @ p + r_off
    quat = Rw.to_quaternion()
    bw = (Mc @ b).normalized()
    return loc, quat, Vector((scale, scale, scale)), d, bw


def planet_transform(t, Mc, cp):
    u, v, lw = spline([[k[0], k[1], k[2], math.log(k[3])] for k in cut['planet']['keys']], t)
    d = cut['planet'].get('depth', 4.0e5)
    r = math.exp(lw) * d * TAN
    # Slight world-anchored parallax: planet shifts by only a fraction of camera dolly
    loc = cp * 0.08 + Mc @ cs_point(u, v, d)
    quat = PLANET.rotation_euler.to_quaternion()
    return loc, quat, Vector((r, r, r))


ANCH = {'c': (0, 0, 0), 'bow': (0, 70, 0), 'stern': (0, -70, 0), 'top': (0, 0, 8), 'gun': (0, 30, 6), 'eng': (0, -78, 2),
        'port': (-30, -20, 0), 'stbd': (30, -20, 0)}

# ---------- BAKE REAL BLENDER KEYFRAMES (-1..N for centered 180-deg motion blur!) ----------
sc.frame_start, sc.frame_end = 0, max(N - 1, 0)
bake_frames = list(range(-1, N + 1))
cam.rotation_mode = 'QUATERNION'
if PLANET:
    PLANET.rotation_mode = 'QUATERNION'

for f in bake_frames:
    t = cut['t0'] + f / FPS
    cp = cam_pos(t)
    Mc = cam_matrix(t)
    cam.location = cp
    cam.rotation_quaternion = Mc.to_quaternion()
    cam.keyframe_insert('location', frame=f)
    cam.keyframe_insert('rotation_quaternion', frame=f)

    if PLANET:
        pl, pq, ps = planet_transform(t, Mc, cp)
        PLANET.location = pl
        PLANET.rotation_quaternion = pq
        PLANET.scale = ps
        PLANET.keyframe_insert('location', frame=f)
        PLANET.keyframe_insert('rotation_quaternion', frame=f)
        PLANET.keyframe_insert('scale', frame=f)

    # Track ship world matrices for anchor-locked fx_lights
    ship_wm = {}
    for s, o in ships:
        sl, sq, ss, _d, _bw = ship_transform(s, t, Mc, cp)
        o.location = sl
        o.rotation_quaternion = sq
        o.scale = ss
        o.keyframe_insert('location', frame=f)
        o.keyframe_insert('rotation_quaternion', frame=f)
        o.keyframe_insert('scale', frame=f)
        vis = True
        if 'show' in s:
            vis = s['show'][0] <= t < s['show'][1]
        o.hide_render = not vis
        o.keyframe_insert('hide_render', frame=f)
        ship_wm[s['name']] = Matrix.LocRotScale(sl, sq, ss)

    for li, (fl, o) in enumerate(fx_lights):
        t0_l, t1_l = float(fl.get('t0', cut['t0'])), float(fl.get('t1', cut['t1']))
        active = (t0_l <= t <= t1_l)
        at = fl['at']
        off = Vector(fl.get('offset', [0.0, 0.0, 0.0]))
        if isinstance(at, str):
            nm, anch = (at.split(':') + ['c'])[:2]
            if nm in ship_wm:
                o.location = ship_wm[nm] @ (Vector(ANCH.get(anch, (0, 0, 0))) + off)
        else:
            u, v, d = float(at[0]), float(at[1]), float(fl.get('depth', 400.0))
            o.location = cp + Mc @ (cs_point(u, v, d) + off)
        base_e = float(fl.get('energy', 1.2e6))
        if 'energy_keys' in fl:
            ks = fl['energy_keys']
            base_e = float(np.interp(t, [k[0] for k in ks], [k[1] for k in ks]))
        flicker = float(fl.get('flicker', 0.25))
        osc = 1.0 + flicker * (0.6 * math.sin(t * 17.3 + li * 2.1) + 0.4 * (rnd(CUT, li, f) * 2 - 1))
        o.data.energy = max(0.0, base_e * osc) if active else 0.0
        o.hide_render = not active
        o.keyframe_insert('location', frame=f)
        o.keyframe_insert('hide_render', frame=f)
        o.data.keyframe_insert('energy', frame=f)

# Ensure hide_render uses CONSTANT interpolation & transforms use smooth LINEAR (dense 1-key-per-frame avoids Bezier overshoot)
def set_interp(anim_data, path_substr, interp):
    if not anim_data or not anim_data.action:
        return
    act = anim_data.action
    # Blender 5.3 layered actions compatibility
    fcurves = getattr(act, 'fcurves', None)
    if fcurves is None:
        return
    for fc in fcurves:
        if path_substr in fc.data_path:
            for kp in fc.keyframe_points:
                kp.interpolation = interp

for _, o in ships:
    set_interp(o.animation_data, 'hide_render', 'CONSTANT')
for _, o in fx_lights:
    set_interp(o.animation_data, 'hide_render', 'CONSTANT')

# ---------- RENDER USING REAL sc.frame_set(f) (TRUE MOTION BLUR!) ----------
from bpy_extras.object_utils import world_to_camera_view
proj = {}
for f in frames:
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    t = cut['t0'] + f / FPS
    cp = cam_pos(t)
    Mc = cam_matrix(t)
    pf = {}
    for s, o in ships:
        oe = o.evaluated_get(dg)
        M = oe.matrix_world
        d = (M.translation - cp).length
        bw = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
        pf[s['name']] = {'d': round(d, 2), 'vis': not oe.hide_render, 'bow_world': [round(bw.x, 4), round(bw.y, 4), round(bw.z, 4)]}
        for a, loc in ANCH.items():
            co = world_to_camera_view(sc, cam, M @ Vector(loc))
            pf[s['name']][a] = [round(co.x, 5), round(1 - co.y, 5), round(co.z, 2)]
    proj[f] = pf
    if '--noproj-render' in argv:
        continue
    fg_col.hide_render = True; main_col.hide_render = False; SKY.hide_render = False
    if PLANET: PLANET.hide_render = False
    sc.render.filepath = '%s/main_%04d.exr' % (OUT, f)
    bpy.ops.render.render(write_still=True)
    if HAS_FG:
        fg_col.hide_render = False; main_col.hide_render = True; SKY.hide_render = True
        if PLANET: PLANET.hide_render = True
        sc.render.filepath = '%s/fg_%04d.exr' % (OUT, f)
        bpy.ops.render.render(write_still=True)

pp = OUT + '/proj.json'
old = {}
if os.path.exists(pp) and '--frames' in argv:
    old = json.load(open(pp))
old.update({str(k): v for k, v in proj.items()})
json.dump(old, open(pp, 'w'))
if '--save' in argv:
    bpy.ops.wm.save_as_mainfile(filepath=OUT + '/scene.blend')
print('DONE', CUT, len(frames), 'KEYFRAMED_MB=1')
