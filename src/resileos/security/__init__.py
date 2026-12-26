"""Pure-Python packet security, golden rotation, and LALS/ZRC masking."""

from resileos.security.golden_rotation import (
    PHI,
    account_hash,
    golden_spiral_index,
    golden_spiral_point,
    key_id,
    prev_checkpoint_hash,
    rotate_key,
)
from resileos.security.lals_zrc_adapter import (
    bind_lean_bridge,
    lals_zrc_mask,
    lals_zrc_unmask,
    set_lals_zrc_backend,
)
from resileos.security.replay_guard import ReplayError, ReplayGuard, default_guard
from resileos.security.secure_packet import (
    HEADER_SIZE,
    MAGIC,
    FixedHeader128,
    OpenedPacket,
    PacketError,
    SvmKeyError,
    open_packet,
    seal_packet,
    verify_svm_commitment,
)

__all__ = [
    "HEADER_SIZE",
    "MAGIC",
    "PHI",
    "FixedHeader128",
    "OpenedPacket",
    "PacketError",
    "ReplayError",
    "ReplayGuard",
    "SvmKeyError",
    "account_hash",
    "bind_lean_bridge",
    "default_guard",
    "golden_spiral_index",
    "golden_spiral_point",
    "key_id",
    "lals_zrc_mask",
    "lals_zrc_unmask",
    "open_packet",
    "prev_checkpoint_hash",
    "rotate_key",
    "seal_packet",
    "set_lals_zrc_backend",
    "verify_svm_commitment",
]
