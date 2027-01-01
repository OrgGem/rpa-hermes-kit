"""The TinyASR native library (C API version 10) through ctypes."""

from __future__ import annotations

import ctypes
import gzip
import json
import os
import platform
import threading
from pathlib import Path
from typing import Optional

_HERE = Path(__file__).parent
_SUFFIXES = {"windows": ".dll", "darwin": ".dylib"}
_ERROR_BYTES = 512

_lock = threading.Lock()
_library: Optional[ctypes.CDLL] = None
# Loaded models are never freed: a transcription on another thread may still be reading one.
_models: dict[Path, int] = {}


def library_path() -> Path:
    system = platform.system().lower()
    return _HERE / "lib" / f"{system}-{platform.machine().lower()}{_SUFFIXES.get(system, '.so')}"


def _load_library() -> ctypes.CDLL:
    lib = ctypes.CDLL(str(library_path()))
    pointer, text, size = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t
    signatures = {
        "tinyasr_load": (pointer, [text, size, text, size, text, size]),
        "tinyasr_set_threads": (None, [pointer, ctypes.c_uint32]),
        "tinyasr_file_new": (pointer, [pointer, text, ctypes.c_uint32, text, size]),
        "tinyasr_file_set_context": (None, [pointer, text, text, text, ctypes.c_float]),
        "tinyasr_file_push": (None, [pointer, text, size]),
        "tinyasr_file_finish": (None, [pointer]),
        "tinyasr_file_next": (text, [pointer]),
        "tinyasr_file_free": (None, [pointer]),
    }
    for name, (result, arguments) in signatures.items():
        function = getattr(lib, name)
        function.restype, function.argtypes = result, arguments
    return lib


def _model(path: Path) -> tuple[ctypes.CDLL, int]:
    """The library and the loaded recognizer in *path*; the first call for a model takes about half a second."""
    global _library
    with _lock:
        if _library is None:
            _library = _load_library()
        if path not in _models:
            recognizer = path.read_bytes()
            if path.suffix == ".gz":
                recognizer = gzip.decompress(recognizer)
            voice_activity = gzip.decompress((_HERE / "silero_vad.onnx.gz").read_bytes())
            error = ctypes.create_string_buffer(_ERROR_BYTES)
            handle = _library.tinyasr_load(
                recognizer, len(recognizer), voice_activity, len(voice_activity), error, _ERROR_BYTES)
            if not handle:
                raise RuntimeError(f"{path.name}: {error.value.decode('utf-8', 'replace')}")
            _library.tinyasr_set_threads(handle, min(4, max(1, (os.cpu_count() or 2) // 2)))
            _models[path] = handle
        return _library, _models[path]


def transcribe(pcm: bytes, model: Path, language: str, words: str = "") -> str:
    """Text of *pcm* (16 kHz mono 32-bit float). *words* are names and terms to prefer when they sound right."""
    lib, handle = _model(model)
    error = ctypes.create_string_buffer(_ERROR_BYTES)
    job = lib.tinyasr_file_new(handle, language.encode(), 0, error, _ERROR_BYTES)
    if not job:
        raise RuntimeError(error.value.decode("utf-8", "replace"))
    try:
        if words:
            lib.tinyasr_file_set_context(job, None, words.encode(), None, 0.0)  # 0: the library's own strength
        lib.tinyasr_file_push(job, pcm, len(pcm) // ctypes.sizeof(ctypes.c_float))
        lib.tinyasr_file_finish(job)
        pieces: list[str] = []
        while (piece := lib.tinyasr_file_next(job)) is not None:
            pieces.extend(word["text"] for word in json.loads(piece))
        return " ".join(pieces)
    finally:
        lib.tinyasr_file_free(job)
