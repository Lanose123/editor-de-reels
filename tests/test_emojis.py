"""Testes de reconhecimento de emojis (emojis.match)."""
from __future__ import annotations

import pytest

import core
import emojis

SAMPLE_EMOJIS = ["😀", "🔥", "❤️", "👍", "🎉", "🐍", "🌹", "👀", "💦", "👑"]


@pytest.mark.parametrize("target", SAMPLE_EMOJIS)
def test_emoji_match_roundtrip(target: str) -> None:
    font = core._emoji_font(64)
    if font is None:
        pytest.skip("Fonte de emojis coloridos não encontrada no sistema.")
    rendered = emojis._render(target, font)
    if rendered is None:
        pytest.skip(f"Fonte de emojis não renderizou {target} em cor.")
    res = emojis.match(rendered, font)
    assert res is not None, f"emojis.match devolveu None para {target}"
    matched, dist = res
    assert matched == target, f"Esperava {target}, reconheceu {matched} (dist={dist:.3f})"
    assert dist < 0.05
