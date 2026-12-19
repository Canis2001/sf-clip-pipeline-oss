# 工程① 仕様書(JSON, SHIP_SPEC.md)から艦を組み立て、無傷/破損/残骸の3状態を作って .blend に保存する。
# usage: blender -b --factory-startup -P build_from_spec.py -- <spec.json> <out_dir> --as blue_hero [--greebles 0.12] [--into models.blend]
#   --into: 既存の models.blend を開き、そこへ <as> 系の物を置き換えて保存（他の艦はそのまま）
import bpy, bmesh, sys, os, json, math, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import hero_lib as H
from mathutils import Vector

argv = H.args(); SPEC = json.load(open(argv[0], encoding="utf-8-sig")); OUT = os.path.abspath(argv[1]); os.makedirs(OUT, exist_ok=True)
AS = H.opt(argv, "--as", 1, SPEC["name"]); INTO = H.opt(argv, "--into", 1, None)
H.GREEBLE_SCALE = float(H.opt(argv, "--greebles", 1, "1.0"))
if INTO:
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(INTO))
    for o in [o for o in bpy.data.objects if o.name == AS or o.name.startswith(AS + "_") or o.name == AS.replace("_hero", "_engine_glow")]:
        bpy.data.objects.remove(o, do_unlink=True)
else:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
sc = H.scene()

def srgb(c): return tuple(((v / 255) / 12.92) if v / 255 <= 0.04045 else (((v / 255) + 0.055) / 1.055) ** 2.4 for v in c)
M = bpy.data.materials
base = H.base_materials() if "gunmetal" not in M else {"dark": M["gunmetal"], "window": M["window"], "engine": M["engine"]}
pal = SPEC.get("palette", {})
paint_name = "paint_blue" if "blue" in AS else ("paint_yellow" if "yellow" in AS else f"paint_{AS}")
mats = {"dark": base["dark"], "window": base["window"], "engine": base["engine"],
        "paint": M.get(paint_name) or H.hull_paint(paint_name, srgb(pal.get("paint", (150, 150, 160)))),
        "trim": M.get(f"trim_{AS}") or H.simple(f"trim_{AS}", srgb(pal.get("trim", (120, 124, 130))), 0.8, 0.4)}
mats["accent"] = M.get(f"accent_{AS}") or H.simple(f"accent_{AS}", srgb(tuple(pal.get("accent", (232, 236, 240)))[:3]), 0.1, 0.5)   # white stripes / light belly
def _glow(name, col):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes
    for n in list(N): N.remove(n)
    o = N.new("ShaderNodeOutputMaterial"); e = N.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*col, 1); e.inputs["Strength"].default_value = 4.0
    m.node_tree.links.new(e.outputs[0], o.inputs["Surface"]); return m
mats["glow"] = M.get(f"glow_{AS}") or _glow(f"glow_{AS}", srgb(tuple(pal.get("glow", (90, 230, 255)))[:3]))   # cyan light lines
char = M.get("char") or H.simple("char", (0.02, 0.018, 0.016), 0.2, 0.9)

def mirrored(p):
    if not p.get("mirror"): return [(p["id"], 1)]
    return [(p["id"] + "_L", -1), (p["id"] + "_R", 1)]
def mx(v, s): return (v[0] * s, v[1], v[2])

def build_part(p, pid, s):
    t = p["type"]; out = []; glows = []; m = mats.get(p.get("mat", "paint"), mats["paint"])
    if t == "loft":
        ob = H.loft(pid, [tuple(st) for st in p["stations"]]); ob.location = mx(p.get("pos", (0, 0, 0)), s); out.append(ob)
    elif t == "wing":
        bm = bmesh.new(); z = p.get("z", 0.0); th = p.get("thickness", 0.01) / 2
        vs = [bm.verts.new((x * s, y, z + d)) for x, y in p["planform"] for d in (-th, th)]
        bmesh.ops.convex_hull(bm, input=vs); ob = H.new_obj(pid, bm)
        bv = ob.modifiers.new("bevel", "BEVEL"); bv.width = th * 0.4; out.append(ob)
    elif t == "box":
        out.append(H.box(pid, mx(p["pos"], s), p["size"], [math.radians(a) * (s if i == 2 else 1) for i, a in enumerate(p.get("rot_deg", (0, 0, 0)))]))
    elif t == "cyl":
        rot = {"X": (0, math.pi / 2, 0), "Y": (math.pi / 2, 0, 0), "Z": (0, 0, 0)}[p.get("axis", "Z")]
        out.append(H.cyl(pid, mx(p["pos"], s), p["r"], p["depth"], rot=rot, r2=p.get("r2")))
    elif t == "turret":
        out += H.turret(pid, mx(p["pos"], s), p.get("scale", 1.0), p.get("barrels", 2), facing=math.pi if p.get("facing") == "aft" else 0.0, mats=mats); m = None
    elif t == "engine":
        parts, gl = H.engines(pid, [mx(v, s) for v in p["spots"]], p["r"], mats, depth=p.get("depth", 0.08)); out += parts; glows += gl; m = None
    if m is not None:
        for o in out: o.data.materials.append(m)
    return out, glows

parts, glows = {}, []
for p in SPEC["parts"]:
    for pid, s in mirrored(p):
        objs, gl = build_part(p, f"{AS}_p_{pid}", s); glows += gl
        parts[pid] = {"objs": objs, "greeble": p.get("greeble", p["type"] == "loft")}

# greebles: one deterministic scatter over the greeble parts, then each greeble is assigned to the part it sits on
gp = [o for v in parts.values() if v["greeble"] for o in v["objs"]]
if gp:
    gspec = SPEC.get("greebles", {}); n = max(int(gspec.get("count", 300) * H.GREEBLE_SCALE), 1)
    tmp = H.join(gp, f"{AS}_gbase")   # join consumes the parts: they are rebuilt below
    gr = H.greeble(tmp, n, mats, seed=gspec.get("seed", 1))
    bpy.data.objects.remove(tmp, do_unlink=True)
    for p in SPEC["parts"]:   # rebuild the greeble parts that join consumed
        for pid, s in mirrored(p):
            if parts[pid]["greeble"]: parts[pid]["objs"] = build_part(p, f"{AS}_p_{pid}", s)[0]
    host = [k for k, v in parts.items() if v["greeble"]][0]
    parts[host]["objs"] += gr

dmg = SPEC.get("damage", {})
def state(name, drop, dent):
    objs = []
    for pid, v in parts.items():
        if pid in drop: continue
        for o in v["objs"]:
            c = o.copy(); c.data = o.data.copy(); sc.collection.objects.link(c); objs.append(c)
    ob = H.join(objs, name)
    if dent:
        if "char" not in [m.name for m in ob.data.materials if m]: ob.data.materials.append(char)
        ci = [m.name for m in ob.data.materials].index("char")
        bm = bmesh.new(); bm.from_mesh(ob.data); bm.normal_update()
        for bp in dmg.get("breach_points", []):
            c = Vector(bp); r = dent
            for v in bm.verts:
                d = (v.co - c).length
                if d < r: v.co -= v.normal * (r - d) * 0.35
            for f in bm.faces:
                if (f.calc_center_median() - c).length < r * 1.25: f.material_index = ci
        bm.to_mesh(ob.data); bm.free()
    return ob

lose = set(dmg.get("lose_on_damage", [])); det = set(dmg.get("detach_on_wreck", []))
lose |= {pid for pid in parts if any(pid == f"{l}_L" or pid == f"{l}_R" for l in lose)}
intact = state(AS, set(), 0)
damaged = state(AS + "_damaged", lose, 0.035)
wreck = state(AS + "_wreck", lose | det, 0.06)
debris = []
for pid in det:
    if pid in parts and pid not in lose:
        objs = [o.copy() for o in parts[pid]["objs"]]
        for c, o in zip(objs, parts[pid]["objs"]): c.data = o.data.copy(); sc.collection.objects.link(c)
        d = H.join(objs, f"{AS}_wd_{pid}")
        cen = sum((Vector(b) for b in d.bound_box), Vector()) / 8   # origin at the part's centre so it can tumble
        d.data.transform(__import__("mathutils").Matrix.Translation(-cen)); d.location = cen; d["rest"] = tuple(cen)
        if "char" not in [m.name for m in d.data.materials if m]: d.data.materials.append(char)
        debris.append(d)
glow = H.join(glows, AS.replace("_hero", "") + "_engine_glow") if glows else None
if glow:  # the join keeps the first disc's turn (90 deg about X) as the object's own: bake it into the mesh, or any
    # code that resets location/rotation swings every nozzle glow off the hull (the white ovals hanging under the ship)
    glow.data.transform(glow.matrix_world); glow.matrix_world = __import__("mathutils").Matrix.Identity(4)

for v in parts.values():
    for o in v["objs"]:
        if o.name in bpy.data.objects: bpy.data.objects.remove(o, do_unlink=True)
col = bpy.data.collections.get("HERO_SHIPS") or bpy.data.collections.new("HERO_SHIPS")
if col.name not in sc.collection.children: sc.collection.children.link(col)
row = [intact, damaged, wreck] + debris + ([glow] if glow else [])
for ob in row:
    for c in list(ob.users_collection): c.objects.unlink(ob)
    col.objects.link(ob)
for k, ob in enumerate((intact, damaged, wreck)): ob.location.x = 0.7 + 1.2 * k if INTO else 1.2 * k   # side by side for viewing
for d in debris: d.location.x += wreck.location.x
if glow: glow.location.x = intact.location.x
dst = os.path.abspath(INTO) if INTO else os.path.join(OUT, f"{AS}_states.blend")
bpy.ops.wm.save_as_mainfile(filepath=dst)
print("SPEC_SHIP_SAVED", dst, {o.name: len(o.data.polygons) for o in (intact, damaged, wreck)}, "debris", [d.name for d in debris])
