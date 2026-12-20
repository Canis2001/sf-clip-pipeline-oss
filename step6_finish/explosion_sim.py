# A real (simulated) explosion made once and reused: Mantaflow fire + smoke from a sudden burst, rendered with
# Cycles on a transparent film as an RGBA PNG sequence. The edit layer lays it over the hit point (harness/merge.py,
# overlay type "explosion_real"), so no shot ever simulates or renders fire again.
# usage: blender -b --factory-startup -P explosion_sim.py -- <out_dir> [--res 160] [--frames 84] [--px 640] [--seed 3]
import math
import os
import random
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0])


def opt(name, default):
    return type(default)(argv[argv.index(name) + 1]) if name in argv else default


RES, NF, PX, SEED = opt("--res", 160), opt("--frames", 84), opt("--px", 640), opt("--seed", 3)
rnd = random.Random(SEED)
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, NF
cache = os.path.join(OUT, "_cache")

# domain: a 10 m box, the burst near its centre; fire rises nowhere (space): gravity off
bpy.ops.mesh.primitive_cube_add(size=10, location=(0, 0, 0))
dom = bpy.context.object; dom.name = "domain"
m = dom.modifiers.new("fluid", "FLUID"); m.fluid_type = "DOMAIN"
d = m.domain_settings
d.domain_type = "GAS"; d.resolution_max = RES; d.cache_directory = cache; d.cache_type = "ALL"
d.cache_frame_start, d.cache_frame_end = 1, NF
d.use_adaptive_domain = False
if hasattr(d, "gravity"): d.gravity = (0, 0, 0)
sc.use_gravity = False
d.alpha = 0.0; d.beta = 0.6                     # no buoyancy from density, heat pushes out a little
d.vorticity = 0.35; d.use_noise = True; d.noise_scale = 2; d.noise_strength = 1.4
d.flame_vorticity = 0.6; d.burning_rate = 0.3; d.flame_smoke = 1.2; d.flame_ignition = 1.3; d.flame_max_temp = 3.2
d.dissolve_speed = 70; d.use_dissolve_smoke = True; d.use_dissolve_smoke_log = True

# emitters: a main ball and a few lobes that fire outward for a handful of frames (an uneven, lumpy blast)
lobes = [((0, 0, 0), 0.7, (0, 0, 0))]
for k in range(11):
    th, ph = rnd.uniform(0, 2 * math.pi), math.acos(rnd.uniform(-1, 1))
    v = (math.sin(ph) * math.cos(th), math.sin(ph) * math.sin(th), math.cos(ph))
    lobes.append((tuple(0.35 * c for c in v), rnd.uniform(0.25, 0.4), tuple(rnd.uniform(10, 15) * c for c in v)))
for k, (p, r, vel) in enumerate(lobes):
    bpy.ops.mesh.primitive_ico_sphere_add(radius=r, subdivisions=2, location=p)
    e = bpy.context.object; e.name = f"burst{k}"; e.hide_render = True
    fm = e.modifiers.new("fluid", "FLUID"); fm.fluid_type = "FLOW"
    f = fm.flow_settings
    f.flow_type = "BOTH"; f.flow_behavior = "INFLOW"; f.flow_source = "MESH"
    f.fuel_amount = 2.2; f.temperature = 3.0; f.density = 1.0; f.surface_distance = 0.6
    f.use_initial_velocity = True; f.velocity_factor = 0.0; f.velocity_coord = vel
    for fr, on in ((1, True), (9 + k % 4, True), (11 + k % 4, False)):
        f.use_inflow = on; f.keyframe_insert("use_inflow", frame=fr)

print("SIM_BAKE res", RES, "frames", NF)
bpy.context.view_layer.objects.active = dom
bpy.ops.fluid.bake_all()
print("SIM_BAKED")

# shading: blackbody fire + warm-grey smoke that goes dark as it cools
mat = bpy.data.materials.new("blast"); mat.use_nodes = True
N = mat.node_tree.nodes; L = mat.node_tree.links
for n in list(N):
    N.remove(n)
out = N.new("ShaderNodeOutputMaterial")
pv = N.new("ShaderNodeVolumePrincipled")
pv.inputs["Color"].default_value = (0.5, 0.45, 0.4, 1)
pv.inputs["Density"].default_value = 2.2
pv.inputs["Blackbody Intensity"].default_value = 1.0
fl = N.new("ShaderNodeAttribute"); fl.attribute_name = "flame"
mr = N.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.0; mr.inputs["From Max"].default_value = 1.0
mr.inputs["To Min"].default_value = 0.0; mr.inputs["To Max"].default_value = 9.0
L.new(fl.outputs["Fac"], mr.inputs["Value"]); L.new(mr.outputs["Result"], pv.inputs["Emission Strength"])
tp = N.new("ShaderNodeAttribute"); tp.attribute_name = "temperature"
tm = N.new("ShaderNodeMath"); tm.operation = "MULTIPLY"; tm.inputs[1].default_value = 850.0
L.new(tp.outputs["Fac"], tm.inputs[0]); L.new(tm.outputs[0], pv.inputs["Temperature"])
pv.inputs["Blackbody Intensity"].default_value = 0.0
ramp = N.new("ShaderNodeValToRGB"); cr = ramp.color_ramp   # flame 0..1 -> deep red, orange, yellow, white-hot core
cr.elements[0].position = 0.0; cr.elements[0].color = (0.35, 0.03, 0.0, 1)
cr.elements[1].position = 1.0; cr.elements[1].color = (1.0, 0.95, 0.8, 1)
for pos, col in ((0.3, (1.0, 0.22, 0.02, 1)), (0.6, (1.0, 0.55, 0.08, 1)), (0.85, (1.0, 0.8, 0.35, 1))):
    e_ = cr.elements.new(pos); e_.color = col
L.new(fl.outputs["Fac"], ramp.inputs["Fac"]); L.new(ramp.outputs["Color"], pv.inputs["Emission Color"])
L.new(pv.outputs["Volume"], out.inputs["Volume"])
dom.data.materials.append(mat)

# light the smoke from one side (a nearby star) so it reads as volume, not a flat cut-out
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = 3.0; ld.angle = 0.1
lo = bpy.data.objects.new("sun", ld); sc.collection.objects.link(lo); lo.rotation_euler = (0.9, 0.2, 0.7)
cd = bpy.data.cameras.new("cam"); cd.lens = 50; cd.sensor_width = 36
co = bpy.data.objects.new("cam", cd); sc.collection.objects.link(co); sc.camera = co
co.location = (0, -19, 0); co.rotation_euler = (math.pi / 2, 0, 0)
w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0; sc.world = w

r = sc.render
r.engine = "CYCLES"; sc.cycles.samples = 48; sc.cycles.use_denoising = True
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"; prefs.get_devices()
    for dv in prefs.devices:
        dv.use = True
    sc.cycles.device = "GPU"
except Exception as ex:  # noqa: BLE001
    print("GPU not set:", ex)
sc.cycles.volume_bounces = 2; sc.cycles.volume_step_rate = 2.0
r.film_transparent = True; r.resolution_x = r.resolution_y = PX
r.image_settings.file_format = "PNG"; r.image_settings.color_mode = "RGBA"
sc.view_settings.view_transform = "Standard"
r.filepath = os.path.join(OUT, "")
r.use_file_extension = True
for fr in range(1, NF + 1):
    sc.frame_set(fr)
    r.filepath = os.path.join(OUT, f"{fr:04d}")
    bpy.ops.render.render(write_still=True)
print("SIM_DONE", OUT)
