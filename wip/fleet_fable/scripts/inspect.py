import bpy,sys
from mathutils import Vector
for p in sys.argv[sys.argv.index('--')+1:]:
    bpy.ops.wm.open_mainfile(filepath=p)
    print('FILE',p,'engine',bpy.context.scene.render.engine)
    print(' collections',[ (c.name,len(c.all_objects)) for c in bpy.data.collections])
    roots=[o for o in bpy.data.objects if o.parent is None]
    print(' roots',[(o.name,o.type,tuple(round(x,3) for x in o.scale)) for o in roots])
    mn=Vector((1e9,)*3);mx=Vector((-1e9,)*3);n=0;tris=0
    for o in bpy.data.objects:
        if o.type=='MESH':
            n+=1;tris+=len(o.data.polygons)
            for c in o.bound_box:
                w=o.matrix_world@Vector(c)
                for i in range(3):mn[i]=min(mn[i],w[i]);mx[i]=max(mx[i],w[i])
    print(' meshes',n,'polys',tris,'bbox',[round(x,1) for x in mn],[round(x,1) for x in mx])
    print(' mats',[m.name for m in bpy.data.materials][:30])
    print(' lights',[o.name for o in bpy.data.objects if o.type in('LIGHT','CAMERA')])
    print(' anim',[a.name for a in bpy.data.actions][:10])
