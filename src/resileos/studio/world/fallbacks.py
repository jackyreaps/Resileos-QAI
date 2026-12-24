"""Named world-engine fallbacks. Off unless the caller opts in.

Kept out of the main build, package inits, and the default Remotion path:

- genie: hosted Genie 4
- gemini_omni_upscale: Gemini Omni 1.2 Flash upscale
- genie_selfhost: Tencent self-hosted Genie clone (adapter not added in PR 1)

This module does not invent extra backends.
"""
from __future__ import annotations

from typing import Any, Optional

NAMED_FALLBACKS = (
    "genie",
    "gemini_omni_upscale",
    "genie_selfhost",
)


class FallbackOff(RuntimeError):
    """A fallback renderer was requested while it is off."""


def resolve_world_fallback(
    name: Optional[str] = None,
    *,
    enable: bool = False,
    api_call: Any = None,
    sdk: Any = None,
) -> Any:
    """Return a fallback adapter only when enable is true and name is known."""
    if not enable or not name:
        raise FallbackOff("world-engine fallbacks stay off unless enable=True")
    key = str(name).strip().lower()
    if key not in NAMED_FALLBACKS:
        raise FallbackOff(f"unknown world-engine fallback {name!r} was not loaded")
    if key == "genie":
        if api_call is None:
            raise FallbackOff("genie fallback requires an injected api_call")
        from resileos.studio.world.adapters.genie_adapter import GenieAdapter

        return GenieAdapter(api_call=api_call)
    if key == "gemini_omni_upscale":
        if sdk is None:
            raise FallbackOff("gemini_omni_upscale fallback requires an injected sdk")
        from resileos.studio.world.adapters.upscale_adapter import UpscaleAdapter

        return UpscaleAdapter(sdk=sdk)
    raise FallbackOff(
        "genie_selfhost is a named fallback; the adapter is not in this build"
    )
