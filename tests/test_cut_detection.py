"""Testes de detecção de corte entre a foto inicial e o vídeo (core.detect_cut)."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

import core
from tests.conftest import make_colorful_bg, write_synthetic_video


def test_detect_cut_finds_transition(tmp_path: Path) -> None:
    fps = 20.0
    photo_frames = 30  # 1,5 s
    video_frames = 40  # 2,0 s
    w, h = 360, 640

    scene_a = make_colorful_bg(w, h)
    cv2.circle(scene_a, (180, 260), 90, (40, 200, 240), -1)

    frames: list[np.ndarray] = [scene_a] * photo_frames
    for i in range(video_frames):
        scene_b = np.full((h, w, 3), (20, 30, 180), dtype=np.uint8)
        cx = 60 + (i * 7) % (w - 120)
        cy = 100 + (i * 11) % (h - 200)
        cv2.rectangle(scene_b, (cx - 40, cy - 40), (cx + 40, cy + 40), (240, 240, 50), -1)
        frames.append(scene_b)

    vid = write_synthetic_video(tmp_path / "corte.mp4", frames, fps=fps)
    info = core.VideoInfo(width=w, height=h, fps=fps, duration=(photo_frames + video_frames) / fps, has_audio=False)
    cut = core.detect_cut(vid, info)
    assert 1.4 <= cut <= 1.6, f"Corte fora do intervalo esperado [1.4, 1.6]: {cut}"


def test_detect_cut_static_video_returns_full_duration(tmp_path: Path) -> None:
    fps = 20.0
    n_frames = 60  # 3,0 s
    w, h = 360, 640
    static = make_colorful_bg(w, h)

    vid = write_synthetic_video(tmp_path / "parado.mp4", [static] * n_frames, fps=fps)
    duration = n_frames / fps
    info = core.VideoInfo(width=w, height=h, fps=fps, duration=duration, has_audio=False)
    cut = core.detect_cut(vid, info)
    assert abs(cut - duration) <= 0.15, f"Esperava duração inteira ({duration}s), veio {cut}s"
