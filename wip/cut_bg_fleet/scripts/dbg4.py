import bpy
sc=bpy.context.scene
for vl in sc.view_layers:
    def walk(lc,d=0):
        for c in lc.children:
            print("DBG4",vl.name," "*d+c.name,"excl",c.exclude,"hold",c.holdout,"objs",len(c.collection.objects), "hr", c.collection.hide_render); walk(c,d+1)
    walk(vl.layer_collection)
for o in bpy.data.collections["bgfleet_escorts"].objects: print("DBG4 esc",o.name,o.hide_render,[m.type for m in o.modifiers], len(o.data.vertices))
for c in bpy.data.collections:
    if c.name.startswith("proto"): print("DBG4 proto",c.name,[(o.name,o.type,o.hide_render) for o in c.objects])
