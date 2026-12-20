import bpy, json, sys
sc = bpy.context.scene
cam = sc.camera
out = {"file": bpy.data.filepath, "fps": sc.render.fps/sc.render.fps_base, "frames":[sc.frame_start, sc.frame_end],
 "res":[sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage], "engine": sc.render.engine,
 "camera": cam.name if cam else None, "unit": sc.unit_settings.scale_length,
 "cam_lens": cam.data.lens if cam else None, "sensor": cam.data.sensor_width if cam else None,
 "cam_anim": bool(cam and cam.animation_data and cam.animation_data.action), "cam_parent": cam.parent.name if cam and cam.parent else None,
 "cam_constraints":[c.type+":"+str(getattr(c,'target',None) and c.target.name) for c in cam.constraints] if cam else [],
 "world": sc.world.name if sc.world else None, "view_layers":[v.name for v in sc.view_layers], "objs":[]}
for o in bpy.data.objects:
    if o.parent is None:
        d = [round(x,2) for x in o.dimensions]
        out["objs"].append([o.name, o.type, [round(x,1) for x in o.matrix_world.translation], d, len(o.children), bool(o.animation_data and o.animation_data.action), o.hide_render])
for f in [sc.frame_start, (sc.frame_start+sc.frame_end)//2, sc.frame_end]:
    sc.frame_set(f); out.setdefault("cam_at",[]).append([f,[round(x,2) for x in cam.matrix_world.translation],[round(x,3) for x in cam.matrix_world.to_euler()], round(cam.data.lens,1)])
print("INSPECT_JSON"+json.dumps(out))
