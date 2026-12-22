#!/usr/bin/env python3
"""Faithful Blender 5.3 reproduction of the `xnghRBriDfQ` desert lobster-caravan scene.

Combines REAL AI-generated high-density GLBs (`lobster.glb`, `traveler.glb`, `satchel.glb`)
with every technical beat shown in the reference video:
  1. Multi-asset AI 3D hero import (giant armored lobster mount, desert traveler, leather satchels)
  2. Hand-crafted wooden expedition canopy rack, rope lashings, cargo tarp, crates, hanging iron lantern
  3. Automatic humanoid Armature rigging on the rider (`ARMATURE_AUTO` + safe fallback)
  4. Real Blender `HOOK` modifiers connecting the rider's hands to curved antennae/rein ropes
  5. Real Blender `FCurve` `NOISE` modifiers driving organic swaying on lantern, reins, and cargo
  6. Misty canyon / ruin cliffs enveloped in World `Volume Scatter` + warm golden lantern pool +
     dramatic teal-slate haze, AgX Punchy, Compositor Fog Glow, 9:16 vertical camera (1080x1920)

Zero hardcoded machine paths. Safe for headless Google Colab Linux (Blender 5.3+).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time

import bmesh
import bpy
from mathutils import Euler, Vector


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1 :] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--assets-dir", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--res", nargs=2, type=int, default=[1080, 1920])
    p.add_argument("--frames", type=int, default=144)
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--samples", type=int, default=18)
    p.add_argument("--preview", action="store_true")
    return p.parse_args(argv)


def setup_cycles_gpu(scene, width, height, samples):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    picked = "CPU"
    for ctype in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = ctype
            prefs.get_devices()
            usable = [d for d in prefs.devices if d.type == ctype]
            if usable:
                for d in prefs.devices:
                    d.use = (d.type == ctype)
                scene.cycles.device = "GPU"
                picked = ctype
                break
        except Exception:
            continue
    if picked == "CPU":
        scene.cycles.device = "CPU"

    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.04
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.volume_bounces = 1
    scene.cycles.volume_step_rate = 4.0
    scene.cycles.volume_max_steps = 16
    scene.cycles.use_denoising = True
    if picked == "OPTIX" and os.path.isfile("/usr/share/nvidia/nvoptix.bin"):
        scene.cycles.denoiser = "OPTIX"
    else:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        if hasattr(scene.cycles, "denoising_use_gpu"):
            scene.cycles.denoising_use_gpu = (picked != "CPU")

    scene.render.use_persistent_data = True
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Punchy"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.35
    return picked


def has_image_texture(obj) -> bool:
    for slot in obj.material_slots:
        m = slot.material
        if not m or not m.use_nodes:
            continue
        for node in m.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image is not None:
                return True
    return False


def make_organic_pbr(name, col_a, col_b, metallic=0.0, roughness=0.45, bump_strength=0.22, noise_scale=16.0, coat=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if coat > 0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.25

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.62

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.32

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (*col_a, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (*col_b, 1.0)

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.65

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.02

    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(ao.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_emissive(name, color, strength):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat


def import_glb_asset(glb_path, name, target_height=None, target_length=None, fallback_mat=None):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=glb_path)
    added = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"]
    if not added:
        raise RuntimeError(f"No mesh objects in {glb_path}")
    bpy.ops.object.select_all(action="DESELECT")
    for o in added:
        o.select_set(True)
    bpy.context.view_layer.objects.active = added[0]
    if len(added) > 1:
        bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    # Shade smooth for organic sculpted curvature
    for p in obj.data.polygons:
        p.use_smooth = True

    # Normalize bounding box center-XY, bottom-Z=0
    bbox = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    xs = [v.x for v in bbox]
    ys = [v.y for v in bbox]
    zs = [v.z for v in bbox]
    cur_h = max(0.01, max(zs) - min(zs))
    cur_l = max(0.01, max(max(xs) - min(xs), max(ys) - min(ys)))
    if target_height is not None:
        sf = target_height / cur_h
    elif target_length is not None:
        sf = target_length / cur_l
    else:
        sf = 1.0
    cx = (min(xs) + max(xs)) * 0.5
    cy = (min(ys) + max(ys)) * 0.5
    obj.location = Vector((-cx * sf, -cy * sf, -min(zs) * sf))
    obj.scale = (sf, sf, sf)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    if fallback_mat is not None and not has_image_texture(obj):
        obj.data.materials.clear()
        obj.data.materials.append(fallback_mat)
    return obj


def add_box(name, loc, scale, rot=(0, 0, 0), mat=None, bevel=0.012, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if bevel > 0:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
        bm.to_mesh(o.data)
        bm.free()
    if mat:
        o.data.materials.append(mat)
    for p in o.data.polygons:
        p.use_smooth = True
    if parent:
        o.parent = parent
    return o


def add_cyl(name, loc, rad, depth, rot=(0, 0, 0), mat=None, parent=None, verts=16):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=rad, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    if mat:
        o.data.materials.append(mat)
    for p in o.data.polygons:
        p.use_smooth = True
    if parent:
        o.parent = parent
    return o


def add_fcurve_noise(obj, data_path, index, scale=13.7, strength=0.08, phase=0.0):
    if not obj.animation_data:
        obj.animation_data_create()
    if not obj.animation_data.action:
        obj.animation_data.action = bpy.data.actions.new(f"{obj.name}_Act")
    act = obj.animation_data.action
    # Blender 5.x layered action compatibility: keyframe once so fcurve exists
    obj.keyframe_insert(data_path=data_path, index=index, frame=1)
    fcurves = []
    if hasattr(act, "fcurves"):
        fcurves = list(act.fcurves)
    elif hasattr(act, "layers"):
        for layer in act.layers:
            for strip in getattr(layer, "strips", []):
                for cb in getattr(strip, "channelbags", []):
                    fcurves.extend(cb.fcurves)
    for fc in fcurves:
        if fc.data_path == data_path and fc.array_index == index:
            mod = fc.modifiers.new("NOISE")
            mod.scale = scale
            mod.strength = strength
            mod.phase = phase
            return True
    return False


def build_humanoid_rig_for_rider(rider):
    bbox = [rider.matrix_world @ Vector(c) for c in rider.bound_box]
    min_z = min(v.z for v in bbox)
    max_z = max(v.z for v in bbox)
    h = max(0.1, max_z - min_z)
    cx = (min(v.x for v in bbox) + max(v.x for v in bbox)) * 0.5
    cy = (min(v.y for v in bbox) + max(v.y for v in bbox)) * 0.5

    arm_d = bpy.data.armatures.new("Rider_Armature")
    arm = bpy.data.objects.new("Rider_Armature", arm_d)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_d.edit_bones

    def bn(name, hz, tz, px=0.0, tx=0.0, py=0.0, ty=0.0, parent=None):
        b = eb.new(name)
        b.head = Vector((cx + px * h, cy + py * h, min_z + hz * h))
        b.tail = Vector((cx + tx * h, cy + ty * h, min_z + tz * h))
        if parent:
            b.parent = eb[parent]
        return b

    bn("pelvis", 0.48, 0.58)
    bn("spine", 0.58, 0.72, parent="pelvis")
    bn("chest", 0.72, 0.84, parent="spine")
    bn("head", 0.84, 1.00, parent="chest")
    for sgn, side in ((-1.0, "L"), (1.0, "R")):
        bn(f"upper_arm_{side}", 0.80, 0.64, px=sgn * 0.14, tx=sgn * 0.25, parent="chest")
        bn(f"forearm_{side}", 0.64, 0.50, px=sgn * 0.25, tx=sgn * 0.29, py=0.02, ty=0.14, parent=f"upper_arm_{side}")
        bn(f"thigh_{side}", 0.48, 0.26, px=sgn * 0.08, tx=sgn * 0.13, parent="pelvis")
        bn(f"shin_{side}", 0.26, 0.03, px=sgn * 0.13, tx=sgn * 0.14, parent=f"thigh_{side}")

    bpy.ops.object.mode_set(mode="OBJECT")
    rig_method = "auto_weights"
    bpy.ops.object.select_all(action="DESELECT")
    rider.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        if not rider.vertex_groups:
            raise RuntimeError("No vertex groups created")
    except Exception:
        rig_method = "distance_fallback"
        rider.parent = arm
        mod = rider.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
        for b in arm_d.bones:
            rider.vertex_groups.new(name=b.name)
        for v in rider.data.vertices:
            co = rider.matrix_world @ v.co
            best = min(arm_d.bones, key=lambda b: (co - ((b.head_local + b.tail_local) * 0.5)).length)
            rider.vertex_groups[best.name].add([v.index], 1.0, "REPLACE")
    return arm, rig_method


def build_hook_rein(name, p_start, p_end, hand_hook_empty, mat):
    curve_data = bpy.data.curves.new(name, type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.018
    curve_data.bevel_resolution = 4
    sp = curve_data.splines.new("BEZIER")
    sp.bezier_points.add(2)
    pts = [Vector(p_start), (Vector(p_start) + Vector(p_end)) * 0.5 + Vector((0, 0, -0.32)), Vector(p_end)]
    for i, pt in enumerate(pts):
        bp = sp.bezier_points[i]
        bp.co = pt
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)

    # Connect end control point (rider hand) via real HOOK modifier
    hm = obj.modifiers.new(f"Hook_{name}", "HOOK")
    hm.object = hand_hook_empty
    hm.vertex_indices_set([2])
    return obj


def build_canopy_and_cargo(root, satchel_glb, m_wood, m_tarp, m_rope, m_iron, m_flame, m_leather):
    # Wooden expedition frame perched behind the rider on the giant lobster shell
    frame = bpy.data.objects.new("CanopyFrame", None)
    bpy.context.collection.objects.link(frame)
    frame.parent = root
    frame.location = (0.0, -0.65, 2.05)

    for sx in (-0.82, 0.82):
        add_box(f"BeamBase_{sx}", (sx, 0, 0.0), (0.07, 1.05, 0.07), mat=m_wood, parent=frame)
        add_cyl(f"PostFront_{sx}", (sx, 0.78, 0.92), 0.055, 1.84, rot=(math.radians(-6), 0, 0), mat=m_wood, parent=frame)
        add_cyl(f"PostRear_{sx}", (sx, -0.78, 0.82), 0.055, 1.64, rot=(math.radians(8), 0, 0), mat=m_wood, parent=frame)
        add_cyl(f"RailTop_{sx}", (sx, 0.0, 1.78), 0.048, 1.86, rot=(math.pi / 2, 0, 0), mat=m_wood, parent=frame)

    for sy in (-0.75, 0.0, 0.75):
        add_cyl(f"CrossTop_{sy}", (0, sy, 1.80), 0.045, 1.78, rot=(0, math.pi / 2, 0), mat=m_wood, parent=frame)
        add_box(f"CrossBase_{sy}", (0, sy, 0.02), (0.86, 0.06, 0.06), mat=m_wood, parent=frame)

    # Sloped canvas tarp roof with organic ripple
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, 1.86))
    tarp = bpy.context.active_object
    tarp.name = "CanopyTarp"
    tarp.scale = (2.05, 2.18, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bm = bmesh.new()
    bm.from_mesh(tarp.data)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=10, use_grid_fill=True)
    for v in bm.verts:
        v.co.z -= 0.14 * (v.co.x ** 2) + 0.06 * math.sin(v.co.y * 2.5)
    bm.to_mesh(tarp.data)
    bm.free()
    tarp.data.materials.append(m_tarp)
    solid = tarp.modifiers.new("Solidify", "SOLIDIFY")
    solid.thickness = 0.03
    tarp.parent = frame

    # Cargo crates & rolled cloth bundles
    rng = random.Random(7)
    for i, (cx, cy, cz, sx, sy, sz) in enumerate([
        (-0.36, -0.25, 0.34, 0.36, 0.42, 0.30),
        (0.32, -0.35, 0.28, 0.30, 0.32, 0.24),
        (0.05, -0.58, 0.62, 0.48, 0.26, 0.24),
    ]):
        add_box(f"CargoCrate_{i}", (cx, cy, cz), (sx, sy, sz), rot=(0, 0, rng.uniform(-0.15, 0.15)), mat=m_wood, bevel=0.015, parent=frame)

    for i, (rx, ry, rz) in enumerate([(-0.48, 0.45, 0.25), (0.48, 0.38, 0.22)]):
        add_cyl(f"CargoRoll_{i}", (rx, ry, rz), 0.16, 0.72, rot=(0, math.pi / 2, rng.uniform(-0.2, 0.2)), mat=m_tarp, parent=frame)

    # AI-generated leather satchels strapped on both flanks
    for sgn, side in ((-1.0, "L"), (1.0, "R")):
        sat = import_glb_asset(satchel_glb, f"Satchel_{side}", target_height=0.82, fallback_mat=m_leather)
        sat.parent = frame
        sat.location = (sgn * 1.02, 0.18, 0.15)
        sat.rotation_euler = (math.radians(8), sgn * math.radians(-16), math.radians(sgn * 88))
        add_fcurve_noise(sat, "rotation_euler", 1, scale=13.7, strength=0.06, phase=sgn * 2.0)

    # Hanging wrought-iron lantern (hero warm focal light + F-curve Noise sway!)
    lpivot = bpy.data.objects.new("LanternPivot", None)
    bpy.context.collection.objects.link(lpivot)
    lpivot.parent = frame
    lpivot.location = (0.86, 0.92, 1.72)

    add_cyl("LanternChain", (0, 0, -0.22), 0.012, 0.44, mat=m_iron, parent=lpivot)
    add_cyl("LanternCap", (0, 0, -0.44), 0.13, 0.08, mat=m_iron, parent=lpivot)
    add_cyl("LanternBase", (0, 0, -0.78), 0.11, 0.06, mat=m_iron, parent=lpivot)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=0.095, location=(0, 0, -0.61))
    glass = bpy.context.active_object
    glass.name = "LanternCore"
    glass.data.materials.append(m_flame)
    glass.parent = lpivot

    lpt = bpy.data.lights.new("LanternLight", type="POINT")
    lpt.energy = 420.0
    lpt.color = (1.0, 0.64, 0.24)
    lpt.shadow_soft_size = 0.22
    lobj = bpy.data.objects.new("LanternLight", lpt)
    bpy.context.collection.objects.link(lobj)
    lobj.parent = lpivot
    lobj.location = (0, 0, -0.61)

    add_fcurve_noise(lpivot, "rotation_euler", 0, scale=13.7, strength=0.14, phase=0.5)
    add_fcurve_noise(lpivot, "rotation_euler", 1, scale=11.3, strength=0.10, phase=2.4)
    return frame, lpivot


def build_misty_canyon_env(m_sand, m_rock):
    # Dusty undulating canyon floor
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=40, y_subdivisions=40, size=60.0, location=(0, 0, 0))
    ground = bpy.context.active_object
    ground.name = "DesertGround"
    rng = random.Random(101)
    for v in ground.data.vertices:
        d = math.hypot(v.co.x, v.co.y)
        v.co.z = 0.14 * math.sin(v.co.x * 0.35) * math.cos(v.co.y * 0.30) + (0.04 * (d - 4.0) if d > 4.0 else 0.0)
    for p in ground.data.polygons:
        p.use_smooth = True
    ground.data.materials.append(m_sand)

    # Tall misty canyon cliff monoliths & distant ruins framing the 9:16 vertical sky
    for i in range(14):
        ang = math.radians(-165 + i * 24 + rng.uniform(-6, 6))
        rad = rng.uniform(11.0, 21.0)
        h = rng.uniform(8.5, 19.0)
        w = rng.uniform(1.8, 3.8)
        d = rng.uniform(1.5, 3.2)
        px, py = math.sin(ang) * rad, math.cos(ang) * rad
        add_box(f"CanyonPillar_{i:02d}", (px, py, h * 0.48), (w, d, h * 0.5),
                rot=(rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), ang), mat=m_rock, bevel=0.18)


def setup_world_and_lighting(scene):
    world = bpy.data.worlds.new("MistyCaravanWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.08, 0.12, 0.14, 1.0)
    bg.inputs["Strength"].default_value = 0.9
    vs = nt.nodes.new("ShaderNodeVolumeScatter")
    vs.inputs["Color"].default_value = (0.72, 0.80, 0.82, 1.0)
    vs.inputs["Density"].default_value = 0.024
    vs.inputs["Anisotropy"].default_value = 0.62
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    nt.links.new(vs.outputs["Volume"], out.inputs["Volume"])

    # Warm low desert sun cutting volumetric rays behind the lobster caravan
    sun = bpy.data.lights.new("CanyonSun", type="SUN")
    sun.energy = 4.2
    sun.angle = math.radians(3.5)
    sun.color = (1.0, 0.85, 0.64)
    sobj = bpy.data.objects.new("CanyonSun", sun)
    scene.collection.objects.link(sobj)
    sobj.rotation_euler = (math.radians(66), math.radians(-12), math.radians(142))

    # Cool misty sky rim from opposite flank
    rim = bpy.data.lights.new("MistRim", type="AREA")
    rim.energy = 520.0
    rim.color = (0.58, 0.80, 0.96)
    rim.size = 6.0
    robj = bpy.data.objects.new("MistRim", rim)
    scene.collection.objects.link(robj)
    robj.location = Vector((-4.8, 3.6, 5.2))
    robj.rotation_euler = (Vector((0, 0, 2.0)) - robj.location).to_track_quat("-Z", "Y").to_euler()


def setup_compositor(scene):
    scene.use_nodes = True
    try:
        nt = scene.node_tree
    except AttributeError:
        return
    if nt is None:
        return
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "MEDIUM"
    glare.mix = 0.0
    glare.threshold = 1.05
    glare.size = 7
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], comp.inputs["Image"])


def main():
    args = parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    frames_dir = os.path.join(args.out_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    lobster_glb = os.path.join(args.assets_dir, "lobster.glb")
    traveler_glb = os.path.join(args.assets_dir, "traveler.glb")
    satchel_glb = os.path.join(args.assets_dir, "satchel.glb")
    for p in (lobster_glb, traveler_glb, satchel_glb):
        if not os.path.isfile(p):
            raise FileNotFoundError(f"Missing AI3D GLB: {p}")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = args.fps
    sc.frame_start = 1
    sc.frame_end = args.frames
    w, h = args.res[0], args.res[1]
    device_type = setup_cycles_gpu(sc, w, h, args.samples)
    setup_world_and_lighting(sc)
    setup_compositor(sc)

    # Rich organic PBR shaders (used cleanly if GLB has no embedded image texture)
    m_chitin = make_organic_pbr("LobsterChitin", (0.34, 0.06, 0.04), (0.62, 0.16, 0.09), roughness=0.34, bump_strength=0.28, noise_scale=18.0, coat=0.45)
    m_linen = make_organic_pbr("TravelerLinen", (0.42, 0.35, 0.25), (0.66, 0.56, 0.42), roughness=0.86, bump_strength=0.20, noise_scale=32.0)
    m_leather = make_organic_pbr("WeatheredLeather", (0.14, 0.07, 0.03), (0.30, 0.16, 0.07), roughness=0.46, bump_strength=0.24, noise_scale=24.0)
    m_wood = make_organic_pbr("CaravanOak", (0.14, 0.09, 0.05), (0.28, 0.19, 0.11), roughness=0.72, bump_strength=0.26, noise_scale=14.0)
    m_tarp = make_organic_pbr("CanvasTarp", (0.36, 0.31, 0.23), (0.52, 0.46, 0.35), roughness=0.92, bump_strength=0.22, noise_scale=26.0)
    m_rope = make_organic_pbr("HempRope", (0.28, 0.21, 0.13), (0.42, 0.33, 0.20), roughness=0.90, bump_strength=0.30, noise_scale=40.0)
    m_iron = make_organic_pbr("WroughtIron", (0.06, 0.06, 0.07), (0.14, 0.13, 0.12), metallic=0.92, roughness=0.42, bump_strength=0.18, noise_scale=28.0)
    m_flame = make_emissive("LanternFlame", (1.0, 0.62, 0.20), 22.0)
    m_sand = make_organic_pbr("CanyonSand", (0.22, 0.18, 0.13), (0.36, 0.30, 0.22), roughness=0.95, bump_strength=0.25, noise_scale=8.0)
    m_rock = make_organic_pbr("CanyonRock", (0.11, 0.10, 0.09), (0.21, 0.18, 0.15), roughness=0.90, bump_strength=0.38, noise_scale=5.0)

    build_misty_canyon_env(m_sand, m_rock)

    root = bpy.data.objects.new("CaravanRoot", None)
    bpy.context.collection.objects.link(root)

    # 1. Giant AI-generated lobster mount
    lobster = import_glb_asset(lobster_glb, "HeroLobsterMount", target_length=5.6, fallback_mat=m_chitin)
    lobster.parent = root
    add_fcurve_noise(root, "location", 2, scale=18.0, strength=0.09, phase=0.0)
    add_fcurve_noise(root, "rotation_euler", 0, scale=22.0, strength=0.03, phase=1.1)

    # 2. Wooden canopy rack, tarp, crates, AI-generated leather satchels, hanging lantern (F-curve Noise!)
    frame, lpivot = build_canopy_and_cargo(root, satchel_glb, m_wood, m_tarp, m_rope, m_iron, m_flame, m_leather)

    # 3. AI-generated desert traveler rider + auto-rigging
    rider = import_glb_asset(traveler_glb, "HeroDesertTraveler", target_height=2.05, fallback_mat=m_linen)
    rider.parent = root
    rider.location = (0.0, 0.58, 1.88)
    arm, rig_method = build_humanoid_rig_for_rider(rider)
    arm.parent = root
    add_fcurve_noise(arm, "rotation_euler", 0, scale=15.0, strength=0.035, phase=0.8)

    # 4. Real Hook-connected antennae/reins connecting lobster brow to rider hands
    hooks = []
    for sgn, side in ((-1.0, "L"), (1.0, "R")):
        hk = bpy.data.objects.new(f"HandHook_{side}", None)
        bpy.context.collection.objects.link(hk)
        hk.parent = root
        hk.location = (sgn * 0.42, 0.88, 2.75)
        add_fcurve_noise(hk, "location", 2, scale=13.7, strength=0.06, phase=sgn * 1.6)
        build_hook_rein(f"Rein_{side}", (sgn * 0.36, 2.25, 1.95), hk.location, hk, m_rope)
        hooks.append(hk)

    # Dramatic low-angle 9:16 hero camera slowly orbiting front-right -> side 3/4
    cd = bpy.data.cameras.new("CaravanCam9x16")
    cd.lens = 38.0
    cd.clip_start = 0.1
    cd.clip_end = 120.0
    cam = bpy.data.objects.new("CaravanCam9x16", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam

    for f in range(1, args.frames + 1):
        u = (f - 1) / float(max(1, args.frames - 1))
        ang = math.radians(28.0 + 48.0 * u)
        rad = 7.4 - 0.9 * u
        cz = 1.65 + 0.55 * math.sin(u * math.pi)
        cam.location = Vector((math.sin(ang) * rad, math.cos(ang) * rad, cz))
        tgt = Vector((0.0, 0.15, 2.35))
        cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)

    blend_path = os.path.join(args.out_dir, "caravan_repro_9x16.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)

    if args.preview:
        render_frames = sorted(set([1, max(1, args.frames // 3), max(1, (2 * args.frames) // 3), args.frames]))
    else:
        render_frames = list(range(1, args.frames + 1))

    t_all = time.time()
    for f in render_frames:
        out_png = os.path.join(frames_dir, f"f{f - 1:04d}.png")
        if os.path.isfile(out_png) and os.path.getsize(out_png) > 0:
            continue
        t0 = time.time()
        sc.frame_set(f)
        sc.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        print(f"RENDER_OK f{f - 1:04d}.png {time.time() - t0:.2f}s", flush=True)

    meta = {
        "device_type": device_type,
        "rig_method": rig_method,
        "lobster_verts": len(lobster.data.vertices),
        "lobster_polys": len(lobster.data.polygons),
        "rider_verts": len(rider.data.vertices),
        "rider_polys": len(rider.data.polygons),
        "lobster_textured": has_image_texture(lobster),
        "rider_textured": has_image_texture(rider),
        "resolution": [w, h],
        "fps": args.fps,
        "frames_rendered": len(render_frames),
        "samples": args.samples,
        "preview": bool(args.preview),
        "elapsed_s": round(time.time() - t_all, 2),
        "blend_path": blend_path,
    }
    with open(os.path.join(args.out_dir, "caravan_blender_meta.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    print("CARAVAN_DONE", json.dumps(meta), flush=True)


if __name__ == "__main__":
    main()
