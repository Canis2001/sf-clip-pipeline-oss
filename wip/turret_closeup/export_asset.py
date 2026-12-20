# Opens turret.blend, strips the scene down to the turret and re-tints it in the yellow battleship livery.
# Output: turret_yellow_asset.blend  (units: metres, +Z up, turret front = local +Y)
import bpy, math, os
OUT = "D:/ai_tmp/turret_closeup/asset/turret_yellow_asset.blend"
os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.wm.open_mainfile(filepath="D:/ai_tmp/turret_closeup/turret.blend")

def srgb(c):
    f = lambda v: (v/255/12.92) if v/255 <= 0.04045 else ((v/255 + 0.055)/1.055) ** 2.4
    return tuple(f(v) for v in c) + (1,)
MUSTARD, CHAR, ACC = srgb((226, 172, 58)), srgb((44, 46, 54)), srgb((214, 70, 38))

keep_prefix = ("turret_yaw", "gun_pivot", "recoil", "mantlet", "barrel", "ring", "muzzle", "mpt", "bore", "beam", "flash",
               "t_", "sensor", "hatch", "vent", "rplate", "rail", "splate", "sb", "locker", "ftile", "gblk", "slit",
               "fin", "mcol", "slot", "cable", "clamp", "mblk", "mbolt", "tbolt", "barbette", "bolt")
drop_exact = ("cam", "cam_target", "sun", "rim", "fill", "deck", "tower", "tower2", "tower_win", "tower2_win", "tower2_cap",
              "antenna", "lamp1", "hazard_ring", "hazard_inner")
for o in list(bpy.data.objects):
    n = o.name
    if n in drop_exact or n.startswith(("strip", "g", "pipe", "dgroove", "dvent")) and not n.startswith(("gun_pivot", "gblk")):
        bpy.data.objects.remove(o, do_unlink=True)

# re-tint: turret hull -> mustard, dark parts -> charcoal, accent lamp stays red-orange
for m in bpy.data.materials:
    if not m.use_nodes: continue
    if m.name.startswith("turret"):
        m.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.2
        for n in m.node_tree.nodes:
            if n.type == 'TEX_BRICK':
                n.inputs["Color1"].default_value = MUSTARD
                n.inputs["Color2"].default_value = tuple(c * 0.8 for c in MUSTARD[:3]) + (1,)
                n.inputs["Mortar"].default_value = tuple(c * 0.35 for c in MUSTARD[:3]) + (1,)
    elif m.name.startswith("dark"):
        b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = CHAR
    elif m.name.startswith("redlamp"):
        b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Emission Color"].default_value = ACC
# colour band: turret barbette ring keeps the hull grey in the original; give it charcoal too
for o in bpy.data.objects:
    if o.name.startswith(("barbette",)) and o.type == 'MESH':
        o.data.materials.clear(); o.data.materials.append(bpy.data.materials["dark"])

# neutral key/rim so the file previews sensibly; the host scene should delete these
col = bpy.data.collections.new("TURRET_ASSET"); bpy.context.scene.collection.children.link(col)
for o in list(bpy.context.scene.collection.objects):
    bpy.context.scene.collection.objects.unlink(o); col.objects.link(o)
root = bpy.data.objects.new("TURRET_ROOT", None); col.objects.link(root)
yaw = bpy.data.objects["turret_yaw"]
for o in col.objects:
    if o.parent is None and o is not root and o.name != "gun_pivot":
        o.parent = root
root["spec"] = ("units=m, +Z up, front=+Y. animate: turret_yaw.rotation_euler[2] (yaw), gun_pivot.rotation_euler[0] (pitch, +=up), "
                "recoil.location[1] (slide back = negative). muzzle empties: mpt-0.85, mpt0.85 (beams/flash lights are children, keyed f24+). "
                "footprint: barbette dia 9.2 m, turret house 7.0 m wide, barrels to +Y 13.5 m from yaw axis")
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("ASSET_SAVED", OUT, [o.name for o in col.objects][:8], len(col.objects))
