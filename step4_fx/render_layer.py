# Stage C layered render: one pass of the anime look per layer, so effects can be retimed / recoloured /
# swapped in the edit without rendering the ships again (comp_recipe stacks them: bg normal, ships over, fx add).
#   bg    : background only (world, stars, nebula, planets); ships and effects hidden
#   ships : ships (and planets) over a transparent film, effects hidden          -> RGBA, blended "over"
#   fx    : effects only on black; ships held out so they still hide what is behind them -> blended "add"
# usage: blender -b <fx.blend> -P render_layer.py -- <out_dir> --layer bg|ships|fx [--frames a b] [--res W H] [--preset p]
import bpy, sys, os, runpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import hero_lib as H

argv = sys.argv[sys.argv.index("--") + 1:]
LAYER = argv[argv.index("--layer") + 1] if "--layer" in argv else "ships"
if LAYER not in ("bg", "ships", "fx"):
    sys.exit(f"render_layer: unknown layer {LAYER!r} (bg | ships | fx)")
# what counts as an effect: the objects step4_fx/effects.py creates (prefix match, numeric suffixes allowed)
# which 3D effect objects belong to which effect type; types staged in the edit layer are hidden here
TYPE_PREFIX = {"beam": ("beam",), "shield": ("shield",), "explosion": ("fireball", "flash", "shock"),
               "smoke": ("smoke",), "debris": ("debris",)}
ALWAYS = ("breach", "wound", "spark", "impact")  # the burning wound itself stays with the hull
FX_TYPES = None
if "--fx-types" in argv:
    _v = argv[argv.index("--fx-types") + 1]
    FX_TYPES = set() if _v == "none" else set(_v.split(","))
FX_PREFIX = ("beam", "breach", "fireball", "smoke", "spark", "shield", "wound", "impact", "flash", "shock", "debris")


def is_fx(o):
    return o.name.lower().startswith(FX_PREFIX)


def staged_elsewhere(o):
    """An effect object whose type is composited in the edit layer: never rendered here."""
    if FX_TYPES is None or not is_fx(o) or o.name.lower().startswith(ALWAYS):
        return False
    return not any(o.name.lower().startswith(TYPE_PREFIX[t]) for t in FX_TYPES if t in TYPE_PREFIX)


def is_bg(o):
    return o.name.lower().startswith(("planet", "atmo", "star", "nebula", "moon", "ring", "sky", "bg_"))


def _fcurves(act):
    """F-curves of an action, old style (action.fcurves) or layered (Blender 4.4+: layers/strips/channelbags)."""
    if getattr(act, "fcurves", None) is not None:
        return list(act.fcurves)
    out = []
    for lay in getattr(act, "layers", []):
        for st in lay.strips:
            for cb in getattr(st, "channelbags", []):
                out += list(cb.fcurves)
    return out


def hide(o):
    """Hide for good: effects.py keys hide_render on its objects, and those keys would switch them back on."""
    ad = o.animation_data
    if ad and ad.action and any(fc.data_path.startswith("hide") for fc in _fcurves(ad.action)):
        ad.action = None  # these objects only move to appear/disappear; nothing else is lost in a hidden layer
    o.hide_render = True


def setup(sc):
    for o in sc.objects:
        if o.type not in ("MESH", "CURVE", "POINTCLOUD", "VOLUME", "GPENCIL", "GREASEPENCIL", "EMPTY"):
            continue
        if o.type == "EMPTY" and o.instance_type != "COLLECTION":
            continue
        if staged_elsewhere(o):
            hide(o)
            continue
        if LAYER == "bg":
            if not is_bg(o):
                hide(o)
        elif LAYER == "ships":
            if is_fx(o):
                hide(o)
            elif is_bg(o):
                o.is_holdout = True              # planets live in bg, but still hide a ship that passes behind them
        else:  # fx
            if not is_fx(o):
                o.is_holdout = True
    if LAYER in ("ships", "fx"):
        sc.render.film_transparent = True
        sc.render.image_settings.color_mode = "RGBA"
    if LAYER == "fx":
        sc.render.use_freestyle = False          # outlines belong to the ships layer
        w = sc.world
        if w and w.node_tree:
            for n in w.node_tree.nodes:
                if n.type == "BACKGROUND":
                    n.inputs["Strength"].default_value = 0.0
    print("RENDER_LAYER", LAYER, "fx", sum(is_fx(o) for o in sc.objects), "objects", len(sc.objects))


# run the anime look unchanged, and apply the layer split right before it renders (after its material swaps)
_render_out = H.render_out


def render_out(av, out, tag):
    setup(H.scene())
    return _render_out(av, out, tag)


H.render_out = render_out
OWN = ("--layer", "--fx-types")
rest = [a for i, a in enumerate(argv) if a not in OWN and (i == 0 or argv[i - 1] not in OWN)]
sys.argv = [sys.argv[0], "--"] + rest
runpy.run_path(os.path.join(HERE, "anime_look.py"), run_name="__main__")
