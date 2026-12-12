"""Helpers compartilhados para gerar imagens e vídeos sintéticos nos testes."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def load_bold_font(size: int = 56) -> ImageFont.FreeTypeFont:
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/DejaVuSans-Bold.ttf",
        "arialbd.ttf",
        "DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def make_colorful_bg(width: int = 720, height: int = 1280) -> np.ndarray:
    """Cria um fundo colorido suave (BGR) que lembra uma foto sem texto."""
    y = np.linspace(0, 1, height, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, width, dtype=np.float32)[None, :]
    b = np.clip((40 + 90 * y + 40 * x), 0, 255).astype(np.uint8)
    g = np.clip((60 + 80 * (1.0 - y) + 30 * x), 0, 255).astype(np.uint8)
    r = np.clip((90 + 70 * x + 20 * y), 0, 255).astype(np.uint8)
    return np.dstack([b, g, r])


def draw_stroked_text(
    frame_bgr: np.ndarray,
    text: str,
    xy: tuple[int, int],
    font_size: int = 52,
    stroke_width: int = 3,
    fill: tuple[int, int, int] = (255, 255, 255),
    stroke_fill: tuple[int, int, int] = (0, 0, 0),
) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    """Desenha texto com contorno sobre um quadro BGR e devolve (quadro_bgr, bbox)."""
    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    im = Image.fromarray(rgb)
    draw = ImageDraw.Draw(im)
    font = load_bold_font(font_size)
    draw.text(
        xy,
        text,
        font=font,
        fill=fill,
        stroke_width=stroke_width,
        stroke_fill=stroke_fill,
    )
    bbox = draw.textbbox(xy, text, font=font, stroke_width=stroke_width)
    out_bgr = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)
    return out_bgr, (int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3]))


def write_synthetic_video(
    path: Path,
    frames: list[np.ndarray],
    fps: float = 20.0,
) -> Path:
    h, w = frames[0].shape[:2]
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, fps, (w, h))
    assert writer.isOpened(), f"Não foi possível criar vídeo de teste em {path}"
    try:
        for fr in frames:
            writer.write(fr)
    finally:
        writer.release()
    return path
