"""``stt.provider: tinyasr``."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any, Optional

from agent.transcription_provider import TranscriptionProvider
from hermes_cli._subprocess_compat import windows_hide_flags
from hermes_cli.config import load_config
from hermes_constants import get_default_hermes_root
from speech.transcription.audio import _find_ffmpeg_binary

from . import engine

_DEFAULT_LANGUAGE = "vi"
# The file to ask for when a language has none yet.
_MODEL_NAMES = {"vi": "vi.tzf.gz", "en": "en-es-it-pt.tzf.gz"}


def _model_folder() -> Path:
    """``stt.tinyasr.model_path``; blank is ``cache/tinyasr`` in the Hermes root, shared by every agent."""
    configured = (load_config()["stt"].get("tinyasr") or {}).get("model_path")
    if not configured:
        return get_default_hermes_root() / "cache" / "tinyasr"
    path = Path(os.path.expandvars(configured)).expanduser()
    return path.parent if path.is_file() else path


def _model_file(folder: Path, language: str) -> Optional[Path]:
    """The model for *language*: a file is named after the languages it knows (``en-ru-uk.tzf.gz``)."""
    for path in sorted([*folder.glob("*.tzf.gz"), *folder.glob("*.tzf")]):
        if language in path.name.split(".")[0].split("-"):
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
        return {"name": self.display_name, "badge": "local", "tag": "Runs on this computer; needs a model file",
                "env_vars": []}

    def is_available(self) -> bool:
        return engine.library_path().is_file()

    def transcribe(
        self, file_path: str, *, model: Optional[str] = None, language: Optional[str] = None, **extra: Any,
    ) -> dict[str, Any]:
        code = (language or _DEFAULT_LANGUAGE).split("-")[0].lower()
        folder = _model_folder()
        path = _model_file(folder, code)
        if path is None:
            return self._failure(f"TinyASR has no model for '{code}'. Copy {_MODEL_NAMES.get(code, f'the {code} model')} to {folder}.")
        try:
            text = engine.transcribe(_decode(file_path), path, code, extra.get("prompt") or "")
        except subprocess.CalledProcessError as exc:
            return self._failure(f"TinyASR could not read the recording: {exc.stderr.decode('utf-8', 'replace').strip()}")
        except (OSError, RuntimeError) as exc:
            return self._failure(f"TinyASR failed: {exc}")
        return {"success": True, "transcript": text, "provider": self.name}

    def _failure(self, error: str) -> dict[str, Any]:
        return {"success": False, "transcript": "", "error": error, "provider": self.name}
