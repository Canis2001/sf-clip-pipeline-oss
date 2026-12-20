# Cut 5 (S5, 6.625-10.417 s of the edit) destroyer blast as a replaceable layer.
# World: metres, +Z up, right-handed; camera and ship poses read from the main run (read only).
# usage: blender -b --factory-startup -P render_cut05.py -- --frames 1,12,24 [--samples 64] [--out D:/ai_tmp/cut05_explosion/exr]
import json, math, os, sys, glob
import bpy
from mathutils import Vector, Euler

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def opt(n, d): return type(d)(argv[argv.index(n) + 1]) if n in argv else d
ROOT = "D:/ai_tmp/cut05_explosion"
RUN = "D:/ai_tmp/sfcp-fleet/runs/fb1/scenes/S5"
OUT = opt("--out", ROOT + "/exr")
SAMPLES = opt("--samples", 64)
FRAMES = opt("--frames", "all")
SCALE = opt("--scale", 92.0)         # 12 m sim box -> 1320 m
FOLLOW = opt("--follow", 1.0)         # fireball keeps 85 % of the dying ship's momentum
SAVE_BLEND = "--save" in argv

shot = json.load(open(RUN + "/shotlist.json", encoding="utf-8"))
poses = json.load(open(RUN + "/poses.json", encoding="utf-8"))
camf = shot["shots"][0]["camera"]["frames"]          # f 0..90
pf = poses["frames"]                                 # f 1..91
NF = len(camf)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, NF
sc.render.fps = 24
sc.render.resolution_x, sc.render.resolution_y = poses["render_px"]
sc.render.resolution_percentage = 100
sc.render.engine = "CYCLES"
cy = sc.cycles
prefs = bpy.context.preferences.addons["cycles"].preferences
for dev in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = dev; prefs.get_devices()
        for d in prefs.devices: d.use = d.type == dev
        cy.device = "GPU"; break
    except Exception as e:
        print("no", dev, e)
cy.samples = SAMPLES; cy.use_denoising = True
cy.volume_step_rate = 1.0; cy.volume_max_steps = 512
cy.max_bounces = 4; cy.volume_bounces = 1; cy.transparent_max_bounces = 8
sc.render.film_transparent = True
sc.view_settings.view_transform = "AgX"
sc.world = bpy.data.worlds.new("black"); sc.world.color = (0, 0, 0)

# ---- camera (baked rig from the main run) ----
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.sensor_width = 36.0; cam.data.sensor_fit = "HORIZONTAL"; cam.data.clip_start = 1; cam.data.clip_end = 1e6
for c in camf:
    fr = c["f"] + 1
    p, la = Vector(c["pos"]), Vector(c["look_at"])
    cam.location = p
    cam.rotation_euler = (la - p).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = c["lens"]
    cam.keyframe_insert("location", frame=fr); cam.keyframe_insert("rotation_euler", frame=fr)
    cam.data.keyframe_insert("lens", frame=fr)

# ---- anchor: the destroyer ("yellow") at f1, drifting on with part of its momentum ----
ypos = [Vector(f["actors"]["yellow"]["pos"]) for f in pf]
anchor = bpy.data.objects.new("blast_anchor", None); sc.collection.objects.link(anchor)
for i, p in enumerate(ypos):
    anchor.location = ypos[0] + (p - ypos[0]) * FOLLOW
    anchor.keyframe_insert("location", frame=i + 1)
for fc in (anchor.animation_data.action.fcurves if hasattr(anchor.animation_data.action, "fcurves") else []):
    for k in fc.keyframe_points: k.interpolation = "LINEAR"

# ---- fireball: the Mantaflow VDB sequence as a Volume object ----
vdbs = sorted(glob.glob(opt("--cache", ROOT + "/cache") + "/data/*.vdb"))
vol = bpy.data.volumes.new("blast"); vol.filepath = vdbs[0]
vol.is_sequence = True; vol.frame_duration = len(vdbs); vol.frame_start = 1; vol.sequence_mode = "CLIP"
vob = bpy.data.objects.new("blast", vol); sc.collection.objects.link(vob)
piv = bpy.data.objects.new("blast_pivot", None); sc.collection.objects.link(piv); piv.parent = anchor
piv.scale = (SCALE,) * 3; piv.rotation_euler = (0.3, -0.5, 0.9)
vob.parent = piv; vob.location = (-6, -6, -6)   # Mantaflow grids sit at 0..12 m
vol.render.space = "OBJECT"

m = bpy.data.materials.new("blast_mat"); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links
for n in list(N): N.remove(n)
out = N.new("ShaderNodeOutputMaterial")
pv = N.new("ShaderNodeVolumePrincipled")
L.new(pv.outputs[0], out.inputs["Volume"])
dens = N.new("ShaderNodeAttribute"); dens.attribute_name = "density"
flame = N.new("ShaderNodeAttribute"); flame.attribute_name = "flame"
dmul = N.new("ShaderNodeMath"); dmul.operation = "MULTIPLY"; dmul.inputs[1].default_value = opt("--dens", 0.04)
L.new(dens.outputs["Fac"], dmul.inputs[0]); L.new(dmul.outputs[0], pv.inputs["Density"])
pv.inputs["Color"].default_value = (0.9, 0.3, 0.2, 1)
# fire colour ramp: white core -> yellow -> orange -> deep red
ramp = N.new("ShaderNodeValToRGB"); e = ramp.color_ramp.elements
e[0].position, e[0].color = 0.0, (0.3, 0.02, 0.0, 1)
e[1].position, e[1].color = 1.0, (1.0, 0.85, 0.75, 1)
for pos, col in ((0.25, (0.9, 0.06, 0.02, 1)), (0.5, (1.0, 0.2, 0.08, 1)), (0.75, (1.0, 0.45, 0.25, 1))):
    el = e.new(pos); el.color = col

# emission strength = flame^1.5 * glow(t): the white flash holds ~2 s then cools
temp = N.new("ShaderNodeAttribute"); temp.attribute_name = "temperature"
tmul = N.new("ShaderNodeMath"); tmul.operation = "MULTIPLY"; tmul.inputs[1].default_value = opt("--tk", 0.32)
L.new(temp.outputs["Fac"], tmul.inputs[0])
heat = N.new("ShaderNodeMath"); heat.operation = "MAXIMUM"; L.new(flame.outputs["Fac"], heat.inputs[0]); L.new(tmul.outputs[0], heat.inputs[1])
pw = N.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 2.2
L.new(heat.outputs[0], pw.inputs[0])
L.new(heat.outputs[0], ramp.inputs["Fac"]); L.new(ramp.outputs["Color"], pv.inputs["Emission Color"])
glow = N.new("ShaderNodeValue"); glow.name = "glow"
em = N.new("ShaderNodeMath"); em.operation = "MULTIPLY"
L.new(pw.outputs[0], em.inputs[0]); L.new(glow.outputs[0], em.inputs[1]); L.new(em.outputs[0], pv.inputs["Emission Strength"])
G0 = opt("--glow", 2.0)
for fr, g in ((1, G0 * 3.0), (10, G0 * 2.7), (50, G0 * 2.2), (66, G0 * 2.4), (91, G0 * 2.2)):
    glow.outputs[0].default_value = g; glow.outputs[0].keyframe_insert("default_value", frame=fr)
# late breakup: a 3D noise mask that eats the cloud from ~f50, leaving orange chunks and dark gaps
tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = opt("--nzs", 0.35); nz.inputs["Detail"].default_value = 6
nz.inputs["Roughness"].default_value = 0.65
L.new(tc.outputs["Object"], nz.inputs["Vector"])
brk = N.new("ShaderNodeValue"); brk.name = "breakup"
for fr, v in ((1, 0.0), (48, 0.0), (72, 0.7), (91, 0.86)):
    brk.outputs[0].default_value = v; brk.outputs[0].keyframe_insert("default_value", frame=fr)
mr = N.new("ShaderNodeMapRange"); L.new(nz.outputs["Fac"], mr.inputs["Value"])
lo = N.new("ShaderNodeMath"); lo.operation = "MULTIPLY_ADD"; lo.inputs[1].default_value = 0.62; lo.inputs[2].default_value = 0.0
L.new(brk.outputs[0], lo.inputs[0])            # From Min = 0.5*breakup  (0 -> no mask)
hi = N.new("ShaderNodeMath"); hi.operation = "ADD"; hi.inputs[1].default_value = 0.04; L.new(lo.outputs[0], hi.inputs[0])
L.new(lo.outputs[0], mr.inputs["From Min"]); L.new(hi.outputs[0], mr.inputs["From Max"])
mask = mr.outputs["Result"]
d2 = N.new("ShaderNodeMath"); d2.operation = "MULTIPLY"; L.new(dmul.outputs[0], d2.inputs[0]); L.new(mask, d2.inputs[1]); L.new(d2.outputs[0], pv.inputs["Density"])
e2 = N.new("ShaderNodeMath"); e2.operation = "MULTIPLY"; L.new(em.outputs[0], e2.inputs[0]); L.new(mask, e2.inputs[1]); L.new(e2.outputs[0], pv.inputs["Emission Strength"])
vob.data.materials.append(m)

# layered copies of the same blast (edit-style stacking): smaller, rotated, delayed lobes for a broken, lumpy mass
for k, (off, rot, sc_k, delay) in enumerate(((( -160, 40, 60), (1.2, 0.4, -0.7), 0.62, 6), ((120, -60, -50), (-0.6, 1.1, 0.3), 0.5, 12)) if "--layers" in argv else ()):
    p2 = bpy.data.objects.new(f"lobe_pivot{k}", None); sc.collection.objects.link(p2); p2.parent = anchor
    p2.location = off; p2.scale = (SCALE * sc_k,) * 3; p2.rotation_euler = rot
    v2 = vol.copy(); v2.frame_offset = -delay
    o2 = bpy.data.objects.new(f"lobe{k}", v2); sc.collection.objects.link(o2); o2.parent = p2; o2.location = (-6, -6, -6)
# light inside the blast so smoke and debris catch the fire
lt = bpy.data.objects.new("blast_light", bpy.data.lights.new("blast_light", "POINT")); sc.collection.objects.link(lt)
lt.parent = anchor; lt.data.color = (1.0, 0.6, 0.3); lt.data.shadow_soft_size = 60
for fr, w in ((1, 4e9), (40, 2.5e9), (60, 8e8), (91, 2e8)):
    lt.data.energy = w; lt.data.keyframe_insert("energy", frame=fr)

# ---- sparks and debris: Geometry Nodes Simulation Zone ----
def gn_sparks(name, count, seed, speed, size, debris, bias_k=0.55):
    me = bpy.data.meshes.new(name); ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); ob.parent = anchor
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n, l = ng.nodes, ng.links
    gin = n.new("NodeGroupInput"); gout = n.new("NodeGroupOutput")
    pts = n.new("GeometryNodePoints"); pts.inputs["Count"].default_value = count
    # direction: random on the sphere, biased toward the camera (debris flies at the lens)
    rv = n.new("FunctionNodeRandomValue"); rv.data_type = "FLOAT_VECTOR"; rv.inputs["Seed"].default_value = seed
    rv.inputs[0].default_value = (-1, -1, -1); rv.inputs[1].default_value = (1, 1, 1)
    nrm = n.new("ShaderNodeVectorMath"); nrm.operation = "NORMALIZE"; l.new(rv.outputs[0], nrm.inputs[0])
    tocam = (Vector(camf[0]["pos"]) - ypos[0]).normalized()
    bias = n.new("ShaderNodeVectorMath"); bias.operation = "ADD"; bias.inputs[1].default_value = tuple(bias_k * tocam)
    l.new(nrm.outputs[0], bias.inputs[0])
    nrm2 = n.new("ShaderNodeVectorMath"); nrm2.operation = "NORMALIZE"; l.new(bias.outputs[0], nrm2.inputs[0])
    rs = n.new("FunctionNodeRandomValue"); rs.data_type = "FLOAT"; rs.inputs["Seed"].default_value = seed + 1
    rs.inputs["Min"].default_value = speed[0]; rs.inputs["Max"].default_value = speed[1]
    vel = n.new("ShaderNodeVectorMath"); vel.operation = "SCALE"
    l.new(nrm2.outputs[0], vel.inputs[0]); l.new(rs.outputs[0], vel.inputs["Scale"])
    st = n.new("GeometryNodeStoreNamedAttribute"); st.data_type = "FLOAT_VECTOR"; st.domain = "POINT"
    st.inputs["Name"].default_value = "vel"
    l.new(pts.outputs[0], st.inputs["Geometry"]); l.new(vel.outputs[0], st.inputs["Value"])
    # zone: x += v dt ; v *= (1 - drag dt)
    si = n.new("GeometryNodeSimulationInput"); so = n.new("GeometryNodeSimulationOutput"); si.pair_with_output(so)
    l.new(st.outputs[0], si.inputs["Geometry"])
    rd = n.new("GeometryNodeInputNamedAttribute"); rd.data_type = "FLOAT_VECTOR"; rd.inputs["Name"].default_value = "vel"
    dt = si.outputs["Delta Time"]
    step = n.new("ShaderNodeVectorMath"); step.operation = "SCALE"
    l.new(rd.outputs["Attribute"], step.inputs[0]); l.new(dt, step.inputs["Scale"])
    sp = n.new("GeometryNodeSetPosition"); l.new(si.outputs["Geometry"], sp.inputs["Geometry"]); l.new(step.outputs[0], sp.inputs["Offset"])
    dr = n.new("ShaderNodeMath"); dr.operation = "MULTIPLY_ADD"; dr.inputs[1].default_value = -0.35; dr.inputs[2].default_value = 1.0
    l.new(dt, dr.inputs[0])
    nv = n.new("ShaderNodeVectorMath"); nv.operation = "SCALE"; l.new(rd.outputs["Attribute"], nv.inputs[0]); l.new(dr.outputs[0], nv.inputs["Scale"])
    st2 = n.new("GeometryNodeStoreNamedAttribute"); st2.data_type = "FLOAT_VECTOR"; st2.domain = "POINT"; st2.inputs["Name"].default_value = "vel"
    l.new(sp.outputs[0], st2.inputs["Geometry"]); l.new(nv.outputs[0], st2.inputs["Value"])
    l.new(st2.outputs[0], so.inputs["Geometry"])
    # instances
    iop = n.new("GeometryNodeInstanceOnPoints"); l.new(so.outputs["Geometry"], iop.inputs["Points"])
    rd2 = n.new("GeometryNodeInputNamedAttribute"); rd2.data_type = "FLOAT_VECTOR"; rd2.inputs["Name"].default_value = "vel"
    rsz = n.new("FunctionNodeRandomValue"); rsz.data_type = "FLOAT"; rsz.inputs["Seed"].default_value = seed + 2
    rsz.inputs["Min"].default_value = size[0]; rsz.inputs["Max"].default_value = size[1]
    if debris:
        ico = n.new("GeometryNodeMeshIcoSphere"); ico.inputs["Radius"].default_value = 0.5; ico.inputs["Subdivisions"].default_value = 1
        shape = n.new("GeometryNodeTransform"); shape.inputs["Scale"].default_value = (1.0, 0.55, 0.28)
        l.new(ico.outputs["Mesh"], shape.inputs["Geometry"])
        rr = n.new("FunctionNodeRandomValue"); rr.data_type = "FLOAT_VECTOR"; rr.inputs["Seed"].default_value = seed + 3
        rr.inputs[0].default_value = (0, 0, 0); rr.inputs[1].default_value = (6.3, 6.3, 6.3)
        tm = n.new("GeometryNodeInputSceneTime")
        spin = n.new("ShaderNodeVectorMath"); spin.operation = "SCALE"; l.new(rr.outputs[0], spin.inputs[0]); l.new(tm.outputs["Seconds"], spin.inputs["Scale"])
        rot = n.new("ShaderNodeVectorMath"); rot.operation = "ADD"; l.new(rr.outputs[0], rot.inputs[0]); l.new(spin.outputs[0], rot.inputs[1])
        e2r = n.new("FunctionNodeEulerToRotation"); l.new(rot.outputs[0], e2r.inputs[0])
        l.new(e2r.outputs[0], iop.inputs["Rotation"])
        l.new(rsz.outputs[0], iop.inputs["Scale"])
    else:
        shape = n.new("GeometryNodeMeshCylinder"); shape.inputs["Vertices"].default_value = 5
        shape.inputs["Radius"].default_value = 0.5; shape.inputs["Depth"].default_value = 1.0
        al = n.new("FunctionNodeAlignRotationToVector"); al.axis = "Z"; l.new(rd2.outputs["Attribute"], al.inputs["Vector"])
        l.new(al.outputs[0], iop.inputs["Rotation"])
        ln = n.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; l.new(rd2.outputs["Attribute"], ln.inputs[0])
        streak = n.new("ShaderNodeMath"); streak.operation = "MULTIPLY"; streak.inputs[1].default_value = 1 / 24 * 0.8
        l.new(ln.outputs["Value"], streak.inputs[0])
        cmb = n.new("ShaderNodeCombineXYZ"); l.new(rsz.outputs[0], cmb.inputs[0]); l.new(rsz.outputs[0], cmb.inputs[1]); l.new(streak.outputs[0], cmb.inputs[2])
        l.new(cmb.outputs[0], iop.inputs["Scale"])
    l.new(shape.outputs[0], iop.inputs["Instance"])
    sm = n.new("GeometryNodeSetMaterial"); l.new(iop.outputs[0], sm.inputs["Geometry"])
    l.new(sm.outputs[0], gout.inputs[0])
    mod = ob.modifiers.new("gn", "NODES"); mod.node_group = ng
    return ob, sm

FG = "--fg" in argv
if FG:   # foreground layer: only pieces thrown at the lens; the fireball is a holdout so they appear as they leave it
    sp_ob, sp_sm = gn_sparks("fg_sparks", 900, 31, (80, 600), (0.5, 1.6), False, 1.6)
    db_ob, db_sm = gn_sparks("fg_debris", 75, 37, (60, 420), (10, 35), True, 1.5)
else:
  sp_ob, sp_sm = gn_sparks("sparks", opt("--nsparks", 1400), 11, (20, 170), (0.25, 0.7), False)
  db_ob, db_sm = gn_sparks("debris", opt("--ndebris", 90), 23, (30, 190), (3, 10), True)
ms = bpy.data.materials.new("spark"); ms.use_nodes = True
b = ms.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0, 0, 0, 1)
b.inputs["Emission Color"].default_value = (1.0, 0.55, 0.18, 1); b.inputs["Emission Strength"].default_value = opt("--spark_em", 25.0)
sp_sm.inputs["Material"].default_value = ms
md = bpy.data.materials.new("debris"); md.use_nodes = True
b = md.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0.18, 0.15, 0.12, 1)
b.inputs["Metallic"].default_value = 0.6; b.inputs["Roughness"].default_value = 0.5
b.inputs["Emission Color"].default_value = (1.0, 0.35, 0.08, 1); b.inputs["Emission Strength"].default_value = 0.6
db_sm.inputs["Material"].default_value = md

if FG:
    md.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.25
    md.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.08, 0.07, 0.065, 1)
    for o in [o for o in sc.objects if o.type == "VOLUME"]:   # holdout did not stop volume emission: drop the fire entirely
        bpy.data.objects.remove(o, do_unlink=True)
# ---- compositor: Glare (fog glow) on top of the beauty ----
from bpy_extras.object_utils import world_to_camera_view
for fr in (1, 24, 60, 91):
    sc.frame_set(fr); print("PROJ", fr, tuple(round(x, 3) for x in world_to_camera_view(sc, cam, anchor.matrix_world.translation)), "grids", [g.name for g in vol.grids] if vol.grids.load() else "noload", flush=True)
try:
    if "--nocomp" in argv: raise RuntimeError("nocomp")
    ct = bpy.data.node_groups.new("comp", "CompositorNodeTree"); sc.compositing_node_group = ct
    ct.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ct.nodes.new("CompositorNodeRLayers"); gl = ct.nodes.new("CompositorNodeGlare"); go = ct.nodes.new("NodeGroupOutput")
    for k, v in (("Type", "Fog Glow"), ("Quality", "High"), ("Threshold", 8.0), ("Size", 0.45), ("Strength", 0.3), ("Saturation", 1.0)):
        if k in gl.inputs:
            try: gl.inputs[k].default_value = v
            except Exception as ex: print("glare", k, ex)
    ct.links.new(rl.outputs["Image"], gl.inputs["Image"]); ct.links.new(gl.outputs["Image"], go.inputs[0])
    print("GLARE inputs", [i.name for i in gl.inputs])
except Exception as ex:
    print("COMPOSITOR setup failed:", ex)

sc.render.image_settings.file_format = "OPEN_EXR"
sc.render.image_settings.color_depth = "16"; sc.render.image_settings.exr_codec = "DWAA"
sc.render.image_settings.color_mode = "RGBA"
if SAVE_BLEND: bpy.ops.wm.save_as_mainfile(filepath=opt("--blend", ROOT + "/cut05_explosion.blend"))

os.makedirs(OUT, exist_ok=True)
frames = range(1, NF + 1) if FRAMES == "all" else [int(x) for x in FRAMES.split(",")]
for fr in frames:   # sim zone needs every frame evaluated in order
    pass
for fr in range(1, max(frames) + 1):
    sc.frame_set(fr)
    if fr in frames:
        sc.render.filepath = f"{OUT}/cut05_expl_{fr:04d}.exr"
        bpy.ops.render.render(write_still=True)
        print("RENDERED", fr, flush=True)
print("DONE")
