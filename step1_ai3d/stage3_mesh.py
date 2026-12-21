"""Stage 3: Pluggable Image-to-3D provider adapter layer (Colab-primary).

Providers:
  - hunyuan3d_colab : Direct Python execution on Colab GPU (CUDA) with HF cache reuse (no ComfyUI required)
  - tripo           : Tripo 3D OpenAPI v2 (`harness.keys("tripo")` or TRIPO_API_KEY)
  - varco3d         : VARCO 3D REST API (`harness.keys("varco")` or VARCO_API_KEY + VARCO_API_BASE_URL)
  - hunyuan3d_comfy : Optional local/remote ComfyUI workflow adapter
  - mock            : Zero-API-key pure-Python GLB test provider
"""

from __future__ import annotations

import abc
import argparse
import json
import mimetypes
import os
import sys
import time
import urllib.request
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _SCRIPT_DIR.parents[0]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def _resolve_key(name: str, env_var: str) -> str:
    try:
        from harness import keys

        v = keys.get(name)
        if v:
            return str(v).strip()
    except Exception:
        pass
    return os.environ.get(env_var, "").strip()


def _http_json(url: str, data: dict | None = None, headers: dict | None = None, timeout: int = 120) -> dict:
    hdrs = dict(headers or {})
    body = None
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=body, headers=hdrs, method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _http_download(url: str, dst: Path, timeout: int = 180) -> None:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(r.read())


def _http_upload_multipart(url: str, field_name: str, file_path: Path, extra_fields: dict | None = None, headers: dict | None = None, timeout: int = 120) -> dict:
    boundary = uuid.uuid4().hex
    ctype = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    chunks: list[bytes] = []
    for k, v in (extra_fields or {}).items():
        chunks.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8"))
    chunks.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field_name}\"; filename=\"{file_path.name}\"\r\n"
        f"Content-Type: {ctype}\r\n\r\n".encode("utf-8")
    )
    chunks.append(file_path.read_bytes())
    chunks.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(chunks)
    hdrs = dict(headers or {})
    hdrs["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    req = urllib.request.Request(url, data=body, headers=hdrs, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def resolve_hf_cache_dir() -> str:
    env_cache = os.environ.get("SFCP_HF_CACHE", "").strip()
    if env_cache:
        return env_cache
    drive_cache = Path("/content/drive/MyDrive/sfcp_colab/_cache/hf")
    if Path("/content/drive/MyDrive").is_dir():
        drive_cache.mkdir(parents=True, exist_ok=True)
        return str(drive_cache)
    local_cache = Path("/content/w/cache/hf")
    local_cache.mkdir(parents=True, exist_ok=True)
    return str(local_cache)


@dataclass
class ProviderResult:
    provider: str
    output_glb: Path
    elapsed_sec: float
    mode: str
    task_id: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": "03_image_to_3d",
            "provider": self.provider,
            "mode": self.mode,
            "outputGlb": str(self.output_glb),
            "fileSizeBytes": self.output_glb.stat().st_size if self.output_glb.is_file() else 0,
            "taskId": self.task_id,
            "elapsedSec": round(self.elapsed_sec, 3),
            "extra": self.extra,
        }


class Base3DProvider(abc.ABC):
    name: str = ""

    @abc.abstractmethod
    def is_configured(self) -> bool:
        pass

    @abc.abstractmethod
    def generate(
        self,
        image_path: Path,
        output_glb: Path,
        spec: dict,
        work_dir: Path,
        blockout_blend: Path | None = None,
        blender_bin: Path | None = None,
    ) -> ProviderResult:
        pass


class Hunyuan3DColabProvider(Base3DProvider):
    """Direct Python Hunyuan3D-2 runner intended for Google Colab GPU (L4/A100)."""

    name = "hunyuan3d_colab"

    def is_configured(self) -> bool:
        try:
            import torch  # type: ignore

            return bool(torch.cuda.is_available())
        except Exception:
            return False

    def generate(
        self,
        image_path: Path,
        output_glb: Path,
        spec: dict,
        work_dir: Path,
        blockout_blend: Path | None = None,
        blender_bin: Path | None = None,
    ) -> ProviderResult:
        if os.environ.get("SFCP_NO_LOCAL_COMPUTE", "").strip().lower() in ("1", "true", "yes", "on"):
            raise RuntimeError(
                "hunyuan3d_colab refused to execute locally (SFCP_NO_LOCAL_COMPUTE=1); "
                "dispatch via ColabExecutor (`ai3d_colab_submit`)."
            )
        try:
            import torch  # type: ignore
        except ImportError as e:
            raise RuntimeError(
                "hunyuan3d_colab requires PyTorch with CUDA on Colab GPU. "
                "Do not run locally; dispatch via ColabExecutor (`ai3d_colab_submit`)."
            ) from e
        if not torch.cuda.is_available():
            raise RuntimeError(
                "hunyuan3d_colab requires a CUDA GPU (Colab L4/A100). "
                "Local zero-compute mode refuses CPU fallback."
            )

        t0 = time.perf_counter()
        cache_dir = resolve_hf_cache_dir()
        os.environ.setdefault("HF_HOME", cache_dir)
        mesh_cfg = spec.get("mesh", {})
        shape_model = mesh_cfg.get("shapeModel") or os.environ.get("SFCP_HY3D_SHAPE_MODEL") or "tencent/Hunyuan3D-2mini"
        paint_model = mesh_cfg.get("paintModel") or os.environ.get("SFCP_HY3D_PAINT_MODEL") or "tencent/Hunyuan3D-2"
        enable_texture = bool(mesh_cfg.get("enableTexture", True))

        from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline  # type: ignore

        pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(shape_model, subfolder="hunyuan3d-dit-v2-mini")
        mesh = pipe(image=str(image_path))[0]

        textured = False
        if enable_texture:
            try:
                from hy3dgen.texgen import Hunyuan3DPaintPipeline  # type: ignore

                paint = Hunyuan3DPaintPipeline.from_pretrained(paint_model)
                mesh = paint(mesh, image=str(image_path))
                textured = True
            except Exception:
                textured = False

        output_glb.parent.mkdir(parents=True, exist_ok=True)
        mesh.export(str(output_glb))
        return ProviderResult(
            provider=self.name,
            output_glb=output_glb,
            elapsed_sec=time.perf_counter() - t0,
            mode="colab_cuda_live",
            extra={
                "shapeModel": shape_model,
                "paintModel": paint_model if textured else None,
                "textured": textured,
                "hfCache": cache_dir,
            },
        )


class Varco3DProvider(Base3DProvider):
    name = "varco3d"

    def __init__(self, poll_interval_sec: float = 5.0, timeout_sec: float = 600.0):
        self.api_key = _resolve_key("varco", "VARCO_API_KEY")
        self.base_url = os.environ.get("VARCO_API_BASE_URL", "").strip().rstrip("/")
        self.poll_interval_sec = poll_interval_sec
        self.timeout_sec = timeout_sec

    def is_configured(self) -> bool:
        return bool(self.api_key and self.base_url)

    def generate(self, image_path: Path, output_glb: Path, spec: dict, work_dir: Path, blockout_blend=None, blender_bin=None) -> ProviderResult:
        if not self.is_configured():
            raise EnvironmentError("VARCO 3D requires VARCO_API_KEY and VARCO_API_BASE_URL.")
        t0 = time.perf_counter()
        headers = {"Authorization": f"Bearer {self.api_key}"}
        submit_data = _http_upload_multipart(
            f"{self.base_url}/image-to-3d", "image", image_path, {"format": "glb"}, headers=headers, timeout=120
        )
        task_id = submit_data.get("task_id") or submit_data.get("id")
        if not task_id:
            raise RuntimeError(f"VARCO 3D submit response missing task_id: {submit_data}")

        deadline = time.monotonic() + self.timeout_sec
        model_url = None
        while time.monotonic() < deadline:
            sdata = _http_json(f"{self.base_url}/tasks/{task_id}", headers=headers, timeout=60)
            state = str(sdata.get("status", "")).lower()
            if state in ("completed", "succeeded", "success", "done"):
                model_url = sdata.get("model_url") or (sdata.get("output") or {}).get("glb_url")
                break
            if state in ("failed", "error", "cancelled"):
                raise RuntimeError(f"VARCO 3D task {task_id} failed: {sdata}")
            time.sleep(self.poll_interval_sec)
        if not model_url:
            raise TimeoutError(f"VARCO 3D task {task_id} timed out.")
        _http_download(model_url, output_glb)
        return ProviderResult(self.name, output_glb, time.perf_counter() - t0, "api_live", str(task_id), {"baseUrl": self.base_url})


class Tripo3DProvider(Base3DProvider):
    name = "tripo"

    def __init__(self, poll_interval_sec: float = 5.0, timeout_sec: float = 600.0):
        self.api_key = _resolve_key("tripo", "TRIPO_API_KEY")
        self.base_url = os.environ.get("TRIPO_API_BASE_URL", "https://api.tripo3d.ai/v2/openapi").strip().rstrip("/")
        self.poll_interval_sec = poll_interval_sec
        self.timeout_sec = timeout_sec

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate(self, image_path: Path, output_glb: Path, spec: dict, work_dir: Path, blockout_blend=None, blender_bin=None) -> ProviderResult:
        if not self.is_configured():
            raise EnvironmentError("Tripo 3D requires TRIPO_API_KEY.")
        t0 = time.perf_counter()
        headers = {"Authorization": f"Bearer {self.api_key}"}
        up = _http_upload_multipart(f"{self.base_url}/upload", "file", image_path, headers=headers, timeout=120)
        image_token = up["data"]["image_token"]
        task_resp = _http_json(
            f"{self.base_url}/task",
            data={"type": "image_to_model", "file": {"type": "png", "file_token": image_token}},
            headers=headers,
            timeout=60,
        )
        task_id = task_resp["data"]["task_id"]
        deadline = time.monotonic() + self.timeout_sec
        model_url = None
        while time.monotonic() < deadline:
            data = _http_json(f"{self.base_url}/task/{task_id}", headers=headers, timeout=60).get("data", {})
            status = str(data.get("status", "")).lower()
            if status == "success":
                output = data.get("output", {})
                model_url = output.get("pbr_model") or output.get("model")
                break
            if status in ("failed", "cancelled", "banned", "expired"):
                raise RuntimeError(f"Tripo 3D task {task_id} failed: {status}")
            time.sleep(self.poll_interval_sec)
        if not model_url:
            raise TimeoutError(f"Tripo 3D task {task_id} timed out.")
        _http_download(model_url, output_glb)
        return ProviderResult(self.name, output_glb, time.perf_counter() - t0, "api_live", str(task_id), {"baseUrl": self.base_url})


class Hunyuan3DComfyProvider(Base3DProvider):
    name = "hunyuan3d_comfy"

    def __init__(self, poll_interval_sec: float = 4.0, timeout_sec: float = 900.0):
        self.base_url = os.environ.get("COMFYUI_BASE_URL", "http://127.0.0.1:8188").strip().rstrip("/")
        self.workflow_path = os.environ.get("HUNYUAN3D_COMFY_WORKFLOW", "").strip()
        self.poll_interval_sec = poll_interval_sec
        self.timeout_sec = timeout_sec

    def is_configured(self) -> bool:
        return bool(self.base_url and self.workflow_path and Path(self.workflow_path).is_file())

    def generate(self, image_path: Path, output_glb: Path, spec: dict, work_dir: Path, blockout_blend=None, blender_bin=None) -> ProviderResult:
        if not self.is_configured():
            raise EnvironmentError("hunyuan3d_comfy requires COMFYUI_BASE_URL and HUNYUAN3D_COMFY_WORKFLOW.")
        t0 = time.perf_counter()
        up = _http_upload_multipart(f"{self.base_url}/upload/image", "image", image_path, {"overwrite": "true"}, timeout=60)
        uploaded_name = up["name"]
        wf = json.loads(Path(self.workflow_path).read_text(encoding="utf-8"))
        injected = False
        for node in wf.values():
            if isinstance(node, dict) and node.get("class_type") == "LoadImage":
                node.setdefault("inputs", {})["image"] = uploaded_name
                injected = True
        if not injected:
            raise RuntimeError("No LoadImage node found in HUNYUAN3D_COMFY_WORKFLOW JSON.")
        pr = _http_json(f"{self.base_url}/prompt", data={"prompt": wf, "client_id": str(uuid.uuid4())}, timeout=60)
        prompt_id = pr["prompt_id"]
        deadline = time.monotonic() + self.timeout_sec
        found_file = None
        while time.monotonic() < deadline:
            entry = _http_json(f"{self.base_url}/history/{prompt_id}", timeout=30).get(prompt_id)
            if entry:
                for node_out in entry.get("outputs", {}).values():
                    for vals in (node_out.values() if isinstance(node_out, dict) else []):
                        if isinstance(vals, list):
                            for item in vals:
                                if isinstance(item, dict) and str(item.get("filename", "")).lower().endswith((".glb", ".gltf", ".obj")):
                                    found_file = item
                                    break
                if found_file:
                    break
            time.sleep(self.poll_interval_sec)
        if not found_file:
            raise TimeoutError(f"ComfyUI prompt {prompt_id} timed out.")
        view_url = (
            f"{self.base_url}/view?filename={found_file['filename']}"
            f"&subfolder={found_file.get('subfolder', '')}&type={found_file.get('type', 'output')}"
        )
        _http_download(view_url, output_glb)
        return ProviderResult(self.name, output_glb, time.perf_counter() - t0, "comfyui_live", prompt_id, {"sourceFilename": found_file["filename"]})


class Mock3DProvider(Base3DProvider):
    """Zero-API-key test provider emitting a valid glTF 2.0 binary cube/turret proxy."""

    name = "mock"

    def is_configured(self) -> bool:
        return True

    def generate(self, image_path: Path, output_glb: Path, spec: dict, work_dir: Path, blockout_blend=None, blender_bin=None) -> ProviderResult:
        from step1_ai3d.common import write_minimal_glb

        t0 = time.perf_counter()
        verts = [
            (-0.6, -0.6, 0.0), (0.6, -0.6, 0.0), (0.6, 0.6, 0.0), (-0.6, 0.6, 0.0),
            (-0.45, -0.45, 0.9), (0.45, -0.45, 0.9), (0.45, 0.45, 0.9), (-0.45, 0.45, 0.9),
        ]
        faces = [
            (0, 3, 2, 1), (4, 5, 6, 7),
            (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
        ]
        write_minimal_glb(output_glb, verts, faces, name=f"{spec.get('jobId', 'ai3d')}_mock")
        return ProviderResult(self.name, output_glb, time.perf_counter() - t0, "mock_pure_python")


PROVIDERS: dict[str, type[Base3DProvider]] = {
    "hunyuan3d_colab": Hunyuan3DColabProvider,
    "tripo": Tripo3DProvider,
    "varco3d": Varco3DProvider,
    "hunyuan3d_comfy": Hunyuan3DComfyProvider,
    "mock": Mock3DProvider,
}


def get_provider(name: str) -> Base3DProvider:
    key = name.strip().lower()
    if key not in PROVIDERS:
        raise ValueError(f"Unknown 3D provider '{name}'. Expected one of {sorted(PROVIDERS)}.")
    return PROVIDERS[key]()


def run_stage3(
    image_path: Path,
    spec_path: Path,
    out_dir: Path,
    provider_name: str | None = None,
    blockout_blend: Path | None = None,
    blender_bin: Path | None = None,
) -> dict:
    from step1_ai3d.common import load_and_validate_spec, write_json

    if not image_path.is_file():
        raise FileNotFoundError(f"Stage 3 input image not found: {image_path}")
    spec = load_and_validate_spec(spec_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    pname = (provider_name or spec["provider3d"]).strip().lower()
    provider = get_provider(pname)
    output_glb = out_dir / "03_generated_raw.glb"
    res = provider.generate(
        image_path=image_path,
        output_glb=output_glb,
        spec=spec,
        work_dir=out_dir,
        blockout_blend=blockout_blend,
        blender_bin=blender_bin,
    )
    meta = res.to_dict()
    write_json(out_dir / "03_image_to_3d_meta.json", meta)
    return meta


def main() -> int:
    from step1_ai3d.common import load_env_file

    load_env_file()
    parser = argparse.ArgumentParser(description="Stage 3: Image-to-3D adapter")
    parser.add_argument("--input", type=str, required=True)
    parser.add_argument("--spec", type=str, required=True)
    parser.add_argument("--out-dir", type=str, required=True)
    parser.add_argument("--provider", type=str, default=None)
    args = parser.parse_args()
    meta = run_stage3(Path(args.input), Path(args.spec), Path(args.out_dir), provider_name=args.provider)
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
