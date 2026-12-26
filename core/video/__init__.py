"""Modelos de dados de vídeo/projeto e `probe` via ffprobe (zero cv2/numpy/PIL no import)."""
from __future__ import annotations

import json
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import app_logging
from core.encode import FFPROBE, NO_WINDOW

logger = app_logging.get_logger(__name__)


@dataclass
class VideoInfo:
    width: int
    height: int
    fps: float
    duration: float
    has_audio: bool


@dataclass
class TextSettings:
    mode: str = "copy"  # 'copy', 'write', 'none'
    key_color: tuple[int, int, int] = (255, 255, 255)
    tolerance: int = 60
    outline: str = "auto"  # 'auto', 'on', 'off'
    boxed: bool = False
    boxes: list[tuple[int, int, int, int]] = field(default_factory=list)
    text: str = ""
    font_size: int = 54
    pos_y: float = 0.25
    color: tuple[int, int, int] = (255, 255, 255)
    style: str = "outline"  # 'outline', 'shadow', 'box'
    rewrite: bool = True
    font_scale: float = 1.0
    phrase: str = ""
    ocr_text: str = ""
    layouts: list[dict] = field(default_factory=list)


@dataclass
class Job:
    reel: str
    photo: str = ""
    cut: float = 2.0
    fit: str = "cover"
    pos_y: float = 0.5
    kenburns: bool = False
    text: TextSettings = field(default_factory=TextSettings)
    info: VideoInfo | None = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("info", None)
        return d


@dataclass
class Watermark:
    enabled: bool = False
    text: str = ""
    opacity: int = 45
    size: int = 28
    pos_y: float = 0.85


def probe(path: str | Path) -> VideoInfo:
    """Lê dimensões, FPS, duração e presença de áudio via ffprobe."""
    cmd = [
        FFPROBE,
        "-v", "error",
        "-show_entries", "stream=codec_type,width,height,avg_frame_rate,r_frame_rate:format=duration",
        "-of", "json",
        str(path),
    ]
    res = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
        creationflags=NO_WINDOW,
    )
    data = json.loads(res.stdout or "{}")
    streams = data.get("streams", [])
    vstream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if vstream is None:
        raise ValueError("Arquivo sem vídeo")

    def rate(val: str | None) -> float:
        if not val or val == "0/0":
            return 0.0
        try:
            num, den = val.split("/")
            return float(num) / float(den) if float(den) else 0.0
        except Exception as exc:
            logger.debug("Taxa de quadros inválida %r em ffprobe: %s", val, exc)
            return 0.0

    fps = rate(vstream.get("avg_frame_rate")) or rate(vstream.get("r_frame_rate")) or 30.0
    width = int(vstream.get("width", 1080))
    height = int(vstream.get("height", 1920))
    duration = float(data.get("format", {}).get("duration") or 0.0)
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    return VideoInfo(width=width, height=height, fps=round(fps, 3), duration=duration, has_audio=has_audio)


def __getattr__(name: str) -> Any:
    if name in ("read_frame", "_ffmpeg_frames", "detect_cut", "load_photo", "fit_photo", "preview", "render", "_cached_photo"):
        import importlib

        cv_mod = importlib.import_module("core._cv_pipeline")
        return getattr(cv_mod, name)
    raise AttributeError(f"module 'core.video' has no attribute {name!r}")
