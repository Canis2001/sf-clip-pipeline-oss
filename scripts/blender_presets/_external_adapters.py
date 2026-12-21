"""Pluggable local adapter layer replacing paid external 3D/AI/cloth/audio APIs."""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from typing import Any

import bpy


class BaseMeshGeneratorAdapter(ABC):
    """Adapter interface for external AI 3D mesh generators (e.g., Tripo3D, Meshy)."""

    adapter_name: str = "base"

    @abstractmethod
    def generate_mesh(self, prompt: str, **kwargs: Any) -> bpy.types.Object:
        raise NotImplementedError


class LocalProceduralMeshAdapter(BaseMeshGeneratorAdapter):
    """Free local fallback: multi-part procedural hero mesh with Remesh/Decimate/WeightedNormal."""

    adapter_name = "local_procedural_mesh"

    def generate_mesh(
        self,
        prompt: str = "original geometric relic",
        location: tuple[float, float, float] = (0.0, 0.0, 1.15),
        voxel_size: float = 0.045,
        decimate_ratio: float = 0.52,
        seed_scale: float = 1.0,
        **kwargs: Any,
    ) -> bpy.types.Object:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.62 * seed_scale, location=location)
        core = bpy.context.active_object
        core.name = "GeneratedHeroCore"

        parts = [core]
        for idx in range(6):
            angle = idx * (math.tau / 6.0)
            px = location[0] + math.cos(angle) * 0.55 * seed_scale
            py = location[1] + math.sin(angle) * 0.55 * seed_scale
            pz = location[2] + (0.18 if idx % 2 == 0 else -0.18) * seed_scale
            bpy.ops.mesh.primitive_cube_add(size=0.38 * seed_scale, location=(px, py, pz))
            fin = bpy.context.active_object
            fin.rotation_euler = (0.35 * (idx % 3), 0.25, angle)
            fin.scale = (0.65, 1.1, 1.65)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            parts.append(fin)

        bpy.ops.object.select_all(action="DESELECT")
        for obj in parts:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = core
        bpy.ops.object.join()

        remesh = core.modifiers.new("VoxelRemesh", "REMESH")
        remesh.mode = "VOXEL"
        remesh.voxel_size = voxel_size
        remesh.use_smooth_shade = True

        decimate = core.modifiers.new("DecimateLOD", "DECIMATE")
        decimate.decimate_type = "COLLAPSE"
        decimate.ratio = decimate_ratio

        wn = core.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
        wn.keep_sharp = True

        core["adapter_source"] = self.adapter_name
        core["adapter_prompt"] = prompt
        return core


class BaseLookdevAdapter(ABC):
    """Adapter interface for external diffusion/compositing lookdev (e.g., ComfyUI, V2V)."""

    adapter_name: str = "base"

    @abstractmethod
    def apply_lookdev(self, scene: bpy.types.Scene, **kwargs: Any) -> dict[str, Any]:
        raise NotImplementedError


class LocalCompositorLookdevAdapter(BaseLookdevAdapter):
    """Free local fallback: Blender compositor bloom + color balance lookdev."""

    adapter_name = "local_compositor_lookdev"

    def apply_lookdev(
        self,
        scene: bpy.types.Scene,
        threshold: float = 0.85,
        strength: float = 0.35,
        exposure: float = 0.05,
        **kwargs: Any,
    ) -> dict[str, Any]:
        scene.view_settings.exposure = exposure
        try:
            scene.use_nodes = True
            ng = getattr(scene, "compositing_node_group", None)
            if ng is None:
                ng = bpy.data.node_groups.new("LookdevCompositor", "CompositorNodeTree")
                scene.compositing_node_group = ng
            ng.nodes.clear()
            rl = ng.nodes.new("CompositorNodeRLayers")
            glare = ng.nodes.new("CompositorNodeGlare")
            out = ng.nodes.new("NodeGroupOutput")
            if not any(s.name == "Image" and s.in_out == "INPUT" for s in ng.interface.items_tree):
                ng.interface.new_socket("Image", in_out="INPUT", socket_type="NodeSocketColor")
            if not any(s.name == "Image" and s.in_out == "OUTPUT" for s in ng.interface.items_tree):
                ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            if "Type" in glare.inputs:
                glare.inputs["Type"].default_value = "Bloom"
            if "Threshold" in glare.inputs:
                glare.inputs["Threshold"].default_value = threshold
            if "Strength" in glare.inputs:
                glare.inputs["Strength"].default_value = strength
            ng.links.new(rl.outputs["Image"], glare.inputs["Image"])
            ng.links.new(glare.outputs["Image"], out.inputs[0])
        except Exception as exc:
            print("LOOKDEV_ADAPTER_WARN:", repr(exc))
        return {"adapter": self.adapter_name, "exposure": exposure, "bloom_strength": strength}


class BaseClothSimAdapter(ABC):
    """Adapter interface for external garment sim tools (e.g., Marvelous Designer)."""

    adapter_name: str = "base"

    @abstractmethod
    def create_draped_cloth(self, **kwargs: Any) -> bpy.types.Object:
        raise NotImplementedError


class LocalBlenderClothAdapter(BaseClothSimAdapter):
    """Free local fallback: native Blender Cloth simulation with pin group."""

    adapter_name = "local_blender_cloth"

    def create_draped_cloth(
        self,
        size: float = 2.6,
        subdivisions: int = 24,
        location: tuple[float, float, float] = (0.0, 0.0, 2.2),
        quality: int = 6,
        **kwargs: Any,
    ) -> bpy.types.Object:
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=subdivisions, y_subdivisions=subdivisions, size=size, location=location)
        cloth = bpy.context.active_object
        cloth.name = "DrapedCloth"
        vg = cloth.vertex_groups.new(name="PinTop")
        top_indices = [v.index for v in cloth.data.vertices if abs(v.co.x) > size * 0.42 and abs(v.co.y) > size * 0.42]
        if top_indices:
            vg.add(top_indices, 1.0, "REPLACE")
        mod = cloth.modifiers.new("ClothSim", "CLOTH")
        mod.settings.quality = quality
        mod.settings.vertex_group_mass = "PinTop"
        mod.collision_settings.use_collision = True
        sub = cloth.modifiers.new("Subsurf", "SUBSURF")
        sub.levels = 1
        sub.render_levels = 1
        cloth["adapter_source"] = self.adapter_name
        return cloth


class BaseAudioAdapter(ABC):
    """Adapter interface for external SFX/BGM APIs."""

    adapter_name: str = "base"

    @abstractmethod
    def build_audio_manifest(self, **kwargs: Any) -> dict[str, Any]:
        raise NotImplementedError


class LocalSilentMetaAdapter(BaseAudioAdapter):
    """Free local fallback: records intended audio cue metadata without paid API calls."""

    adapter_name = "local_silent_meta"

    def build_audio_manifest(self, cues: list[str] | None = None, **kwargs: Any) -> dict[str, Any]:
        return {"adapter": self.adapter_name, "enabled": False, "cues": cues or []}


def get_default_adapters() -> dict[str, Any]:
    return {
        "mesh": LocalProceduralMeshAdapter(),
        "lookdev": LocalCompositorLookdevAdapter(),
        "cloth": LocalBlenderClothAdapter(),
        "audio": LocalSilentMetaAdapter(),
    }
