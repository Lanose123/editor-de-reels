"""Camada de codificação, descoberta de binários FFmpeg/ExifTool e fallback HW→SW (zero cv2/numpy/PIL)."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import app_logging

logger = app_logging.get_logger(__name__)

# Raiz do repositório (ou _MEIPASS no executável empacotado)
RES_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

_ENCODER_CACHE: list[str] | None = None
_SW_ENCODER_CACHE: list[str] | None = None
_HW_ENCODERS = ("h264_nvenc", "h264_qsv", "h264_amf")
_STD_FPS_VALUES = (23.976, 24.0, 25.0, 29.97, 30.0, 50.0, 59.94, 60.0)


def _find_tool(name: str) -> str:
    exe = f"{name}.exe" if os.name == "nt" and not name.endswith(".exe") else name
    for base in (RES_DIR, RES_DIR / "tools", RES_DIR / name):
        cand = base / exe
        if cand.exists():
            return str(cand)
    return shutil.which(name) or name


FFMPEG = _find_tool("ffmpeg")
FFPROBE = _find_tool("ffprobe")


def _find_exiftool() -> str | None:
    names = ("exiftool.exe", "exiftool") if os.name == "nt" else ("exiftool",)
    for base in (RES_DIR, RES_DIR / "tools", RES_DIR / "exiftool"):
        for n in names:
            cand = base / n
            if cand.exists():
                return str(cand)
    return shutil.which("exiftool") or shutil.which("ExifTool")


EXIFTOOL = _find_exiftool()


class Cancelled(Exception):
    """Sinaliza cancelamento solicitado pelo usuário."""


def _encoder_opts(enc: str, crf: int = 19) -> list[str]:
    if enc == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", str(crf), "-b:v", "0", "-profile:v", "high", "-pix_fmt", "yuv420p"]
    if enc == "h264_qsv":
        return ["-c:v", "h264_qsv", "-preset", "faster", "-global_quality", str(crf), "-pix_fmt", "nv12"]
    if enc == "h264_amf":
        return ["-c:v", "h264_amf", "-quality", "speed", "-rc", "cqp", "-qp_i", str(crf), "-qp_p", str(crf), "-pix_fmt", "yuv420p"]
    if enc == "libopenh264":
        return ["-c:v", "libopenh264", "-b:v", "6M", "-pix_fmt", "yuv420p"]
    if enc == "mpeg4":
        return ["-c:v", "mpeg4", "-q:v", "3", "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p"]


def sanitize_fps(fps: float | None, default: float = 30.0) -> float:
    """Normaliza FPS para um valor CFR limpo e suportado por encoders HW (ex.: h264_qsv)."""
    try:
        val = float(fps or default)
    except Exception as exc:
        logger.debug("FPS inválido (%r), usando padrão %.1f: %s", fps, default, exc)
        val = default
    if not (val > 0.0) or val != val:
        return default
    val = max(15.0, min(60.0, val))
    nearest = min(_STD_FPS_VALUES, key=lambda std: abs(val - std))
    if abs(val - nearest) <= 0.15:
        return nearest
    return round(val, 2)


def video_encoder() -> list[str]:
    """Escolhe o codificador de vídeo mais rápido disponível nesta máquina (incluindo fallback p/ Fedora ffmpeg-free)."""
    global _ENCODER_CACHE
    if _ENCODER_CACHE is not None:
        return list(_ENCODER_CACHE)

    sw_fallbacks = ("libx264", "libopenh264", "mpeg4")
    candidates = sw_fallbacks if os.environ.get("EDITOR_REELS_CPU") == "1" else (*_HW_ENCODERS, *sw_fallbacks)

    for enc in candidates:
        opts = _encoder_opts(enc)
        cmd = [FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=320x240:d=0.3", *opts, "-f", "null", "-"]
        try:
            r = subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW, timeout=8)
            if r.returncode == 0:
                _ENCODER_CACHE = opts
                return list(opts)
        except Exception as exc:
            logger.debug("Teste de encoder FFmpeg %s falhou: %s", enc, exc)
    _ENCODER_CACHE = _encoder_opts("libx264")
    return list(_ENCODER_CACHE)


def sw_video_encoder() -> list[str]:
    """Escolhe o melhor codificador por software (CPU) disponível para fallback seguro."""
    global _SW_ENCODER_CACHE
    if _SW_ENCODER_CACHE is not None:
        return list(_SW_ENCODER_CACHE)
    for enc in ("libx264", "libopenh264", "mpeg4"):
        opts = _encoder_opts(enc)
        cmd = [FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=320x240:d=0.3", *opts, "-f", "null", "-"]
        try:
            r = subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW, timeout=8)
            if r.returncode == 0:
                _SW_ENCODER_CACHE = opts
                return list(opts)
        except Exception as exc:
            logger.debug("Teste de encoder SW FFmpeg %s falhou: %s", enc, exc)
    _SW_ENCODER_CACHE = _encoder_opts("libx264")
    return list(_SW_ENCODER_CACHE)


def is_hw_encoder(args: list[str]) -> bool:
    return any(enc in args for enc in _HW_ENCODERS)


def encode_args(clean: bool = True) -> list[str]:
    args = [*video_encoder(), "-movflags", "+faststart"]
    if clean:
        args += ["-map_metadata", "-1", "-map_chapters", "-1"]
    return args


def sw_encode_args(clean: bool = True) -> list[str]:
    args = [*sw_video_encoder(), "-movflags", "+faststart"]
    if clean:
        args += ["-map_metadata", "-1", "-map_chapters", "-1"]
    return args
