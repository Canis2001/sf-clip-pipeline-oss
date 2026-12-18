import bpy, sys
argv = sys.argv[sys.argv.index("--") + 1:]
src, out = argv
for o in list(bpy.data.objects):
    if o.name.startswith("yellow_hero"): bpy.data.objects.remove(o, do_unlink=True)
with bpy.data.libraries.load(src, link=False) as (s, d):
    d.objects = [n for n in s.objects if n.startswith("yellow_hero")]
sc = bpy.context.scene
for ob in d.objects:
    sc.collection.objects.link(ob)
print("SWAP", len(d.objects), [o.name for o in d.objects][:6])
bpy.ops.wm.save_as_mainfile(filepath=out); print("MODELS_SAVED", out)
