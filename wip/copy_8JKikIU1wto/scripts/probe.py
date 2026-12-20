import bpy
for f in [r"D:\ai_tmp\copy_8JKikIU1wto\models\frigate_hero_states.blend", r"D:\ai_tmp\copy_8JKikIU1wto\models\carrier_hero_states.blend"]:
    bpy.ops.wm.open_mainfile(filepath=f)
    for o in bpy.data.objects:
        if o.type in ('MESH','EMPTY') and o.parent is None:
            print("OBJ", f[-30:], o.name, o.type, tuple(round(x,2) for x in o.dimensions), tuple(round(x,2) for x in o.location), [c.name for c in o.children][:4], [m.name for m in getattr(o.data,'materials',[])][:6])
