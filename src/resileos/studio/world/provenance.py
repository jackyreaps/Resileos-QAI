"""Stable node/edge ids and provenance records.

``residual_hash`` is an explicit argument. ControlPacket on this repo
has neither ``residual_hash`` nor ``meta``.
"""
from __future__ import annotations

import hashlib
from typing import Any, Optional


def require_residual_hash(residual_hash: Optional[str]) -> str:
    """Fail closed unless the caller supplies a non-empty residual hash."""
    if residual_hash is None:
        raise ValueError("residual_hash is required")
    text = str(residual_hash).strip()
    if not text:
        raise ValueError("residual_hash must be non-empty")
    return text


def node_id(role: str, name: str) -> str:
    """Stable id for a node. Independent of packet — two packets referencing
    'Athens' produce the same node id, so graph diffs stay meaningful."""
    h = hashlib.sha256(f"{role}:{name}".encode("utf-8")).hexdigest()[:16]
    return f"n:{role}:{name}:{h}"


def edge_id(subject: str, relation: str, obj: str) -> str:
    h = hashlib.sha256(f"{subject}:{relation}:{obj}".encode("utf-8")).hexdigest()[:16]
    return f"e:{relation}:{h}"


def make_provenance(
    packet: Any,
    triple: Optional[dict] = None,
    residual_hash: Optional[str] = None,
    *,
    source: Optional[dict] = None,
) -> dict:
    """The one place provenance is constructed. Everything downstream reads it."""
    packet_id = packet.get("id") if isinstance(packet, dict) else getattr(packet, "id", None)
    record = {
        "residual_hash": residual_hash,
        "packet_id": packet_id,
        "triple": None,
    }
    if triple is not None:
        record["triple"] = {
            "subject": triple["subject"],
            "predicate": triple["predicate"],
            "object": triple["object"],
        }
    if source is not None:
        record["source"] = dict(source)
    return record
