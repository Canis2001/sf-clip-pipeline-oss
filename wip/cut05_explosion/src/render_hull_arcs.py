# Cut 5 extra layers: fractured destroyer hull (cut faces glow) and blue lightning arcs.
# usage: blender -b --factory-startup -P render_hull_arcs.py -- (--hull | --arcs) --frames all [--samples 48] --out <dir>
import json, math, os, random, sys
import bpy, bmesh
from mathutils import Vector, Quaternion, Euler

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def opt(n, d): return type(d)(argv[argv.index(n) + 1]) if n in argv else d
HULL, ARCS = "--hull" in argv, "--arcs" in argv
ROOT = "D:/ai_tmp/cut05_explosion"
RUN = "D:/ai_tmp/sfcp-fleet/runs/fb1/scenes/S5"
SHIP = "C:/Users/Public/sfcp_director/ships/yellow_battleship_v6.blend"
OUT = opt("--out", ROOT + ("/exr_hull" if HULL else "/exr_arc"))
SAMPLES, FRAMES, NCELL = opt("--samples", 48), opt("--frames", "all"), opt("--cells", 30)
rnd = random.Random(7)

shot = json.load(open(RUN + "/shotlist.json", encoding="utf-8"))
poses = json.load(open(RUN + "/poses.json", encoding="utf-8"))
camf = shot["shots"][0]["camera"]["frames"]; pf = poses["frames"]; NF = len(camf)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, NF; sc.render.fps = 24
sc.render.resolution_x, sc.render.resolution_y = poses["render_px"]
sc.render.engine = "CYCLES"; cy = sc.cycles
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "OPTIX"; prefs.get_devices()
    for d in prefs.devices: d.use = d.type == "OPTIX"
    cy.device = "GPU"
except Exception as e: print("gpu", e)
cy.samples = SAMPLES; cy.use_denoising = True
sc.render.film_transparent = True
sc.world = bpy.data.worlds.new("black"); sc.world.color = (0, 0, 0)

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.sensor_width = 36.0; cam.data.sensor_fit = "HORIZONTAL"; cam.data.clip_start = 1; cam.data.clip_end = 1e6
for c in camf:
    fr = c["f"] + 1; p, la = Vector(c["pos"]), Vector(c["look_at"])
    cam.location = p; cam.rotation_euler = (la - p).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = c["lens"]
    cam.keyframe_insert("location", frame=fr); cam.keyframe_insert("rotation_euler", frame=fr); cam.data.keyframe_insert("lens", frame=fr)
ypos = [Vector(f["actors"]["yellow"]["pos"]) for f in pf]
anchor = bpy.data.objects.new("blast_anchor", None); sc.collection.objects.link(anchor)
for i, p in enumerate(ypos):
    anchor.location = p; anchor.keyframe_insert("location", frame=i + 1)

# blast light (same as the fireball layer) so pieces catch the fire
lt = bpy.data.objects.new("blast_light", bpy.data.lights.new("blast_light", "POINT")); sc.collection.objects.link(lt)
lt.parent = anchor; lt.data.color = (1.0, 0.55, 0.3); lt.data.shadow_soft_size = 60
LK = opt("--lightk", 0.3 if HULL else 1.0)
for fr, w in ((1, 4e9 * LK), (40, 2.5e9 * LK), (60, 1.2e9 * LK), (91, 6e8 * LK)):
    lt.data.energy = w; lt.data.keyframe_insert("energy", frame=fr)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
sun.data.energy = 2.0; sun.data.color = (0.75, 0.85, 1.0); sun.rotation_euler = (0.9, 0.3, 2.2)

def mat_emit(name, col, strength, base=(0.05, 0.05, 0.05)):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1); b.inputs["Emission Color"].default_value = (*col, 1)
    b.inputs["Emission Strength"].default_value = strength; b.inputs["Metallic"].default_value = 0.5; b.inputs["Roughness"].default_value = 0.45
    return m, b

if HULL:
    with bpy.data.libraries.load(SHIP) as (src, dst):
        dst.objects = ["yellow_hero_damaged"]
    ship = dst.objects[0]
    me0 = ship.data
    q0 = Quaternion(pf[0]["actors"]["yellow"]["q"])
    k = 320.0 / me0.dimensions.y if hasattr(me0, "dimensions") else 320.0 / 333.0
    hull_m = ship.active_material or mat_emit("hull", (0, 0, 0), 0, (0.45, 0.35, 0.12))[0]
    cut_m, cut_b = mat_emit("cut", (1.0, 0.45, 0.12), 40.0, (0.02, 0.02, 0.02))
    for fr, s in ((1, 40.0), (30, 20.0), (60, 8.0), (91, 3.0)):      # cut faces cool from white-orange to dull red
        cut_b.inputs["Emission Strength"].default_value = s; cut_b.inputs["Emission Strength"].keyframe_insert("default_value", frame=fr)
    bb = [Vector(c) for c in ship.bound_box]; lo = Vector([min(v[i] for v in bb) for i in range(3)]); hi = Vector([max(v[i] for v in bb) for i in range(3)])
    seeds = [Vector([rnd.uniform(lo[i], hi[i]) for i in range(3)]) for _ in range(NCELL)]
    ctr = (lo + hi) / 2
    made = 0
    for i, si in enumerate(seeds):
        bm = bmesh.new(); bm.from_mesh(me0)
        for f in bm.faces: f.material_index = 0
        for j, sj in enumerate(seeds):
            if i == j or not bm.faces: continue
            nrm = (sj - si).normalized(); mid = (si + sj) / 2
            r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=mid, plane_no=nrm, clear_outer=True)
            cut = [e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
            if len(cut) >= 3:
                try:
                    nf = bmesh.ops.triangle_fill(bm, edges=cut, use_beauty=True, use_dissolve=False)["geom"]
                    for f in nf:
                        if isinstance(f, bmesh.types.BMFace): f.material_index = 1
                except Exception as ex: pass
        if len(bm.faces) < 20: bm.free(); continue
        me = bpy.data.meshes.new(f"piece{i}"); bm.to_mesh(me); bm.free()
        cen = sum((v.co for v in me.vertices), Vector()) / len(me.vertices)
        for v in me.vertices: v.co -= cen                      # origin at the piece centre
        me.materials.append(hull_m); me.materials.append(cut_m)
        ob = bpy.data.objects.new(f"piece{i}", me); sc.collection.objects.link(ob); ob.parent = anchor
        p0 = q0 @ (cen * k); ob.scale = (k,) * 3; ob.rotation_mode = "QUATERNION"
        d = (cen - ctr); d = (q0 @ d).normalized() if d.length > 1e-3 else Vector((0, 0, 1))
        v = d * rnd.uniform(35, 140) + Vector([rnd.uniform(-30, 30) for _ in range(3)])
        w = Vector([rnd.uniform(-1, 1) for _ in range(3)]).normalized() * rnd.uniform(0.4, 1.6)   # rad/s
        for fr in range(1, NF + 1, 3):
            t = (fr - 1) / 24.0
            ob.location = p0 + v * (t - 0.18 * t * t)            # a little drag
            ob.rotation_quaternion = Quaternion(w.normalized(), w.length * t) @ q0
            ob.keyframe_insert("location", frame=fr); ob.keyframe_insert("rotation_quaternion", frame=fr)
        made += 1
    print("PIECES", made, flush=True)

if ARCS:
    # blue lightning: short jagged arcs around the wreck, each flickering on a few frames
    am, ab = mat_emit("arc", (0.35, 0.55, 1.0), 120.0, (0, 0, 0))
    ab.inputs["Emission Color"].default_value = (0.45, 0.5, 1.0, 1)
    for a_i in range(opt("--narcs", 26)):
        cu = bpy.data.curves.new(f"arc{a_i}", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = rnd.uniform(0.8, 2.0)
        sp = cu.splines.new("POLY"); n = 18
        c0 = Vector([rnd.uniform(-1, 1) for _ in range(3)]).normalized() * rnd.uniform(60, 260)
        dirv = Vector([rnd.uniform(-1, 1) for _ in range(3)]).normalized(); L = rnd.uniform(60, 220)
        sp.points.add(n - 1)
        for i in range(n):
            t = i / (n - 1); jit = Vector([rnd.uniform(-1, 1) for _ in range(3)]) * L * 0.09 * math.sin(math.pi * t)
            p = c0 + dirv * (t - 0.5) * L + jit; sp.points[i].co = (*p, 1)
        ob = bpy.data.objects.new(f"arc{a_i}", cu); sc.collection.objects.link(ob); ob.parent = anchor; cu.materials.append(am)
        # flicker: mostly in the second half (ref ~9-10.4 s), 2-4 frame bursts
        on = set()
        for _ in range(rnd.randint(2, 4)):
            s = rnd.randint(30, 86); on.update(range(s, s + rnd.randint(2, 4)))
        for fr in range(1, NF + 1):
            ob.hide_render = fr not in on; ob.keyframe_insert("hide_render", frame=fr)

ct = bpy.data.node_groups.new("comp", "CompositorNodeTree"); sc.compositing_node_group = ct
ct.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
rl = ct.nodes.new("CompositorNodeRLayers"); gl = ct.nodes.new("CompositorNodeGlare"); go = ct.nodes.new("NodeGroupOutput")
for k_, v_ in (("Type", "Fog Glow"), ("Quality", "High"), ("Threshold", 6.0), ("Size", 0.4), ("Strength", 0.35)):
    try: gl.inputs[k_].default_value = v_
    except Exception as ex: print("glare", k_, ex)
ct.links.new(rl.outputs["Image"], gl.inputs["Image"]); ct.links.new(gl.outputs["Image"], go.inputs[0])

s = sc.render.image_settings; s.file_format = "OPEN_EXR"; s.color_depth = "16"; s.exr_codec = "ZIP"; s.color_mode = "RGBA"
if "--save" in argv: bpy.ops.wm.save_as_mainfile(filepath=OUT + ".blend")
os.makedirs(OUT, exist_ok=True)
frames = range(1, NF + 1) if FRAMES == "all" else [int(x) for x in FRAMES.split(",")]
for fr in frames:
    sc.frame_set(fr); sc.render.filepath = f"{OUT}/cut05_expl_{fr:04d}.exr"
    bpy.ops.render.render(write_still=True); print("RENDERED", fr, flush=True)
print("DONE")
