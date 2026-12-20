"""
Renders 3-camera turnarounds (3/4 front, rear, side) across lighting/lookdev variants
plus pure black-cutout silhouette checks for Yellow-B and Blue-C v3.
Strictly GPU Cycles (no silent CPU fallback). Windowless execution.
Usage:
  blender.exe -b --python render_turnarounds_v3.py -- yellow|blue [variants]
Outputs under D:/ai_tmp/turret_closeup/out_v3/
"""
import os
import sys
import math
import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import ship_gn_lib as gn

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["yellow"]
SHIP = ARGV[0].lower()
VARIANTS = ARGV[1].split(",") if len(ARGV) > 1 else [
    "variant_a_hero_rim",
    "variant_b_dramatic_backlit",
    "variant_c_studio_clarity",
    "silhouette",
]

ASSET_PATH = os.path.join(SCRIPT_DIR, "asset", f"{SHIP}_ship_gn.blend")
OUT_DIR = os.path.join(SCRIPT_DIR, "out_v3")
os.makedirs(OUT_DIR, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=ASSET_PATH)
sc = bpy.context.scene

# Ensure camera exists
cam = bpy.data.objects.get("c")
if cam is None:
    cd = bpy.data.cameras.new("c")
    cam = bpy.data.objects.new("c", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
cam.data.lens = 38.0
cam.data.clip_end = 2000.0

if SHIP == "yellow":
    CAMS = {
        "34front": ((118, 162, 56), (0, -2, 8)),
        "rear": ((-102, -162, 34), (0, -14, 7)),
        "side": ((228, -4, 14), (0, -4, 8)),
    }
else:
    CAMS = {
        "34front": ((104, 148, 38), (0, -2, 2)),
        "rear": ((-88, -148, 28), (0, -20, 2)),
        "side": ((215, -4, 10), (0, -4, 2)),
    }


def make_black_silhouette_material():
    m = bpy.data.materials.new("SIL_BLACK")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    em.inputs["Strength"].default_value = 0.0
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


# Render each variant cleanly
for var in VARIANTS:
    if var == "silhouette":
        # Temporarily override all objects with pure black emission shader for crisp cutout silhouette
        sil_mat = make_black_silhouette_material()
        orig_override = sc.view_layers[0].material_override
        orig_lights = [(o.name, o.hide_render) for o in bpy.data.objects if o.type == 'LIGHT']
        sc.view_layers[0].material_override = sil_mat
        for oname, _ in orig_lights:
            obj = bpy.data.objects.get(oname)
            if obj is not None:
                obj.hide_render = True
        gn.setup_lighting_preset(sc, preset="silhouette", ship=SHIP)
        gn.configure_cycles_gpu(sc, samples=8, res=(960, 540), transparent=False)
        for view_name, (cp, tg) in CAMS.items():
            cam.location = cp
            cam.rotation_euler = (Vector(tg) - Vector(cp)).to_track_quat('-Z', 'Y').to_euler()
            out_path = os.path.join(OUT_DIR, f"{SHIP}_sil_{view_name}.png")
            sc.render.filepath = out_path
            bpy.ops.render.render(write_still=True)
            print(f"RENDERED {out_path}")
        sc.view_layers[0].material_override = orig_override
        for oname, hr in orig_lights:
            obj = bpy.data.objects.get(oname)
            if obj is not None:
                obj.hide_render = hr
        bpy.data.materials.remove(sil_mat)
    else:
        short = {"variant_a_hero_rim": "varA", "variant_b_dramatic_backlit": "varB", "variant_c_studio_clarity": "varC"}.get(var, var)
        gn.setup_lighting_preset(sc, preset=var, ship=SHIP)
        gn.configure_cycles_gpu(sc, samples=48, res=(1024, 576), transparent=False)
        for view_name, (cp, tg) in CAMS.items():
            cam.location = cp
            cam.rotation_euler = (Vector(tg) - Vector(cp)).to_track_quat('-Z', 'Y').to_euler()
            out_path = os.path.join(OUT_DIR, f"{SHIP}_{short}_{view_name}.png")
            sc.render.filepath = out_path
            bpy.ops.render.render(write_still=True)
            print(f"RENDERED {out_path}")

print(f"TURNAROUND_DONE {SHIP}")
