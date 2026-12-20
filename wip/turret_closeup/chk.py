import bpy, math
bpy.ops.wm.open_mainfile(filepath="D:/ai_tmp/turret_closeup/asset/turret_yellow_asset.blend")
sc=bpy.context.scene
w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True; w.node_tree.nodes["Background"].inputs["Color"].default_value=(0.02,0.02,0.03,1)
sd=bpy.data.lights.new("s",'SUN'); sd.energy=5; so=bpy.data.objects.new("s",sd); sc.collection.objects.link(so); so.rotation_euler=(math.radians(55),0,math.radians(35))
cd=bpy.data.cameras.new("c"); cd.lens=40; c=bpy.data.objects.new("c",cd); sc.collection.objects.link(c); sc.camera=c
c.location=(16,-14,7); c.rotation_euler=(math.radians(75),0,math.radians(48))
sc.frame_set(24)
r=sc.render; r.engine='CYCLES'; sc.cycles.samples=48; sc.cycles.device='GPU'; r.resolution_x=1280; r.resolution_y=720
r.filepath="D:/ai_tmp/turret_closeup/asset/check_yellow.png"
bpy.ops.render.render(write_still=True)
