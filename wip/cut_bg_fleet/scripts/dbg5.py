import bpy
from bpy_extras.object_utils import world_to_camera_view as w2c
sc=bpy.context.scene; pl=bpy.data.objects["planet1"]; cam=sc.camera
print("DBG5 anim", pl.animation_data and pl.animation_data.action and pl.animation_data.action.name, "parent", pl.parent, [c.type for c in pl.constraints])
for f in (5,17,29):
    sc.frame_set(f); print("DBG5", f, [round(x) for x in pl.matrix_world.translation], [round(x,3) for x in w2c(sc,cam,pl.matrix_world.translation)], [round(x) for x in cam.matrix_world.translation], round(cam.data.lens,1))
