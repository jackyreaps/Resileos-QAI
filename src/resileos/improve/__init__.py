"""Self-contained improvement loop: collect, queue, act, optional sinks."""

from resileos.improve.queue import ImprovementQueue, default_queue, reset_queue
from resileos.improve.signals import install_improve_hooks, note_chat_result, note_dream_diff

__all__ = [
    "ImprovementQueue",
    "default_queue",
    "install_improve_hooks",
    "note_chat_result",
    "note_dream_diff",
    "reset_queue",
]
