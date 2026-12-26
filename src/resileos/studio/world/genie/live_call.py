"""One-shot Genie api_call factory. Not imported by the default render path.

session.pump() is left as drafted. The real SDK method name is still
unknown; this fails loudly at first call rather than guessing a no-op.
"""
from __future__ import annotations

from typing import Optional

from resileos.studio.world.genie.session_broker import (
    GENIE_MAX_SECONDS,
    GenieSessionBroker,
    RelayPolicy,
)


def make_genie_api_call(
    *,
    sdk,
    system_instruction: Optional[str] = None,
    relay_policy: Optional[RelayPolicy] = None,
):
    """
    Returns a callable matching GenieAdapter's expected signature:

        api_call(prompt, reference_image, seconds) -> dict

    which drives the full lifecycle via the session broker:
      interactions.create → ephemeral token → connect → world_setup
      → stream (driven by caller) → complete (guaranteed via context).
    """
    broker = GenieSessionBroker(
        sdk=sdk, relay_policy=relay_policy or RelayPolicy(enabled=False)
    )

    def api_call(prompt: str, reference_image: Optional[bytes], seconds: float) -> dict:
        seconds = min(float(seconds), GENIE_MAX_SECONDS)
        with broker.session_context(
            prompt=prompt,
            reference_image=reference_image,
            max_seconds=seconds,
            system_instruction=system_instruction,
            transport="webrtc",
        ) as rec:
            session = rec["session"]

            session.send(
                {
                    "type": "world_setup",
                    "text": prompt,
                    "image_included": reference_image is not None,
                }
            )

            waited = 0.0
            tick = 0.5
            while waited < seconds:
                # ASSUMPTION: SDK session exposes pump(timeout=...). Real method
                # name is still unknown; fail loudly rather than guessing a no-op.
                session.pump(timeout=tick)
                waited += tick

            return {
                "session_id": rec["interaction_id"],
                "stream_url": session.stream_url,
                "duration_seconds": waited,
                "raw_meta": {
                    "transport": rec["transport"],
                    "max_seconds": seconds,
                    "relay_policy": broker.relay_policy.__dict__,
                    "session_broker": broker,
                },
            }

    api_call.broker = broker  # type: ignore[attr-defined]
    return api_call
