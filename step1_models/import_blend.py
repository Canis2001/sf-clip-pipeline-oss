# A ship modelled elsewhere (OpenClaw's Blender build from the AI Studio blueprints) brought into models.blend in the
# same form build_from_spec.py makes: <as>, <as>_damaged, <as>_wreck, unit length along +Y, transforms applied,
# in the HERO_SHIPS collection. Every later stage (merge, fx, cel look, layers) then takes it unchanged.
# usage: blender -b --factory-startup -P import_blend.py -- <ship.blend> <out_dir> --as yellow_hero --into models.blend
import bpy, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import hero_lib as H
from mathutils import Matrix

argv = H.args(); SRC = os.path.abspath(argv[0]); OUT = os.path.abspath(argv[1]); os.makedirs(OUT, exist_ok=True)
AS = H.opt(argv, "--as", 1, "ship_hero"); INTO = H.opt(argv, "--into", 1, None)
if INTO and os.path.isfile(INTO):
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(INTO))
    for o in [o for o in bpy.data.objects if o.name == AS or o.name.startswith(AS + "_") or o.name == AS.replace("_hero", "_engine_glow")]:
        bpy.data.objects.remove(o, do_unlink=True)
else:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
sc = H.scene()
names = [AS, AS + "_damaged", AS + "_wreck"]
with bpy.data.libraries.load(SRC, link=False) as (src, dst):
    dst.objects = [n for n in src.objects if n in names]
got = {o.name: o for o in dst.objects if o}
missing = [n for n in names if n not in got]
if AS not in got:
    raise SystemExit(f"IMPORT_FAIL {SRC} has no object {AS} (has: {', '.join(src.objects)[:300]})")
for n in missing:  # a state that was not modelled falls back to the intact hull (the fx layer still hides the swap)
    c = got[AS].copy(); c.data = got[AS].data.copy(); c.name = n; got[n] = c
col = bpy.data.collections.get("HERO_SHIPS") or bpy.data.collections.new("HERO_SHIPS")
if col.name not in sc.collection.children: sc.collection.children.link(col)
for o in got.values():
    for c in list(o.users_collection): c.objects.unlink(o)
    col.objects.link(o)
    o.parent = None
    o.data = o.data.copy() if o.data.users > 1 else o.data
    o.data.transform(o.matrix_world); o.matrix_world = Matrix.Identity(4)   # bake the source transform into the mesh
L = got[AS].dimensions.y or 1.0
cen = sum((v.co for v in got[AS].data.vertices), got[AS].data.vertices[0].co * 0) / max(1, len(got[AS].data.vertices))
for k, n in enumerate(names):
    o = got[n]
    o.data.transform(Matrix.Translation((-cen.x, -cen.y, -cen.z)))
    o.data.transform(Matrix.Scale(1.0 / L, 4))                              # unit length, like spec-built ships
    o.location.x = 0.7 + 1.2 * k if INTO else 1.2 * k
    o["rest"] = (0.0, 0.0, 0.0); o["source"] = SRC; o["length_m_source"] = round(L, 2)
dst_path = os.path.abspath(INTO) if INTO else os.path.join(OUT, f"{AS}_states.blend")
bpy.ops.wm.save_as_mainfile(filepath=dst_path)
print("BLEND_SHIP_IMPORTED", dst_path, {n: len(got[n].data.polygons) for n in names}, "from", SRC, "length", round(L, 1), "filled:", missing)
