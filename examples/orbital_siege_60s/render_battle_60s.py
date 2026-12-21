#!/usr/bin/env python3
"""
Aegis Fleet: Orbital Siege 60s — True Hollywood Blender 5.3 Cycles GPU (OPTIX) Renderer
Reuses the promoted Turn 1b hero ship builders (build_aegis_cruiser.py, build_obsidian_dreadnought.py),
clean hexagonal UV shield mask (gen_hex_mask.py), photoreal swirling-cloud Earth planet shader,
Principled Volume fireballs, feathered radial shockwave plane, and GPU OptiX denoising.

100% original IP: AEGIS-IX, VALKYRIE x2, OBSIDIAN, VIPER x6.
Zero hardcoded machine paths.
"""

import argparse
import math
import os
import random
import subprocess
import sys
import time

import bmesh
import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
FPS = 24
CUT_LEN = 144  # 6.0 s per cut x 10 cuts = 60.0 s (1,440 frames)


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1 :] if "--" in argv else []
    p = argparse.ArgumentParser(description="Render Aegis Fleet: Orbital Siege 60s")
    p.add_argument("--out", default="./out_orbital_siege")
    p.add_argument("--res", nargs="+", default=["1280", "536"])
    p.add_argument("--frames", nargs="+", default=["1", "1440"])
    p.add_argument("--samples", type=int, default=16)
    p.add_argument("--preview", action="store_true")
    args = p.parse_args(argv)

    rt = [int(x) for tok in args.res for x in tok.replace("x", " ").replace(",", " ").split()]
    args.width, args.height = (rt[0], rt[1]) if len(rt) >= 2 else (1280, 536)

    ft = [int(x) for tok in args.frames for x in tok.replace("-", " ").replace(",", " ").split()]
    if len(ft) == 1:
        args.f_start, args.f_end = ft[0], ft[0]
    elif len(ft) >= 2:
        args.f_start, args.f_end = ft[0], ft[1]
    else:
        args.f_start, args.f_end = 1, 1440
    return args


def ensure_hero_assets(out_dir):
    assets_dir = os.path.join(os.path.dirname(os.path.abspath(out_dir)), "assets")
    os.makedirs(assets_dir, exist_ok=True)
    aegis_blend = os.path.join(assets_dir, "aegis_cruiser.blend")
    obsidian_blend = os.path.join(assets_dir, "obsidian_dreadnought.blend")
    hex_mask_png = os.path.join(assets_dir, "hex_shield_mask.png")

    nowin = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    if not os.path.isfile(aegis_blend):
        print("BUILD_ASSET aegis_cruiser.blend", flush=True)
        subprocess.run(
            [bpy.app.binary_path, "-b", "--factory-startup", "--python-exit-code", "1",
             "-P", os.path.join(SCRIPT_DIR, "build_aegis_cruiser.py"), "--", "--out", aegis_blend],
            check=True, creationflags=nowin,
        )
    if not os.path.isfile(obsidian_blend):
        print("BUILD_ASSET obsidian_dreadnought.blend", flush=True)
        subprocess.run(
            [bpy.app.binary_path, "-b", "--factory-startup", "--python-exit-code", "1",
             "-P", os.path.join(SCRIPT_DIR, "build_obsidian_dreadnought.py"), "--", "--out", obsidian_blend],
            check=True, creationflags=nowin,
        )
    if not os.path.isfile(hex_mask_png):
        print("BUILD_ASSET hex_shield_mask.png", flush=True)
        py_exe = sys.executable or "python3"
        try:
            subprocess.run(
                [py_exe, os.path.join(SCRIPT_DIR, "gen_hex_mask.py"), "--out", hex_mask_png],
                check=True, creationflags=nowin,
            )
        except Exception:
            subprocess.run(
                ["python3", os.path.join(SCRIPT_DIR, "gen_hex_mask.py"), "--out", hex_mask_png],
                check=True, creationflags=nowin,
            )
    return aegis_blend, obsidian_blend, hex_mask_png


def setup_cycles_fast_gpu(scene, width, height, samples):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    picked_type = "CPU"
    for ctype in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = ctype
            prefs.get_devices()
            usable = [d for d in prefs.devices if d.type == ctype]
            if usable:
                for d in prefs.devices:
                    d.use = (d.type == ctype)
                scene.cycles.device = "GPU"
                picked_type = ctype
                break
        except Exception:
            continue
    if picked_type == "CPU":
        scene.cycles.device = "CPU"

    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.045
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.volume_step_rate = 2.5
    scene.cycles.volume_max_steps = 36
    scene.render.use_persistent_data = True
    scene.render.use_motion_blur = False

    # Fast GPU denoising: use OPTIX ONLY when nvoptix.bin weights exist; else GPU OIDN
    denoiser_used = "NONE"
    gpu_denoise = False
    scene.cycles.use_denoising = True
    has_optix_weights = os.path.isfile("/usr/share/nvidia/nvoptix.bin") or os.name == "nt"
    if picked_type == "OPTIX" and has_optix_weights:
        try:
            scene.cycles.denoiser = "OPTIX"
            denoiser_used = "OPTIX"
        except Exception:
            denoiser_used = "DEFAULT"
    if denoiser_used != "OPTIX":
        try:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
            scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
            denoiser_used = "OPENIMAGEDENOISE"
        except Exception:
            pass
    if hasattr(scene.cycles, "denoising_use_gpu") and picked_type in ("OPTIX", "CUDA"):
        try:
            scene.cycles.denoising_use_gpu = True
            gpu_denoise = True
        except Exception:
            pass
    print(f"CYCLES_DEVICE={picked_type} DENOISER={denoiser_used} GPU_DENOISE={gpu_denoise} OPTIX_BIN={has_optix_weights} SAMPLES={samples}", flush=True)

    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Punchy"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.22

    # Fast subtle Fog Glow glare (Blender 5.3 CompositorNodeTree)
    try:
        scene.use_nodes = True
        ng = bpy.data.node_groups.new("Siege60s_Comp", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        scene.compositing_node_group = ng
        rl = ng.nodes.new("CompositorNodeRLayers")
        glare = ng.nodes.new("CompositorNodeGlare")
        glare.inputs["Type"].default_value = "Fog Glow"
        glare.inputs["Threshold"].default_value = 1.9
        glare.inputs["Strength"].default_value = 0.48
        glare.inputs["Size"].default_value = 7
        comp = ng.nodes.new("NodeGroupOutput")
        ng.links.new(rl.outputs["Image"], glare.inputs["Image"])
        ng.links.new(glare.outputs["Image"], comp.inputs["Image"])
    except Exception:
        pass


def setup_fast_starfield_world(scene):
    world = bpy.data.worlds.new("SiegeSpaceWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.0
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 280.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (1.0, 0.96, 0.92, 1.0)
    ramp.color_ramp.elements[1].position = 0.028
    ramp.color_ramp.elements[1].color = (0.0004, 0.0006, 0.0014, 1.0)
    nt.links.new(tc.outputs["Generated"], vor.inputs["Vector"])
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def append_ship(blend_path, col_name, root_name):
    with bpy.data.libraries.load(blend_path, link=False) as (_, data_to):
        data_to.collections = [col_name]
    col = bpy.data.collections[col_name]
    bpy.context.scene.collection.children.link(col)
    return col, bpy.data.objects[root_name]


def build_photoreal_planet(pos=(-1900.0, 3600.0, -1750.0), radius=2450.0):
    """Proven swirling-cloud Earth-like planet + thin Rayleigh cyan atmospheric limb halo."""
    col = bpy.data.collections.new("PLANET_ENV")
    bpy.context.scene.collection.children.link(col)

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=96, v_segments=48, radius=radius)
    mesh = bpy.data.meshes.new("Planet_Surface_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    planet = bpy.data.objects.new("Azure_Planet", mesh)
    planet.location = Vector(pos)
    col.objects.link(planet)

    mat_p = bpy.data.materials.new("Planet_Earth_Photoreal")
    mat_p.use_nodes = True
    nt = mat_p.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    norm_obj = nt.nodes.new("ShaderNodeVectorMath")
    norm_obj.operation = "SCALE"
    norm_obj.inputs["Scale"].default_value = 1.0 / radius
    nt.links.new(tc.outputs["Object"], norm_obj.inputs[0])

    noise_land = nt.nodes.new("ShaderNodeTexNoise")
    noise_land.inputs["Scale"].default_value = 3.2
    noise_land.inputs["Detail"].default_value = 7.0
    noise_land.inputs["Roughness"].default_value = 0.58
    noise_land.inputs["Distortion"].default_value = 0.35
    nt.links.new(norm_obj.outputs["Vector"], noise_land.inputs["Vector"])

    ramp_land = nt.nodes.new("ShaderNodeValToRGB")
    ramp_land.color_ramp.elements[0].position = 0.48
    ramp_land.color_ramp.elements[0].color = (0.015, 0.06, 0.20, 1.0)
    ramp_land.color_ramp.elements.new(0.515).color = (0.025, 0.10, 0.24, 1.0)
    ramp_land.color_ramp.elements.new(0.535).color = (0.055, 0.14, 0.12, 1.0)
    ramp_land.color_ramp.elements[3].position = 0.68
    ramp_land.color_ramp.elements[3].color = (0.085, 0.155, 0.115, 1.0)
    nt.links.new(noise_land.outputs["Fac"], ramp_land.inputs["Fac"])

    rough_land = nt.nodes.new("ShaderNodeMapRange")
    rough_land.inputs["From Min"].default_value = 0.51
    rough_land.inputs["From Max"].default_value = 0.54
    rough_land.inputs["To Min"].default_value = 0.22
    rough_land.inputs["To Max"].default_value = 0.78
    nt.links.new(noise_land.outputs["Fac"], rough_land.inputs["Value"])

    # Swirling domain-warped latitude-stretched cloud bands (ZERO zebra stripes)
    stretch = nt.nodes.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (1.0, 1.0, 2.8)
    nt.links.new(norm_obj.outputs["Vector"], stretch.inputs[0])

    warp_noise = nt.nodes.new("ShaderNodeTexNoise")
    warp_noise.inputs["Scale"].default_value = 2.4
    warp_noise.inputs["Detail"].default_value = 4.0
    nt.links.new(norm_obj.outputs["Vector"], warp_noise.inputs["Vector"])

    warp_mix = nt.nodes.new("ShaderNodeMix")
    warp_mix.data_type = "VECTOR"
    warp_mix.inputs["Factor"].default_value = 0.24
    nt.links.new(stretch.outputs["Vector"], warp_mix.inputs["A"])
    nt.links.new(warp_noise.outputs["Color"], warp_mix.inputs["B"])

    noise_cloud = nt.nodes.new("ShaderNodeTexNoise")
    noise_cloud.inputs["Scale"].default_value = 4.6
    noise_cloud.inputs["Detail"].default_value = 7.0
    noise_cloud.inputs["Roughness"].default_value = 0.64
    noise_cloud.inputs["Distortion"].default_value = 1.45
    nt.links.new(warp_mix.outputs["Result"], noise_cloud.inputs["Vector"])

    ramp_cloud = nt.nodes.new("ShaderNodeValToRGB")
    ramp_cloud.color_ramp.elements[0].position = 0.52
    ramp_cloud.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_cloud.color_ramp.elements[1].position = 0.65
    ramp_cloud.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(noise_cloud.outputs["Fac"], ramp_cloud.inputs["Fac"])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.inputs["B"].default_value = (0.95, 0.98, 1.0, 1.0)
    nt.links.new(ramp_cloud.outputs["Color"], mix_col.inputs["Factor"])
    nt.links.new(ramp_land.outputs["Color"], mix_col.inputs["A"])
    nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])

    mix_rough = nt.nodes.new("ShaderNodeMix")
    mix_rough.data_type = "FLOAT"
    mix_rough.inputs["B"].default_value = 0.82
    nt.links.new(ramp_cloud.outputs["Color"], mix_rough.inputs["Factor"])
    nt.links.new(rough_land.outputs["Result"], mix_rough.inputs["A"])
    nt.links.new(mix_rough.outputs["Result"], bsdf.inputs["Roughness"])
    planet.data.materials.append(mat_p)

    # Thin Rayleigh atmospheric cyan rim shell
    bm_a = bmesh.new()
    bmesh.ops.create_uvsphere(bm_a, u_segments=96, v_segments=48, radius=radius * 1.018)
    mesh_a = bpy.data.meshes.new("Planet_Atmosphere_Mesh")
    bm_a.to_mesh(mesh_a)
    bm_a.free()
    for p in mesh_a.polygons:
        p.use_smooth = True
    atmo = bpy.data.objects.new("Azure_Planet_Atmosphere", mesh_a)
    atmo.location = Vector(pos)
    atmo.visible_shadow = False
    col.objects.link(atmo)

    mat_a = bpy.data.materials.new("Planet_Rayleigh_Halo")
    mat_a.use_nodes = True
    nt_a = mat_a.node_tree
    nt_a.nodes.clear()
    out_a = nt_a.nodes.new("ShaderNodeOutputMaterial")
    mix_sh = nt_a.nodes.new("ShaderNodeMixShader")
    transp = nt_a.nodes.new("ShaderNodeBsdfTransparent")
    emis = nt_a.nodes.new("ShaderNodeEmission")
    emis.inputs["Color"].default_value = (0.18, 0.64, 1.0, 1.0)
    emis.inputs["Strength"].default_value = 3.2
    lw = nt_a.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.20
    ramp_a = nt_a.nodes.new("ShaderNodeValToRGB")
    ramp_a.color_ramp.elements[0].position = 0.60
    ramp_a.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_a.color_ramp.elements.new(0.84).color = (0.85, 0.85, 0.85, 1.0)
    ramp_a.color_ramp.elements[2].position = 0.98
    ramp_a.color_ramp.elements[2].color = (0.18, 0.18, 0.18, 1.0)
    nt_a.links.new(lw.outputs["Facing"], ramp_a.inputs["Fac"])
    nt_a.links.new(ramp_a.outputs["Color"], mix_sh.inputs["Fac"])
    nt_a.links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
    nt_a.links.new(emis.outputs["Emission"], mix_sh.inputs[2])
    nt_a.links.new(mix_sh.outputs["Shader"], out_a.inputs["Surface"])
    atmo.data.materials.append(mat_a)


def build_hex_shield(aegis_root, hex_mask_png):
    """Proven translucent UV-mapped cyan hexagonal shield with localized impact falloff."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1.0, calc_uvs=True)
    shield = bpy.context.active_object
    shield.name = "AEGIS_Hex_Shield"
    for c in list(shield.users_collection):
        c.objects.unlink(shield)
    for p in shield.data.polygons:
        p.use_smooth = True
    shield.parent = aegis_root
    shield.location = Vector((0.0, -14.5, 4.2))
    shield.scale = Vector((114.0, 222.0, 76.0))
    shield.visible_shadow = False
    aegis_root.users_collection[0].objects.link(shield)

    mat = bpy.data.materials.new("AEGIS_Hex_Shield_Mat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    emis = nt.nodes.new("ShaderNodeEmission")
    emis.inputs["Color"].default_value = (0.12, 0.72, 1.0, 1.0)
    emis.inputs["Strength"].default_value = 7.5

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tex_hex = nt.nodes.new("ShaderNodeTexImage")
    img_hex = bpy.data.images.load(hex_mask_png, check_existing=True)
    img_hex.colorspace_settings.name = "Non-Color"
    tex_hex.image = img_hex
    nt.links.new(tc.outputs["UV"], tex_hex.inputs["Vector"])

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.24
    fres_tiny = nt.nodes.new("ShaderNodeMath")
    fres_tiny.operation = "MULTIPLY"
    fres_tiny.inputs[1].default_value = 0.012
    nt.links.new(lw.outputs["Fresnel"], fres_tiny.inputs[0])

    # Starboard-bow impact point in shield local unit sphere
    vdist = nt.nodes.new("ShaderNodeVectorMath")
    vdist.operation = "DISTANCE"
    vdist.inputs[1].default_value = (0.48, 0.68, 0.16)
    nt.links.new(tc.outputs["Object"], vdist.inputs[0])

    zone = nt.nodes.new("ShaderNodeMapRange")
    zone.inputs["From Min"].default_value = 0.0
    zone.inputs["From Max"].default_value = 0.78
    zone.inputs["To Min"].default_value = 1.05
    zone.inputs["To Max"].default_value = 0.0
    nt.links.new(vdist.outputs["Value"], zone.inputs["Value"])

    hex_masked = nt.nodes.new("ShaderNodeMath")
    hex_masked.operation = "MULTIPLY"
    nt.links.new(tex_hex.outputs["Color"], hex_masked.inputs[0])
    nt.links.new(zone.outputs["Result"], hex_masked.inputs[1])

    add_fres = nt.nodes.new("ShaderNodeMath")
    add_fres.operation = "ADD"
    nt.links.new(hex_masked.outputs["Value"], add_fres.inputs[0])
    nt.links.new(fres_tiny.outputs["Value"], add_fres.inputs[1])

    gate = nt.nodes.new("ShaderNodeValue")
    gate.name = "ShieldIntensity"
    gate.outputs[0].default_value = 0.0

    mul_gate = nt.nodes.new("ShaderNodeMath")
    mul_gate.operation = "MULTIPLY"
    mul_gate.use_clamp = True
    nt.links.new(add_fres.outputs["Value"], mul_gate.inputs[0])
    nt.links.new(gate.outputs[0], mul_gate.inputs[1])

    nt.links.new(mul_gate.outputs["Value"], mix_sh.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(emis.outputs["Emission"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
    shield.data.materials.append(mat)
    return shield, gate.outputs[0]


def make_emissive_mat(name, color, strength=10.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1.0)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_hull_mat(name, base_color, metallic=0.72, roughness=0.34):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = 0.55
    return mat


def make_fireball_mat(name="Fireball_Vol_Mat"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.14, 0.05, 0.02, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.25

    tc = nt.nodes.new("ShaderNodeTexCoord")
    dist = nt.nodes.new("ShaderNodeVectorMath")
    dist.operation = "DISTANCE"
    dist.inputs[1].default_value = (0.5, 0.5, 0.5)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.8
    noise.inputs["Detail"].default_value = 5.0
    sub = nt.nodes.new("ShaderNodeMath")
    sub.operation = "SUBTRACT"
    sub.inputs[0].default_value = 0.48
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    ramp_d = nt.nodes.new("ShaderNodeValToRGB")
    ramp_d.color_ramp.elements[0].position = 0.06
    ramp_d.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_d.color_ramp.elements[1].position = 0.34
    ramp_d.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    mul_d = nt.nodes.new("ShaderNodeMath")
    mul_d.operation = "MULTIPLY"
    mul_d.inputs[1].default_value = 4.5
    ramp_c = nt.nodes.new("ShaderNodeValToRGB")
    ramp_c.color_ramp.elements[0].position = 0.06
    ramp_c.color_ramp.elements[0].color = (0.55, 0.04, 0.01, 1.0)
    ramp_c.color_ramp.elements.new(0.42).color = (1.0, 0.34, 0.03, 1.0)
    ramp_c.color_ramp.elements[2].position = 0.86
    ramp_c.color_ramp.elements[2].color = (1.0, 0.90, 0.68, 1.0)
    mul_e = nt.nodes.new("ShaderNodeMath")
    mul_e.operation = "MULTIPLY"
    mul_e.inputs[1].default_value = 16.0

    nt.links.new(tc.outputs["Generated"], dist.inputs[0])
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(dist.outputs["Value"], sub.inputs[1])
    nt.links.new(sub.outputs["Value"], mul.inputs[0])
    nt.links.new(noise.outputs["Fac"], mul.inputs[1])
    nt.links.new(mul.outputs["Value"], ramp_d.inputs["Fac"])
    nt.links.new(ramp_d.outputs["Color"], mul_d.inputs[0])
    nt.links.new(ramp_d.outputs["Color"], ramp_c.inputs["Fac"])
    nt.links.new(ramp_d.outputs["Color"], mul_e.inputs[0])
    nt.links.new(mul_d.outputs["Value"], vol.inputs["Density"])
    nt.links.new(ramp_c.outputs["Color"], vol.inputs["Emission Color"])
    nt.links.new(mul_e.outputs["Value"], vol.inputs["Emission Strength"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return mat


def make_shockwave_mat():
    mat = bpy.data.materials.new("Shockwave_Ring_Mat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    emis = nt.nodes.new("ShaderNodeEmission")
    emis.inputs["Color"].default_value = (1.0, 0.72, 0.40, 1.0)
    emis.inputs["Strength"].default_value = 5.5
    tc = nt.nodes.new("ShaderNodeTexCoord")
    dist = nt.nodes.new("ShaderNodeVectorMath")
    dist.operation = "DISTANCE"
    dist.inputs[1].default_value = (0.5, 0.5, 0.5)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 8.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp.color_ramp.elements.new(0.41).color = (0.75, 0.75, 0.75, 1.0)
    ramp.color_ramp.elements[2].position = 0.49
    ramp.color_ramp.elements[2].color = (0.0, 0.0, 0.0, 1.0)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(tc.outputs["Generated"], dist.inputs[0])
    nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])
    nt.links.new(dist.outputs["Value"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mul.inputs[0])
    nt.links.new(noise.outputs["Fac"], mul.inputs[1])
    nt.links.new(mul.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(emis.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def add_prim(kind, name, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), mat=None, parent=None, bevel=0.0):
    if kind == "SPHERE":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=16, location=loc)
    elif kind == "CYLINDER":
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, location=loc)
    elif kind == "CONE":
        bpy.ops.mesh.primitive_cone_add(vertices=12, location=loc)
    elif kind == "PLANE":
        bpy.ops.mesh.primitive_plane_add(size=2.0, location=loc)
    else:
        bpy.ops.mesh.primitive_cube_add(location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    if obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = True
        if bevel > 0.0:
            bm_mod = obj.modifiers.new("Bev", "BEVEL")
            bm_mod.width = bevel
            bm_mod.segments = 1
            bm_mod.limit_method = "ANGLE"
    if parent:
        obj.parent = parent
    return obj


def build_valkyrie(name, hull_mat, dark_mat, cyan_mat, amber_mat):
    """Sleek angular twin-boom escort frigate (~110m)."""
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    add_prim("CUBE", f"{name}_Spine", (0, 6, 0), (6.5, 38, 3.2), mat=hull_mat, parent=root, bevel=0.4)
    add_prim("CUBE", f"{name}_Bridge", (0, 12, 3.4), (5.0, 10, 2.0), mat=dark_mat, parent=root, bevel=0.3)
    add_prim("CONE", f"{name}_Bow", (0, 52, 0), (6.5, 2.8, 12), (-math.pi / 2, 0, 0), mat=hull_mat, parent=root)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        add_prim("CUBE", f"{name}_Wing_{side}", (sgn * 16, -6, 0), (14, 10, 1.2), (0, 0, sgn * -0.28), mat=hull_mat, parent=root, bevel=0.2)
        add_prim("CUBE", f"{name}_Boom_{side}", (sgn * 28, -14, 0.5), (3.0, 24, 2.6), mat=dark_mat, parent=root, bevel=0.25)
        add_prim("SPHERE", f"{name}_Eng_{side}", (sgn * 28, -38, 0.5), (2.2, 1.8, 2.0), mat=cyan_mat, parent=root)
        add_prim("CUBE", f"{name}_Trim_{side}", (sgn * 28, 2, 2.2), (0.8, 7.0, 0.5), mat=amber_mat, parent=root)
    return root


def build_viper(name, hull_mat, crimson_mat):
    """Compact delta-wing interceptor (~22m)."""
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    add_prim("CONE", f"{name}_Body", (0, 0, 0), (8.0, 1.6, 11.5), (-math.pi / 2, 0, 0), mat=hull_mat, parent=root)
    add_prim("SPHERE", f"{name}_Thruster", (0, -11, 0), (1.6, 1.2, 1.4), mat=crimson_mat, parent=root)
    for sgn in (-1.0, 1.0):
        add_prim("CYLINDER", f"{name}_Gun_{int(sgn)}", (sgn * 7.2, 1.5, 0), (0.45, 0.45, 3.8), (math.pi / 2, 0, 0), mat=crimson_mat, parent=root)
    return root


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def vlerp(a, b, t):
    return (lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t))


def aim(obj, pos, target):
    obj.location = Vector(pos)
    obj.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()


def set_beam(obj, p0, p1, radius=1.5, visible=True):
    obj.hide_render = not visible
    if not visible:
        return
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    if diff.length < 0.1:
        obj.hide_render = True
        return
    obj.location = (v0 + v1) * 0.5
    obj.scale = (radius, radius, diff.length * 0.5)
    obj.rotation_euler = diff.to_track_quat("Z", "Y").to_euler()


def set_group_vis(root_obj, visible):
    root_obj.hide_render = not visible
    for ch in root_obj.children_recursive:
        ch.hide_render = not visible


def update_frame(frame_1b, actors, cams, fx):
    cut = min(9, max(0, (frame_1b - 1) // CUT_LEN))
    lf = (frame_1b - 1) % CUT_LEN
    u = lf / float(CUT_LEN - 1)
    s = smoothstep(u)

    aegis = actors["AEGIS"]
    shield = actors["SHIELD"]
    v1, v2 = actors["VALK1"], actors["VALK2"]
    obs = actors["OBSIDIAN"]
    vipers = actors["VIPERS"]

    set_group_vis(aegis, cut in (0, 2, 3, 4, 5, 7, 8, 9))
    set_group_vis(v1, cut in (0, 2, 4, 7, 9))
    set_group_vis(v2, cut in (0, 2, 4, 9))
    set_group_vis(obs, cut in (0, 1, 2, 4, 5, 6, 7, 8, 9))
    for vp in vipers:
        set_group_vis(vp, cut in (1, 2))
    shield.hide_render = True
    fx["shield_val"].default_value = 0.0
    for grp in (fx["amber"], fx["crimson"], fx["flak"], fx["torps"], fx["tails"], fx["fireballs"], fx["debris"]):
        for o in grp:
            o.hide_render = True
    fx["spark"].hide_render = True
    fx["shockwave"].hide_render = True

    if cut == 0:
        # C01: Orbital Arrival — Earth swirling clouds behind, AEGIS+escorts lower-left, OBSIDIAN upper-right
        aegis.location = vlerp((-260, -140, -60), (-150, -30, -35), s)
        aegis.rotation_euler = (math.radians(4), math.radians(-10), math.radians(-38))
        v1.location = vlerp((-420, -240, -15), (-300, -120, 15), s)
        v1.rotation_euler = aegis.rotation_euler
        v2.location = vlerp((-140, -300, -125), (-40, -180, -95), s)
        v2.rotation_euler = aegis.rotation_euler
        obs.location = vlerp((470, 590, 190), (410, 510, 165), s)
        obs.rotation_euler = (math.radians(-6), math.radians(8), math.radians(142))
        aim(cams[0], vlerp((-370, -520, -40), (-340, -460, -25), s), (60, 220, 40))

    elif cut == 1:
        # C02: Raider Scramble — 6 VIPERs dive past OBSIDIAN's split prow
        obs.location = (0, 540, 100)
        obs.rotation_euler = (math.radians(-8), math.radians(6), math.radians(172))
        for i, vp in enumerate(vipers):
            col = (i - 2.5) * 44.0
            row = (i % 2) * 32.0
            vp.location = vlerp((col * 0.55, 290 + row, 75 + (i % 3) * 16), (col * 1.9, -220 - row, -35 - (i % 3) * 18), u)
            vp.rotation_euler = (math.radians(-14), math.radians((i - 2.5) * 14 * u), math.radians(180 + (i - 2.5) * 6))
        aim(cams[1], vlerp((40, -380, -40), (-20, -440, -55), s), (0, 190, 35))

    elif cut == 2:
        # C03: Point-Defense Barrage
        aegis.location = (-160, -80, 0)
        aegis.rotation_euler = (math.radians(4), math.radians(-12 + 5 * s), math.radians(-42))
        v1.location = (-290, 40, 68)
        v1.rotation_euler = aegis.rotation_euler
        v2.location = (-140, -260, -68)
        v2.rotation_euler = aegis.rotation_euler
        obs.location = (760, 640, 160)
        obs.rotation_euler = (0, 0, math.radians(145))
        for i, vp in enumerate(vipers):
            vp.location = vlerp((300 + i * 32, 220 - i * 28, 35 + (i % 3) * 28), (90 + i * 26, 20 - i * 20, 15), u)
            vp.rotation_euler = (math.radians(8), math.radians(22), math.radians(125))
        for k, fl in enumerate(fx["flak"]):
            ph = (u * 3.0 + k * 0.25) % 1.0
            src = (-80 + k * 14, -40 + k * 18, 12)
            dst = (230 - k * 18, 140 - k * 15, 32)
            set_beam(fl, vlerp(src, dst, max(0.0, ph - 0.16)), vlerp(src, dst, ph), radius=1.5, visible=True)
        fb = fx["fireballs"][0]
        fb.hide_render = False
        fb.location = (180, 95, 28)
        fs = 18.0 + 20.0 * math.sin(u * math.pi)
        fb.scale = (fs, fs, fs)
        aim(cams[2], vlerp((-430, -410, 20), (-390, -440, 32), s), (40, 60, 15))

    elif cut == 3:
        # C04: Heavy Siege Broadside — crisp UV hex shield localized around starboard-bow impact
        aegis.location = (0, 0, 0)
        aegis.rotation_euler = (math.radians(4), math.radians(-10), math.radians(-22))
        shield.hide_render = False
        fx["shield_val"].default_value = 0.72 + 0.28 * math.sin(u * math.pi * 4.0)
        hit_pt = (68, 118, 22)
        set_beam(fx["crimson"][0], (480, 440, 120), hit_pt, radius=2.6, visible=True)
        set_beam(fx["crimson"][1], (460, 490, 60), (88, 92, 16), radius=1.8, visible=True)
        fx["spark"].hide_render = False
        fx["spark"].location = hit_pt
        sp = 7.5 + 4.5 * math.sin(u * math.pi * 8.0)
        fx["spark"].scale = (sp, sp, sp)
        aim(cams[3], vlerp((285, 275, 42), (260, 250, 52), s), (22, 68, 10))

    elif cut == 4:
        # C05: Trench Dive & Escort Flank — chase behind AEGIS cobalt nacelles toward OBSIDIAN
        aegis.location = vlerp((-20, -180, 25), (10, 120, -20), s)
        aegis.rotation_euler = (math.radians(-10), math.radians(-22 + 8 * s), math.radians(-10))
        v1.location = (aegis.location.x - 165, aegis.location.y - 30, aegis.location.z + 40)
        v1.rotation_euler = aegis.rotation_euler
        v2.location = (aegis.location.x + 175, aegis.location.y - 20, aegis.location.z + 25)
        v2.rotation_euler = aegis.rotation_euler
        obs.location = (10, 690, -20)
        obs.rotation_euler = (0, 0, math.radians(175))
        for k, fl in enumerate(fx["flak"][:3]):
            ph = (u * 3.5 + k * 0.33) % 1.0
            src = (-140 + k * 140, aegis.location.y + 80, aegis.location.z)
            dst = (0, 580, -10)
            set_beam(fl, vlerp(src, dst, max(0.0, ph - 0.18)), vlerp(src, dst, ph), radius=1.8, visible=True)
        aim(cams[4], (aegis.location.x + 95, aegis.location.y - 270, aegis.location.z + 65), (0, 420, 0))

    elif cut == 5:
        # C06: Counter-Fire Over the Saucer — iconic beam + 3 glowing photonic torpedoes
        aegis.location = (-100, -210, -20)
        aegis.rotation_euler = (math.radians(5), math.radians(-6), math.radians(-30))
        obs.location = (240, 420, 55)
        obs.rotation_euler = (math.radians(-4), math.radians(6), math.radians(142))
        beam_src = (-68, -110, -2)
        beam_dst = (205, 345, 58)
        set_beam(fx["amber"][0], beam_src, beam_dst, radius=2.8, visible=True)
        fx["spark"].hide_render = False
        fx["spark"].location = beam_dst
        fx["spark"].scale = (14, 14, 14)
        for ti in range(3):
            tp = max(0.0, min(1.0, (u * 1.15 - ti * 0.18)))
            tpos = vlerp((-65, -105, -8), (200, 340, 48 + ti * 14), tp)
            fx["torps"][ti].hide_render = False
            fx["torps"][ti].location = tpos
            fx["torps"][ti].scale = (8.5, 8.5, 8.5)
            set_beam(fx["tails"][ti], vlerp((-65, -105, -8), tpos, 0.72), tpos, radius=3.2, visible=(tp > 0.05))
        aim(cams[5], vlerp((-155, -245, 52), (-145, -235, 58), s), (165, 290, 42))

    elif cut == 6:
        # C07: Turret Detonation Close-Up — OBSIDIAN deck & turrets stay crisp around localized fireballs
        obs.location = (0, 0, 0)
        obs.rotation_euler = (0, 0, 0)
        fb_locs = [(-45, 90, 48), (50, 15, 56), (-15, -70, 62)]
        for k, fb in enumerate(fx["fireballs"]):
            fb.hide_render = False
            fb.location = fb_locs[k]
            fs = 24.0 + 26.0 * smoothstep(min(1.0, u * 1.2 - k * 0.12))
            fb.scale = (fs, fs, fs)
        for i, d in enumerate(fx["debris"]):
            d.hide_render = False
            d.location = (-30 + i * 16, 75 - i * 24 + u * 20, 52 + u * (38 + i * 5))
            d.rotation_euler = (u * 5.0 + i, u * 4.0, u * 3.0)
        aim(cams[6], vlerp((-265, 230, 130), (-240, -140, 118), s), (10, 10, 28))

    elif cut == 7:
        # C08: Final Precision Strike — twin converging amber beams
        aegis.location = (-280, -140, 55)
        aegis.rotation_euler = (math.radians(-6), math.radians(-10), math.radians(-58))
        v1.location = (-300, -40, -90)
        v1.rotation_euler = (math.radians(8), math.radians(-8), math.radians(-65))
        obs.location = (230, 220, 10)
        obs.rotation_euler = (math.radians(4), math.radians(8), math.radians(146))
        hit = (195, 185, 18)
        set_beam(fx["amber"][0], (-170, -70, 52), hit, radius=3.0, visible=True)
        set_beam(fx["amber"][1], (-245, -15, -88), hit, radius=2.2, visible=True)
        fx["fireballs"][0].hide_render = False
        fx["fireballs"][0].location = hit
        fs = 28.0 + 36.0 * u
        fx["fireballs"][0].scale = (fs, fs, fs)
        aim(cams[7], vlerp((-85, -490, 65), (45, -460, 78), s), (90, 120, 15))

    elif cut == 8:
        # C09: Catastrophic Hull Breach — OBSIDIAN mid-left exploding with shockwave, AEGIS banks foreground-right
        obs.location = (-140, 320, 30)
        obs.rotation_euler = (math.radians(6 * u), math.radians(14 * u), math.radians(148))
        aegis.location = vlerp((210, -120, -10), (340, -240, 45), s)
        aegis.rotation_euler = (math.radians(12), math.radians(28), math.radians(-24))
        for k, fb in enumerate(fx["fireballs"]):
            fb.hide_render = False
            fb.location = (-140 + (k - 1) * 45, 320 + (k - 1) * 28, 30 + k * 14)
            fs = 55.0 + 125.0 * smoothstep(u)
            fb.scale = (fs, fs, fs)
        fx["shockwave"].hide_render = False
        fx["shockwave"].location = (-140, 320, 32)
        fx["shockwave"].rotation_euler = (math.radians(18), math.radians(-12), 0.0)
        sw = 90.0 + 380.0 * u
        fx["shockwave"].scale = (sw, sw, 1.0)
        for i, d in enumerate(fx["debris"]):
            d.hide_render = False
            ang = i * 0.9
            d.location = (-140 + math.cos(ang) * (50 + 210 * u), 320 + math.sin(ang) * (50 + 210 * u), 30 + ((i % 3) - 1) * 90 * u)
            d.rotation_euler = (u * 7.0 + i, u * 5.0, u * 6.0)
        aim(cams[8], vlerp((180, -490, 20), (240, -560, 45), s), (-10, 180, 25))

    else:
        # C10: Victory Pull-Back — AEGIS + VALKYRIE formation over Earth dawn limb
        obs.location = (620, 760, -80)
        obs.rotation_euler = (math.radians(14), math.radians(22), math.radians(120))
        aegis.location = vlerp((-140, -140, 45), (-40, 120, 95), s)
        aegis.rotation_euler = (math.radians(6), math.radians(-8), math.radians(-24))
        v1.location = vlerp((-300, -210, 75), (-200, 50, 125), s)
        v1.rotation_euler = aegis.rotation_euler
        v2.location = vlerp((40, -250, 10), (140, 10, 60), s)
        v2.rotation_euler = aegis.rotation_euler
        for i, d in enumerate(fx["debris"]):
            d.hide_render = False
            d.location = (460 + i * 38, 560 - i * 28, -40 + i * 16)
            d.rotation_euler = (u * 1.4 + i, u * 1.1, u * 0.9)
        aim(cams[9], vlerp((-340, -540, 115), (-440, -680, 165), s), (-20, 160, 55))

    return cut


def main():
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)
    aegis_blend, obsidian_blend, hex_mask_png = ensure_hero_assets(args.out)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    setup_cycles_fast_gpu(sc, args.width, args.height, args.samples)
    setup_fast_starfield_world(sc)

    # Key Sun + Cool Earth Bounce Fill
    sun = bpy.data.lights.new("KeySun", type="SUN")
    sun.energy = 5.4
    sun.angle = math.radians(0.8)
    sun.color = (1.0, 0.96, 0.90)
    sobj = bpy.data.objects.new("KeySun", sun)
    sobj.rotation_euler = (math.radians(54), math.radians(-20), math.radians(36))
    sc.collection.objects.link(sobj)

    fill = bpy.data.lights.new("EarthFill", type="SUN")
    fill.energy = 0.95
    fill.angle = math.radians(20.0)
    fill.color = (0.34, 0.66, 1.0)
    fobj = bpy.data.objects.new("EarthFill", fill)
    fobj.rotation_euler = (math.radians(-62), math.radians(14), math.radians(-128))
    sc.collection.objects.link(fobj)

    build_photoreal_planet()

    _, aegis = append_ship(aegis_blend, "AEGIS_ROOT", "AEGIS_CENTER")
    _, obs = append_ship(obsidian_blend, "OBSIDIAN_ROOT", "OBSIDIAN_CENTER")
    shield, shield_val = build_hex_shield(aegis, hex_mask_png)

    valk_hull = make_hull_mat("ValkHull", (0.72, 0.75, 0.80), 0.70, 0.30)
    valk_dark = make_hull_mat("ValkDark", (0.24, 0.27, 0.32), 0.78, 0.36)
    viper_hull = make_hull_mat("ViperHull", (0.22, 0.25, 0.29), 0.80, 0.34)
    cyan_mat = make_emissive_mat("CyanEmit", (0.18, 0.74, 1.0), 12.0)
    amber_mat = make_emissive_mat("AmberEmit", (1.0, 0.56, 0.12), 18.0)
    crimson_mat = make_emissive_mat("CrimsonEmit", (1.0, 0.10, 0.14), 16.0)
    flak_mat = make_emissive_mat("FlakEmit", (0.30, 0.94, 1.0), 18.0)
    spark_mat = make_emissive_mat("SparkEmit", (1.0, 0.82, 0.42), 26.0)
    fb_mat = make_fireball_mat()
    sw_mat = make_shockwave_mat()

    valk1 = build_valkyrie("VALKYRIE-1", valk_hull, valk_dark, cyan_mat, amber_mat)
    valk2 = build_valkyrie("VALKYRIE-2", valk_hull, valk_dark, cyan_mat, amber_mat)
    vipers = [build_viper(f"VIPER-{i + 1}", viper_hull, crimson_mat) for i in range(6)]

    rng = random.Random(42)
    debris = [
        add_prim(
            "CUBE", f"Debris_{i}",
            scale=(rng.uniform(4.0, 11.0), rng.uniform(3.0, 8.0), rng.uniform(2.0, 5.5)),
            mat=valk_dark if i % 2 == 0 else amber_mat, bevel=0.35,
        )
        for i in range(8)
    ]

    fx = {
        "amber": [add_prim("CYLINDER", f"AmberBeam_{i}", mat=amber_mat) for i in range(2)],
        "crimson": [add_prim("CYLINDER", f"CrimsonBeam_{i}", mat=crimson_mat) for i in range(2)],
        "flak": [add_prim("CYLINDER", f"CyanFlak_{i}", mat=flak_mat) for i in range(4)],
        "torps": [add_prim("SPHERE", f"Torp_{i}", mat=spark_mat) for i in range(3)],
        "tails": [add_prim("CYLINDER", f"Tail_{i}", mat=amber_mat) for i in range(3)],
        "spark": add_prim("SPHERE", "ImpactSpark", mat=spark_mat),
        "fireballs": [add_prim("SPHERE", f"Fireball_{i}", mat=fb_mat) for i in range(3)],
        "shockwave": add_prim("PLANE", "ShockwaveRing", mat=sw_mat),
        "debris": debris,
        "shield_val": shield_val,
    }
    fx["shockwave"].visible_shadow = False

    lenses = [34, 30, 36, 46, 32, 38, 36, 38, 30, 32]
    cams = []
    for i in range(10):
        cd = bpy.data.cameras.new(f"Cam_C{i + 1:02d}")
        cd.lens = lenses[i]
        cd.clip_start = 1.0
        cd.clip_end = 25000.0
        co = bpy.data.objects.new(f"Cam_C{i + 1:02d}", cd)
        sc.collection.objects.link(co)
        cams.append(co)

    actors = {"AEGIS": aegis, "SHIELD": shield, "VALK1": valk1, "VALK2": valk2, "OBSIDIAN": obs, "VIPERS": vipers}

    if args.preview:
        render_list = [(c * CUT_LEN + 72, f"preview_C{c + 1:02d}.png") for c in range(10)]
    else:
        render_list = [(f, f"f{f - 1:04d}.png") for f in range(args.f_start, args.f_end + 1)]

    done = 0
    for f1b, fname in render_list:
        out_path = os.path.join(args.out, fname)
        if os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
            continue
        t0 = time.time()
        cut = update_frame(f1b, actors, cams, fx)
        sc.camera = cams[cut]
        sc.frame_set(f1b)
        sc.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        done += 1
        print(f"RENDER_OK {fname} {time.time() - t0:.2f}s", flush=True)

    print(f"ALL_DONE {done}", flush=True)


if __name__ == "__main__":
    main()
