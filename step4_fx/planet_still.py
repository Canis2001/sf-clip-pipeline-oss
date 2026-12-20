# Planet from photoreal stills (harness/planet_views.py): the planet sphere shows a still of a whole planet disc,
# picked by phase and turned so its lit side faces the sun, all inside the shader, so every camera and every frame
# gets the right still with no per-frame data.
#   uv   : the sphere's camera-space normal (x, y) is where that point sits on the disc image
#   turn : the sun direction in camera space gives the lit side's angle on screen; the stills are lit from the right
#   pick : phase = angle sun-planet-camera = acos(sun_cam.z); the still whose phase bin holds it
# anime_look.py --planet still --planet-views <run>/look/planet_views.json
import json
import math
import os

import bpy

SUN_EULER_DEG = (40, 10, 35)  # same key sun as step3_merge/merge.py and harness/planet_views.py


def _to_sun():
    from mathutils import Euler, Vector
    v = Vector((0, 0, -1)); v.rotate(Euler([math.radians(a) for a in SUN_EULER_DEG], "XYZ"))
    return -v


def material(stills, disc=0.45):
    """stills: [(phase_lo_deg, image path)] sorted by phase."""
    m = bpy.data.materials.new("planet_still"); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; N.clear()
    L = lambda a, b: nt.links.new(a, b)
    o = N.new("ShaderNodeOutputMaterial")
    geo = N.new("ShaderNodeNewGeometry")
    nc = N.new("ShaderNodeVectorTransform"); nc.vector_type = "NORMAL"; nc.convert_from = "WORLD"; nc.convert_to = "CAMERA"
    L(geo.outputs["Normal"], nc.inputs["Vector"])
    sv = N.new("ShaderNodeCombineXYZ"); s = _to_sun(); sv.inputs[0].default_value, sv.inputs[1].default_value, sv.inputs[2].default_value = s.x, s.y, s.z
    sc = N.new("ShaderNodeVectorTransform"); sc.vector_type = "VECTOR"; sc.convert_from = "WORLD"; sc.convert_to = "CAMERA"
    L(sv.outputs["Vector"], sc.inputs["Vector"])
    ns, ss = N.new("ShaderNodeSeparateXYZ"), N.new("ShaderNodeSeparateXYZ")
    L(nc.outputs["Vector"], ns.inputs["Vector"]); L(sc.outputs["Vector"], ss.inputs["Vector"])

    def M(op, a, b=None):
        n = N.new("ShaderNodeMath"); n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L(v, n.inputs[i])
        return n.outputs[0]
    # camera space: x right, y up, z toward the viewer. Blender camera looks down -Z, so a point facing us has n.z>0.
    ang = M("ARCTAN2", ss.outputs["Y"], ss.outputs["X"])           # lit side's angle on screen
    c, s_ = M("COSINE", ang), M("SINE", ang)
    nx, ny = ns.outputs["X"], ns.outputs["Y"]
    u = M("ADD", M("MULTIPLY", nx, c), M("MULTIPLY", ny, s_))       # rotate by -ang: sun onto +x
    v = M("SUBTRACT", M("MULTIPLY", ny, c), M("MULTIPLY", nx, s_))
    uv = N.new("ShaderNodeCombineXYZ")
    L(M("ADD", M("MULTIPLY", u, disc), 0.5), uv.inputs[0]); L(M("ADD", M("MULTIPLY", v, disc), 0.5), uv.inputs[1])
    phase = M("MULTIPLY", M("ARCCOSINE", ss.outputs["Z"]), 180 / math.pi)
    col = None
    for lo, path in stills:
        tx = N.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(path, check_existing=True); tx.extension = "CLIP"
        tx.interpolation = "Cubic"; L(uv.outputs["Vector"], tx.inputs["Vector"])
        if col is None:
            col = tx.outputs["Color"]
            continue
        mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"
        L(M("GREATER_THAN", phase, lo), mx.inputs["Factor"]); L(col, mx.inputs["A"]); L(tx.outputs["Color"], mx.inputs["B"])
        col = mx.outputs["Result"]
    em = N.new("ShaderNodeEmission"); L(col, em.inputs["Color"]); em.inputs["Strength"].default_value = 1.0
    L(em.outputs["Emission"], o.inputs["Surface"])
    return m


def apply(sc, views_json):
    run = os.path.dirname(os.path.dirname(os.path.abspath(views_json)))
    v = json.load(open(views_json, encoding="utf-8"))
    stills = []
    for k, view in v["views"].items():
        p = os.path.join(run, view.get("still") or "")
        if view.get("method") == "still" and os.path.isfile(p):
            lo = int(k.split("_ph")[1][:3])
            stills.append((lo, p))
    if not stills:
        print("PLANET_STILL none ready"); return False
    stills.sort()
    pl = sc.objects.get("planet1")
    if not pl:
        print("PLANET_STILL no planet1"); return False
    pl.data.materials.clear(); pl.data.materials.append(material(stills))
    for name in ("planet_clouds", "atmosphere"):  # the still already has its clouds and limb
        ob = sc.objects.get(name)
        if ob:
            ob.hide_render = True
    for c in list(pl.users_collection):
        if c.name == "HERO_SHIPS": c.objects.unlink(pl)
    print("PLANET_STILL", [(lo, os.path.basename(os.path.dirname(p))) for lo, p in stills]); return True
