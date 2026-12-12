"""Testes de limpeza de texto do OCR (ocr._tidy)."""
from __future__ import annotations

import pytest

import ocr


def test_ocr_tidy_splits_glued_words_with_wordfreq() -> None:
    pytest.importorskip("wordfreq")
    assert ocr._tidy("seeucurtir") == "se eu curtir"


def test_ocr_tidy_accents_and_capitalization() -> None:
    assert ocr._tidy("voce") == "você"
    assert ocr._tidy("olha Isso aqui") == "olha isso aqui"
