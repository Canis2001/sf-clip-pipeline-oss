# Render one view layer of a built shot. usage: blender -b shot.blend -P render.py -- <layer BG|FLEET|ALL> <outdir> <f0> <f1> [W H] [png]
import bpy, sys, os
a = sys.argv[sys.argv.index("--")+1:]
layer, outdir, f0, f1 = a[0], a[1], int(a[2]), int(a[3])
sc = bpy.context.scene
if len(a) >= 6: sc.render.resolution_x, sc.render.resolution_y = int(a[4]), int(a[5])
sc.render.resolution_percentage = 100
png = len(a) >= 7 and a[6] == "png"
for vl in sc.view_layers:
    vl.use = (layer == "ALL" and vl.name == "BG") or vl.name == layer
if layer == "ALL":   # preview: everything in one layer
    vl = sc.view_layers["BG"]
    for c in vl.layer_collection.children: c.exclude = c.name.startswith("proto_")
sc.render.film_transparent = (layer == "FLEET")
sc.render.use_compositing = False   # the main file's compositor reads its own layer; our layers are written raw
if png:
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA" if layer == "FLEET" else "RGB"
else:
    sc.render.image_settings.file_format = "OPEN_EXR"; sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "16"; sc.render.image_settings.exr_codec = "ZIP"
sc.render.filepath = os.path.join(outdir, layer.lower() + "_")
for f in range(f0, f1 + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(outdir, "%s_%04d" % (layer.lower(), f))
    bpy.ops.render.render(write_still=True)
print("RENDER_DONE", layer, f0, f1)
