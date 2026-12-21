"""Shared utilities for the Colab-unified Blender + AI 3D pipeline.

Designed for zero hard third-party dependencies in CI (lazy-imports jsonschema/dotenv).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path
from typing import Iterable, Sequence

REPO_ROOT = Path(__file__).resolve().parents[1]
PIPELINE_DIR = Path(__file__).resolve().parent
DEFAULT_SCHEMA_PATH = PIPELINE_DIR / "spec_schema.json"

_VALID_PROVIDERS = {"hunyuan3d_colab", "tripo", "varco3d", "hunyuan3d_comfy", "mock"}
_VALID_TEXTURE_MODES = {"preserve_pbr", "remesh_bake", "clay_gunmetal"}
_VALID_RENDER_DEVICES = {"AUTO", "OPTIX", "CUDA", "CPU"}
_VALID_PRESETS = {
    "mecha_joint",
    "arch_pillar",
    "prop_crate",
    "starship_bridge",
    "starship_turret",
    "starship_nacelle",
    "custom_primitives",
}


def load_env_file(repo_root: Path | None = None) -> Path | None:
    """Load simple KEY=VALUE lines from .env if present (never overrides existing env)."""
    root = repo_root or REPO_ROOT
    env_path = root / ".env"
    if not env_path.is_file():
        return None
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv(dotenv_path=env_path, override=False)
        return env_path
    except ImportError:
        pass
    for raw in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v
    return env_path


def _version_sort_key(path: Path) -> tuple[int, ...]:
    nums = [int(x) for x in re.findall(r"\d+", path.parent.name)]
    return tuple(nums) if nums else (0,)


def find_blender_executable(explicit_path: str | None = None) -> Path | None:
    """Discover Blender executable: explicit -> BLENDER_EXECUTABLE -> PATH -> OS defaults."""
    candidates: list[Path] = []
    if explicit_path:
        p = Path(explicit_path).expanduser()
        return p.resolve() if p.is_file() else None

    env_bin = os.environ.get("BLENDER_EXECUTABLE", "").strip()
    if env_bin:
        p = Path(env_bin).expanduser()
        if p.is_file():
            return p.resolve()

    which_bin = shutil.which("blender")
    if which_bin:
        return Path(which_bin).resolve()

    if sys.platform == "win32":
        for base in (
            os.environ.get("ProgramFiles", r"C:\Program Files"),
            os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        ):
            bf = Path(base) / "Blender Foundation"
            if bf.is_dir():
                found = [d / "blender.exe" for d in bf.iterdir() if d.is_dir() and (d / "blender.exe").is_file()]
                found.sort(key=_version_sort_key, reverse=True)
                candidates.extend(found)
    elif sys.platform == "darwin":
        mac_bin = Path("/Applications/Blender.app/Contents/MacOS/Blender")
        if mac_bin.is_file():
            candidates.append(mac_bin)
    else:
        for linux_path in (
            Path("/content/w/blender/blender"),
            Path("/usr/bin/blender"),
            Path("/usr/local/bin/blender"),
            Path("/snap/bin/blender"),
        ):
            if linux_path.is_file():
                candidates.append(linux_path)

    return candidates[0].resolve() if candidates else None


def get_blender_version(blender_bin: Path) -> str:
    kwargs: dict = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    res = subprocess.run(
        [str(blender_bin), "--version"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        **kwargs,
    )
    first_line = (res.stdout or "").splitlines()
    return first_line[0].strip() if first_line else "unknown"


def run_blender_script(
    blender_bin: Path,
    script_path: Path,
    script_args: Sequence[str],
    timeout_sec: int = 300,
    factory_startup: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Execute a Python script inside headless Blender without opening a console window."""
    cmd = [str(blender_bin), "--background"]
    if factory_startup:
        cmd.append("--factory-startup")
    cmd.extend(["--python-exit-code", "1", "--python", str(script_path), "--"])
    cmd.extend(list(script_args))

    kwargs: dict = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_sec,
        **kwargs,
    )


def configure_cycles_device(scene, preference: str = "AUTO") -> str:
    """Configure Blender Cycles GPU device (OPTIX -> CUDA -> CPU) + OIDN denoising.

    Safe to call inside Blender Python; returns the active device string.
    """
    import bpy  # type: ignore

    pref = str(preference or "AUTO").strip().upper()
    scene.render.engine = "CYCLES"
    scene.cycles.use_adaptive_sampling = True
    try:
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except Exception:
        pass

    if pref == "CPU":
        scene.cycles.device = "CPU"
        return "CPU"

    order = [pref] if pref in ("OPTIX", "CUDA") else ["OPTIX", "CUDA"]
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in order:
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                usable = [d for d in prefs.devices if getattr(d, "type", "") == dev_type]
                if usable:
                    for d in prefs.devices:
                        d.use = getattr(d, "type", "") == dev_type
                    scene.cycles.device = "GPU"
                    return dev_type
            except Exception:
                continue
    except Exception:
        pass

    scene.cycles.device = "CPU"
    return "CPU"


def _validate_fallback(spec: dict) -> None:
    if not isinstance(spec, dict):
        raise ValueError("AI3D spec must be a JSON object.")
    for key in ("jobId", "promptDetail", "blockoutPreset", "provider3d", "remeshVoxelSize", "cameraAngles"):
        if key not in spec:
            raise ValueError(f"Missing required field '{key}' in AI3D spec.")
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", str(spec["jobId"])):
        raise ValueError(f"Invalid jobId '{spec['jobId']}'.")
    if spec["provider3d"] not in _VALID_PROVIDERS:
        raise ValueError(f"Unsupported provider3d '{spec['provider3d']}'. Expected one of {sorted(_VALID_PROVIDERS)}.")
    preset = spec["blockoutPreset"].get("presetName") if isinstance(spec["blockoutPreset"], dict) else None
    if preset not in _VALID_PRESETS:
        raise ValueError(f"Unsupported blockoutPreset.presetName '{preset}'.")
    tmode = (spec.get("remesh") or {}).get("textureMode", "preserve_pbr")
    if tmode not in _VALID_TEXTURE_MODES:
        raise ValueError(f"Unsupported remesh.textureMode '{tmode}'.")
    rdev = spec.get("renderDevice", "AUTO")
    if rdev not in _VALID_RENDER_DEVICES:
        raise ValueError(f"Unsupported renderDevice '{rdev}'.")


def load_and_validate_spec(spec_path: Path, schema_path: Path | None = None) -> dict:
    s_path = schema_path or DEFAULT_SCHEMA_PATH
    with spec_path.open("r", encoding="utf-8") as f:
        spec = json.load(f)
    try:
        from jsonschema import validate  # type: ignore

        with s_path.open("r", encoding="utf-8") as f:
            schema = json.load(f)
        validate(instance=spec, schema=schema)
    except ImportError:
        _validate_fallback(spec)
    return spec


def write_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return path


def read_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def resolve_resolution(spec: dict) -> tuple[int, int]:
    res = spec.get("resolution", [1024, 1024])
    return int(res[0]), int(res[1])


def write_solid_png(path: Path, width: int = 256, height: int = 256, rgb: tuple[int, int, int] = (54, 64, 78)) -> Path:
    """Zero-dependency pure-stdlib PNG writer for CI/dry-run placeholders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    r, g, b = int(rgb[0]) & 0xFF, int(rgb[1]) & 0xFF, int(rgb[2]) & 0xFF
    row = b"\x00" + bytes([r, g, b]) * width
    raw = row * height
    compressed = zlib.compress(raw, level=6)

    def _chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    with path.open("wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(_chunk(b"IHDR", ihdr))
        f.write(_chunk(b"IDAT", compressed))
        f.write(_chunk(b"IEND", b""))
    return path


def write_minimal_glb(
    output_path: Path,
    vertices: Iterable[Sequence[float]],
    faces: Iterable[Sequence[int]],
    name: str = "AI3D_MockMesh",
) -> Path:
    """Write a valid pure-Python binary glTF 2.0 (.glb) file for mock/dry-run fallback."""
    verts = [tuple(float(c) for c in v) for v in vertices]
    tris: list[tuple[int, int, int]] = []
    for face in faces:
        if len(face) == 3:
            tris.append((int(face[0]), int(face[1]), int(face[2])))
        elif len(face) == 4:
            tris.append((int(face[0]), int(face[1]), int(face[2])))
            tris.append((int(face[0]), int(face[2]), int(face[3])))
    if not verts or not tris:
        raise ValueError("Cannot write GLB with empty vertices or faces.")

    pos_bytes = bytearray()
    min_xyz = [float("inf"), float("inf"), float("inf")]
    max_xyz = [float("-inf"), float("-inf"), float("-inf")]
    for vx, vy, vz in verts:
        pos_bytes.extend(struct.pack("<3f", vx, vy, vz))
        min_xyz = [min(min_xyz[0], vx), min(min_xyz[1], vy), min(min_xyz[2], vz)]
        max_xyz = [max(max_xyz[0], vx), max(max_xyz[1], vy), max(max_xyz[2], vz)]

    idx_bytes = bytearray()
    for i0, i1, i2 in tris:
        idx_bytes.extend(struct.pack("<3I", i0, i1, i2))

    pos_offset = 0
    pos_length = len(pos_bytes)
    idx_offset = pos_length
    idx_length = len(idx_bytes)
    bin_blob = bytes(pos_bytes) + bytes(idx_bytes)
    while len(bin_blob) % 4 != 0:
        bin_blob += b"\x00"

    gltf = {
        "asset": {"version": "2.0", "generator": "sfcp-step1-ai3d"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}],
        "meshes": [{"name": name, "primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "mode": 4}]}],
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": pos_offset, "byteLength": pos_length, "target": 34962},
            {"buffer": 0, "byteOffset": idx_offset, "byteLength": idx_length, "target": 34963},
        ],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": len(verts),
                "type": "VEC3",
                "min": min_xyz,
                "max": max_xyz,
            },
            {
                "bufferView": 1,
                "componentType": 5125,
                "count": len(tris) * 3,
                "type": "SCALAR",
            },
        ],
    }
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total_len))
        f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        f.write(json_bytes)
        f.write(struct.pack("<II", len(bin_blob), 0x004E4942))
        f.write(bin_blob)
    return output_path
