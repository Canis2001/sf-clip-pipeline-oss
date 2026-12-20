import bpy
m=bpy.data.objects["planet1"].active_material; nt=m.node_tree
mr=[n for n in nt.nodes if n.type=="MAP_RANGE" and n.inputs["Value"].links and n.inputs["Value"].links[0].from_node.type=="VECT_MATH"][0]
em=[n for n in nt.nodes if n.type=="EMISSION"][0]
nt.links.new(mr.outputs[0], em.inputs["Color"])
vl=bpy.context.scene.view_layers["BG"]
