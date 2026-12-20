import bpy, mathutils
pl=bpy.data.objects["planet1"]; m=pl.active_material
print("DBG mods", [x.type for x in pl.modifiers], "scale", tuple(pl.scale), "mats", [s.material.name for s in pl.material_slots])
for n in m.node_tree.nodes:
    if n.type=="VECT_MATH": print("DBG dot", n.operation, tuple(n.inputs[1].default_value), [l.from_node.type+":"+l.from_socket.name for l in n.inputs[0].links])
me=pl.data; print("DBG normals sample", [tuple(round(c,2) for c in p.normal) for p in me.polygons[:3]], len(me.polygons))
