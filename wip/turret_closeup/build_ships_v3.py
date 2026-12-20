"""
Cinema-grade procedural Geometry Nodes ship builder v3 for Yellow-B and Blue-C.
Preserves: metres, +Z up, +Y bow, ~140m length scale, livery.py colors, turret sockets, DAMAGE_PARTS.
Usage:
  blender.exe -b --python build_ships_v3.py -- yellow|blue
Writes:
  D:/ai_tmp/turret_closeup/asset/<ship>_ship_asset.blend
  D:/ai_tmp/turret_closeup/asset/<ship>_ship_gn.blend
"""
import os
import sys
import math
import random
import bpy
import bmesh
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import ship_gn_lib as gn

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["yellow"]
SHIP = ARGV[0].lower()
if SHIP not in ("yellow", "blue"):
    raise ValueError(f"Expected yellow|blue, got {SHIP}")

random.seed(17 if SHIP == "yellow" else 29)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system = 'METRIC'

OUT_DIR = os.path.join(SCRIPT_DIR, "asset")
os.makedirs(OUT_DIR, exist_ok=True)

# ---------------------------------------------------------------------------
# Livery colors (exact values from sfcp-fleet livery.py)
# ---------------------------------------------------------------------------
LIV = {
    "yellow": dict(
        top=(226, 172, 58),
        bot=(44, 46, 54),
        acc=(214, 70, 38),
        spine=(238, 232, 214),
        tip=(34, 36, 42),
        win_emit=(1.0, 0.72, 0.34),
        strip_emit=(1.0, 0.42, 0.12),
        eng_inner=(0.86, 0.96, 1.0),
        eng_outer=(0.18, 0.52, 1.0),
        core_emit=(1.0, 0.80, 0.45),
    ),
    "blue": dict(
        top=(46, 96, 186),
        bot=(150, 158, 172),
        acc=(70, 220, 255),
        spine=(232, 238, 246),
        tip=(22, 40, 92),
        win_emit=(0.55, 0.90, 1.0),
        strip_emit=(0.18, 0.82, 1.0),
        eng_inner=(0.85, 0.98, 1.0),
        eng_outer=(0.08, 0.55, 1.0),
        core_emit=(0.55, 0.95, 1.0),
    ),
}[SHIP]

# Materials (Blender 5.3 Cycles PBR + Bevel + AO + regular hull panel grid, zero dark speckles)
M_TOP = gn.make_hull_material("paint_top", gn.srgb_to_linear(LIV["top"]), panel_scale=2.4, rough=0.43, metal=0.28, coat=0.14, bevel_r=0.16)
M_BOT = gn.make_hull_material("paint_bot", gn.srgb_to_linear(LIV["bot"]), panel_scale=2.6, rough=0.48, metal=0.36, coat=0.10, bevel_r=0.16)
M_DARK = gn.make_hull_material("dark", gn.srgb_to_linear((68, 72, 82)), panel_scale=2.0, rough=0.46, metal=0.62, coat=0.06, bevel_r=0.12)
# Softer tonal armor-rib / greeble-cap material avoids stark black speckle dots at distance
M_RIB = gn.make_hull_material(
    "armor_rib",
    gn.srgb_to_linear((182, 140, 62) if SHIP == "yellow" else (58, 92, 152)),
    panel_scale=2.2,
    rough=0.46,
    metal=0.34,
    coat=0.08,
    bevel_r=0.14,
)
M_TIP = gn.make_hull_material("tip_navy", gn.srgb_to_linear(LIV["tip"]), panel_scale=2.0, rough=0.40, metal=0.40, coat=0.16, bevel_r=0.12)
M_BOLT = gn.make_plain_mat("bolt", (0.28, 0.30, 0.33), metal=0.92, rough=0.26)
M_ACC = gn.make_plain_mat("accent", gn.srgb_to_linear(LIV["acc"]), metal=0.25, rough=0.32, emit=LIV["strip_emit"], strength=0.6)
M_STRIP = gn.make_plain_mat("emission_strip", gn.srgb_to_linear(LIV["acc"]), metal=0.1, rough=0.22, emit=LIV["strip_emit"], strength=4.2)
M_SPINE = gn.make_plain_mat("spine", gn.srgb_to_linear(LIV["spine"]), metal=0.15, rough=0.44)
M_WIN = gn.make_plain_mat("windows", (0.04, 0.05, 0.07), metal=0.6, rough=0.15, emit=LIV["win_emit"], strength=4.8)
M_GLASS = gn.make_plain_mat("canopy", (0.02, 0.06, 0.12), metal=0.88, rough=0.07, emit=LIV["win_emit"], strength=0.55)
M_GLOW = gn.make_engine_core_mat("engine_glow", LIV["eng_inner"], LIV["eng_outer"], strength=5.6 if SHIP == "yellow" else 6.8)
M_HOT = gn.make_plain_mat("engine_hot", (0.28, 0.14, 0.06), metal=0.0, rough=0.25, emit=LIV["core_emit"], strength=6.8)

# ---------------------------------------------------------------------------
# Turret asset loader (exact existing detailed turret_yellow_asset.blend)
# ---------------------------------------------------------------------------
with bpy.data.libraries.load(os.path.join(OUT_DIR, "turret_yellow_asset.blend")) as (df, dt):
    dt.collections = ["TURRET_ASSET"]
tcol = dt.collections[0]
sc.collection.children.link(tcol)
if SHIP == "blue":
    def _sr(c):
        return gn.srgb_to_linear(c) + (1.0,)
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        if m.name.startswith("turret"):
            for n in m.node_tree.nodes:
                if n.type == 'TEX_BRICK':
                    n.inputs["Color1"].default_value = _sr(LIV["top"])
                    n.inputs["Color2"].default_value = _sr((34, 74, 150))
                    n.inputs["Mortar"].default_value = _sr((16, 32, 70))
        elif m.name.startswith("dark."):
            b = m.node_tree.nodes.get("Principled BSDF")
            if b:
                b.inputs["Base Color"].default_value = _sr((22, 40, 92))
        elif m.name.startswith("redlamp"):
            b = m.node_tree.nodes.get("Principled BSDF")
            if b:
                b.inputs["Emission Color"].default_value = _sr(LIV["acc"])

# Exclude source template collection from rendering (only instances render)
lc_tur = bpy.context.view_layer.layer_collection.children.get(tcol.name)
if lc_tur:
    lc_tur.exclude = True
for o in tcol.all_objects:
    if o.animation_data:
        o.animation_data_clear()
    if o.data and getattr(o.data, "animation_data", None):
        o.data.animation_data_clear()


def put_turret(name, loc, scale=1.0, facing=0.0):
    e = bpy.data.objects.new(name, None)
    e.instance_type = 'COLLECTION'
    e.instance_collection = tcol
    e.location = loc
    e.scale = (scale, scale, scale)
    e.rotation_euler = (0.0, 0.0, facing)
    gn.link_obj(e)
    return e


def add_nav_light(name, loc, col, power=2400.0, size=0.42):
    ld = bpy.data.lights.new(name, 'POINT')
    ld.color = col
    ld.energy = power
    ld.shadow_soft_size = size
    o = bpy.data.objects.new(name, ld)
    o.location = loc
    gn.link_obj(o)
    em = gn.make_plain_mat(f"{name}_mat", (0, 0, 0), metal=0.0, rough=0.3, emit=col, strength=8.5)
    gn.add_box(f"{name}_bulb", loc, (size, size, size), em, bevel=0.04)


def add_damage_collection(y_range, x_max, z_deck):
    dcol = bpy.data.collections.new("DAMAGE_PARTS")
    sc.collection.children.link(dcol)
    m_scorch = gn.make_plain_mat("scorch", (0.02, 0.018, 0.015), 0.35, 0.85)
    m_exp = gn.make_plain_mat("exposed", (0.06, 0.06, 0.07), 0.9, 0.35, emit=(1.0, 0.35, 0.1), strength=3.5)
    for i in range(8):
        x = random.uniform(-x_max, x_max)
        y = random.uniform(y_range[0], y_range[1])
        r = random.uniform(3.2, 6.8)
        gn.add_cyl(f"dmg_scorch{i}", (x, y, z_deck + 0.08), r, 0.14, m_scorch, verts=24, bevel=0.0, col=dcol)
        gn.add_cyl(f"dmg_core{i}", (x, y, z_deck + 0.14), r * 0.42, 0.16, m_exp, verts=16, bevel=0.0, col=dcol)
        for k in range(4):
            a = random.uniform(0, math.tau)
            d = r * random.uniform(0.65, 1.15)
            gn.add_box(
                f"dmg_shard{i}_{k}",
                (x + math.cos(a) * d, y + math.sin(a) * d, z_deck + 0.38),
                (random.uniform(0.7, 1.8), random.uniform(0.7, 1.8), 0.32),
                random.choice([M_TOP, M_DARK]),
                bevel=0.04,
                rot=(random.uniform(-0.35, 0.35), random.uniform(-0.35, 0.35), random.uniform(0, 3.14)),
                col=dcol,
            )
    dcol.hide_render = True
    dcol.hide_viewport = True


# ---------------------------------------------------------------------------
# YELLOW-B v3: Forward-swept armored catamaran battleship
# ---------------------------------------------------------------------------
hull_objs_for_gn = []

if SHIP == "yellow":
    # 1. Central keel (top deck strictly z=8.0 across turret socket band y=-68..+28)
    hull_objs_for_gn.append(gn.poly_hull("Y_keel", [
        (-16.0, -68.0, -9.5), (16.0, -68.0, -9.5), (-14.5, 28.0, -8.5), (14.5, 28.0, -8.5),
        (-7.5, 62.0, -5.8), (7.5, 62.0, -5.8),
        (-14.5, -68.0, 8.0), (14.5, -68.0, 8.0), (-12.5, 28.0, 8.0), (12.5, 28.0, 8.0),
        (-5.2, 62.0, 5.2), (5.2, 62.0, 5.2),
    ], M_TOP, M_BOT, bevel=0.45, segments=2))

    # Sculpted ventral belly armor block (adds mass for low-angle shots)
    gn.poly_hull("Y_belly_keel", [
        (-11.5, -62.0, -12.6), (11.5, -62.0, -12.6), (-8.0, 44.0, -10.8), (8.0, 44.0, -10.8),
        (-15.0, -66.0, -8.2), (15.0, -66.0, -8.2), (-10.0, 54.0, -6.5), (10.0, 54.0, -6.5),
    ], M_BOT, M_DARK, bevel=0.40, segments=2)

    # Ventral structural ribs
    for y in range(-54, 46, 10):
        hw = 11.2 - max(0, (y - 10) * 0.08)
        gn.add_box(f"Y_vrib_{y}", (0, y, -11.6), (hw * 1.9, 1.5, 2.2), M_DARK, bevel=0.08)

    # Tapered bow nose + cheek braces + heavy spinal cannon
    gn.poly_hull("Y_nose", [
        (-7.5, 55.0, -5.8), (7.5, 55.0, -5.8), (0.0, 77.0, -2.5),
        (-5.2, 55.0, 5.2), (5.2, 55.0, 5.2), (0.0, 74.0, 3.2),
    ], M_TOP, M_DARK, bevel=0.35, segments=2)
    gn.add_cyl("Y_spinal", (0, 73.5, -0.8), 3.1, 13.0, M_DARK, r2=2.7, verts=40, rot=(math.pi / 2, 0, 0), bevel=0.08)
    # Non-uniform cooling rings + recessed longitudinal shroud rails (breaks uniform banding)
    for k, (dy, rr, dd, mat) in enumerate((
        (67.8, 3.65, 1.35, M_TOP),
        (70.6, 3.35, 0.55, M_BOLT),
        (72.3, 3.50, 0.90, M_TOP),
        (74.8, 3.28, 0.55, M_BOLT),
        (76.6, 3.42, 1.15, M_RIB),
    )):
        gn.add_cyl(f"Y_sring{k}", (0, dy, -0.8), rr, dd, mat, verts=40, rot=(math.pi / 2, 0, 0), bevel=0.04)
    for s in (-1, 1):
        gn.add_box(f"Y_srail{s}", (s * 3.1, 73.0, -0.8), (0.55, 11.2, 0.72), M_BOLT, bevel=0.04)
    gn.add_cyl("Y_spinal_collar", (0, 79.8, -0.8), 2.95, 1.1, M_BOLT, verts=32, rot=(math.pi / 2, 0, 0), bevel=0.05)
    gn.add_cyl("Y_spinal_in", (0, 80.1, -0.8), 1.65, 0.45, M_HOT, verts=32, rot=(math.pi / 2, 0, 0), bevel=0.0)

    # Armored aft engine crossbeam shoulder
    gn.poly_hull("Y_aft_block", [
        (-38.0, -64.0, -7.8), (38.0, -64.0, -7.8), (-35.0, -40.0, -7.5), (35.0, -40.0, -7.5),
        (-36.5, -64.0, 6.8), (36.5, -64.0, 6.8), (-33.0, -40.0, 7.6), (33.0, -40.0, 7.6),
    ], M_TOP, M_BOT, bevel=0.45, segments=2)

    # 2. Forward-swept twin sponsons + split terrace armor caps (keeps (±29.4, 2.8) turret well CLEAR!)
    belt_curves = []
    strip_curves = []
    window_curves = []
    for s in (-1, 1):
        # Main sponson slab (flat deck z=8.0)
        hull_objs_for_gn.append(gn.poly_hull(f"Y_spon{s}", [
            (s * 12.0, -52.0, -8.5), (s * 35.5, -45.0, -7.2), (s * 42.5, 29.0, -5.2), (s * 31.5, 59.0, -3.0), (s * 12.0, 44.0, -8.0),
            (s * 12.0, -52.0, 8.0), (s * 34.8, -45.0, 8.0), (s * 41.2, 29.0, 8.0), (s * 30.8, 59.0, 5.2), (s * 12.0, 44.0, 8.0),
        ], M_TOP, M_BOT, bevel=0.48, segments=2))

        # Sponson beveled dark armor trim prow
        gn.poly_hull(f"Y_spon_prow{s}", [
            (s * 15.0, 42.0, -6.5), (s * 40.2, 27.0, -4.6), (s * 31.8, 60.2, -2.5),
            (s * 15.0, 42.0, 6.8), (s * 39.2, 27.0, 6.8), (s * 31.0, 59.6, 4.6),
        ], M_DARK, M_BOT, bevel=0.30, segments=2)

        # Forward terrace cap (y = 11.5 .. 49.0) — strictly clear of turret Y_tp±1 at y=2.8!
        hull_objs_for_gn.append(gn.poly_hull(f"Y_spon_cap_fwd{s}", [
            (s * 16.0, 12.5, 8.0), (s * 37.5, 12.5, 8.0), (s * 36.5, 31.0, 7.6), (s * 28.5, 49.0, 6.2), (s * 16.0, 40.0, 8.0),
            (s * 18.0, 14.5, 10.6), (s * 34.5, 14.5, 10.6), (s * 33.8, 29.0, 10.2), (s * 26.8, 44.0, 8.4), (s * 18.0, 36.0, 10.6),
        ], M_TOP, M_DARK, bevel=0.38, segments=2))

        # Aft terrace cap (y = -46.0 .. -7.5) — strictly clear of turret Y_tp±1 at y=2.8!
        hull_objs_for_gn.append(gn.poly_hull(f"Y_spon_cap_aft{s}", [
            (s * 16.0, -46.0, 8.0), (s * 34.5, -41.0, 8.0), (s * 37.0, -7.5, 8.0), (s * 16.0, -7.5, 8.0),
            (s * 18.0, -43.0, 10.8), (s * 32.0, -38.0, 10.8), (s * 34.2, -9.8, 10.8), (s * 18.0, -9.8, 10.8),
        ], M_TOP, M_DARK, bevel=0.38, segments=2))

        # Recessed flank hangar / trench bay (dark slot with warm amber inner light rail)
        gn.add_box(f"Y_trench{s}", (s * 39.2, -4.0, 2.2), (2.2, 50.0, 3.0), M_DARK, bevel=0.06, rot=(0, 0, -s * 0.088))
        gn.add_box(f"Y_barb_ring{s}", (s * 29.4, 2.8, 7.6), (8.6, 8.6, 0.9), M_DARK, bevel=0.12)
        gn.add_cyl(f"Y_barb_cyl{s}", (s * 29.4, 2.8, 7.7), 4.6, 0.7, M_BOLT, verts=28, bevel=0.05)

        # Outboard heavy engine pod shoulder (stepped armored cap + cooling vents + ribs)
        gn.poly_hull(f"Y_pod{s}", [
            (s * 35.5, -60.0, -6.2), (s * 49.0, -60.0, -6.2), (s * 49.0, -16.0, -3.5), (s * 38.0, -12.0, -4.0),
            (s * 35.5, -60.0, 7.2), (s * 49.0, -60.0, 7.2), (s * 49.0, -16.0, 6.2), (s * 38.0, -12.0, 6.8),
        ], M_TOP, M_BOT, bevel=0.45, segments=2)
        gn.poly_hull(f"Y_pod_cap{s}", [
            (s * 37.5, -56.0, 7.1), (s * 47.0, -56.0, 7.1), (s * 47.0, -20.0, 6.5), (s * 39.2, -16.0, 6.8),
            (s * 38.6, -54.0, 9.0), (s * 45.6, -54.0, 9.0), (s * 45.6, -22.0, 8.2), (s * 40.0, -18.5, 8.4),
        ], M_DARK, M_TOP, bevel=0.28, segments=2)
        gn.add_box(f"Y_pod_stripe{s}", (s * 49.1, -38.0, 1.5), (0.55, 38.0, 1.5), M_DARK, bevel=0.05)
        for py in (-48.0, -34.0, -22.0):
            gn.add_box(f"Y_pod_rib{s}_{int(py)}", (s * 49.25, py, 1.4), (0.65, 2.8, 9.0), M_RIB, bevel=0.10)
        strip_curves.append([(s * 49.3, -55.0, 1.5), (s * 49.3, -19.0, 1.5)])
        window_curves.append([(s * 49.1, -50.0, 4.4), (s * 49.1, -22.0, 4.4)])

        # Enlarged detailed engine clusters
        gn.build_engine_cluster(f"Y_eng_out{s}", (s * 42.2, -60.0, 0.5), 7.8, 13.0, M_DARK, M_BOLT, M_GLOW, M_HOT, fins=10)
        gn.build_engine_cluster(f"Y_eng_mid{s}", (s * 30.2, -57.0, 0.2), 5.4, 10.5, M_DARK, M_BOLT, M_GLOW, M_HOT, fins=8)

        # Curve rails for GN modules (outer armor belt, emission strips, broadside windows)
        belt_curves.append([(s * 35.2, -43.0, 3.8), (s * 41.8, 28.0, 3.8)])
        belt_curves.append([(s * 35.8, -43.0, -2.5), (s * 42.2, 28.0, -1.8)])
        strip_curves.append([(s * 31.2, 59.0, 1.2), (s * 41.8, 29.0, 1.2), (s * 35.5, -44.0, 1.2)])
        strip_curves.append([(s * 39.8, -28.0, 2.2), (s * 41.6, 20.0, 2.2)])  # hangar trench light rail
        strip_curves.append([(s * 2.5, -62.0, 8.15), (s * 2.5, 58.0, 5.55)])  # spine guide
        strip_curves.append([(s * 17.5, -42.0, 10.85), (s * 17.5, -10.5, 10.85)])
        strip_curves.append([(s * 17.5, 15.0, 10.65), (s * 17.5, 36.0, 10.65)])
        # Broadside lit window strips
        window_curves.append([(s * 37.8, -32.0, 5.6), (s * 41.4, 24.0, 5.6)])
        window_curves.append([(s * 37.2, -32.0, -0.4), (s * 40.9, 24.0, -0.4)])

    # Central quad main engine cluster
    for ix, sx in enumerate((-7.2, 7.2)):
        for iz, sz in enumerate((-3.8, 3.6)):
            gn.build_engine_cluster(f"Y_eng_main{ix}{iz}", (sx, -68.0, sz), 5.0, 11.0, M_DARK, M_BOLT, M_GLOW, M_HOT, fins=8)

    # 3. Sculpted Terraced Superstructure (strictly y = -37 .. -12 so Y_t2 at +4.2 and Y_t3 at -46.2 are 100% clear!)
    gn.poly_hull("Y_citadel", [
        (-15.0, -37.0, 8.0), (15.0, -37.0, 8.0), (-13.5, -11.5, 8.0), (13.5, -11.5, 8.0),
        (-12.2, -35.5, 18.0), (12.2, -35.5, 18.0), (-10.5, -13.5, 18.0), (10.5, -13.5, 18.0),
    ], M_TOP, M_DARK, bevel=0.42, segments=2)
    # Citadel armor belt collar (tonal bronze-gold avoids harsh dark speckle shadow line on side)
    gn.add_box("Y_cit_belt", (0, -24.5, 13.0), (28.2, 22.8, 1.8), M_RIB, bevel=0.14)

    # Lower tower tier
    gn.poly_hull("Y_tower_lo", [
        (-10.5, -34.0, 18.0), (10.5, -34.0, 18.0), (-8.8, -16.5, 18.0), (8.8, -16.5, 18.0),
        (-8.2, -33.0, 25.2), (8.2, -33.0, 25.2), (-6.8, -19.0, 25.2), (6.8, -19.0, 25.2),
    ], M_TOP, M_DARK, bevel=0.32, segments=2)
    gn.add_box("Y_tow_belt", (0, -25.8, 21.8), (18.4, 15.2, 1.3), M_RIB, bevel=0.10)

    # Upper tower tier + armored side sensor wings
    gn.poly_hull("Y_tower_hi", [
        (-7.4, -32.8, 25.2), (7.4, -32.8, 25.2), (-6.2, -20.0, 25.2), (6.2, -20.0, 25.2),
        (-5.8, -32.0, 32.0), (5.8, -32.0, 32.0), (-4.6, -21.0, 32.0), (4.6, -21.0, 32.0),
    ], M_TOP, M_DARK, bevel=0.28, segments=2)
    for s in (-1, 1):
        gn.add_box(f"Y_bridge_wing{s}", (s * 9.8, -26.5, 29.5), (9.0, 5.2, 2.2), M_DARK, bevel=0.12)
        gn.add_box(f"Y_bridge_wing_top{s}", (s * 10.5, -26.5, 31.0), (7.2, 3.8, 1.0), M_TOP, bevel=0.08)

    # Command Bridge Crown with tapered chamfer cap, overhanging visor brow & recessed amber bridge strip
    gn.poly_hull("Y_bridge", [
        (-8.8, -33.5, 32.0), (8.8, -33.5, 32.0), (-6.8, -15.5, 32.0), (6.8, -15.5, 32.0),
        (-7.6, -33.0, 36.8), (7.6, -33.0, 36.8), (-5.8, -17.5, 36.8), (5.8, -17.5, 36.8),
    ], M_TOP, M_DARK, bevel=0.26, segments=2)
    # Tapered sensor roof penthouse (breaks flat bridge crown silhouette)
    gn.poly_hull("Y_bridge_cap", [
        (-5.6, -31.8, 36.7), (5.6, -31.8, 36.7), (-4.2, -20.5, 36.7), (4.2, -20.5, 36.7),
        (-3.6, -30.5, 38.8), (3.6, -30.5, 38.8), (-2.6, -22.5, 38.4), (2.6, -22.5, 38.4),
    ], M_RIB, M_DARK, bevel=0.20, segments=2)
    gn.add_box("Y_visor_recess", (0, -16.8, 34.4), (10.8, 1.8, 2.0), M_DARK, bevel=0.06)
    gn.add_box("Y_visor_glow", (0, -16.1, 34.4), (9.6, 0.4, 1.15), M_WIN, bevel=0.02)
    gn.add_box("Y_visor_brow", (0, -16.2, 36.2), (11.6, 3.4, 1.1), M_DARK, bevel=0.08)

    # Bridge & citadel window rows (GN curve-driven!)
    for z in (11.0, 15.2):
        window_curves.append([(-12.6, -33.0, z), (-11.2, -14.0, z)])
        window_curves.append([(12.6, -33.0, z), (11.2, -14.0, z)])
        window_curves.append([(-9.5, -36.5, z), (9.5, -36.5, z)])
    for z in (20.2, 23.6):
        window_curves.append([(-8.8, -31.5, z), (-7.8, -18.5, z)])
        window_curves.append([(8.8, -31.5, z), (7.8, -18.5, z)])
    window_curves.append([(-7.4, -30.5, 34.4), (-6.2, -19.5, 34.4)])
    window_curves.append([(7.4, -30.5, 34.4), (6.2, -19.5, 34.4)])

    # Mast, twin radar dishes & sensor array
    gn.add_cyl("Y_mast", (0, -28.0, 41.5), 0.45, 9.8, M_BOLT, r2=0.22, verts=12, bevel=0.02)
    gn.add_box("Y_crossbar", (0, -28.0, 43.2), (8.4, 0.55, 0.55), M_DARK, bevel=0.03)
    gn.add_cyl("Y_radar_main", (0, -28.0, 46.8), 3.1, 0.42, M_DARK, r2=2.7, verts=32, rot=(math.radians(16), 0, 0), bevel=0.04)
    for s in (-1, 1):
        gn.add_cyl(f"Y_ant{s}", (s * 3.8, -28.0, 41.2), 0.14, 7.6, M_BOLT, verts=8, bevel=0.0)
        gn.add_box(f"Y_radar_side{s}", (s * 12.2, -26.5, 32.8), (1.8, 3.6, 0.45), M_DARK, rot=(0, math.radians(s * 18), 0), bevel=0.03)

    # 4. Apply GN modules (flush beveled armor belt, emission strips, window rows, socket-safe greebles)
    gn.apply_gn_armor_belt("GN_ArmorBelt", belt_curves, M_TOP, M_RIB, spacing=7.0, length=6.7, thickness=0.72, height=2.5)
    gn.apply_gn_emission_strips("GN_EmissionStrips", strip_curves, M_STRIP, width=0.42, height=0.28)
    gn.apply_gn_window_rows("GN_WindowRows", window_curves, M_WIN, spacing=1.8, width=0.90, height=0.46, depth=0.45, prob=0.78, seed=17)

    avoid_yellow = [
        (0.0, 22.4, 8.0, 7.2),
        (0.0, 4.2, 8.0, 7.2),
        (0.0, -46.2, 8.0, 7.2),
        (-29.4, 2.8, 8.0, 6.2),
        (29.4, 2.8, 8.0, 6.2),
        (0.0, -24.5, 18.0, 16.0),
    ]
    gn.apply_gn_greebles_filtered("GN_Greebles", hull_objs_for_gn, avoid_yellow, M_TOP, M_TOP, density=0.015, seed=13)

    # 5. Turrets at EXACT hero_lib sockets
    put_turret("Y_t1", (0.0, 22.4, 8.0), 1.0, facing=0.0)
    put_turret("Y_t2", (0.0, 4.2, 8.0), 1.0, facing=0.0)
    put_turret("Y_t3", (0.0, -46.2, 8.0), 1.0, facing=math.pi)
    put_turret("Y_tp-1", (-29.4, 2.8, 8.0), 0.7, facing=0.0)
    put_turret("Y_tp1", (29.4, 2.8, 8.0), 0.7, facing=0.0)

    # Nav lights & mast strobe
    add_nav_light("nav_port", (-31.0, 57.5, 3.2), (1.0, 0.08, 0.05), 3500, 0.5)
    add_nav_light("nav_stbd", (31.0, 57.5, 3.2), (0.08, 1.0, 0.12), 3500, 0.5)
    add_nav_light("nav_mast", (0.0, -28.0, 47.6), (1.0, 1.0, 1.0), 4200, 0.45)

    # Warm bridge bounce light for close-ups
    b_ld = bpy.data.lights.new("bridge_glow", 'AREA')
    b_ld.color = (1.0, 0.72, 0.35)
    b_ld.energy = 3500
    b_ld.size = 6.0
    bo = bpy.data.objects.new("bridge_glow", b_ld)
    bo.location = (0.0, -14.0, 34.4)
    bo.rotation_euler = (math.radians(-90), 0, 0)
    gn.link_obj(bo)

    add_damage_collection((-36.0, 34.0), 32.0, 8.0)

# ---------------------------------------------------------------------------
# BLUE-C v3: Thick-profile Lance Cruiser with Armored Ring Drive & Wings
# ---------------------------------------------------------------------------
else:
    # 1. Deep armored lance hull (dramatically thicker side profile than v2!)
    hull_objs_for_gn.append(gn.poly_hull("B_lance", [
        (-11.5, -28.0, -7.8), (11.5, -28.0, -7.8), (-6.8, 22.0, -5.2), (6.8, 22.0, -5.2),
        (-3.0, 56.0, -2.6), (3.0, 56.0, -2.6), (0.0, 78.0, -0.8),
        (-9.6, -28.0, 6.8), (9.6, -28.0, 6.8), (-5.2, 22.0, 5.2), (5.2, 22.0, 5.2),
        (-2.2, 56.0, 2.8), (2.2, 56.0, 2.8), (0.0, 78.0, 1.1),
    ], M_TOP, M_BOT, bevel=0.42, segments=2, z_thresh=-0.25))

    # Deep ventral keel chin running beneath lance & aft hull (tapered chamfer rear, no boxy step)
    gn.poly_hull("B_ventral_keel", [
        (-5.8, -60.0, -11.6), (5.8, -60.0, -11.6), (-5.2, -16.0, -10.8), (5.2, -16.0, -10.8),
        (-3.2, 34.0, -7.2), (3.2, 34.0, -7.2), (0.0, 62.0, -2.8),
        (-11.2, -67.0, -6.2), (11.2, -67.0, -6.2), (-8.5, -16.0, -5.4), (8.5, -16.0, -5.4),
        (-4.8, 34.0, -3.5), (4.8, 34.0, -3.5), (0.0, 62.0, -0.5),
    ], M_BOT, M_DARK, bevel=0.40, segments=2)

    # Sleek tapered forward armor chevron inlays (flush to lance slope, no boxy dark stripes)
    gn.poly_hull("B_lance_inlay", [
        (-4.5, 34.0, -3.6), (4.5, 34.0, -3.6), (-2.1, 56.0, -2.0), (2.1, 56.0, -2.0),
        (-3.6, 34.0, 3.8), (3.6, 34.0, 3.8), (-1.5, 56.0, 2.3), (1.5, 56.0, 2.3),
    ], M_TIP, M_BOT, bevel=0.24, segments=2)

    # 2. Deep Aft Engineering Hull (turret socket B_t1 at (0, -42.0, 8.4) sits flush & unobstructed!)
    hull_objs_for_gn.append(gn.poly_hull("B_aft", [
        (-13.8, -68.0, -9.8), (13.8, -68.0, -9.8), (-13.5, -24.0, -8.2), (13.5, -24.0, -8.2),
        (-11.2, -68.0, 8.4), (11.2, -68.0, 8.4), (-11.0, -24.0, 8.4), (11.0, -24.0, 8.4),
    ], M_TOP, M_BOT, bevel=0.48, segments=2, z_thresh=-0.25))

    # Dedicated raised dorsal barbette ring for B_t1 at (0, -42.0, 8.4)
    gn.add_cyl("B_tur_barb", (0.0, -42.0, 8.0), 4.4, 0.8, M_DARK, verts=28, bevel=0.06)

    # Twin dorsal flank intake cowls (gives armored shoulder thickness around aft engine deck)
    for s in (-1, 1):
        hull_objs_for_gn.append(gn.poly_hull(f"B_intake{s}", [
            (s * 6.2, -62.0, 5.2), (s * 12.2, -62.0, 5.2), (s * 11.4, -18.0, 5.2), (s * 6.0, -18.0, 5.2),
            (s * 6.6, -59.0, 11.4), (s * 10.6, -59.0, 11.4), (s * 10.2, -22.0, 10.6), (s * 6.4, -22.0, 10.6),
        ], M_TOP, M_DARK, bevel=0.32, segments=2))
        gn.add_box(f"B_intake_mouth{s}", (s * 8.6, -19.8, 8.1), (3.8, 2.8, 4.2), M_DARK, bevel=0.08)
        gn.add_box(f"B_intake_glow{s}", (s * 8.6, -18.5, 8.1), (2.4, 0.35, 2.8), M_STRIP, bevel=0.02)

    # 3. Sculpted Dorsal Spine + Angular Armored Command Bridge (NO cylinder canopy!)
    hull_objs_for_gn.append(gn.poly_hull("B_dorsal", [
        (-5.8, -32.0, 6.8), (5.8, -32.0, 6.8), (-4.6, 26.0, 5.0), (4.6, 26.0, 5.0),
        (-4.2, -26.0, 12.2), (4.2, -26.0, 12.2), (-3.2, 22.0, 8.8), (3.2, 22.0, 8.8),
    ], M_TOP, M_DARK, bevel=0.34, segments=2))

    # Armored Command Bridge Housing (y = -8 .. +24, z = 8.4 .. 16.2)
    gn.poly_hull("B_bridge_base", [
        (-6.2, -14.0, 8.4), (6.2, -14.0, 8.4), (-4.4, 24.0, 5.8), (4.4, 24.0, 5.8),
        (-5.0, -10.0, 14.8), (5.0, -10.0, 14.8), (-3.0, 19.0, 10.6), (3.0, 19.0, 10.6),
    ], M_TOP, M_DARK, bevel=0.28, segments=2)
    gn.poly_hull("B_bridge_hood", [
        (-4.6, -8.5, 13.8), (4.6, -8.5, 13.8), (-3.2, 14.5, 11.4), (3.2, 14.5, 11.4),
        (-3.6, -6.5, 16.5), (3.6, -6.5, 16.5), (-2.2, 11.5, 13.8), (2.2, 11.5, 13.8),
    ], M_TIP, M_DARK, bevel=0.22, segments=2)
    # Recessed glowing cyan forward bridge visor
    gn.add_box("B_visor_frame", (0.0, 11.2, 12.4), (5.8, 3.0, 1.8), M_DARK, bevel=0.06, rot=(math.radians(-16), 0, 0))
    gn.add_box("B_visor_glow", (0.0, 12.4, 12.2), (4.8, 0.55, 0.95), M_WIN, bevel=0.02, rot=(math.radians(-16), 0, 0))
    # Dorsal sensor fin & comms blades
    gn.poly_hull("B_sensor_fin", [
        (-0.8, -10.0, 15.8), (0.8, -10.0, 15.8), (-0.5, 0.0, 15.2), (0.5, 0.0, 15.2),
        (-0.4, -13.0, 21.6), (0.4, -13.0, 21.6), (-0.2, -5.0, 20.5), (0.2, -5.0, 20.5),
    ], M_TIP, M_DARK, bevel=0.10, segments=2)
    for s in (-1, 1):
        gn.add_cyl(f"B_ant{s}", (s * 2.2, -6.5, 18.8), 0.14, 5.2, M_BOLT, verts=8, bevel=0.0)

    # 4. Thick Airfoil Delta Wings + Canted Vertical Tail Fins + Twin Under-Wing Nacelles
    belt_curves = []
    strip_curves = []
    window_curves = []
    for s in (-1, 1):
        # Stepped thick delta wing (root thickness 4.4m -> tip 1.8m)
        gn.poly_hull(f"B_wing{s}", [
            (s * 10.5, -52.0, -2.6), (s * 37.5, -67.0, -1.6), (s * 37.5, -50.0, -1.6), (s * 9.5, -4.0, -2.2),
            (s * 10.5, -52.0, 2.2), (s * 37.5, -67.0, 0.9), (s * 37.5, -50.0, 0.9), (s * 9.5, -4.0, 2.0),
        ], M_TOP, M_BOT, bevel=0.35, segments=2)
        # Wingtip dark armor shoulder cap
        gn.poly_hull(f"B_wingcap{s}", [
            (s * 32.0, -67.2, -2.2), (s * 38.6, -67.2, -2.2), (s * 38.6, -49.0, -1.8), (s * 32.0, -47.0, -1.8),
            (s * 32.0, -67.2, 2.2), (s * 38.6, -67.2, 2.2), (s * 38.6, -49.0, 2.0), (s * 32.0, -47.0, 2.0),
        ], M_TIP, M_DARK, bevel=0.22, segments=2)

        # Thick sculpted vertical stabilizer fin (canted outward slightly for dynamic silhouette!)
        gn.poly_hull(f"B_fin{s}", [
            (s * 34.4, -67.5, 1.4), (s * 36.8, -67.5, 1.4), (s * 36.8, -49.5, 1.4), (s * 34.4, -49.5, 1.4),
            (s * 37.2, -68.2, 19.5), (s * 38.8, -68.2, 19.5), (s * 38.8, -59.0, 18.2), (s * 37.2, -59.0, 18.2),
        ], M_TOP, M_TIP, bevel=0.20, segments=2)
        gn.add_box(f"B_fin_trim{s}", (s * 38.3, -63.5, 15.6), (0.35, 8.6, 0.9), M_STRIP, bevel=0.02)

        # Wingtip outboard thruster + chamfered sculpted under-wing booster nacelle fairing
        gn.build_engine_cluster(f"B_eng_tip{s}", (s * 35.6, -65.0, 6.2), 2.3, 6.8, M_DARK, M_BOLT, M_GLOW, M_HOT, fins=6)
        gn.poly_hull(f"B_nac_pylon{s}", [
            (s * 14.5, -58.0, -5.2), (s * 22.8, -58.0, -3.6), (s * 21.8, -26.0, -2.2), (s * 13.8, -20.0, -3.2),
            (s * 14.8, -57.0, 2.8), (s * 22.2, -57.0, 1.4), (s * 21.2, -28.0, 1.6), (s * 13.8, -22.0, 2.6),
        ], M_TOP, M_BOT, bevel=0.35, segments=2)
        gn.build_engine_cluster(f"B_eng_sub{s}", (s * 18.8, -58.0, -1.6), 4.4, 14.0, M_DARK, M_BOLT, M_GLOW, M_HOT, fins=8)

        # Curve rails for GN modules
        belt_curves.append([(s * 13.4, -64.0, 1.5), (s * 13.0, -25.0, 2.2)])
        belt_curves.append([(s * 11.4, -24.0, 0.2), (s * 6.5, 22.0, 0.5)])
        strip_curves.append([(s * 9.8, -3.0, 2.15), (s * 37.8, -50.0, 1.15)])  # cyan leading edge!
        strip_curves.append([(s * 1.9, 54.0, 2.95), (s * 3.8, 22.0, 5.45), (s * 4.5, -24.0, 12.1)])
        strip_curves.append([(s * 10.6, -61.0, 8.6), (s * 10.4, -24.0, 8.6)])
        # Regular flank & bridge side window strips
        window_curves.append([(s * 12.8, -60.0, 4.8), (s * 12.6, -28.0, 4.8)])
        window_curves.append([(s * 10.2, -22.0, 3.2), (s * 6.2, 20.0, 2.6)])
        window_curves.append([(s * 4.5, -8.0, 12.4), (s * 3.2, 10.0, 11.2)])

    # 5. Enlarged Armored Ring Engine Drive at (0, -70, -0.2)
    bpy.ops.mesh.primitive_torus_add(
        location=(0.0, -70.0, -0.2),
        rotation=(math.pi / 2, 0.0, 0.0),
        major_radius=10.2,
        minor_radius=2.6,
        major_segments=64,
        minor_segments=24,
    )
    ring = bpy.context.active_object
    ring.name = "B_ring_engine"
    ring.data.materials.append(M_DARK)
    for p in ring.data.polygons:
        p.use_smooth = True
    # External armor collar clamps & glowing cyan accent ring
    for k in range(12):
        ang = (k / 12) * math.tau
        rx = math.cos(ang) * 11.2
        rz = -0.2 + math.sin(ang) * 11.2
        gn.add_box(f"B_rclamp{k}", (rx, -69.5, rz), (1.7, 5.8, 2.4), M_TIP if k % 2 == 0 else M_BOLT, bevel=0.08, rot=(0, -ang, 0))
    bpy.ops.mesh.primitive_torus_add(
        location=(0.0, -72.6, -0.2),
        rotation=(math.pi / 2, 0.0, 0.0),
        major_radius=9.6,
        minor_radius=0.35,
        major_segments=64,
        minor_segments=12,
    )
    r_glow_trim = bpy.context.active_object
    r_glow_trim.name = "B_ring_trim"
    r_glow_trim.data.materials.append(M_STRIP)

    # Recessed plasma core + angled turbine stator vanes + central thrust cone
    gn.add_cyl("B_ring_glow", (0.0, -69.2, -0.2), 7.8, 0.45, M_GLOW, verts=64, rot=(math.pi / 2, 0, 0), bevel=0.0)
    for k in range(12):
        ang = (k / 12) * math.pi
        gn.add_box(f"B_rvane{k}", (0.0, -70.6, -0.2), (15.4, 1.35, 0.42), M_BOLT, bevel=0.03, rot=(0.22, ang, 0))
    gn.add_cyl("B_ring_cone", (0.0, -70.9, -0.2), 2.8, 4.8, M_HOT, r2=0.9, verts=32, rot=(-math.pi / 2, 0, 0), bevel=0.04)

    # 6. Apply GN modules (varied wide spacing + steel-blue tonal ribs so zero zebra banding)
    gn.apply_gn_armor_belt("GN_ArmorBelt", belt_curves, M_TOP, M_RIB, spacing=6.8, length=5.6, thickness=0.80, height=2.1)
    gn.apply_gn_emission_strips("GN_EmissionStrips", strip_curves, M_STRIP, width=0.38, height=0.26)
    gn.apply_gn_window_rows("GN_WindowRows", window_curves, M_WIN, spacing=1.7, width=0.80, height=0.40, depth=0.42, prob=0.72, seed=29)

    avoid_blue = [
        (0.0, -42.0, 8.4, 6.2),
        (0.0, 10.0, 12.0, 10.0),
    ]
    gn.apply_gn_greebles_filtered("GN_Greebles", hull_objs_for_gn, avoid_blue, M_TOP, M_RIB, density=0.020, seed=23)

    # 7. Turret at EXACT hero_lib socket
    put_turret("B_t1", (0.0, -42.0, 8.4), 0.7, facing=math.pi)

    # Nav lights & cyan canopy glow
    add_nav_light("nav_port", (-38.2, -66.0, 19.6), (1.0, 0.08, 0.05), 3200, 0.5)
    add_nav_light("nav_stbd", (38.2, -66.0, 19.6), (0.08, 1.0, 0.12), 3200, 0.5)
    add_nav_light("nav_dorsal", (0.0, -12.5, 21.8), (0.7, 0.95, 1.0), 3600, 0.45)

    c_ld = bpy.data.lights.new("canopy_glow", 'POINT')
    c_ld.color = (0.28, 0.78, 1.0)
    c_ld.energy = 6000
    c_ld.shadow_soft_size = 2.5
    co = bpy.data.objects.new("canopy_glow", c_ld)
    co.location = (0.0, 14.0, 12.5)
    gn.link_obj(co)

    add_damage_collection((-36.0, 26.0), 10.0, 8.4)

# ---------------------------------------------------------------------------
# Parent ship assembly to canonical ROOT & save both asset + gn .blend files
# ---------------------------------------------------------------------------
root = bpy.data.objects.new(f"{SHIP.upper()}_SHIP_ROOT", None)
gn.link_obj(root)
for o in list(sc.collection.objects):
    if o is root or o.parent is not None:
        continue
    if o.name in ("key", "rim", "under", "c"):
        continue
    o.parent = root

root["spec"] = (
    f"{SHIP} ship v3 (procedural GN), ~140 m long, nose +Y, +Z up. "
    "hero unit 1.0 = 140 m -> scale ROOT by 1/140 to match sfcp-fleet lib/hero_lib.py. "
    "Delete lights 'key','rim','under' and camera 'c' on import."
)

# Default preview lighting & camera inside saved .blend (AgX Punchy + hard sun key + cool rim)
gn.setup_lighting_preset(sc, preset="variant_a_hero_rim", ship=SHIP)
cd = bpy.data.cameras.new("c")
cd.lens = 38
cam = bpy.data.objects.new("c", cd)
gn.link_obj(cam)
sc.camera = cam
cp, tg = ((105, 150, 52), (0, -2, 6)) if SHIP == "yellow" else ((92, 132, 36), (0, -4, 3))
cam.location = cp
cam.rotation_euler = (Vector(tg) - Vector(cp)).to_track_quat('-Z', 'Y').to_euler()
gn.configure_cycles_gpu(sc, samples=64, res=(1280, 720), transparent=False)

# Save both canonical asset & gn paths so downstream consumers always get v3
for fname in (f"{SHIP}_ship_asset.blend", f"{SHIP}_ship_gn.blend"):
    fpath = os.path.join(OUT_DIR, fname)
    bpy.ops.wm.save_as_mainfile(filepath=fpath)
    print(f"SAVED {fpath}")

# Print exact bounding box & GN vertex count verification
dg = bpy.context.evaluated_depsgraph_get()
min_v = Vector((1e9, 1e9, 1e9))
max_v = Vector((-1e9, -1e9, -1e9))
gn_stats = {}
for o in sc.collection.all_objects:
    if o.type == 'MESH' or (o.type == 'CURVE' and len(o.modifiers) > 0):
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        if o.name.startswith("GN_"):
            gn_stats[o.name] = (len(me.vertices), len(me.polygons))
        mw = o.matrix_world
        for v in me.vertices:
            wv = mw @ v.co
            min_v.x = min(min_v.x, wv.x); min_v.y = min(min_v.y, wv.y); min_v.z = min(min_v.z, wv.z)
            max_v.x = max(max_v.x, wv.x); max_v.y = max(max_v.y, wv.y); max_v.z = max(max_v.z, wv.z)
        ev.to_mesh_clear()

span = max_v - min_v
print(f"BBOX_{SHIP.upper()} x=[{min_v.x:.1f},{max_v.x:.1f}] y=[{min_v.y:.1f},{max_v.y:.1f}] z=[{min_v.z:.1f},{max_v.z:.1f}] "
      f"L={span.y:.1f}m W={span.x:.1f}m H={span.z:.1f}m H/L={span.z / max(span.y, 1e-6):.3f}")
print(f"GN_STATS_{SHIP.upper()} {gn_stats}")
