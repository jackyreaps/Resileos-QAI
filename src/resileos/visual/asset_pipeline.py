"""Optional glTF optimizer. Guarded CLI; no required third-party deps."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


class GltfTransformNotInstalledError(RuntimeError):
    """Raised when the optional ``gltf-transform`` CLI is not on PATH."""


def optimize(input_glb: str, out: str, tri_budget: int = 67000) -> str:
    """glTF → Draco + KTX2. Requires the optional ``gltf-transform`` CLI."""
    binary = shutil.which("gltf-transform")
    if binary is None:
        raise GltfTransformNotInstalledError(
            "gltf-transform is not installed or not on PATH"
        )
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / "scene.glb"
    subprocess.run(
        [
            binary,
            "optimize",
            input_glb,
            str(dest),
            "--compress",
            "draco",
            "--texture-compress",
            "ktx2",
            "--texture-size",
            "1024",
        ],
        check=True,
    )
    _ = tri_budget  # reserved for callers that budget triangle count
    return str(dest)
