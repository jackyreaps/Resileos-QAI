"""Cross-domain codec and Clay Engine bridge."""

from resileos.bridge.clay_adapter import (
    CLAY_OBOL,
    ClayNotInstalledError,
    ClayPublishDeniedError,
    build_game,
    publish_game,
    run_game,
)
from resileos.bridge.codec import decode, encode, ref_hash
from resileos.bridge.domains import TABLES, register_domain

__all__ = [
    "CLAY_OBOL",
    "ClayNotInstalledError",
    "ClayPublishDeniedError",
    "TABLES",
    "build_game",
    "decode",
    "encode",
    "publish_game",
    "ref_hash",
    "register_domain",
    "run_game",
]
