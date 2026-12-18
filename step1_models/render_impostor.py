# Impostor atlas of one ship: a ring of views (azimuth x elevation) per damage state, so crowd ships far from the
# camera are drawn as one textured card that turns to face the camera (no mesh in the scene).
# usage: blender -b models.blend -P render_impostor.py -- <out_dir> --as <name> [--views 12 5] [--tile 256]
#        [--states intact,damaged,wreck]
# out: <out_dir>/<state>.png (RGBA atlas, rows = elevations from low to high, columns = azimuths from the bow
#      counter-clockwise) and <out_dir>/meta.json {as, views, tile, radius, states, azimuths, elevations}.
# The atlas is colour only; the card's depth is taken as a sphere of `radius` (enough for crowd ships).
import bpy, sys, os, math, json
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(a[0])
def opt(k, d, n=1):
    if k not in a: return d
    i = a.index(k); return a[i + 1] if n == 1 else a[i + 1:i + 1 + n]
AS = opt("--as", "yellow_hero")
NAZ, NEL = [int(v) for v in opt("--views", ["12", "5"], 2)]
TILE = int(opt("--tile", "256"))
WANT = opt("--states", "intact,damaged,wreck").split(",")
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene

names = {"intact": AS, "damaged": AS + "_damaged", "wreck": AS + "_wreck"}
states = [s for s in WANT if names.get(s) in bpy.data.objects]
if not states:
    raise SystemExit(f"IMPOSTOR_FAIL no object named {AS} in this file")

def parts(root):  # the ship and everything parented under it (hulls built from specs are trees of parts)
    out = [root]
    for c in root.children_recursive: out.append(c)
    return out

def bounds(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
    c = sum(pts, Vector()) / len(pts)
    return c, max((p - c).length for p in pts)

for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try: sc.render.engine = eng; break
    except Exception: pass
sc.render.film_transparent = True
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
sc.render.resolution_x = sc.render.resolution_y = TILE; sc.render.resolution_percentage = 100
sc.view_settings.view_transform = "Standard"
# Light from every side: the card is seen from below as well (the views at -30 and -60 degrees came out black when only
# the scene's top lights were on). A key and fill from above, a bounce from below, and a soft grey sky for ambient.
for o in [o for o in sc.objects if o.type == "LIGHT"]: o.hide_render = True
for nm, rot, e in (("imp_key", (50, 0, 30), 4.0), ("imp_fill", (60, 0, 210), 1.2),
                   ("imp_under", (-130, 0, 120), 1.6), ("imp_rim", (90, 0, 300), 0.8)):
    ld = bpy.data.lights.new(nm, "SUN"); ld.energy = e
    ob = bpy.data.objects.new(nm, ld); sc.collection.objects.link(ob); ob.rotation_euler = [math.radians(x) for x in rot]
wo = bpy.data.worlds.new("imp_sky"); wo.use_nodes = True; sc.world = wo
bgn = wo.node_tree.nodes.get("Background")
if bgn: bgn.inputs["Color"].default_value = (0.45, 0.47, 0.5, 1); bgn.inputs["Strength"].default_value = 0.6
cd = bpy.data.cameras.new("imp_cam"); cd.type = "ORTHO"
cam = bpy.data.objects.new("imp_cam", cd); sc.collection.objects.link(cam); sc.camera = cam

azs = [360.0 * i / NAZ for i in range(NAZ)]
els = [-60.0 + 120.0 * j / max(1, NEL - 1) for j in range(NEL)] if NEL > 1 else [0.0]
meta = {"as": AS, "views": [NAZ, NEL], "tile": TILE, "states": {}, "azimuths": azs, "elevations": els}
all_mesh = [o for o in sc.objects if o.type == "MESH"]
for st in states:
    root = bpy.data.objects[names[st]]
    mine = set(parts(root))
    for o in all_mesh: o.hide_render = o not in mine
    c, r = bounds(list(mine))
    cd.ortho_scale = 2.1 * r; cd.clip_end = 20 * r
    tiles = []
    for j, el in enumerate(els):
        for i, az in enumerate(azs):
            d = Vector((math.cos(math.radians(el)) * math.cos(math.radians(az)),
                        math.cos(math.radians(el)) * math.sin(math.radians(az)), math.sin(math.radians(el))))
            cam.location = c + d * (6 * r)
            # the camera looks down its -Z with its Y as up ("-Z" with "Z" names one axis twice: Blender then
            # ignores the up axis and every azimuth of the top row came out the same)
            cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
            p = os.path.join(OUT, f"_{st}_{j}_{i}.png"); sc.render.filepath = p
            bpy.ops.render.render(write_still=True); tiles.append(p)
    # one atlas per state with Blender's own image API (no OpenCV inside Blender)
    W, H = TILE * NAZ, TILE * NEL
    px = [0.0] * (W * H * 4)
    for k, p in enumerate(tiles):
        im = bpy.data.images.load(p); src = list(im.pixels)
        ox, oy = (k % NAZ) * TILE, (k // NAZ) * TILE   # image rows start at the bottom: row 0 = lowest elevation
        for y in range(TILE):
            s = ((oy + y) * W + ox) * 4; px[s:s + TILE * 4] = src[y * TILE * 4:(y + 1) * TILE * 4]
        bpy.data.images.remove(im); os.remove(p)
    atlas = bpy.data.images.new(f"imp_{st}", W, H, alpha=True); atlas.pixels = px
    atlas.filepath_raw = os.path.join(OUT, f"{st}.png"); atlas.file_format = "PNG"; atlas.save()
    meta["states"][st] = f"{st}.png"; meta["radius"] = round(r, 4)
    print("IMPOSTOR_STATE", st, atlas.filepath_raw)
with open(os.path.join(OUT, "meta.json"), "w", encoding="utf-8") as f:
    json.dump(meta, f, indent=1)
print("IMPOSTOR_DONE", OUT, states)
