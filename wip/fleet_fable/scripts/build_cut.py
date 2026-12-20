# Blender: build + render ONE cut from scene_table.json (the only source of truth).
# blender -b --factory-startup -P build_cut.py -- <cut_id> [--frames a,b,c] [--res W H] [--out dir]
import bpy, sys, json, math, os
import numpy as np
from mathutils import Matrix, Vector, Euler

ROOT = 'D:/ai_tmp/fleet_fable'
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


def spline(keys, t):
    """keys: list of [t, v0, v1, ...]; smooth Hermite (Catmull-Rom tangents), clamped ends."""
    k = np.array(keys, dtype=float)
    ts = k[:, 0]; vs = k[:, 1:]
    if len(ts) == 1 or t <= ts[0]:
        return vs[0]
    if t >= ts[-1]:
        return vs[-1]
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


# ---------- scene ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
try:
    sc.render.engine = 'BLENDER_EEVEE'
except Exception:
    sc.render.engine = 'BLENDER_EEVEE_NEXT'
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.resolution_percentage = 100
sc.render.film_transparent = True
sc.render.image_settings.file_format = 'OPEN_EXR'
sc.render.image_settings.color_mode = 'RGBA'
sc.render.image_settings.color_depth = '16'
sc.render.image_settings.exr_codec = 'ZIP'
sc.view_settings.view_transform = 'Standard'
ee = sc.eevee
ee.taa_render_samples = int(cut.get('samples', T.get('samples', 16)))
for a, v in (('use_shadows', True), ('use_raytracing', False)):
    try:
        setattr(ee, a, v)
    except Exception:
        pass
world = bpy.data.worlds.new('w'); sc.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)

cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('CAM', cam_d)
sc.collection.objects.link(cam); sc.camera = cam
cam_d.sensor_fit = 'HORIZONTAL'; cam_d.sensor_width = 36
cam_d.lens = 18 / TAN
cam_d.clip_start = 0.5; cam_d.clip_end = 2.0e6


def cam_rot(t):
    d = cut.get('cam', {}).get('drift')
    if not d:
        return Matrix.Identity(3)
    y, p, r = spline(d, t)
    # base: camera looks along world +Y, up +Z
    return (Euler((0, 0, math.radians(y)), 'XYZ').to_matrix() @ Euler((math.radians(p), 0, 0), 'XYZ').to_matrix()
            @ Euler((0, math.radians(r), 0), 'XYZ').to_matrix())


BASE = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))  # cam local (x right, y up, -z fwd) -> world (fwd=+Y, up=+Z)
# columns: cam x -> world x ; cam y -> world z ; cam z -> world -y
BASE = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))


def cam_matrix(t):
    return cam_rot(t) @ BASE


def cs_point(u, v, d):
    return Vector(((u - 0.5) * 2 * d * TAN, (0.5 - v) * 2 * d * TAN * H / W, -d))


# ---------- sky dome (stars + nebula), fixed in world ----------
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
    # stars: voronoi distance to point -> tiny dots
    vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = sky.get('star_scale', 260)
    nt.links.new(nrm.outputs[0], vor.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].position = sky.get('star_size', 0.035); ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(vor.outputs['Distance'], ramp.inputs[0])
    # per-star brightness variation
    mulv = nt.nodes.new('ShaderNodeMixRGB'); mulv.blend_type = 'MULTIPLY'; mulv.inputs[0].default_value = 1
    nt.links.new(ramp.outputs[0], mulv.inputs[1]); nt.links.new(vor.outputs['Color'], mulv.inputs[2])
    # nebula: noise along a band given by direction 'neb_dir'
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = sky.get('neb_scale', 2.2)
    nz.inputs['Detail'].default_value = 6; nz.inputs['Roughness'].default_value = 0.62
    nt.links.new(nrm.outputs[0], nz.inputs['Vector'])
    dot = nt.nodes.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'
    nd = Vector(sky.get('neb_dir', [0.2, 1, 0.1])).normalized()
    dot.inputs[1].default_value = nd
    nt.links.new(nrm.outputs[0], dot.inputs[0])
    band = nt.nodes.new('ShaderNodeMapRange')
    band.inputs[1].default_value = sky.get('neb_from', 0.55); band.inputs[2].default_value = 1.0
    band.inputs[3].default_value = 0; band.inputs[4].default_value = 1
    nt.links.new(dot.outputs['Value'], band.inputs[0])
    nr = nt.nodes.new('ShaderNodeValToRGB')
    nr.color_ramp.elements[0].position = 0.42; nr.color_ramp.elements[0].color = (0, 0, 0, 1)
    nr.color_ramp.elements[1].position = 0.8; nr.color_ramp.elements[1].color = tuple(sky.get('neb_col', [0.05, 0.16, 0.55])) + (1,)
    nt.links.new(nz.outputs['Fac'], nr.inputs[0])
    nm = nt.nodes.new('ShaderNodeMixRGB'); nm.blend_type = 'MULTIPLY'; nm.inputs[0].default_value = 1
    nt.links.new(nr.outputs[0], nm.inputs[1]); nt.links.new(band.outputs[0], nm.inputs[2])
    ns = nt.nodes.new('ShaderNodeMixRGB'); ns.blend_type = 'MULTIPLY'; ns.inputs[0].default_value = 1
    nt.links.new(nm.outputs[0], ns.inputs[1]); ns.inputs[2].default_value = (sky.get('neb_gain', 1.0),) * 3 + (1,)
    add = nt.nodes.new('ShaderNodeMixRGB'); add.blend_type = 'ADD'; add.inputs[0].default_value = 1
    sg = nt.nodes.new('ShaderNodeMixRGB'); sg.blend_type = 'MULTIPLY'; sg.inputs[0].default_value = 1
    nt.links.new(mulv.outputs[0], sg.inputs[1]); sg.inputs[2].default_value = (sky.get('star_gain', 2.5),) * 3 + (1,)
    nt.links.new(sg.outputs[0], add.inputs[1]); nt.links.new(ns.outputs[0], add.inputs[2])
    nt.links.new(add.outputs[0], em.inputs['Color']); nt.links.new(em.outputs[0], out.inputs['Surface'])
    o.data.materials.append(m)
    o.visible_shadow = False
    return o


SKY = make_sky()

# ---------- lights: one sun (+ faint rim), direction given in camera space at t0 ----------
def add_sun(name, d_cam, strength, col=(1, 1, 1)):
    L = bpy.data.lights.new(name, 'SUN'); L.energy = strength; L.color = col; L.angle = math.radians(1.0)
    o = bpy.data.objects.new(name, L); sc.collection.objects.link(o)
    dw = (cam_matrix(cut['t0']) @ Vector(d_cam)).normalized()  # direction TOWARD the light
    o.rotation_euler = dw.to_track_quat('Z', 'Y').to_euler()
    return o


add_sun('SUN', cut.get('sun', [-0.6, 0.5, 0.6]), cut.get('sun_power', 6.0), (1.0, 0.97, 0.9))
if cut.get('rim_power', 0.6) > 0:
    add_sun('RIM', cut.get('rim', [0.7, 0.2, -0.7]), cut.get('rim_power', 0.6), (0.55, 0.7, 1.0))

# ---------- planet ----------
PLANET = None
if cut.get('planet'):
    P = cut['planet']
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=1.0)
    PLANET = bpy.context.object; PLANET.name = 'PLANET'
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new('planet'); m.use_nodes = True
    nt = m.node_tree; bsdf = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = P.get('tex_scale', 3.0)
    n1.inputs['Detail'].default_value = 10; n1.inputs['Roughness'].default_value = 0.6
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    # dark vein network (reference: olive planet with dark river-like lines)
    v1 = nt.nodes.new('ShaderNodeTexVoronoi'); v1.feature = 'DISTANCE_TO_EDGE'; v1.inputs['Scale'].default_value = P.get('vein_scale', 7.0)
    warp = nt.nodes.new('ShaderNodeMixRGB'); warp.blend_type = 'ADD'; warp.inputs[0].default_value = 0.35
    nt.links.new(tc.outputs['Object'], warp.inputs[1]); nt.links.new(n1.outputs['Color'], warp.inputs[2])
    nt.links.new(warp.outputs[0], v1.inputs['Vector'])
    vr = nt.nodes.new('ShaderNodeValToRGB')
    vr.color_ramp.elements[0].position = 0.0; vr.color_ramp.elements[0].color = (0.25, 0.25, 0.25, 1)
    vr.color_ramp.elements[1].position = 0.07; vr.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(v1.outputs['Distance'], vr.inputs[0])
    cr = nt.nodes.new('ShaderNodeValToRGB')
    c0 = P.get('col0', [0.10, 0.09, 0.03]); c1 = P.get('col1', [0.42, 0.38, 0.14])
    cr.color_ramp.elements[0].position = 0.35; cr.color_ramp.elements[0].color = tuple(c0) + (1,)
    cr.color_ramp.elements[1].position = 0.7; cr.color_ramp.elements[1].color = tuple(c1) + (1,)
    nt.links.new(n1.outputs['Fac'], cr.inputs[0])
    mul = nt.nodes.new('ShaderNodeMixRGB'); mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 1
    nt.links.new(cr.outputs[0], mul.inputs[1]); nt.links.new(vr.outputs[0], mul.inputs[2])
    # own lighting (independent of the ship sun): emission = albedo * (ambient + soft N.L) + glint
    Lw = (cam_matrix(cut['t0']) @ Vector(P.get('light', [0.5, 0.6, 0.6]))).normalized()
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    dt = nt.nodes.new('ShaderNodeVectorMath'); dt.operation = 'DOT_PRODUCT'; dt.inputs[1].default_value = Lw
    nt.links.new(geo.outputs['Normal'], dt.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'
    mr.inputs[1].default_value = -0.35; mr.inputs[2].default_value = 0.9
    mr.inputs[3].default_value = P.get('ambient', 0.06); mr.inputs[4].default_value = P.get('gain', 1.0)
    nt.links.new(dt.outputs['Value'], mr.inputs[0])
    sh = nt.nodes.new('ShaderNodeMixRGB'); sh.blend_type = 'MULTIPLY'; sh.inputs[0].default_value = 1
    nt.links.new(mul.outputs[0], sh.inputs[1]); nt.links.new(mr.outputs[0], sh.inputs[2])
    final = sh.outputs[0]
    if P.get('glint'):
        Gw = (cam_matrix(cut['t0']) @ Vector(P['glint'])).normalized()
        d2 = nt.nodes.new('ShaderNodeVectorMath'); d2.operation = 'DOT_PRODUCT'; d2.inputs[1].default_value = Gw
        nt.links.new(geo.outputs['Normal'], d2.inputs[0])
        pw = nt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = P.get('glint_pow', 60)
        mx = nt.nodes.new('ShaderNodeMath'); mx.operation = 'MAXIMUM'; mx.inputs[1].default_value = 0
        nt.links.new(d2.outputs['Value'], mx.inputs[0]); nt.links.new(mx.outputs[0], pw.inputs[0])
        g2 = nt.nodes.new('ShaderNodeMath'); g2.operation = 'MULTIPLY'; g2.inputs[1].default_value = P.get('glint_gain', 2.0)
        nt.links.new(pw.outputs[0], g2.inputs[0])
        ad = nt.nodes.new('ShaderNodeMixRGB'); ad.blend_type = 'ADD'; ad.inputs[0].default_value = 1
        nt.links.new(final, ad.inputs[1]); nt.links.new(g2.outputs[0], ad.inputs[2]); final = ad.outputs[0]
    em = nt.nodes.new('ShaderNodeEmission'); nt.links.new(final, em.inputs['Color'])
    nt.links.new(em.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    PLANET.data.materials.append(m)
    PLANET.visible_shadow = False
    PLANET.rotation_euler = [math.radians(a) for a in P.get('rot', [20, 0, 40])]

# ---------- ships ----------
def link_asset(name):
    if name in bpy.data.objects:
        return bpy.data.objects[name]
    with bpy.data.libraries.load('%s/assets/%s.blend' % (ROOT, name)) as (src, dst):
        dst.objects = [name]
    o = dst.objects[0]
    for s in o.material_slots:
        m = s.material
        if not m or not m.use_nodes:
            continue
        for n in m.node_tree.nodes:   # boost emissive parts so engines/windows read and bloom in post
            if n.type == 'EMISSION':
                n.inputs['Strength'].default_value *= T.get('emit_gain', 1.0)
    return o


ships = []
main_col = bpy.data.collections.new('MAIN'); sc.collection.children.link(main_col)
fg_col = bpy.data.collections.new('FG'); sc.collection.children.link(fg_col)
for s in cut.get('ships', []):
    src = link_asset(s['asset'])
    o = bpy.data.objects.new(s['name'], src.data)
    (fg_col if s.get('layer') == 'fg' else main_col).objects.link(o)
    ships.append((s, o))
HAS_FG = any(s.get('layer') == 'fg' for s, _ in ships)


def ship_matrix(s, t, Mc):
    # keys: [t, u, v, size_w, bx, by, bz, roll]
    u, v, lsz, bx, by, bz, roll = spline([[k[0], k[1], k[2], math.log(k[3]), k[4], k[5], k[6], k[7] if len(k) > 7 else 0] for k in s['keys']], t)
    scale = s.get('scale', 1.0)
    d = SHIP_LEN * scale / (2 * TAN * math.exp(lsz))
    p = cs_point(u, v, d)
    b = Vector((bx, by, bz)).normalized()
    up = Vector((0, 1, 0)); up = up - up.dot(b) * b
    if up.length < 1e-3:
        up = Vector((0, 0, 1)) - Vector((0, 0, 1)).dot(b) * b
    up.normalize()
    up = Matrix.Rotation(math.radians(roll), 3, b) @ up
    x = b.cross(up)
    R = Matrix((x, b, up)).transposed()
    Rw = Mc @ R
    M = Rw.to_4x4() @ Matrix.Scale(scale, 4)
    M.translation = Mc @ p
    return M, d


def planet_matrix(t, Mc):
    u, v, lw = spline([[k[0], k[1], k[2], math.log(k[3])] for k in cut['planet']['keys']], t)
    d = cut['planet'].get('depth', 4.0e5)
    r = math.exp(lw) * d * TAN
    M = Matrix.Translation(Mc @ cs_point(u, v, d)) @ PLANET.rotation_euler.to_matrix().to_4x4() @ Matrix.Scale(r, 4)
    return M


from bpy_extras.object_utils import world_to_camera_view
ANCH = {'c': (0, 0, 0), 'bow': (0, 70, 0), 'stern': (0, -70, 0), 'top': (0, 0, 8), 'gun': (0, 30, 6), 'eng': (0, -78, 2),
        'port': (-30, -20, 0), 'stbd': (30, -20, 0)}
proj = {}
sc.frame_start, sc.frame_end = 0, max(N - 1, 0)
for f in frames:
    t = cut['t0'] + f / FPS
    Mc = cam_matrix(t)
    cam.matrix_world = Mc.to_4x4()
    if PLANET:
        PLANET.matrix_world = planet_matrix(t, Mc)
    pf = {}
    for s, o in ships:
        M, d = ship_matrix(s, t, Mc)
        o.matrix_world = M
        vis = True
        if 'show' in s:
            vis = s['show'][0] <= t < s['show'][1]
        o.hide_render = not vis
        bpy.context.view_layer.update()
        pf[s['name']] = {'d': d, 'vis': vis}
        for a, loc in ANCH.items():
            co = world_to_camera_view(sc, cam, M @ Vector(loc))
            pf[s['name']][a] = [round(co.x, 5), round(1 - co.y, 5), round(co.z, 2)]
    proj[f] = pf
    bpy.context.view_layer.update()
    if '--noproj-render' in argv:
        continue
    # main pass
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
print('DONE', CUT, len(frames))
