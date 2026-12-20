import bpy
from bpy_extras.object_utils import world_to_camera_view as w2c
sc=bpy.context.scene; sc.frame_set(106); cam=sc.camera
vl=sc.view_layers["FLEET"]
for o in sc.objects:
    if o.type=='MESH' and not o.hide_render:
        p=w2c(sc,cam,o.matrix_world.translation)
        if 0<p.z<3000 and -0.5<p.x<1.5: print("DBG6", o.name, [round(x,2) for x in p], [c.name for c in o.users_collection])
