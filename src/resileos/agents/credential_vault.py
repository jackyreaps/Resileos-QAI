"""Per-(user_key, agent_id) ChaCha20-Poly1305 credential vault.

Keys are derived with SHA-256. ``export_metadata`` returns names and
timestamps only. Persistence is atomic: tmp file, fsync, rename, 0o600.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

from resileos.security.secure_packet import aead_open, aead_seal

_NONCE_SIZE = 12


class VaultError(PermissionError):
    """Raised when a vault operation is refused."""


def derive_vault_key(user_key: bytes | str, agent_id: str) -> bytes:
    if isinstance(user_key, bytes):
        material = user_key
    else:
        material = str(user_key).encode("utf-8")
    return hashlib.sha256(material + b"|" + str(agent_id).encode("utf-8")).digest()


class AgentVault:
    def __init__(
        self,
        user_key: bytes | str,
        agent_id: str,
        path: str | os.PathLike[str] | None = None,
    ):
        self.user_key = user_key
        self.agent_id = str(agent_id)
        self._key = derive_vault_key(user_key, self.agent_id)
        self.path = Path(path) if path is not None else None
        self._slots: dict[str, dict[str, Any]] = {}
        if self.path is not None and self.path.exists():
            self._load()

    def set(self, name: str, secret: bytes | str) -> dict[str, Any]:
        slot = str(name)
        plaintext = secret.encode("utf-8") if isinstance(secret, str) else bytes(secret)
        nonce = os.urandom(_NONCE_SIZE)
        aad = f"{self.agent_id}:{slot}".encode("utf-8")
        blob = nonce + aead_seal(self._key, nonce, plaintext, aad)
        now = time.time()
        previous = self._slots.get(slot) or {}
        self._slots[slot] = {
            "name": slot,
            "created_at": previous.get("created_at", now),
            "updated_at": now,
            "ciphertext": blob.hex(),
        }
        self._persist()
        return {"name": slot, "updated_at": now}

    def get(self, name: str) -> bytes:
        slot = str(name)
        row = self._slots.get(slot)
        if not row:
            raise VaultError(f"unknown credential {slot}")
        raw = bytes.fromhex(str(row["ciphertext"]))
        nonce, sealed = raw[:_NONCE_SIZE], raw[_NONCE_SIZE:]
        aad = f"{self.agent_id}:{slot}".encode("utf-8")
        try:
            return aead_open(self._key, nonce, sealed, aad)
        except Exception as exc:
            raise VaultError("vault isolation refused decrypt") from exc

    def revoke(self, name: str) -> dict[str, Any]:
        slot = str(name)
        existed = slot in self._slots
        self._slots.pop(slot, None)
        self._persist()
        return {"name": slot, "revoked": existed}

    def export_metadata(self) -> list[dict[str, Any]]:
        rows = []
        for name in sorted(self._slots):
            row = self._slots[name]
            rows.append(
                {
                    "name": row["name"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            )
        return rows

    def ciphertext_map(self) -> dict[str, bytes]:
        return {name: bytes.fromhex(str(row["ciphertext"])) for name, row in self._slots.items()}

    def _persist(self) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "agent_id": self.agent_id,
            "slots": self._slots,
        }
        tmp = self.path.with_name(self.path.name + ".tmp")
        data = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        with open(tmp, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.path)
        os.chmod(self.path, 0o600)

    def _load(self) -> None:
        if self.path is None or not self.path.exists():
            return
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        if str(payload.get("agent_id") or "") != self.agent_id:
            raise VaultError("vault file belongs to a different agent_id")
        self._slots = dict(payload.get("slots") or {})
