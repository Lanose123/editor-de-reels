"""Pacote modular `core` — fronteiras limpas (video, encode, text, clean) sem cv2/numpy/PIL no import.

Preserva 100% de retrocompatibilidade com `import core`:
- Submódulos leves (`encode`, `clean`, `video` dataclasses/`probe`, `coords`, `text_layer`)
  importam em ambiente puro stdlib (destrava testes unitários sem stubs de `cv2`).
- Funções CV/PIL (`read_frame`, `fit_photo`, `auto_text_boxes`, `_box_alpha`, `preview`, `render`, etc.)
  são carregadas sob demanda via `__getattr__`.
"""
from __future__ import annotations

from typing import Any

from core import clean, encode, text, video
from core.clean import (
    _blank_compressor_name,
    clean_image,
    clean_name,
    clean_video,
    exiftool_clean,
    output_name,
    pair_photos,
    probe_codec,
    read_metadata,
)
from core.encode import (
    EXIFTOOL,
    FFMPEG,
    FFPROBE,
    IMAGE_EXT,
    NO_WINDOW,
    RES_DIR,
    VIDEO_EXT,
    Cancelled,
    _encoder_opts,
    _find_exiftool,
    _find_tool,
    encode_args,
    is_hw_encoder,
    sanitize_fps,
    sw_encode_args,
    sw_video_encoder,
    video_encoder,
)
from core.video import Job, TextSettings, VideoInfo, Watermark, probe


def __getattr__(name: str) -> Any:
    import importlib

    if name in ("coords", "text_layer", "text_render", "_cv_pipeline"):
        return importlib.import_module(f"core.{name}")
    cv_mod = importlib.import_module("core._cv_pipeline")
    if hasattr(cv_mod, name):
        return getattr(cv_mod, name)
    raise AttributeError(f"module 'core' has no attribute {name!r}")


def __dir__() -> list[str]:
    import importlib

    base = set(globals().keys()) | {"coords", "text_layer", "text_render"}
    try:
        cv_mod = importlib.import_module("core._cv_pipeline")
        base |= set(dir(cv_mod))
    except Exception as exc:
        import app_logging

        app_logging.get_logger(__name__).debug("Submódulo _cv_pipeline indisponível em __dir__: %s", exc)
    return sorted(base)


__all__ = [
    "clean",
    "encode",
    "text",
    "video",
    "RES_DIR",
    "NO_WINDOW",
    "VIDEO_EXT",
    "IMAGE_EXT",
    "FFMPEG",
    "FFPROBE",
    "EXIFTOOL",
    "Cancelled",
    "VideoInfo",
    "TextSettings",
    "Job",
    "Watermark",
    "probe",
    "video_encoder",
    "sw_video_encoder",
    "is_hw_encoder",
    "sanitize_fps",
    "encode_args",
    "sw_encode_args",
    "exiftool_clean",
    "read_metadata",
    "probe_codec",
    "clean_video",
    "clean_image",
    "clean_name",
    "pair_photos",
    "output_name",
]
