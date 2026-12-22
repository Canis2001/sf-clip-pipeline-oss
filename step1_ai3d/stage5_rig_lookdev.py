#!/usr/bin/env python3
"""Stage 5: Auto-Rigging, Procedural Noise Animation, and 9:16 Volume Scatter Lookdev.

Implements the `ai_enhanced_detail_workflow` finishing stage inside `step1_ai3d`:
- Imports a cleaned GLB from Stage 4 (`04_clean_model.glb`) OR builds a 100% original-IP
  procedural hero mech-droid (`AEGIS-MK4 CARAPACE`) inside a geometric monolith chamber.
- Attaches a humanoid Armature using `ARMATURE_AUTO` (Automatic Weights) with a safe
  nearest-bone distance-weight fallback for non-manifold AI-generated meshes.
- Applies procedural noise-driven secondary motion (Displace + animated noise empty)
  alongside subtle idle breathing and floating thruster pod oscillation.
- Renders a vertical 9:16 (1080x1920) orbital camera showcase with World Volume Scatter,
  three-point rim lighting, AgX Punchy color management, and GPU OIDN denoising.

Zero hardcoded machine paths. Safe for headless Google Colab Linux (Blender 5.3+).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _SCRIPT_DIR.parents[0]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def _nowin() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def _blender_script_body() -> str:
    return r'''
import argparse
import json
import math
import os
import sys
import time

import bmesh
import bpy
from mathutils import Euler, Vector


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1 :] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--in-glb", default="")
    p.add_argument("--out-dir", required=True)
    p.add_argument("--res", nargs=2, type=int, default=[1080, 1920])
    p.add_argument("--frames", type=int, default=144)
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--samples", type=int, default=16)
    p.add_argument("--preview", action="store_true")
    p.add_argument("--procedural-demo", action="store_true")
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
    scene.view_settings.exposure = 0.25
    return picked


def make_pbr_mat(name, base_color, metallic=0.75, roughness=0.32, emit=None, emit_strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emit is not None and emit_strength > 0:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    # Subtle procedural micro-bump for close-up surface detail
    if emit_strength == 0:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 18.0
        noise.inputs["Detail"].default_value = 6.0
        noise.inputs["Roughness"].default_value = 0.58
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.14
        bump.inputs["Distance"].default_value = 0.015
        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def add_beveled_part(name, kind, loc, scale, rot=(0, 0, 0), mat=None, bevel=0.02, segments=2):
    if kind == "CUBE":
        bpy.ops.mesh.primitive_cube_add(size=2.0, location=loc, rotation=rot)
    elif kind == "CYL":
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=1.0, depth=2.0, location=loc, rotation=rot)
    elif kind == "SPHERE":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=1.0, location=loc, rotation=rot)
    elif kind == "CONE":
        bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=1.0, radius2=0.35, depth=2.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if bevel > 0 and kind in ("CUBE", "CYL", "CONE"):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=segments, affect="EDGES", clamp_overlap=True)
        bm.to_mesh(obj.data)
        bm.free()
    if mat is not None:
        obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def build_procedural_carapace_droid():
    """Original-IP articulated mechanical-organic carapace droid (~2.0m tall)."""
    m_armor = make_pbr_mat("CarapaceArmor", (0.28, 0.31, 0.35), metallic=0.82, roughness=0.28)
    m_dark = make_pbr_mat("CarapaceFrame", (0.10, 0.11, 0.14), metallic=0.88, roughness=0.38)
    m_brass = make_pbr_mat("CarapaceTrim", (0.66, 0.48, 0.24), metallic=0.92, roughness=0.26)
    m_cyan = make_pbr_mat("CarapaceCyan", (0.16, 0.86, 1.0), metallic=0.0, roughness=0.1, emit=(0.16, 0.86, 1.0), emit_strength=18.0)
    m_amber = make_pbr_mat("CarapaceAmber", (1.0, 0.56, 0.14), metallic=0.0, roughness=0.1, emit=(1.0, 0.56, 0.14), emit_strength=14.0)

    parts = []
    # Pelvis & spine
    parts.append(add_beveled_part("Pelvis", "CUBE", (0, 0, 0.94), (0.20, 0.13, 0.10), mat=m_dark, bevel=0.02))
    parts.append(add_beveled_part("WaistCore", "CYL", (0, 0, 1.12), (0.12, 0.11, 0.14), mat=m_brass, bevel=0.012))
    # Armored chest carapace
    parts.append(add_beveled_part("ChestMain", "CUBE", (0, 0.02, 1.38), (0.26, 0.17, 0.20), mat=m_armor, bevel=0.045, segments=3))
    parts.append(add_beveled_part("ChestPlateL", "CUBE", (-0.17, 0.14, 1.40), (0.12, 0.07, 0.14), (0.15, -0.1, 0.24), mat=m_armor, bevel=0.025))
    parts.append(add_beveled_part("ChestPlateR", "CUBE", (0.17, 0.14, 1.40), (0.12, 0.07, 0.14), (0.15, 0.1, -0.24), mat=m_armor, bevel=0.025))
    parts.append(add_beveled_part("ReactorRing", "CYL", (0, 0.20, 1.40), (0.075, 0.075, 0.025), (math.pi / 2, 0, 0), mat=m_brass, bevel=0.008))
    parts.append(add_beveled_part("ReactorCore", "SPHERE", (0, 0.21, 1.40), (0.052, 0.028, 0.052), mat=m_cyan, bevel=0))
    # Neck & head visor
    parts.append(add_beveled_part("Neck", "CYL", (0, 0.0, 1.63), (0.075, 0.075, 0.08), mat=m_dark, bevel=0.01))
    parts.append(add_beveled_part("HeadHelm", "CUBE", (0, 0.02, 1.79), (0.125, 0.145, 0.125), mat=m_armor, bevel=0.045, segments=3))
    parts.append(add_beveled_part("HeadCrest", "CUBE", (0, 0.0, 1.92), (0.032, 0.12, 0.038), mat=m_brass, bevel=0.012))
    parts.append(add_beveled_part("HeadVisor", "CUBE", (0, 0.15, 1.79), (0.095, 0.025, 0.028), mat=m_cyan, bevel=0.006))

    # Shoulders, arms, hands
    for sgn, side in ((-1.0, "L"), (1.0, "R")):
        parts.append(add_beveled_part(f"Pauldron_{side}", "SPHERE", (sgn * 0.36, 0.0, 1.50), (0.14, 0.13, 0.10), mat=m_armor, bevel=0))
        parts.append(add_beveled_part(f"PauldronTrim_{side}", "CYL", (sgn * 0.39, 0.04, 1.51), (0.035, 0.035, 0.06), (0, math.pi / 2, 0), mat=m_amber, bevel=0.005))
        parts.append(add_beveled_part(f"UpperArm_{side}", "CYL", (sgn * 0.39, 0.0, 1.27), (0.062, 0.062, 0.18), mat=m_dark, bevel=0.01))
        parts.append(add_beveled_part(f"Elbow_{side}", "SPHERE", (sgn * 0.41, 0.02, 1.07), (0.062, 0.062, 0.062), mat=m_brass, bevel=0))
        parts.append(add_beveled_part(f"ForeArm_{side}", "CUBE", (sgn * 0.43, 0.08, 0.90), (0.062, 0.065, 0.15), (0.28, 0, sgn * -0.06), mat=m_armor, bevel=0.02))
        parts.append(add_beveled_part(f"Hand_{side}", "CUBE", (sgn * 0.44, 0.13, 0.72), (0.045, 0.055, 0.065), mat=m_dark, bevel=0.015))
        # Legs
        parts.append(add_beveled_part(f"Thigh_{side}", "CUBE", (sgn * 0.14, 0.0, 0.70), (0.085, 0.092, 0.21), mat=m_armor, bevel=0.025))
        parts.append(add_beveled_part(f"Knee_{side}", "CYL", (sgn * 0.14, 0.08, 0.48), (0.058, 0.058, 0.07), (0, math.pi / 2, 0), mat=m_brass, bevel=0.01))
        parts.append(add_beveled_part(f"Shin_{side}", "CUBE", (sgn * 0.14, -0.02, 0.27), (0.078, 0.095, 0.20), mat=m_dark, bevel=0.025))
        parts.append(add_beveled_part(f"Foot_{side}", "CUBE", (sgn * 0.14, 0.07, 0.055), (0.092, 0.16, 0.055), mat=m_armor, bevel=0.02))

    # Join hero body into one mesh for automatic weighting
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    hero = bpy.context.active_object
    hero.name = "HeroCarapaceDroid"

    # Secondary-motion backpack pods & trailing noise-deformed fins (animated separately)
    accessories = []
    pack = add_beveled_part("BackpackCore", "CUBE", (0, -0.22, 1.40), (0.18, 0.10, 0.22), mat=m_dark, bevel=0.03)
    accessories.append(pack)
    for sgn, side in ((-1.0, "L"), (1.0, "R")):
        pod = add_beveled_part(f"BackpackPod_{side}", "CONE", (sgn * 0.29, -0.28, 1.56), (0.068, 0.068, 0.24), (math.radians(-22), sgn * math.radians(16), 0), mat=m_armor, bevel=0.015)
        glow = add_beveled_part(f"BackpackGlow_{side}", "SPHERE", (sgn * 0.34, -0.35, 1.38), (0.042, 0.042, 0.042), mat=m_cyan, bevel=0)
        glow.parent = pod
        fin = add_beveled_part(f"NoiseFin_{side}", "CUBE", (sgn * 0.22, -0.34, 1.66), (0.012, 0.06, 0.32), (math.radians(-18), sgn * math.radians(8), 0), mat=m_brass, bevel=0.004)
        # Subdivide fin for smooth procedural noise vertex animation
        bm = bmesh.new()
        bm.from_mesh(fin.data)
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=6, use_grid_fill=True)
        bm.to_mesh(fin.data)
        bm.free()
        accessories.extend([pod, fin])
    return hero, accessories, (m_dark, m_armor, m_cyan, m_amber)


def import_and_normalize_glb(glb_path):
    bpy.ops.import_scene.gltf(filepath=glb_path)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh objects imported from {glb_path}")
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    hero = bpy.context.active_object
    hero.name = "AI3D_HeroAsset"
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    bbox = [hero.matrix_world @ Vector(c) for c in hero.bound_box]
    min_z = min(v.z for v in bbox)
    max_z = max(v.z for v in bbox)
    h = max(0.01, max_z - min_z)
    scale_f = 1.9 / h
    cx = (min(v.x for v in bbox) + max(v.x for v in bbox)) * 0.5
    cy = (min(v.y for v in bbox) + max(v.y for v in bbox)) * 0.5
    hero.location = Vector((-cx * scale_f, -cy * scale_f, -min_z * scale_f))
    hero.scale = (scale_f, scale_f, scale_f)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return hero


def build_humanoid_armature_and_rig(hero):
    """Creates a clean humanoid armature and binds hero mesh via Automatic Weights (with safe fallback)."""
    arm_data = bpy.data.armatures.new("AutoRig_Armature")
    arm = bpy.data.objects.new("AutoRig_Armature", arm_data)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def bone(name, head, tail, parent=None):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent is not None:
            b.parent = eb[parent]
        return b

    bone("root", (0, 0, 0), (0, 0, 0.25))
    bone("pelvis", (0, 0, 0.90), (0, 0, 1.08), "root")
    bone("spine", (0, 0, 1.08), (0, 0, 1.32), "pelvis")
    bone("chest", (0, 0, 1.32), (0, 0, 1.60), "spine")
    bone("neck", (0, 0, 1.60), (0, 0, 1.72), "chest")
    bone("head", (0, 0, 1.72), (0, 0, 1.96), "neck")
    for sgn, side in ((-1.0, "L"), (1.0, "R")):
        bone(f"shoulder_{side}", (sgn * 0.14, 0, 1.50), (sgn * 0.34, 0, 1.50), "chest")
        bone(f"upper_arm_{side}", (sgn * 0.34, 0, 1.50), (sgn * 0.40, 0.02, 1.08), f"shoulder_{side}")
        bone(f"forearm_{side}", (sgn * 0.40, 0.02, 1.08), (sgn * 0.44, 0.12, 0.72), f"upper_arm_{side}")
        bone(f"thigh_{side}", (sgn * 0.14, 0, 0.90), (sgn * 0.14, 0.04, 0.48), "pelvis")
        bone(f"shin_{side}", (sgn * 0.14, 0.04, 0.48), (sgn * 0.14, 0.02, 0.06), f"thigh_{side}")

    bpy.ops.object.mode_set(mode="OBJECT")

    rig_method = "auto_weights"
    bpy.ops.object.select_all(action="DESELECT")
    hero.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        if not any(vg.name for vg in hero.vertex_groups):
            raise RuntimeError("Empty vertex groups after ARMATURE_AUTO")
    except Exception:
        rig_method = "distance_fallback"
        hero.parent = arm
        mod = hero.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
        for b in arm_data.bones:
            hero.vertex_groups.new(name=b.name)
        for v in hero.data.vertices:
            co = hero.matrix_world @ v.co
            best_b = min(
                arm_data.bones,
                key=lambda b: (co - ((b.head_local + b.tail_local) * 0.5)).length,
            )
            hero.vertex_groups[best_b.name].add([v.index], 1.0, "REPLACE")

    return arm, rig_method, len(arm_data.bones)


def animate_rig_and_noise(arm, accessories, frames):
    # Subtle breathing & heroic idle motion on armature pose bones
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm.pose.bones
    keys = [1, frames // 4, frames // 2, (3 * frames) // 4, frames]
    for f in keys:
        ph = 2.0 * math.pi * (f - 1) / float(max(1, frames - 1))
        if "spine" in pb:
            pb["spine"].rotation_mode = "XYZ"
            pb["spine"].rotation_euler = (math.radians(2.2 * math.sin(ph)), 0.0, math.radians(1.6 * math.cos(ph)))
            pb["spine"].keyframe_insert("rotation_euler", frame=f)
        if "chest" in pb:
            pb["chest"].rotation_mode = "XYZ"
            pb["chest"].rotation_euler = (math.radians(2.8 * math.sin(ph + 0.6)), 0.0, 0.0)
            pb["chest"].keyframe_insert("rotation_euler", frame=f)
        if "head" in pb:
            pb["head"].rotation_mode = "XYZ"
            pb["head"].rotation_euler = (math.radians(-2.0 * math.sin(ph)), 0.0, math.radians(6.5 * math.sin(ph)))
            pb["head"].keyframe_insert("rotation_euler", frame=f)
        for sgn, side in ((-1.0, "L"), (1.0, "R")):
            if f"upper_arm_{side}" in pb:
                b = pb[f"upper_arm_{side}"]
                b.rotation_mode = "XYZ"
                b.rotation_euler = (math.radians(3.5 * math.sin(ph + sgn * 0.5)), 0.0, math.radians(sgn * 2.5 * math.cos(ph)))
                b.keyframe_insert("rotation_euler", frame=f)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Procedural noise empty + Displace modifier for organic secondary vibration
    noise_empty = bpy.data.objects.new("NoiseDriveEmpty", None)
    bpy.context.collection.objects.link(noise_empty)
    noise_empty.location = (0, 0, 0)
    noise_empty.keyframe_insert("location", frame=1)
    noise_empty.location = (0.0, 0.0, 3.2)
    noise_empty.keyframe_insert("location", frame=frames)

    tex = bpy.data.textures.new("ProcNoiseTex", type="CLOUDS")
    tex.noise_scale = 0.25
    tex.noise_depth = 3

    for i, acc in enumerate(accessories):
        if acc.type == "MESH" and "Fin" in acc.name:
            dm = acc.modifiers.new("NoiseDeform", "DISPLACE")
            dm.texture = tex
            dm.texture_coords = "OBJECT"
            dm.texture_coords_object = noise_empty
            dm.strength = 0.032
        base_loc = acc.location.copy()
        for f in range(1, frames + 1, max(1, frames // 12)):
            ph = 2.0 * math.pi * (f - 1) / float(max(1, frames - 1))
            acc.location = base_loc + Vector((0.0, 0.0, 0.025 * math.sin(ph * 2.0 + i)))
            acc.keyframe_insert("location", frame=f)


def build_monolith_stage(mats=None):
    if mats is None:
        m_stone = make_pbr_mat("MonolithBasalt", (0.09, 0.10, 0.12), metallic=0.18, roughness=0.46)
        m_floor = make_pbr_mat("ObsidianFloor", (0.04, 0.045, 0.06), metallic=0.35, roughness=0.16)
        m_cyan = make_pbr_mat("RuneCyan", (0.12, 0.78, 1.0), metallic=0.0, roughness=0.1, emit=(0.12, 0.78, 1.0), emit_strength=10.0)
        m_amber = make_pbr_mat("RuneAmber", (1.0, 0.55, 0.14), metallic=0.0, roughness=0.1, emit=(1.0, 0.55, 0.14), emit_strength=9.0)
    else:
        m_stone, m_floor, m_cyan, m_amber = mats

    # Reflective floor disc + glowing ring pedestal
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=16.0, depth=0.2, location=(0, 0, -0.1))
    fl = bpy.context.active_object
    fl.name = "ObsidianFloor"
    fl.data.materials.append(m_floor)

    add_beveled_part("PedestalRing", "CYL", (0, 0, 0.02), (1.15, 1.15, 0.025), mat=m_stone, bevel=0.01)
    add_beveled_part("PedestalGlow", "CYL", (0, 0, 0.048), (1.02, 1.02, 0.008), mat=m_cyan, bevel=0)

    # Geometric monolith stone pillars arranged in a dramatic ring
    for i in range(10):
        ang = (2.0 * math.pi * i / 10.0) + 0.18
        rad = 4.6 + (i % 2) * 1.4
        px, py = math.cos(ang) * rad, math.sin(ang) * rad
        h = 3.2 + (i % 3) * 1.1
        tilt = (math.radians((i % 3 - 1) * 4.0), math.radians((i % 2 - 0.5) * 5.0), ang)
        add_beveled_part(f"Monolith_{i:02d}", "CUBE", (px, py, h * 0.5), (0.36, 0.30, h * 0.5), tilt, mat=m_stone, bevel=0.04)
        strip_mat = m_cyan if i % 2 == 0 else m_amber
        add_beveled_part(
            f"MonolithRune_{i:02d}", "CUBE",
            (px * 0.91, py * 0.91, h * 0.55),
            (0.035, 0.035, h * 0.30),
            tilt, mat=strip_mat, bevel=0.005,
        )


def setup_volume_world_and_lights(scene):
    world = bpy.data.worlds.new("LookdevVolumeWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.012, 0.018, 0.030, 1.0)
    bg.inputs["Strength"].default_value = 0.65
    vs = nt.nodes.new("ShaderNodeVolumeScatter")
    vs.inputs["Color"].default_value = (0.62, 0.78, 1.0, 1.0)
    vs.inputs["Density"].default_value = 0.016
    vs.inputs["Anisotropy"].default_value = 0.58
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    nt.links.new(vs.outputs["Volume"], out.inputs["Volume"])

    def add_area(name, loc, target, energy, color, size=2.4):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.color = color
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()
        return lo

    # Dramatic cinematic three-point lighting cutting through Volume Scatter
    add_area("KeyWarm", (2.6, 2.8, 3.4), (0, 0, 1.15), 240.0, (1.0, 0.86, 0.68), size=1.8)
    add_area("RimCyan", (-2.2, -3.0, 2.8), (0, 0, 1.25), 360.0, (0.28, 0.76, 1.0), size=2.2)
    add_area("FillAmber", (2.4, -2.0, 1.4), (0, 0, 1.10), 120.0, (1.0, 0.58, 0.24), size=1.6)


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
    glare.threshold = 1.15
    glare.size = 7
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], comp.inputs["Image"])


def main():
    args = parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    frames_dir = os.path.join(args.out_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = args.fps
    sc.frame_start = 1
    sc.frame_end = args.frames
    w, h = args.res[0], args.res[1]
    device_type = setup_cycles_gpu(sc, w, h, args.samples)
    setup_volume_world_and_lights(sc)
    setup_compositor(sc)

    if args.in_glb and os.path.isfile(args.in_glb) and not args.procedural_demo:
        hero = import_and_normalize_glb(args.in_glb)
        accessories = []
        build_monolith_stage()
        source_mode = "glb_import"
    else:
        hero, accessories, stage_mats = build_procedural_carapace_droid()
        build_monolith_stage(stage_mats)
        source_mode = "procedural_carapace_droid"

    arm, rig_method, bone_count = build_humanoid_armature_and_rig(hero)
    animate_rig_and_noise(arm, accessories, args.frames)

    # Vertical 9:16 orbital showcase camera
    cd = bpy.data.cameras.new("OrbitalCam9x16")
    cd.lens = 42.0
    cd.clip_start = 0.1
    cd.clip_end = 100.0
    cam = bpy.data.objects.new("OrbitalCam9x16", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam

    for f in range(1, args.frames + 1):
        u = (f - 1) / float(max(1, args.frames - 1))
        ang = math.radians(32.0 + 135.0 * u)
        rad = 3.9 - 0.55 * math.sin(u * math.pi)
        cz = 1.05 + 0.65 * math.sin(u * math.pi)
        cam.location = Vector((math.sin(ang) * rad, math.cos(ang) * rad, cz))
        tgt = Vector((0.0, 0.0, 1.12))
        cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)

    blend_path = os.path.join(args.out_dir, "05_rigged_lookdev.blend")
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
        "source_mode": source_mode,
        "device_type": device_type,
        "rig_method": rig_method,
        "bone_count": bone_count,
        "hero_vertices": len(hero.data.vertices),
        "hero_polygons": len(hero.data.polygons),
        "accessories_count": len(accessories),
        "resolution": [w, h],
        "fps": args.fps,
        "frames_rendered": len(render_frames),
        "total_frames": args.frames,
        "samples": args.samples,
        "preview": bool(args.preview),
        "elapsed_s": round(time.time() - t_all, 2),
        "blend_path": blend_path,
    }
    with open(os.path.join(args.out_dir, "rig_lookdev_blender_meta.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    print("RIG_LOOKDEV_DONE", json.dumps(meta), flush=True)


if __name__ == "__main__":
    main()
'''


def _build_contact_sheet(frames_dir: Path, out_jpg: Path) -> bool:
    pngs = sorted(p for p in frames_dir.iterdir() if p.suffix.lower() == ".png")
    if not pngs:
        return False
    picks = [pngs[0], pngs[len(pngs) // 3], pngs[(2 * len(pngs)) // 3], pngs[-1]]
    try:
        from PIL import Image  # type: ignore

        tw, th = 360, 640
        sheet = Image.new("RGB", (tw * 2 + 12, th * 2 + 12), (8, 10, 14))
        for i, p in enumerate(picks):
            im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            r, c = divmod(i, 2)
            sheet.paste(im, (4 + c * (tw + 4), 4 + r * (th + 4)))
        sheet.save(out_jpg, quality=92)
        return True
    except ImportError:
        return False


def _probe_mp4(mp4_path: Path) -> dict:
    try:
        r = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries",
                "stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,duration:format=duration,size",
                "-of", "json", str(mp4_path),
            ],
            capture_output=True, text=True, check=True, creationflags=_nowin(),
        )
        return json.loads(r.stdout or "{}")
    except Exception as e:
        return {"error": str(e)}


def run_stage5(
    out_dir: Path,
    in_glb: Path | None = None,
    blender_bin: str | None = None,
    width: int = 1080,
    height: int = 1920,
    frames: int = 144,
    fps: int = 24,
    samples: int = 16,
    preview: bool = False,
    procedural_demo: bool = False,
    dry_run: bool = False,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()

    if dry_run:
        manifest = {
            "schema": "sfcp.ai3d_rig_lookdev.v1",
            "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
            "dryRun": True,
            "sourceMode": "procedural_carapace_droid" if (procedural_demo or not in_glb) else "glb_import",
            "resolution": [width, height],
            "frames": frames,
            "fps": fps,
            "samples": samples,
            "preview": preview,
            "inGlb": str(in_glb) if in_glb else None,
            "outDir": str(out_dir),
            "elapsedSec": round(time.perf_counter() - t0, 3),
        }
        (out_dir / "rig_lookdev_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return manifest

    if not blender_bin:
        raise RuntimeError("Blender executable is required when dry_run=False")

    script_path = out_dir / "_stage5_blender_job.py"
    script_path.write_text(_blender_script_body(), encoding="utf-8")

    cmd = [
        blender_bin, "-b", "--factory-startup", "--python-exit-code", "1",
        "-P", str(script_path), "--",
        "--out-dir", str(out_dir),
        "--res", str(width), str(height),
        "--frames", str(frames),
        "--fps", str(fps),
        "--samples", str(samples),
    ]
    if in_glb and in_glb.is_file():
        cmd += ["--in-glb", str(in_glb)]
    if preview or not (in_glb and in_glb.is_file()):
        if preview:
            cmd.append("--preview")
        if procedural_demo or not (in_glb and in_glb.is_file()):
            cmd.append("--procedural-demo")

    subprocess.run(cmd, check=True, creationflags=_nowin())

    frames_dir = out_dir / "frames"
    sheet_jpg = out_dir / "05_contact_sheet.jpg"
    sheet_ok = _build_contact_sheet(frames_dir, sheet_jpg)

    mp4_path = out_dir / "05_repro_9x16.mp4"
    probe = {}
    if not preview:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-framerate", str(fps), "-start_number", "0",
                "-i", str(frames_dir / "f%04d.png"),
                "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                str(mp4_path),
            ],
            check=True, creationflags=_nowin(),
        )
        probe = _probe_mp4(mp4_path)

    bmeta_path = out_dir / "rig_lookdev_blender_meta.json"
    bmeta = json.loads(bmeta_path.read_text(encoding="utf-8")) if bmeta_path.is_file() else {}
    manifest = {
        "schema": "sfcp.ai3d_rig_lookdev.v1",
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "dryRun": False,
        "preview": preview,
        "resolution": [width, height],
        "frames": frames,
        "fps": fps,
        "samples": samples,
        "blenderMeta": bmeta,
        "outputs": {
            "blend": str(out_dir / "05_rigged_lookdev.blend"),
            "contactSheet": str(sheet_jpg) if sheet_ok else None,
            "mp4": str(mp4_path) if mp4_path.is_file() else None,
        },
        "ffprobe": probe,
        "elapsedSec": round(time.perf_counter() - t0, 3),
    }
    (out_dir / "rig_lookdev_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> int:
    ap = argparse.ArgumentParser(description="Stage 5: Auto-Rig + Noise Anim + 9:16 Volume Scatter Lookdev")
    ap.add_argument("--in-glb", type=str, default="")
    ap.add_argument("--out-dir", type=str, required=True)
    ap.add_argument("--blender-bin", type=str, default="")
    ap.add_argument("--res", nargs=2, type=int, default=[1080, 1920])
    ap.add_argument("--frames", type=int, default=144)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--samples", type=int, default=16)
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--procedural-demo", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    mf = run_stage5(
        out_dir=Path(args.out_dir),
        in_glb=Path(args.in_glb) if args.in_glb else None,
        blender_bin=args.blender_bin or None,
        width=args.res[0],
        height=args.res[1],
        frames=args.frames,
        fps=args.fps,
        samples=args.samples,
        preview=args.preview,
        procedural_demo=args.procedural_demo,
        dry_run=args.dry_run,
    )
    print(json.dumps(mf, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
