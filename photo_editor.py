"""Editor de foto: Transformação Livre (escala, rotação, posição, espelhar) + Coloração (HSL, brilho, contraste)."""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

import core


@dataclass
class PhotoAdjustments:
    scale: float = 1.0          # 0.2 a 3.0
    rotation: float = 0.0       # -180.0 a 180.0 graus
    offset_x: float = 0.0       # -1.0 a 1.0 (fração da largura)
    offset_y: float = 0.0       # -1.0 a 1.0 (fração da altura)
    flip_h: bool = False
    flip_v: bool = False
    hue: float = 0.0            # -180 a +180 graus
    saturation: float = 1.0     # 0.0 a 2.0
    lightness: float = 0.0      # -100 a +100
    contrast: float = 1.0       # 0.5 a 2.0
    brightness: float = 0.0     # -100 a +100


def apply_photo_adjustments(
    bgr: np.ndarray,
    adj: PhotoAdjustments,
    out_w: int = 1080,
    out_h: int = 1920,
    fit_mode: str = "cover",
) -> np.ndarray:
    """Aplica enquadramento base + transformação livre + ajustes de cor HSL/brilho/contraste."""
    if bgr is None or bgr.size == 0:
        return np.zeros((out_h, out_w, 3), dtype=np.uint8)

    base = core.fit_photo(bgr, out_w, out_h, mode=fit_mode, pos_y=0.5, zoom=1.0)

    if adj.flip_h:
        base = cv2.flip(base, 1)
    if adj.flip_v:
        base = cv2.flip(base, 0)

    # Transformação livre (escala, rotação e translação em torno do centro)
    if (
        abs(adj.scale - 1.0) > 1e-3
        or abs(adj.rotation) > 1e-3
        or abs(adj.offset_x) > 1e-3
        or abs(adj.offset_y) > 1e-3
    ):
        cx, cy = out_w / 2.0, out_h / 2.0
        m = cv2.getRotationMatrix2D((cx, cy), -adj.rotation, max(0.05, adj.scale))
        m[0, 2] += adj.offset_x * out_w
        m[1, 2] += adj.offset_y * out_h
        base = cv2.warpAffine(
            base, m, (out_w, out_h),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0, 0, 0),
        )

    # Coloração HSL (BGR -> HLS no OpenCV: H in [0..179], L in [0..255], S in [0..255])
    if abs(adj.hue) > 0.5 or abs(adj.saturation - 1.0) > 1e-3 or abs(adj.lightness) > 0.5:
        hls = cv2.cvtColor(base, cv2.COLOR_BGR2HLS).astype(np.float32)
        if abs(adj.hue) > 0.5:
            hls[:, :, 0] = (hls[:, :, 0] + (adj.hue / 2.0)) % 180.0
        if abs(adj.lightness) > 0.5:
            hls[:, :, 1] = np.clip(hls[:, :, 1] + (adj.lightness * 2.55), 0, 255)
        if abs(adj.saturation - 1.0) > 1e-3:
            hls[:, :, 2] = np.clip(hls[:, :, 2] * adj.saturation, 0, 255)
        base = cv2.cvtColor(hls.astype(np.uint8), cv2.COLOR_HLS2BGR)

    # Brilho e Contraste
    if abs(adj.contrast - 1.0) > 1e-3 or abs(adj.brightness) > 0.5:
        f = base.astype(np.float32)
        f = (f - 127.5) * adj.contrast + 127.5 + (adj.brightness * 2.55)
        base = np.clip(f, 0, 255).astype(np.uint8)

    return base
