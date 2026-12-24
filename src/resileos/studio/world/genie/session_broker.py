"""Genie 4 session lifecycle. complete() is the billing stop.

Session records are dicts, so they live in a dict keyed on interaction_id.
Rolling relay stays off by default. complete/cancel/expire is terminal.
"""
from __future__ import annotations

import atexit
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Optional

# Genie 4 runtime constants (from the google-gemini/gemini-skills SKILL.md).
GENIE_MODEL = "models/genie-4"
GENIE_API_VERSION = "v1beta"
GENIE_MAX_SECONDS = 120.0
COHERENCE_WINDOW = (45.0, 90.0)  # strongest visual coherence band
SDK_MIN_VERSION = "3.3.0"


@dataclass
class RelayPolicy:
    """
    Rolling-relay config. Off by default — overlapping sessions ~double cost.
    Timing is anchored to the coherence window, not the 120s cap.
    """

    enabled: bool = False
    prewarm_at_seconds: float = 75.0  # start standby session
    crossfade_at_seconds: float = 88.0  # switch stream to standby
    coherence_window: tuple = COHERENCE_WINDOW

    def should_prewarm(self, elapsed: float) -> bool:
        return self.enabled and elapsed >= self.prewarm_at_seconds

    def should_crossfade(self, elapsed: float) -> bool:
        return self.enabled and elapsed >= self.crossfade_at_seconds


class GenieSessionBroker:
    """
    Owns the Genie 4 session lifecycle. Two hard invariants:
      1. complete() MUST be called for every created session — detach/close
         does NOT stop server-side generation or billing.
      2. No resumption. A completed/cancelled/expired session cannot be
         re-entered; the relay pattern is pre-warm-and-swap, not reconnect.

    The actual SDK calls are injected via `sdk` so this file has no hard
    dependency on google-genai and can be tested offline.
    """

    def __init__(self, sdk, *, relay_policy: Optional[RelayPolicy] = None):
        """
        sdk: object exposing:
          - auth_tokens.create(api_version=..., model=..., config=...) -> token
          - interactions.create(api_version=..., model=..., input=..., response_modalities=...) -> interaction
          - connect(interaction, token, transport="webrtc"|"websocket") -> session
          - complete(session) -> None
        """
        self.sdk = sdk
        self.relay_policy = relay_policy or RelayPolicy(enabled=False)
        # Dict keyed on interaction_id. Session records are dicts and unhashable.
        self._live: dict[str, dict] = {}
        self._lock = threading.Lock()
        atexit.register(self._complete_all_on_exit)

    def mint_ephemeral_token(self, *, system_instruction: Optional[str] = None) -> dict:
        """
        Single-session ephemeral token. Browser never sees the real API key.
        system_instruction is locked via liveConnectConstraints so it can't
        be overridden client-side.
        """
        config = {"uses": 1}
        if system_instruction:
            config["liveConnectConstraints"] = {
                "model": GENIE_MODEL,
                "config": {"systemInstruction": system_instruction},
            }
        return self.sdk.auth_tokens.create(
            api_version=GENIE_API_VERSION,
            model=GENIE_MODEL,
            config=config,
        )

    def create_session(
        self,
        *,
        prompt: str,
        reference_image: Optional[bytes] = None,
        max_seconds: float = GENIE_MAX_SECONDS,
        system_instruction: Optional[str] = None,
        transport: str = "webrtc",
    ) -> dict:
        """
        Create interaction + mint token + connect. Does NOT start streaming —
        the caller drives world_setup / user_action / input messages.
        """
        if max_seconds > GENIE_MAX_SECONDS:
            max_seconds = GENIE_MAX_SECONDS

        inputs = [{"type": "text", "text": prompt}]
        if reference_image is not None:
            # ASSUMPTION: SDK shape for inline image input; adjust if it differs.
            inputs.append(
                {
                    "type": "image",
                    "mime_type": "image/png",
                    "data": reference_image,
                }
            )

        interaction = self.sdk.interactions.create(
            api_version=GENIE_API_VERSION,
            model=GENIE_MODEL,
            input=inputs,
            response_modalities=["video", "audio"],
        )
        token = self.mint_ephemeral_token(system_instruction=system_instruction)
        session = self.sdk.connect(interaction, token, transport=transport)

        session_record = {
            "interaction_id": interaction.id,
            "session": session,
            "transport": transport,
            "created_at": time.monotonic(),
            "max_seconds": max_seconds,
            "completed": False,
        }
        with self._lock:
            self._live[interaction.id] = session_record
        return session_record

    def complete(self, session_record: dict) -> None:
        """The only thing that stops server-side generation and billing."""
        interaction_id = session_record.get("interaction_id")
        with self._lock:
            stored = self._live.get(interaction_id, session_record)
            if stored.get("completed") or session_record.get("completed"):
                session_record["completed"] = True
                stored["completed"] = True
                return
            try:
                self.sdk.complete(stored["session"])
            finally:
                stored["completed"] = True
                session_record["completed"] = True

    def active_count(self) -> int:
        """Sessions created and not yet completed."""
        with self._lock:
            return sum(1 for rec in self._live.values() if not rec.get("completed"))

    def is_completed(self, interaction_id: str) -> bool:
        with self._lock:
            rec = self._live.get(interaction_id)
            if rec is None:
                return True
            return bool(rec.get("completed"))

    def _complete_all_on_exit(self) -> None:
        with self._lock:
            for rec in list(self._live.values()):
                if rec.get("completed"):
                    continue
                try:
                    self.sdk.complete(rec["session"])
                    rec["completed"] = True
                except Exception:
                    rec["completed"] = True

    @contextmanager
    def session_context(self, **create_kwargs):
        """
        Use this, not create_session directly, whenever possible:
            with broker.session_context(prompt=..., reference_image=...) as s:
                ...stream...
            # complete() guaranteed here even on exception
        """
        rec = self.create_session(**create_kwargs)
        try:
            yield rec
        finally:
            self.complete(rec)

    def maybe_prewarm(
        self, current_record: dict, elapsed: float, standby_kwargs: dict
    ) -> Optional[dict]:
        """
        If policy says pre-warm and no standby exists yet, create one.
        Caller decides whether to swap; broker does not swap automatically.
        """
        if not self.relay_policy.should_prewarm(elapsed):
            return None
        if current_record.get("standby") is not None:
            return current_record["standby"]
        standby = self.create_session(**standby_kwargs)
        current_record["standby"] = standby
        return standby

    def maybe_crossfade(self, current_record: dict, elapsed: float) -> Optional[dict]:
        """
        If policy says crossfade and a standby exists, return the standby
        record to hand to the client. Caller completes the old session AFTER
        the client confirms the new stream is live (avoids a visible gap).
        """
        if not self.relay_policy.should_crossfade(elapsed):
            return None
        standby = current_record.get("standby")
        if standby is None:
            return None
        return standby

    def retire_after_crossfade(self, old_record: dict) -> None:
        """Call once the client has confirmed the standby stream is live."""
        self.complete(old_record)
