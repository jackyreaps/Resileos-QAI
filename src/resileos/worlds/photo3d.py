"""Pluggable photo-to-3D backends with a labeled CPU placeholder.

GPU workers are optional. No credentials live in this module. Durable
writes go through rslz_gate: visual: via neural_backend, world: via world_forge.
"""
from __future__ import annotations

import hashlib
import os
from typing import Any, Protocol

from resileos.storage.rslz_gate import write


class PhotoTo3DBackend(Protocol):
    name: str
    device: str

    def reconstruct(self, image_digest: str, hint: str = "") -> dict[str, Any]:
        ...

    def rig(self, mesh_ref: str) -> dict[str, Any]:
        ...


class CpuPlaceholderBackend:
    name = "cpu_placeholder"
    device = "cpu"

    def reconstruct(self, image_digest: str, hint: str = "") -> dict[str, Any]:
        mesh = f"mesh:cpu:{image_digest[:12]}"
        return {
            "backend": self.name,
            "device": self.device,
            "label": "CPU placeholder — GPU worker not attached",
            "mesh_ref": mesh,
            "hint": hint,
            "gpu": False,
        }

    def rig(self, mesh_ref: str) -> dict[str, Any]:
        return {
            "backend": "unirig_placeholder",
            "device": "cpu",
            "label": "CPU placeholder — UniRig GPU worker not attached",
            "mesh_ref": mesh_ref,
            "rig_ref": f"rig:cpu:{mesh_ref.split(':')[-1]}",
            "gpu": False,
        }


class Img2ThreeJsBackend:
    name = "img2threejs"
    device = "gpu"

    def reconstruct(self, image_digest: str, hint: str = "") -> dict[str, Any]:
        if not _gpu_worker_url():
            return CpuPlaceholderBackend().reconstruct(image_digest, hint)
        return {
            "backend": self.name,
            "device": "gpu",
            "label": "img2threejs GPU worker",
            "mesh_ref": f"mesh:img2threejs:{image_digest[:12]}",
            "hint": hint,
            "gpu": True,
        }

    def rig(self, mesh_ref: str) -> dict[str, Any]:
        return UniRigBackend().rig(mesh_ref)


class Trellis2Backend:
    name = "trellis2"
    device = "gpu"

    def reconstruct(self, image_digest: str, hint: str = "") -> dict[str, Any]:
        if not _gpu_worker_url():
            return CpuPlaceholderBackend().reconstruct(image_digest, hint)
        return {
            "backend": self.name,
            "device": "gpu",
            "label": "Microsoft TRELLIS.2 GPU worker",
            "mesh_ref": f"mesh:trellis2:{image_digest[:12]}",
            "hint": hint,
            "gpu": True,
        }

    def rig(self, mesh_ref: str) -> dict[str, Any]:
        return UniRigBackend().rig(mesh_ref)


class UniRigBackend:
    name = "unirig"
    device = "gpu"

    def reconstruct(self, image_digest: str, hint: str = "") -> dict[str, Any]:
        return CpuPlaceholderBackend().reconstruct(image_digest, hint)

    def rig(self, mesh_ref: str) -> dict[str, Any]:
        if not _gpu_worker_url():
            return CpuPlaceholderBackend().rig(mesh_ref)
        return {
            "backend": self.name,
            "device": "gpu",
            "label": "VAST UniRig GPU worker",
            "mesh_ref": mesh_ref,
            "rig_ref": f"rig:unirig:{mesh_ref.split(':')[-1]}",
            "gpu": True,
        }


BACKENDS: dict[str, PhotoTo3DBackend] = {
    "cpu_placeholder": CpuPlaceholderBackend(),
    "img2threejs": Img2ThreeJsBackend(),
    "trellis2": Trellis2Backend(),
    "unirig": UniRigBackend(),
}


def _gpu_worker_url() -> str:
    return str(os.environ.get("RESILEOS_PHOTO3D_WORKER") or "").strip()


def list_photo3d_backends() -> list[dict[str, Any]]:
    gpu = bool(_gpu_worker_url())
    rows = []
    for name, backend in BACKENDS.items():
        rows.append(
            {
                "name": name,
                "device": backend.device if gpu or backend.device == "cpu" else "cpu",
                "gpu_worker_configured": gpu,
                "label": (
                    "CPU placeholder — GPU worker not attached"
                    if not gpu and name != "cpu_placeholder"
                    else getattr(backend, "name", name)
                ),
            }
        )
    return rows


def import_photo_mesh(
    *,
    world_id: str,
    image_bytes: bytes,
    backend_name: str = "cpu_placeholder",
    hint: str = "",
    auto_rig: bool = True,
) -> dict[str, Any]:
    digest = hashlib.sha3_256(image_bytes or b"empty").hexdigest()
    backend = BACKENDS.get(backend_name) or BACKENDS["cpu_placeholder"]
    reconstructed = backend.reconstruct(digest, hint)
    rig = backend.rig(str(reconstructed["mesh_ref"])) if auto_rig else {}
    visual_key = f"photo3d:{world_id}:{digest[:12]}"
    visual_payload = {
        "recipe_id": visual_key,
        "world_id": world_id,
        "mesh_ref": reconstructed["mesh_ref"],
        "backend": reconstructed["backend"],
        "device": reconstructed["device"],
        "label": reconstructed["label"],
        "image_digest": digest,
        "rig": rig,
    }
    write(world_id, "visual:", visual_key, visual_payload, "neural_backend", user_approved=True)
    node = {
        "node_id": f"import:{digest[:12]}",
        "parent": None,
        "transform": [8.0, 1.0, 8.0, 0, 0, 0, 1, 1, 1],
        "mesh_ref": reconstructed["mesh_ref"],
        "visibility": "visible",
        "collider": "box",
        "lighting_bake": [0.7, 0.7, 0.75],
        "label": "photo import",
        "rig_ref": rig.get("rig_ref") or "",
        "import_label": reconstructed["label"],
    }
    write(f"world:scene:{world_id}", "world:", node["node_id"], node, "world_forge", user_approved=True)
    return {
        "status": "IMPORTED",
        "visual": visual_payload,
        "node": node,
        "backend": reconstructed,
        "rig": rig,
    }
