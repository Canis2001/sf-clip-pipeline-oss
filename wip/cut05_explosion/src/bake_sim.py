# Cut 5 (S5) destroyer blast: Mantaflow gas bake in a 12 m local box (scaled to world metres at render time).
# usage: blender -b --factory-startup -P bake_sim.py -- <cache_dir> [--res 128] [--frames 96] [--seed 5]
import math, os, random, sys
import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CACHE = os.path.abspath(argv[0])
def opt(n, d): return type(d)(argv[argv.index(n) + 1]) if n in argv else d
RES, NF, SEED = opt("--res", 128), opt("--frames", 96), opt("--seed", 5)
BURN, CORE_END, FUEL = opt("--burn", 0.55), opt("--core_end", 5), opt("--fuel", 2.6)
rnd = random.Random(SEED)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, NF
sc.use_gravity = False

bpy.ops.mesh.primitive_cube_add(size=12, location=(0, 0, 0))
dom = bpy.context.object; dom.name = "domain"
d = dom.modifiers.new("fluid", "FLUID"); d.fluid_type = "DOMAIN"; d = d.domain_settings
d.domain_type = "GAS"; d.resolution_max = RES; d.cache_directory = CACHE; d.cache_type = "ALL"
d.cache_frame_start, d.cache_frame_end = 1, NF
d.use_adaptive_domain = False
d.alpha = 0.0; d.beta = 0.25
d.vorticity = 0.25
d.use_noise = False
d.flame_vorticity = 0.9; d.burning_rate = BURN; d.flame_smoke = 1.6; d.flame_ignition = 1.2; d.flame_max_temp = 3.5
d.flame_smoke_color = (0.35, 0.3, 0.28)
d.use_dissolve_smoke = True; d.dissolve_speed = 140; d.use_dissolve_smoke_log = True
d.time_scale = 0.8

# a hot core plus ~18 outward lobes: a lumpy sphere that keeps expanding
lobes = [((0, 0, 0), 0.9, (0, 0, 0), 1, CORE_END)]
for k in range(18):
    th, ph = rnd.uniform(0, 2 * math.pi), math.acos(rnd.uniform(-1, 1))
    v = (math.sin(ph) * math.cos(th), math.sin(ph) * math.sin(th), math.cos(ph))
    sp = rnd.uniform(7, 13)
    lobes.append((tuple(0.5 * c for c in v), rnd.uniform(0.3, 0.55), tuple(sp * c for c in v), 1 + k % 3, 5 + k % 5))
for k, (p, r, vel, f0, f1) in enumerate(lobes):
    bpy.ops.mesh.primitive_ico_sphere_add(radius=r, subdivisions=2, location=p)
    e = bpy.context.object; e.name = f"burst{k}"
    fm = e.modifiers.new("fluid", "FLUID"); fm.fluid_type = "FLOW"; f = fm.flow_settings
    f.flow_type = "BOTH"; f.flow_behavior = "INFLOW"; f.flow_source = "MESH"
    f.fuel_amount = FUEL; f.temperature = 3.2; f.density = 1.0; f.surface_distance = 0.5
    f.use_initial_velocity = True; f.velocity_factor = 0.0; f.velocity_coord = vel
    for fr, on in ((1, True), (f1, True), (f1 + 1, False)):
        f.use_inflow = on; f.keyframe_insert("use_inflow", frame=fr)

bpy.ops.object.select_all(action="DESELECT")
dom.select_set(True); bpy.context.view_layer.objects.active = dom
print("BAKE start", RES, NF, flush=True)
with bpy.context.temp_override(object=dom, active_object=dom):
    bpy.ops.fluid.bake_all()
print("BAKE done", CACHE, flush=True)
