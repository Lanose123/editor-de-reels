"""Testes de detecção de caixas de frase e máscara de letras (core.py)."""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageDraw

import core
from tests.conftest import draw_stroked_text, load_bold_font, make_colorful_bg


def test_auto_text_boxes_detects_stroked_phrase() -> None:
    bg = make_colorful_bg(720, 1280)
    frame, (tx0, ty0, tx1, ty1) = draw_stroked_text(
        bg,
        "Quando ele olha assim",
        xy=(80, 320),
        font_size=50,
        stroke_width=3,
    )

    boxes = core.auto_text_boxes(frame)
    assert len(boxes) == 1, f"Esperava 1 caixa, veio {boxes}"
    bx0, by0, bx1, by1 = boxes[0]
    # A caixa detectada deve conter a região do texto desenhado (com pequena folga de borda)
    assert bx0 <= tx0 + 8 and by0 <= ty0 + 8
    assert bx1 >= tx1 - 8 and by1 >= ty1 - 8


def test_auto_text_boxes_empty_background() -> None:
    bg = make_colorful_bg(720, 1280)
    assert core.auto_text_boxes(bg) == []


def test_auto_text_boxes_ignores_white_shirt() -> None:
    bg = make_colorful_bg(720, 1280)
    # Camiseta branca grande sem contorno escuro
    cv2.rectangle(bg, (160, 520), (560, 1080), (245, 245, 245), -1)
    assert core.auto_text_boxes(bg) == []


def test_box_alpha_covers_letters_without_leaking() -> None:
    w, h = 520, 140
    roi = make_colorful_bg(w, h)
    font = load_bold_font(54)
    text = "Teste claro"
    xy = (40, 35)

    # Desenha máscara de referência das letras (preenchimento puro, sem contorno)
    mask_im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask_im).text(xy, text, font=font, fill=255)
    letter_mask = np.asarray(mask_im) > 128

    # Desenha máscara expandida (letras + contorno) para medir vazamento fora do texto
    stroke_im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(stroke_im).text(xy, text, font=font, fill=255, stroke_width=4, stroke_fill=255)
    outside_mask = np.asarray(stroke_im) == 0

    roi_with_text, _ = draw_stroked_text(roi, text, xy=xy, font_size=54, stroke_width=3)
    alpha, _ = core._box_alpha(
        roi_with_text,
        key_rgb=(255, 255, 255),
        tolerance=60,
        with_outline=True,
        boxed=False,
        frame_size=(720, 1280),
    )

    covered = alpha > 0.5
    letter_coverage = float(covered[letter_mask].mean())
    outside_leak = float(covered[outside_mask].mean())

    assert letter_coverage >= 0.90, f"Cobertura das letras baixa: {letter_coverage:.2%}"
    assert outside_leak < 0.02, f"Vazamento fora das letras alto: {outside_leak:.2%}"
