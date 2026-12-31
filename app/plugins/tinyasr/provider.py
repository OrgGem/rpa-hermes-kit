"""``stt.provider: tinyasr``."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Optional

from agent.transcription_provider import TranscriptionProvider
from hermes_cli._subprocess_compat import windows_hide_flags
from hermes_constants import display_hermes_home, get_hermes_home
from speech.transcription.audio import _find_ffmpeg_binary

from . import engine

_DEFAULT_LANGUAGE = "vi"
_BUNDLED_MODELS = Path(__file__).parent / "models"


def _model_file(language: str) -> Optional[Path]:
    """The model for *language*. A file is named after the languages it knows (``en-ru-uk.tzf.gz``); this
    computer's own ``cache/tinyasr/`` comes before the kit's."""
    for folder in (get_hermes_home() / "cache" / "tinyasr", _BUNDLED_MODELS):
        for path in sorted(folder.glob("*.tzf.gz")):
            if language in path.name.removesuffix(".tzf.gz").split("-"):
                return path
    return None


def _decode(file_path: str) -> bytes:
    """Any recording as 16 kHz mono 32-bit float samples."""
    ffmpeg = _find_ffmpeg_binary()
    if not ffmpeg:
        raise RuntimeError("ffmpeg was not found")
    return subprocess.run(
        [ffmpeg, "-loglevel", "error", "-i", file_path, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
        check=True, capture_output=True, stdin=subprocess.DEVNULL, creationflags=windows_hide_flags()).stdout


class TinyASRProvider(TranscriptionProvider):
    @property
    def name(self) -> str:
        return "tinyasr"

    @property
    def display_name(self) -> str:
        return "TinyASR"

    def get_setup_schema(self) -> dict[str, Any]:
        return {"name": self.display_name, "badge": "local", "tag": "Runs on this computer; Vietnamese model included",
                "env_vars": []}

    def is_available(self) -> bool:
        return engine.library_path().is_file()

    def transcribe(
        self, file_path: str, *, model: Optional[str] = None, language: Optional[str] = None, **extra: Any,
    ) -> dict[str, Any]:
        code = (language or _DEFAULT_LANGUAGE).split("-")[0].lower()
        path = _model_file(code)
        if path is None:
            return self._failure(f"TinyASR has no model for '{code}'. Copy its .tzf.gz file to "
                                 f"{display_hermes_home()}/cache/tinyasr, or change stt.language.")
        try:
            text = engine.transcribe(_decode(file_path), path, code, extra.get("prompt") or "")
        except subprocess.CalledProcessError as exc:
            return self._failure(f"TinyASR could not read the recording: {exc.stderr.decode('utf-8', 'replace').strip()}")
        except (OSError, RuntimeError) as exc:
            return self._failure(f"TinyASR failed: {exc}")
        return {"success": True, "transcript": text, "provider": self.name}

    def _failure(self, error: str) -> dict[str, Any]:
        return {"success": False, "transcript": "", "error": error, "provider": self.name}
