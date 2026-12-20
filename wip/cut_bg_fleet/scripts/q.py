import bpy
sc=bpy.context.scene; c=sc.camera
print("Q", sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure, c.data.clip_start, c.data.clip_end, c.data.sensor_fit, [ (l.name,l.type,l.energy) for l in bpy.data.lights], sc.use_nodes if hasattr(sc,'use_nodes') else None)
