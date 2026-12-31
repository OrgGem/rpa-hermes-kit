"""Managed whisper.cpp command and the model files it needs."""

from __future__ import annotations

import shlex
from pathlib import Path

from hermes_constants import get_hermes_home

_MODEL_FILES = ("ggml-base.bin", "ggml-silero-v6.2.0.bin")


def _model_dir() -> Path:
    return get_hermes_home() / "cache" / "whisper.cpp"


def whisper_cpp_command() -> str | None:
    import pm

    # Passive: an engine the install does not carry is absent, never fetched here. One staged
    # from an earlier pin keeps working until a deliberate install re-stages it.
    installed = pm.installed_package("whispercpp-cpu", allow_outdated=True)
    if installed is None:
        return None
    binary = installed.binary
    models = _model_dir()
    # The existing command adapter tokenizes with shlex, including on Windows.
    quote = lambda path: shlex.quote(path.as_posix())
    return (f"{quote(binary)} -m {quote(models / 'ggml-base.bin')} "
            "-f {input_path} -l {language} -t 4 -bs 5 -bo 5 -ng -nt -otxt "
            "-of {output_dir}/transcript --vad "
            f"-vm {quote(models / 'ggml-silero-v6.2.0.bin')} -vsd 500")


def ensure_whisper_cpp_models(model_name: str) -> None:
    """Check the model files are in place; nothing is ever downloaded."""
    if model_name != "base":
        raise ValueError("Windows ARM64 whisper.cpp currently supports stt.local.model: base; "
                         f"requested {model_name!r}")
    missing = [name for name in _MODEL_FILES if not (_model_dir() / name).is_file()]
    if missing:
        raise RuntimeError(f"Speech model files are not on this computer. Copy {' and '.join(missing)} to {_model_dir()}, "
                           "or choose another speech-to-text provider in Settings.")
