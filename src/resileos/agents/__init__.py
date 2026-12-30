"""Internal-first dispatch. Deterministic solvers before any external call."""

from resileos.agents.digest import digest
from resileos.agents.internal_dispatch import (
    INTERNAL_ACTIONS,
    default_engines,
    try_internal,
)

__all__ = [
    "INTERNAL_ACTIONS",
    "default_engines",
    "digest",
    "try_internal",
]
