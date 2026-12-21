#!/usr/bin/env python3
"""
Aegis Fleet: Orbital Siege 60s — Standalone Blender 5.3 Headless Render Script
100% original IP: AEGIS-IX, VALKYRIE x2, OBSIDIAN, VIPER x6, Planet Terra.
"""

import argparse
import math
import os
import random
import sys
import time

import bpy
import bmesh
from mathutils import Euler, Vector


# ---------------------------------------------------------------------------
# CLI Parsing (after '--')
# ---------------------------------------------------------------------------
def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []

    p = argparse.ArgumentParser(description="Render Orbital Siege 60s")
    p.add_argument("--out", default="./out_orbital_siege", help="Output directory")
    p.add_argument("--res", nargs="+", default=["1280", "536"], help="Resolution W H")
    p.add_argument("--frames", nargs="+", default=["1", "1440"], help="1-based inclusive frame range")
    p.add_argument("--samples", type=int, default=24, help="Cycles samples")
    p.add_argument("--preview", action="store_true", help="Render 10 peak preview frames only")
    args = p.parse_args(argv)

    # Parse resolution
    res_tokens = []
    for tok in args.res:
        for part in tok.replace("x", " ").replace(",", " ").split():
            res_tokens.append(int(part))
    if len(res_tokens) < 2:
        res_tokens = [1280, 536]
    args.width, args.height = res_tokens[0], res_tokens[1]

    # Parse frame range
    f_tokens = []
    for tok in args.frames:
        for part in tok.replace("-", " ").replace(",", " ").split():
            f_tokens.append(int(part))
    if len(f_tokens) == 1:
        args.f_start, args.f_end = f_tokens[0], f_tokens[0]
    elif len(f_tokens) >= 2:
        args.f_start, args.f_end = f_tokens[0], f_tokens[1]
    else:
        args.f_start, args.f_end = 1, 1440

    return args


# ---------------------------------------------------------------------------
# Scene & Render Engine Setup (Blender 5.3 Safe)
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup_render(scene, width, height, samples):
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.fps = 24
    scene.frame_start = 1
    scene.frame_end = 1440

    # GPU auto-detection: OPTIX -> CUDA -> CPU
    device_set = False
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for compute_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = compute_type
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type in ("OPTIX", "CUDA")]
                if gpus:
                    for d in prefs.devices:
                        d.use = (d.type == compute_type)
                    scene.cycles.device = "GPU"
                    device_set = True
                    break
            except Exception:
                continue
    except Exception:
        pass
    if not device_set:
        scene.cycles.device = "CPU"

    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.035
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.render.use_persistent_data = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.volume_step_rate = 2.0
    scene.cycles.volume_max_steps = 48

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Punchy"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.15

    scene.render.use_motion_blur = False


# ---------------------------------------------------------------------------
# Procedural Materials (Blender 5.3 Safe: no Specular, no use_auto_smooth)
# ---------------------------------------------------------------------------
def make_starfield_world(scene):
    world = bpy.data.worlds.new("OrbitalSpace")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.0

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 260.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (1.0, 0.98, 0.95, 1.0)
    ramp.color_ramp.elements[1].position = 0.055
    ramp.color_ramp.elements[1].color = (0.0004, 0.0006, 0.0012, 1.0)

    nt.links.new(tex_coord.outputs["Generated"], vor.inputs["Vector"])
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def make_pbr_aztec_mat(name, base_a, base_b, metallic=0.72, roughness=0.34, scale=14.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = 0.55
    bsdf.inputs["Coat Weight"].default_value = 0.12

    tc = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.inputs["Scale"].default_value = scale
    brick.inputs["Mortar Size"].default_value = 0.015
    brick.inputs["Color1"].default_value = (*base_a, 1.0)
    brick.inputs["Color2"].default_value = (*base_b, 1.0)
    brick.inputs["Mortar"].default_value = (base_b[0] * 0.65, base_b[1] * 0.65, base_b[2] * 0.65, 1.0)

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale * 1.8
    noise.inputs["Detail"].default_value = 5.0

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.inputs["Factor"].default_value = 0.25

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    bump.inputs["Distance"].default_value = 0.2

    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], mix_col.inputs[6])
    nt.links.new(noise.outputs["Color"], mix_col.inputs[7])
    nt.links.new(mix_col.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(brick.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_emissive_mat(name, color, strength=8.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    bsdf.inputs["Roughness"].default_value = 0.2
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_planet_mat():
    mat = bpy.data.materials.new("PlanetTerraMat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.65
    bsdf.inputs["Specular IOR Level"].default_value = 0.35

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise_land = nt.nodes.new("ShaderNodeTexNoise")
    noise_land.inputs["Scale"].default_value = 3.2
    noise_land.inputs["Detail"].default_value = 8.0
    noise_land.inputs["Roughness"].default_value = 0.58

    ramp_land = nt.nodes.new("ShaderNodeValToRGB")
    ramp_land.color_ramp.elements[0].position = 0.44
    ramp_land.color_ramp.elements[0].color = (0.03, 0.13, 0.34, 1.0)
    e_mid = ramp_land.color_ramp.elements.new(0.52)
    e_mid.color = (0.14, 0.26, 0.16, 1.0)
    ramp_land.color_ramp.elements[2].position = 0.68
    ramp_land.color_ramp.elements[2].color = (0.36, 0.32, 0.24, 1.0)

    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = 2.6
    wave.inputs["Distortion"].default_value = 7.5
    wave.inputs["Detail"].default_value = 6.0

    noise_cloud = nt.nodes.new("ShaderNodeTexNoise")
    noise_cloud.inputs["Scale"].default_value = 5.5
    noise_cloud.inputs["Detail"].default_value = 7.0

    mix_cw = nt.nodes.new("ShaderNodeMath")
    mix_cw.operation = "MULTIPLY"

    ramp_cloud = nt.nodes.new("ShaderNodeValToRGB")
    ramp_cloud.color_ramp.elements[0].position = 0.28
    ramp_cloud.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_cloud.color_ramp.elements[1].position = 0.62
    ramp_cloud.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)

    mix_surface = nt.nodes.new("ShaderNodeMix")
    mix_surface.data_type = "RGBA"
    mix_surface.inputs[7].default_value = (0.94, 0.96, 1.0, 1.0)

    nt.links.new(tc.outputs["Object"], noise_land.inputs["Vector"])
    nt.links.new(noise_land.outputs["Fac"], ramp_land.inputs["Fac"])
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], noise_cloud.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], mix_cw.inputs[0])
    nt.links.new(noise_cloud.outputs["Fac"], mix_cw.inputs[1])
    nt.links.new(mix_cw.outputs["Value"], ramp_cloud.inputs["Fac"])
    nt.links.new(ramp_cloud.outputs["Color"], mix_surface.inputs["Factor"])
    nt.links.new(ramp_land.outputs["Color"], mix_surface.inputs[6])
    nt.links.new(mix_surface.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_atmosphere_mat():
    mat = bpy.data.materials.new("PlanetAtmoMat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    emis = nt.nodes.new("ShaderNodeEmission")
    emis.inputs["Color"].default_value = (0.22, 0.72, 1.0, 1.0)
    emis.inputs["Strength"].default_value = 3.2

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.22

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp.color_ramp.elements[1].position = 0.92
    ramp.color_ramp.elements[1].color = (0.85, 0.85, 0.85, 1.0)

    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix_sh.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(emis.outputs["Emission"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
    return mat


def make_hex_shield_mat():
    """
    Translucent, impact-localized Fresnel cyan hexagonal shield.
    Hull & windows stay crystal-clear inside; only impact zone + subtle rim glow.
    """
    mat = bpy.data.materials.new("AegisHexShieldMat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    emis = nt.nodes.new("ShaderNodeEmission")
    emis.inputs["Color"].default_value = (0.18, 0.88, 1.0, 1.0)
    emis.inputs["Strength"].default_value = 11.0

    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Hex / cell edge pattern via Voronoi Distance to Edge
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 18.0

    hex_ramp = nt.nodes.new("ShaderNodeValToRGB")
    hex_ramp.color_ramp.elements[0].position = 0.0
    hex_ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    hex_ramp.color_ramp.elements[1].position = 0.09
    hex_ramp.color_ramp.elements[1].color = (0.04, 0.04, 0.04, 1.0)

    # Impact-localized distance falloff around starboard-bow impact point facing C04 camera
    vec_sub = nt.nodes.new("ShaderNodeVectorMath")
    vec_sub.operation = "DISTANCE"
    vec_sub.inputs[1].default_value = (0.76, 0.80, 0.56)

    dist_ramp = nt.nodes.new("ShaderNodeValToRGB")
    dist_ramp.color_ramp.elements[0].position = 0.0
    dist_ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    dist_ramp.color_ramp.elements[1].position = 0.48
    dist_ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)

    # Subtle Fresnel rim
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.18

    # Combine: hex * (impact_falloff + 0.25 * fresnel)
    mul_fres = nt.nodes.new("ShaderNodeMath")
    mul_fres.operation = "MULTIPLY"
    mul_fres.inputs[1].default_value = 0.25

    add_mask = nt.nodes.new("ShaderNodeMath")
    add_mask.operation = "ADD"
    add_mask.use_clamp = True

    mul_final = nt.nodes.new("ShaderNodeMath")
    mul_final.operation = "MULTIPLY"
    mul_final.use_clamp = True

    # Controllable overall intensity (Value node driven per frame)
    val_intensity = nt.nodes.new("ShaderNodeValue")
    val_intensity.name = "ShieldIntensity"
    val_intensity.outputs[0].default_value = 0.0

    mul_gate = nt.nodes.new("ShaderNodeMath")
    mul_gate.operation = "MULTIPLY"
    mul_gate.use_clamp = True

    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    nt.links.new(vor.outputs["Distance"], hex_ramp.inputs["Fac"])
    nt.links.new(tc.outputs["Generated"], vec_sub.inputs[0])
    nt.links.new(vec_sub.outputs["Value"], dist_ramp.inputs["Fac"])

    nt.links.new(lw.outputs["Fresnel"], mul_fres.inputs[0])
    nt.links.new(dist_ramp.outputs["Color"], add_mask.inputs[0])
    nt.links.new(mul_fres.outputs["Value"], add_mask.inputs[1])
    nt.links.new(hex_ramp.outputs["Color"], mul_final.inputs[0])
    nt.links.new(add_mask.outputs["Value"], mul_final.inputs[1])
    nt.links.new(mul_final.outputs["Value"], mul_gate.inputs[0])
    nt.links.new(val_intensity.outputs["Value"], mul_gate.inputs[1])

    nt.links.new(mul_gate.outputs["Value"], mix_sh.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(emis.outputs["Emission"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
    return mat


def make_fireball_volume_mat(name="FireballVolMat"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.18, 0.08, 0.04, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.25

    tc = nt.nodes.new("ShaderNodeTexCoord")
    # Spherical falloff from center (0.5, 0.5, 0.5)
    dist = nt.nodes.new("ShaderNodeVectorMath")
    dist.operation = "DISTANCE"
    dist.inputs[1].default_value = (0.5, 0.5, 0.5)

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 4.2
    noise.inputs["Detail"].default_value = 6.0

    # Density = max(0, (0.48 - dist) * 2.2) * noise
    sub_d = nt.nodes.new("ShaderNodeMath")
    sub_d.operation = "SUBTRACT"
    sub_d.inputs[0].default_value = 0.48

    mul_n = nt.nodes.new("ShaderNodeMath")
    mul_n.operation = "MULTIPLY"

    ramp_dens = nt.nodes.new("ShaderNodeValToRGB")
    ramp_dens.color_ramp.elements[0].position = 0.06
    ramp_dens.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_dens.color_ramp.elements[1].position = 0.34
    ramp_dens.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)

    mul_dens = nt.nodes.new("ShaderNodeMath")
    mul_dens.operation = "MULTIPLY"
    mul_dens.inputs[1].default_value = 5.5

    ramp_col = nt.nodes.new("ShaderNodeValToRGB")
    ramp_col.color_ramp.elements[0].position = 0.08
    ramp_col.color_ramp.elements[0].color = (0.65, 0.06, 0.01, 1.0)
    e_mid = ramp_col.color_ramp.elements.new(0.45)
    e_mid.color = (1.0, 0.38, 0.04, 1.0)
    ramp_col.color_ramp.elements[2].position = 0.85
    ramp_col.color_ramp.elements[2].color = (1.0, 0.92, 0.72, 1.0)

    mul_emit = nt.nodes.new("ShaderNodeMath")
    mul_emit.operation = "MULTIPLY"
    mul_emit.inputs[1].default_value = 18.0

    nt.links.new(tc.outputs["Generated"], dist.inputs[0])
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(dist.outputs["Value"], sub_d.inputs[1])
    nt.links.new(sub_d.outputs["Value"], mul_n.inputs[0])
    nt.links.new(noise.outputs["Fac"], mul_n.inputs[1])
    nt.links.new(mul_n.outputs["Value"], ramp_dens.inputs["Fac"])
    nt.links.new(ramp_dens.outputs["Color"], mul_dens.inputs[0])
    nt.links.new(ramp_dens.outputs["Color"], ramp_col.inputs["Fac"])
    nt.links.new(ramp_dens.outputs["Color"], mul_emit.inputs[0])

    nt.links.new(mul_dens.outputs["Value"], vol.inputs["Density"])
    nt.links.new(ramp_col.outputs["Color"], vol.inputs["Emission Color"])
    nt.links.new(mul_emit.outputs["Value"], vol.inputs["Emission Strength"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return mat


def make_shockwave_ring_mat():
    mat = bpy.data.materials.new("ShockwaveRingMat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    emis = nt.nodes.new("ShaderNodeEmission")
    emis.inputs["Color"].default_value = (1.0, 0.68, 0.35, 1.0)
    emis.inputs["Strength"].default_value = 6.5

    tc = nt.nodes.new("ShaderNodeTexCoord")
    dist = nt.nodes.new("ShaderNodeVectorMath")
    dist.operation = "DISTANCE"
    dist.inputs[1].default_value = (0.5, 0.5, 0.5)

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 10.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    e1 = ramp.color_ramp.elements.new(0.41)
    e1.color = (0.72, 0.72, 0.72, 1.0)
    ramp.color_ramp.elements[2].position = 0.49
    ramp.color_ramp.elements[2].color = (0.0, 0.0, 0.0, 1.0)

    mul_n = nt.nodes.new("ShaderNodeMath")
    mul_n.operation = "MULTIPLY"

    nt.links.new(tc.outputs["Generated"], dist.inputs[0])
    nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])
    nt.links.new(dist.outputs["Value"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mul_n.inputs[0])
    nt.links.new(noise.outputs["Fac"], mul_n.inputs[1])
    nt.links.new(mul_n.outputs["Value"], mix_sh.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(emis.outputs["Emission"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
    return mat


# ---------------------------------------------------------------------------
# Geometry Helpers (Blender 5.3 Safe: shade_smooth + BevelModifier)
# ---------------------------------------------------------------------------
def smooth_obj(obj, bevel_width=0.0):
    if obj.type == "MESH" and obj.data:
        for poly in obj.data.polygons:
            poly.use_smooth = True
        if bevel_width > 0.0:
            bev = obj.modifiers.new("Bevel", "BEVEL")
            bev.width = bevel_width
            bev.segments = 2
            bev.limit_method = "ANGLE"


def add_prim(kind, name, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), mat=None, parent=None, bevel=0.0):
    if kind == "SPHERE":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, location=loc)
    elif kind == "CYLINDER":
        bpy.ops.mesh.primitive_cylinder_add(vertices=36, location=loc)
    elif kind == "CUBE":
        bpy.ops.mesh.primitive_cube_add(location=loc)
    elif kind == "CONE":
        bpy.ops.mesh.primitive_cone_add(vertices=24, location=loc)
    elif kind == "TORUS":
        bpy.ops.mesh.primitive_torus_add(major_segments=48, minor_segments=16, location=loc)
    elif kind == "PLANE":
        bpy.ops.mesh.primitive_plane_add(size=2.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    smooth_obj(obj, bevel)
    if parent:
        obj.parent = parent
    return obj


# ---------------------------------------------------------------------------
# Procedural Ship Builders (100% Original IP)
# ---------------------------------------------------------------------------
def build_aegis_ix(mats):
    root = bpy.data.objects.new("AEGIS-IX", None)
    bpy.context.collection.objects.link(root)

    hull = mats["aegis_hull"]
    dark = mats["aegis_dark"]
    win_warm = mats["win_warm"]
    win_cool = mats["win_cool"]
    cobalt = mats["cobalt_emit"]
    amber = mats["amber_emit"]
    sapphire = mats["sapphire_emit"]

    # Main beveled saucer (+Y is forward bow)
    add_prim("CYLINDER", "Aegis_Saucer", (0, 62, 6), (82, 86, 5.5), mat=hull, parent=root, bevel=1.4)
    add_prim("CYLINDER", "Aegis_SaucerUpper", (0, 62, 11.5), (56, 58, 3.2), mat=hull, parent=root, bevel=0.8)
    add_prim("SPHERE", "Aegis_BridgeDome", (0, 64, 15.5), (14, 16, 4.2), mat=hull, parent=root)
    add_prim("SPHERE", "Aegis_BridgeBeacon", (0, 66, 19.6), (3.5, 4.0, 1.2), mat=win_cool, parent=root)

    # Clustered saucer rim window strips (warm + cool)
    for i in range(24):
        ang = (2.0 * math.pi * i) / 24.0
        wx = math.sin(ang) * 80.5
        wy = 62.0 + math.cos(ang) * 84.5
        wmat = win_warm if (i % 3 != 0) else win_cool
        add_prim("CUBE", f"Aegis_RimWin_{i}", (wx, wy, 6.4), (2.2, 0.9, 0.7), (0, 0, -ang), mat=wmat, parent=root)

    # Dorsal neck & engineering hull
    add_prim("CUBE", "Aegis_Neck", (0, 8, -4), (10, 38, 12), (-0.28, 0, 0), mat=hull, parent=root, bevel=0.8)
    add_prim("CYLINDER", "Aegis_EngHull", (0, -34, -18), (18, 18, 62), (math.pi / 2, 0, 0), mat=hull, parent=root, bevel=0.6)
    add_prim("SPHERE", "Aegis_DeflectorDish", (0, 27, -18), (13, 5, 13), mat=sapphire, parent=root)
    add_prim("TORUS", "Aegis_DeflectorRim", (0, 26, -18), (13, 13, 13), (math.pi / 2, 0, 0), mat=dark, parent=root)

    # Twin swept pylons & nacelles
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        add_prim("CUBE", f"Aegis_Pylon_{side}", (sgn * 34, -46, 2), (4.5, 20, 26), (0.15, sgn * -0.58, 0), mat=hull, parent=root, bevel=0.5)
        nx, ny, nz = sgn * 56, -54, 24
        add_prim("CYLINDER", f"Aegis_NacelleBody_{side}", (nx, ny, nz), (8.5, 8.5, 76), (math.pi / 2, 0, 0), mat=hull, parent=root, bevel=0.4)
        add_prim("CYLINDER", f"Aegis_NacelleCoil_{side}", (nx, ny - 4, nz), (9.0, 9.0, 56), (math.pi / 2, 0, 0), mat=cobalt, parent=root)
        # Dark rib cages along nacelle
        for r_idx in range(6):
            ry = ny - 44 + r_idx * 16
            add_prim("TORUS", f"Aegis_Rib_{side}_{r_idx}", (nx, ry, nz), (9.6, 9.6, 9.6), (math.pi / 2, 0, 0), mat=dark, parent=root)
        # Amber front collector dome
        add_prim("SPHERE", f"Aegis_Collector_{side}", (nx, ny + 76, nz), (8.8, 10.5, 8.8), mat=amber, parent=root)

    # Localized translucent hex shield shell (for C04)
    shield = add_prim("SPHERE", "Aegis_HexShield", (0, 44, 2), (112, 130, 52), mat=mats["hex_shield"], parent=root)
    shield.visible_shadow = False
    return root, shield


def build_valkyrie(name, mats):
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)

    hull = mats["valkyrie_hull"]
    trim = mats["amber_emit"]
    vent = mats["cobalt_emit"]

    # Central fuselage + twin booms (~120m)
    add_prim("CUBE", f"{name}_Core", (0, 10, 0), (11, 46, 6), mat=hull, parent=root, bevel=0.6)
    add_prim("CONE", f"{name}_Nose", (0, 62, 0), (9, 9, 18), (-math.pi / 2, 0, 0), mat=hull, parent=root)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        add_prim("CUBE", f"{name}_Wing_{side}", (sgn * 22, -6, 0), (18, 14, 2.2), (0, 0, sgn * -0.25), mat=hull, parent=root, bevel=0.3)
        add_prim("CYLINDER", f"{name}_Boom_{side}", (sgn * 34, -18, 1), (4.5, 4.5, 34), (math.pi / 2, 0, 0), mat=hull, parent=root, bevel=0.3)
        add_prim("CYLINDER", f"{name}_Vent_{side}", (sgn * 34, -52, 1), (3.8, 3.8, 3.0), (math.pi / 2, 0, 0), mat=vent, parent=root)
        add_prim("CUBE", f"{name}_Trim_{side}", (sgn * 34, 4, 4.6), (1.2, 12, 0.8), mat=trim, parent=root)
    return root


def build_obsidian(mats):
    root = bpy.data.objects.new("OBSIDIAN", None)
    bpy.context.collection.objects.link(root)

    hull = mats["obsidian_hull"]
    dark = mats["obsidian_dark"]
    crimson = mats["crimson_emit"]

    # 560m split-prow wedge (+Y bow)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        add_prim("CUBE", f"Obsidian_Prow_{side}", (sgn * 56, 130, -4), (42, 140, 22), (0, 0, sgn * 0.24), mat=hull, parent=root, bevel=1.5)
        add_prim("CUBE", f"Obsidian_Flank_{side}", (sgn * 82, -70, 0), (54, 150, 28), (0, 0, sgn * -0.14), mat=hull, parent=root, bevel=1.5)

    # Tiered armored citadel + dorsal core canyon
    add_prim("CUBE", "Obsidian_Citadel1", (0, -40, 26), (56, 160, 18), mat=dark, parent=root, bevel=1.2)
    add_prim("CUBE", "Obsidian_Citadel2", (0, -70, 44), (34, 110, 14), mat=hull, parent=root, bevel=1.0)
    add_prim("CUBE", "Obsidian_BridgeTower", (0, -110, 66), (26, 28, 16), mat=dark, parent=root, bevel=0.8)
    add_prim("CUBE", "Obsidian_CoreCanyon", (0, 20, 10), (14, 110, 8), mat=crimson, parent=root)

    # 16 beveled dual-barrel turrets (barrels attached to root to avoid non-uniform parent scale stretch)
    turrets = []
    for idx in range(16):
        side = -1.0 if (idx % 2 == 0) else 1.0
        row = idx // 2
        tx = side * (36 + (row % 3) * 16)
        ty = 120 - row * 34
        tz = 26 + (10 if row > 3 else 0)
        t_obj = add_prim("CUBE", f"Obsidian_Turret_{idx}", (tx, ty, tz), (6.5, 8.0, 4.5), mat=dark, parent=root, bevel=0.6)
        add_prim("CYLINDER", f"Obsidian_BarrelA_{idx}", (tx - 2.0, ty + 11.0, tz + 1.0), (0.85, 0.85, 6.0), (math.pi / 2, 0, 0), mat=hull, parent=root)
        add_prim("CYLINDER", f"Obsidian_BarrelB_{idx}", (tx + 2.0, ty + 11.0, tz + 1.0), (0.85, 0.85, 6.0), (math.pi / 2, 0, 0), mat=hull, parent=root)
        turrets.append(t_obj)

    # Recessed crimson slit windows
    for w_idx in range(14):
        wy = 160 - w_idx * 24
        for sgn in (-1.0, 1.0):
            add_prim("CUBE", f"Obsidian_Slit_{w_idx}_{int(sgn)}", (sgn * 62, wy, 12), (1.4, 8.5, 1.4), mat=crimson, parent=root)

    # 6 hollowed stern turbine nozzles with glowing crimson cores
    for n_idx in range(6):
        nx = -75 + n_idx * 30
        nz = -6 + (n_idx % 2) * 16
        add_prim("CYLINDER", f"Obsidian_Nozzle_{n_idx}", (nx, -238, nz), (12, 12, 16), (math.pi / 2, 0, 0), mat=dark, parent=root, bevel=0.5)
        add_prim("SPHERE", f"Obsidian_NozzleCore_{n_idx}", (nx, -252, nz), (8.5, 4.0, 8.5), mat=crimson, parent=root)

    return root, turrets


def build_viper(name, mats):
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)

    hull = mats["viper_hull"]
    crimson = mats["crimson_emit"]

    # ~22m delta interceptor
    add_prim("CONE", f"{name}_Delta", (0, 0, 0), (8.5, 2.2, 11.0), (-math.pi / 2, 0, 0), mat=hull, parent=root)
    for sgn in (-1.0, 1.0):
        add_prim("CYLINDER", f"{name}_Cannon_{int(sgn)}", (sgn * 7.8, 2.0, 0), (0.6, 0.6, 4.5), (math.pi / 2, 0, 0), mat=crimson, parent=root)
    add_prim("SPHERE", f"{name}_Engine", (0, -11, 0), (1.8, 1.4, 1.8), mat=crimson, parent=root)
    return root


# ---------------------------------------------------------------------------
# Camera Builder & Aim Helper
# ---------------------------------------------------------------------------
def aim_camera(cam_obj, pos, target):
    cam_obj.location = Vector(pos)
    direction = Vector(target) - Vector(pos)
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam_obj.rotation_euler = rot_quat.to_euler()


def build_cut_cameras():
    cams = []
    lenses = [35, 28, 40, 45, 32, 38, 35, 42, 28, 32]
    for i in range(10):
        cdata = bpy.data.cameras.new(f"Cam_C{i+1:02d}")
        cdata.lens = lenses[i]
        cdata.clip_start = 1.0
        cdata.clip_end = 25000.0
        cobj = bpy.data.objects.new(f"Cam_C{i+1:02d}", cdata)
        bpy.context.collection.objects.link(cobj)
        cams.append(cobj)
    return cams


# ---------------------------------------------------------------------------
# Per-Frame Choreography (10 Cuts x 144 Frames = 1440 Frames)
# ---------------------------------------------------------------------------
def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def vlerp(a, b, t):
    return (lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t))


def set_beam(obj, p0, p1, radius=1.2, visible=True):
    obj.hide_render = not visible
    if not visible:
        return
    v0 = Vector(p0)
    v1 = Vector(p1)
    diff = v1 - v0
    dist = diff.length
    if dist < 0.1:
        obj.hide_render = True
        return
    obj.location = (v0 + v1) * 0.5
    obj.scale = (radius, radius, dist * 0.5)
    obj.rotation_euler = diff.to_track_quat("Z", "Y").to_euler()


def set_group_visible(root_obj, visible):
    root_obj.hide_render = not visible
    for child in root_obj.children_recursive:
        child.hide_render = not visible


def update_scene_for_frame(frame_1b, actors, cams, fx):
    cut_idx = min(9, max(0, (frame_1b - 1) // 144))
    local_f = (frame_1b - 1) % 144
    u = local_f / 143.0
    s = smoothstep(u)

    aegis = actors["AEGIS"]
    shield = actors["SHIELD"]
    v1 = actors["VALK1"]
    v2 = actors["VALK2"]
    obs = actors["OBSIDIAN"]
    vipers = actors["VIPERS"]

    # Hide all actors & FX by default; explicitly show participants per cut (zero photobombing)
    set_group_visible(aegis, cut_idx in (0, 2, 3, 4, 5, 7, 8, 9))
    set_group_visible(v1, cut_idx in (0, 2, 3, 4, 7, 9))
    set_group_visible(v2, cut_idx in (0, 2, 3, 4, 9))
    set_group_visible(obs, cut_idx in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9))
    for vp in vipers:
        set_group_visible(vp, cut_idx in (1, 2))
    shield.hide_render = True
    fx["shield_val"].default_value = 0.0
    for b in fx["amber_beams"] + fx["crimson_beams"] + fx["cyan_flak"]:
        b.hide_render = True
    for torp in fx["torpedoes"]:
        torp.hide_render = True
    for fb in fx["fireballs"]:
        fb.hide_render = True
    fx["shockwave"].hide_render = True
    for d in fx["debris"]:
        d.hide_render = True

    if cut_idx == 0:
        # C01: Orbital Arrival
        aegis.location = vlerp((-340, -520, -90), (-120, -240, -20), s)
        aegis.rotation_euler = (0.08, math.radians(-8 + 4 * s), math.radians(-22))
        v1.location = vlerp((-430, -560, -60), (-210, -280, 10), s)
        v1.rotation_euler = aegis.rotation_euler
        v2.location = vlerp((-260, -590, -130), (-40, -310, -60), s)
        v2.rotation_euler = aegis.rotation_euler
        obs.location = vlerp((380, 520, 120), (310, 440, 100), s)
        obs.rotation_euler = (-0.06, math.radians(5), math.radians(155))
        aim_camera(cams[0], vlerp((-520, -760, -180), (-460, -660, -120), s), vlerp((20, 20, 0), (40, 60, 10), s))

    elif cut_idx == 1:
        # C02: Raider Scramble — 6 VIPERs launch past OBSIDIAN split prow toward camera
        obs.location = (0, 380, 90)
        obs.rotation_euler = (-0.12, math.radians(4), math.radians(176))
        aegis.location = (-900, -900, -300)
        v1.location = (-950, -920, -300)
        v2.location = (-850, -950, -300)
        for i, vp in enumerate(vipers):
            col = (i - 2.5) * 32.0
            row = (i % 2) * 28.0
            p0 = (col * 0.4, 240 + row, 75 + (i % 3) * 12)
            p1 = (col * 2.1, -360 - row * 2.0, -45 - (i % 3) * 24)
            vp.location = vlerp(p0, p1, u)
            vp.rotation_euler = (-0.25, math.radians((i - 2.5) * 16 * u), math.radians(180 + (i - 2.5) * 8))
        aim_camera(cams[1], vlerp((20, -420, -90), (-30, -520, -110), s), vlerp((0, 180, 40), (0, -120, -10), s))

    elif cut_idx == 2:
        # C03: Point-Defense Barrage
        aegis.location = (-160, -120, 0)
        aegis.rotation_euler = (0.05, math.radians(-10 + 6 * s), math.radians(-42))
        v1.location = (-230, -40, 55)
        v1.rotation_euler = aegis.rotation_euler
        v2.location = (-190, -210, -55)
        v2.rotation_euler = aegis.rotation_euler
        obs.location = (680, 520, 140)
        for i, vp in enumerate(vipers):
            vp.location = vlerp((280 + i * 24, 160 - i * 18, 40 + (i % 3) * 25), (40 + i * 28, -20 - i * 22, 10), u)
            vp.rotation_euler = (0.1, math.radians(24), math.radians(125))
        for k, flk in enumerate(fx["cyan_flak"]):
            phase = (u * 3.0 + k * 0.25) % 1.0
            src = (-110 + k * 15, -80 + k * 20, 15)
            dst = (180 - k * 20, 80 - k * 15, 35)
            p_a = vlerp(src, dst, max(0.0, phase - 0.18))
            p_b = vlerp(src, dst, phase)
            set_beam(flk, p_a, p_b, radius=1.1, visible=True)
        for k, fb in enumerate(fx["fireballs"][:2]):
            fb.hide_render = False
            fb.location = (120 + k * 55, 45 - k * 30, 28)
            sc = 12.0 + 18.0 * math.sin(u * math.pi)
            fb.scale = (sc, sc, sc)
        aim_camera(cams[2], vlerp((-380, -340, -30), (-340, -380, -10), s), (0, 0, 10))

    elif cut_idx == 3:
        # C04: Heavy Siege Broadside — Translucent localized Fresnel cyan hex shield
        aegis.location = (0, 0, 0)
        aegis.rotation_euler = (0.06, math.radians(-14), math.radians(-20))
        v1.location = (-220, -140, 60)
        v2.location = (200, -180, -70)
        obs.location = (420, 480, 90)
        shield.hide_render = False
        fx["shield_val"].default_value = 0.65 + 0.35 * math.sin(u * math.pi * 6.0)
        for k, cb in enumerate(fx["crimson_beams"][:2]):
            set_beam(cb, (320, 380, 60 + k * 24), (42, 74, 14 + k * 6), radius=1.6, visible=True)
        aim_camera(cams[3], vlerp((185, 220, 28), (165, 205, 36), s), (15, 58, 6))

    elif cut_idx == 4:
        # C05: Trench Dive & Escort Flank
        aegis.location = vlerp((0, -180, 20), (15, 110, -25), s)
        aegis.rotation_euler = (-0.18, math.radians(-28 + 10 * s), math.radians(-8))
        v1.location = vlerp((-110, -160, 45), (-95, 120, 0), s)
        v1.rotation_euler = aegis.rotation_euler
        v2.location = vlerp((115, -165, 35), (105, 115, -10), s)
        v2.rotation_euler = aegis.rotation_euler
        obs.location = (10, 520, -60)
        obs.rotation_euler = (0.0, 0.0, math.radians(180))
        for k, flk in enumerate(fx["cyan_flak"][:3]):
            phase = (u * 4.0 + k * 0.33) % 1.0
            src = (-90 + k * 90, 90, 5)
            dst = (0, 440, -15)
            set_beam(flk, vlerp(src, dst, max(0.0, phase - 0.2)), vlerp(src, dst, phase), radius=1.4, visible=True)
        aim_camera(cams[4], (aegis.location.x + 68, aegis.location.y - 165, aegis.location.z + 42), (0, 340, -20))

    elif cut_idx == 5:
        # C06: Counter-Fire Over the Saucer — glowing amber beam + 3 photonic torpedoes
        aegis.location = (-80, -180, -20)
        aegis.rotation_euler = (0.08, math.radians(-10), math.radians(-35))
        obs.location = (220, 320, 40)
        obs.rotation_euler = (-0.05, math.radians(4), math.radians(145))
        set_beam(fx["amber_beams"][0], (-45, -115, -10), (190, 260, 38), radius=2.4, visible=True)
        for t_idx, torp in enumerate(fx["torpedoes"][:3]):
            torp.hide_render = False
            tp = (u * 1.4 - t_idx * 0.22)
            tp = max(0.0, min(1.0, tp))
            torp.location = vlerp((-40, -110, -12), (200, 280, 36 + t_idx * 8), tp)
            torp.scale = (5.5, 5.5, 5.5)
        aim_camera(cams[5], vlerp((-155, -265, 32), (-145, -255, 38), s), (150, 210, 25))

    elif cut_idx == 6:
        # C07: Turret Detonation Close-Up
        obs.location = (0, 0, 0)
        obs.rotation_euler = (0.0, 0.0, 0.0)
        for k, fb in enumerate(fx["fireballs"]):
            fb.hide_render = False
            fb.location = (-40 + k * 45, 70 - k * 42, 34)
            grow = smoothstep(min(1.0, u * 1.3 - k * 0.15))
            sc = 18.0 + 36.0 * grow
            fb.scale = (sc, sc, sc)
        for idx, deb in enumerate(fx["debris"]):
            deb.hide_render = False
            deb.location = (-30 + idx * 14, 50 - idx * 18 + u * 35, 36 + u * (24 + idx * 6))
            deb.rotation_euler = (u * 6.0 + idx, u * 4.5, u * 3.0)
        aim_camera(cams[6], vlerp((-130, 150, 68), (-115, -75, 62), s), (10, 10, 30))

    elif cut_idx == 7:
        # C08: Final Precision Strike — twin converging beams into OBSIDIAN core canyon
        aegis.location = (-280, -120, 40)
        aegis.rotation_euler = (-0.08, math.radians(-12), math.radians(-58))
        v1.location = (-290, -40, -65)
        v1.rotation_euler = (0.08, math.radians(-8), math.radians(-64))
        obs.location = (180, 140, 0)
        obs.rotation_euler = (0.04, math.radians(6), math.radians(150))
        set_beam(fx["amber_beams"][0], (-210, -80, 35), (175, 135, 12), radius=2.6, visible=True)
        set_beam(fx["amber_beams"][1], (-240, -20, -60), (175, 135, 12), radius=2.0, visible=True)
        fx["fireballs"][0].hide_render = False
        fx["fireballs"][0].location = (175, 135, 16)
        sc = 22.0 + 28.0 * u
        fx["fireballs"][0].scale = (sc, sc, sc)
        aim_camera(cams[7], vlerp((-80, -340, 30), (40, -320, 45), s), (90, 90, 10))

    elif cut_idx == 8:
        # C09: Catastrophic Hull Breach — massive fireball + shockwave + AEGIS banks away
        obs.location = (180, 260, 20)
        obs.rotation_euler = (0.12 * u, math.radians(18 * u), math.radians(145))
        aegis.location = vlerp((-60, -120, -20), (-260, -320, 45), s)
        aegis.rotation_euler = (0.18, math.radians(-36), math.radians(-135))
        for k, fb in enumerate(fx["fireballs"]):
            fb.hide_render = False
            fb.location = (180 + (k - 1) * 35, 260 + (k - 1) * 20, 22 + k * 10)
            sc = 45.0 + 135.0 * smoothstep(u)
            fb.scale = (sc, sc, sc)
        fx["shockwave"].hide_render = False
        fx["shockwave"].location = (180, 260, 22)
        fx["shockwave"].rotation_euler = (0.25, 0.15, 0.0)
        sw_sc = 60.0 + 420.0 * u
        fx["shockwave"].scale = (sw_sc, sw_sc, 1.0)
        for idx, deb in enumerate(fx["debris"]):
            deb.hide_render = False
            ang = idx * 1.1
            deb.location = (180 + math.cos(ang) * (40 + 220 * u), 260 + math.sin(ang) * (40 + 220 * u), 22 + ((idx % 3) - 1) * 80 * u)
            deb.rotation_euler = (u * 8.0 + idx, u * 5.0, u * 7.0)
        aim_camera(cams[8], vlerp((-210, -360, -40), (-340, -480, 10), s), (60, 80, 10))

    else:
        # C10: Victory Pull-Back — heroic glide over planet horizon dawn
        obs.location = (480, 560, -40)
        aegis.location = vlerp((-140, -160, 40), (-40, 140, 95), s)
        aegis.rotation_euler = (0.12, math.radians(-10 + 6 * s), math.radians(-26))
        v1.location = vlerp((-230, -210, 65), (-130, 90, 115), s)
        v1.rotation_euler = aegis.rotation_euler
        v2.location = vlerp((-50, -230, 15), (50, 70, 70), s)
        v2.rotation_euler = aegis.rotation_euler
        for idx, deb in enumerate(fx["debris"]):
            deb.hide_render = False
            deb.location = (380 + idx * 35, 420 - idx * 25, -20 + idx * 12)
            deb.rotation_euler = (u * 1.5 + idx, u * 1.2, u * 0.9)
        aim_camera(cams[9], vlerp((-280, -360, 75), (-380, -460, 115), s), (-40, 100, 65))

    return cut_idx


# ---------------------------------------------------------------------------
# Main Build & Render Loop
# ---------------------------------------------------------------------------
def main():
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)

    clear_scene()
    scene = bpy.context.scene
    setup_render(scene, args.width, args.height, args.samples)
    make_starfield_world(scene)

    # Lighting: strong directional Sun + cool Earth-bounce fill
    sun_data = bpy.data.lights.new("KeySun", type="SUN")
    sun_data.energy = 5.2
    sun_data.angle = math.radians(0.8)
    sun_data.color = (1.0, 0.96, 0.90)
    sun_obj = bpy.data.objects.new("KeySun", sun_data)
    sun_obj.rotation_euler = (math.radians(52), math.radians(-24), math.radians(38))
    bpy.context.collection.objects.link(sun_obj)

    fill_data = bpy.data.lights.new("EarthBounceFill", type="SUN")
    fill_data.energy = 0.85
    fill_data.angle = math.radians(18.0)
    fill_data.color = (0.35, 0.65, 1.0)
    fill_obj = bpy.data.objects.new("EarthBounceFill", fill_data)
    fill_obj.rotation_euler = (math.radians(-65), math.radians(15), math.radians(-120))
    bpy.context.collection.objects.link(fill_obj)

    # Materials
    mats = {
        "aegis_hull": make_pbr_aztec_mat("AegisHullMat", (0.72, 0.75, 0.79), (0.58, 0.62, 0.67), 0.70, 0.32, 16.0),
        "aegis_dark": make_pbr_aztec_mat("AegisDarkMat", (0.24, 0.27, 0.31), (0.18, 0.20, 0.24), 0.80, 0.36, 12.0),
        "valkyrie_hull": make_pbr_aztec_mat("ValkyrieHullMat", (0.76, 0.79, 0.83), (0.62, 0.66, 0.72), 0.72, 0.30, 14.0),
        "obsidian_hull": make_pbr_aztec_mat("ObsidianHullMat", (0.25, 0.26, 0.29), (0.19, 0.20, 0.23), 0.82, 0.34, 18.0),
        "obsidian_dark": make_pbr_aztec_mat("ObsidianDarkMat", (0.18, 0.19, 0.22), (0.14, 0.15, 0.17), 0.85, 0.38, 14.0),
        "viper_hull": make_pbr_aztec_mat("ViperHullMat", (0.24, 0.26, 0.30), (0.18, 0.20, 0.23), 0.80, 0.34, 10.0),
        "win_warm": make_emissive_mat("WinWarm", (1.0, 0.84, 0.56), 6.0),
        "win_cool": make_emissive_mat("WinCool", (0.60, 0.86, 1.0), 6.5),
        "cobalt_emit": make_emissive_mat("CobaltEmit", (0.14, 0.52, 1.0), 14.0),
        "sapphire_emit": make_emissive_mat("SapphireEmit", (0.18, 0.65, 1.0), 12.0),
        "amber_emit": make_emissive_mat("AmberEmit", (1.0, 0.55, 0.12), 16.0),
        "crimson_emit": make_emissive_mat("CrimsonEmit", (1.0, 0.10, 0.16), 14.0),
        "cyan_flak": make_emissive_mat("CyanFlak", (0.25, 0.92, 1.0), 18.0),
        "hex_shield": make_hex_shield_mat(),
        "fireball_vol": make_fireball_volume_mat(),
        "shockwave": make_shockwave_ring_mat(),
    }

    # Planet Terra + Atmosphere
    planet = add_prim("SPHERE", "Planet_Terra", (-600, 3200, -1950), (2400, 2400, 2400), mat=make_planet_mat())
    atmo = add_prim("SPHERE", "Planet_Atmo", (-600, 3200, -1950), (2445, 2445, 2445), mat=make_atmosphere_mat())
    atmo.visible_shadow = False

    # Ships
    aegis, shield = build_aegis_ix(mats)
    valk1 = build_valkyrie("VALKYRIE-1", mats)
    valk2 = build_valkyrie("VALKYRIE-2", mats)
    obs, _turrets = build_obsidian(mats)
    vipers = [build_viper(f"VIPER-{i+1}", mats) for i in range(6)]

    actors = {
        "AEGIS": aegis,
        "SHIELD": shield,
        "VALK1": valk1,
        "VALK2": valk2,
        "OBSIDIAN": obs,
        "VIPERS": vipers,
    }

    # FX Pools
    amber_beams = [add_prim("CYLINDER", f"AmberBeam_{i}", mat=mats["amber_emit"]) for i in range(2)]
    crimson_beams = [add_prim("CYLINDER", f"CrimsonBeam_{i}", mat=mats["crimson_emit"]) for i in range(2)]
    cyan_flak = [add_prim("CYLINDER", f"CyanFlak_{i}", mat=mats["cyan_flak"]) for i in range(4)]
    torpedoes = [add_prim("SPHERE", f"Torpedo_{i}", mat=mats["amber_emit"]) for i in range(3)]
    fireballs = [add_prim("SPHERE", f"Fireball_{i}", mat=mats["fireball_vol"]) for i in range(3)]
    shockwave = add_prim("PLANE", "ShockwaveRing", scale=(100, 100, 1.0), mat=mats["shockwave"])
    shockwave.visible_shadow = False

    debris = []
    rng = random.Random(42)
    for i in range(8):
        d = add_prim(
            "CUBE",
            f"Debris_{i}",
            scale=(rng.uniform(4.0, 12.0), rng.uniform(3.0, 9.0), rng.uniform(2.0, 6.0)),
            mat=mats["obsidian_hull"] if i % 2 == 0 else mats["amber_emit"],
            bevel=0.4,
        )
        debris.append(d)

    shield_val_node = mats["hex_shield"].node_tree.nodes["ShieldIntensity"].outputs[0]

    fx = {
        "amber_beams": amber_beams,
        "crimson_beams": crimson_beams,
        "cyan_flak": cyan_flak,
        "torpedoes": torpedoes,
        "fireballs": fireballs,
        "shockwave": shockwave,
        "debris": debris,
        "shield_val": shield_val_node,
    }

    cams = build_cut_cameras()

    # Determine frames to render
    if args.preview:
        # 10 peak frames, one per cut
        render_list = [(c * 144 + 72, f"preview_C{c+1:02d}.png") for c in range(10)]
    else:
        render_list = [(f, f"f{f - 1:04d}.png") for f in range(args.f_start, args.f_end + 1)]

    rendered_count = 0
    for frame_1b, fname in render_list:
        out_path = os.path.join(args.out, fname)
        if os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
            continue

        t0 = time.time()
        cut_idx = update_scene_for_frame(frame_1b, actors, cams, fx)
        scene.camera = cams[cut_idx]
        scene.frame_set(frame_1b)
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t0
        rendered_count += 1
        print(f"RENDER_OK {fname} {dt:.2f}s", flush=True)

    print(f"ALL_DONE {rendered_count}", flush=True)


if __name__ == "__main__":
    main()
