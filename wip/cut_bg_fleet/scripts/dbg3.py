import bpy
m=bpy.data.objects["planet1"].active_material; nt=m.node_tree
for n in nt.nodes:
    if n.type=="MIX": print("DBG3", n.name, n.data_type, n.blend_type, [(s.name,s.type,s.is_linked, s.enabled if hasattr(s,'enabled') else None) for s in n.inputs])
