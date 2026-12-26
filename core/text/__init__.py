"""Camada de texto, OCR e emojis do `core` (carregamento sob demanda de CV/PIL)."""
from __future__ import annotations

from typing import Any

from core.video import TextSettings

_CV_TEXT_EXPORTS = {
    "auto_text_boxes",
    "_strip_wide",
    "_open2",
    "_otsu",
    "_stroke_half",
    "_color_core",
    "outline_is_dark",
    "_clip_box",
    "is_fix_box",
    "fix_box_dst",
    "inside_image",
    "_fix_alpha",
    "missing_hints",
    "_gap_emojis",
    "_emoji_mask",
    "_box_alpha",
    "_fc_match",
    "_font_path",
    "_font",
    "_emoji_font",
    "_is_emoji",
    "_segments",
    "phrase_layout",
    "drop_wordless_boxes",
    "read_phrase",
    "_insert_emojis",
    "_fit_font_size",
    "_emoji_clusters",
    "render_rewrite_layer",
    "_emoji_key",
    "_emoji_base_key",
    "_original_emoji",
    "_qt_render_emoji",
    "_render_sys_emoji",
    "prewarm_emojis",
    "_draw_emoji",
    "uses_rewrite",
    "render_text_layer",
    "_job_layer",
    "resolve_outline",
    "rewrite_block_rects",
    "_paste_box",
    "compose",
    "ComposeCache",
    "render_watermark",
    "apply_layer",
}


def __getattr__(name: str) -> Any:
    import importlib

    if name in _CV_TEXT_EXPORTS:
        cv_mod = importlib.import_module("core._cv_pipeline")
        return getattr(cv_mod, name)
    if name in ("coords", "text_layer", "text_render"):
        return importlib.import_module(f"core.{name}")
    raise AttributeError(f"module 'core.text' has no attribute {name!r}")


__all__ = sorted({"TextSettings", *_CV_TEXT_EXPORTS})
