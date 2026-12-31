"""TinyASR: speech to text on this computer, with no network access.

``engine`` calls the native library, ``provider`` is the ``stt.provider: tinyasr`` backend.
"""

from __future__ import annotations

from .provider import TinyASRProvider


def register(ctx) -> None:
    ctx.register_transcription_provider(TinyASRProvider())
