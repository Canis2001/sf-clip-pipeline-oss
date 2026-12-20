# joins each ship asset (including evaluated Geometry Nodes!) into ONE mesh object for fast instancing.
# out: assets/YELLOW.blend & assets/BLUE.blend (preserves source smooth/bevel shading!)
import bpy, sys, os

SRC = {
    'YELLOW': os.environ.get('SRC_YELLOW', 'D:/ai_tmp/turret_closeup/asset/yellow_ship_asset.blend'),
    'BLUE': os.environ.get('SRC_BLUE', 'D:/ai_tmp/turret_closeup/asset/blue_ship_asset.blend'),
}
SKIPMAT = {'beam', 'halo0', 'halo1', 'bore'}

for name, path in SRC.items():
    bpy.ops.wm.open_mainfile(filepath=path)
    dg = bpy.context.evaluated_depsgraph_get()
    sc = bpy.context.scene
    tmp = []
    for inst in dg.object_instances:
        ob = inst.object
        if ob.type != 'MESH':
            continue
        on = ob.original.name if ob.original else ob.name
        if on.startswith('dmg_') or on.lower().startswith('socket'):
            continue
        mats = [s.material.name.split('.')[0] for s in ob.material_slots if s.material]
        if any(m in SKIPMAT for m in mats):
            continue
        me = bpy.data.meshes.new_from_object(ob)
        me.transform(inst.matrix_world.copy())
        if len(me.polygons) == 0:
            bpy.data.meshes.remove(me)
            continue
        o = bpy.data.objects.new('p', me)
        sc.collection.objects.link(o)
        tmp.append(o)
    print(name, 'parts', len(tmp))
    if not tmp:
        raise RuntimeError(f'No mesh parts extracted from {path}')
    bpy.ops.object.select_all(action='DESELECT')
    for o in tmp:
        o.select_set(True)
    bpy.context.view_layer.objects.active = tmp[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    o.data.name = name
    print(name, 'polys', len(o.data.polygons), 'dims', tuple(round(x, 1) for x in o.dimensions),
          'mats', [s.material.name for s in o.material_slots if s.material])
    for s in o.material_slots:
        m = s.material
        if m and not m.name.startswith(name):
            m.name = name + '_' + m.name.split('.')[0]
    lib = 'D:/ai_tmp/fleet_fable/assets/%s.blend' % name
    bpy.data.libraries.write(lib, {o}, fake_user=True)
    print('WROTE', lib)
print('ok')
