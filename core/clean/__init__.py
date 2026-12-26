"""Camada de limpeza de metadados (FFmpeg/ExifTool) e utilitários de nomeação/pareamento (zero cv2/numpy)."""
from __future__ import annotations

import json
import random
import subprocess
from pathlib import Path

import app_logging
from core.encode import EXIFTOOL, FFMPEG, FFPROBE, NO_WINDOW, VIDEO_EXT

logger = app_logging.get_logger(__name__)


def _blank_compressor_name(path: str | Path) -> None:
    """Zera o nome do codificador (ex.: 'Lavc libx264') no cabeçalho MP4/MOV."""
    try:
        with open(path, "r+b") as f:
            data = f.read()
            for marker in (b"Lavc", b"Lavf", b"x264"):
                idx = 0
                while True:
                    pos = data.find(marker, idx)
                    if pos == -1:
                        break
                    end = pos
                    while end < len(data) and 32 <= data[end] < 127 and (end - pos) < 48:
                        end += 1
                    f.seek(pos)
                    f.write(b" " * (end - pos))
                    idx = end
    except OSError as exc:
        logger.warning("Falha ao zerar assinatura de software no header MP4 %s: %s", path, exc)


def exiftool_clean(path: str | Path) -> None:
    """Segunda passada de limpeza com ExifTool para remover tags remanescentes."""
    _blank_compressor_name(path)
    if not EXIFTOOL:
        return
    subprocess.run(
        [EXIFTOOL, "-all=", "-overwrite_original", "-q", str(path)],
        capture_output=True,
        creationflags=NO_WINDOW,
    )


def read_metadata(path: str | Path) -> dict[str, str]:
    """Lê tags visíveis pelo ExifTool (útil para inspeção antes/depois)."""
    if not EXIFTOOL:
        return {}
    res = subprocess.run(
        [EXIFTOOL, "-j", "-G1", "-a", str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
        creationflags=NO_WINDOW,
    )
    try:
        arr = json.loads(res.stdout or "[]")
        if not arr:
            return {}
        return {k: str(v) for k, v in arr[0].items() if not k.startswith("SourceFile")}
    except Exception as exc:
        logger.warning("Falha ao ler metadados via exiftool em %s: %s", path, exc)
        return {}


def probe_codec(path: str | Path) -> str:
    res = subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
        creationflags=NO_WINDOW,
    )
    return (res.stdout or "").strip().lower()


def clean_video(src: str | Path, dst: str | Path) -> None:
    """Limpeza completa de vídeo sem recodificar (cópia de fluxos + remoção de metadados)."""
    dst_p = Path(dst)
    dst_p.parent.mkdir(parents=True, exist_ok=True)
    codec = probe_codec(src)
    base_cmd = [
        FFMPEG, "-y", "-v", "error", "-i", str(src),
        "-map", "0:v:0", "-map", "0:a?",
        "-c", "copy",
        "-map_metadata", "-1", "-map_chapters", "-1",
        "-fflags", "+bitexact",
        "-metadata:s:v", "handler_name=",
        "-metadata:s:a", "handler_name=",
        "-movflags", "+faststart",
    ]
    cmd = [*base_cmd, "-bsf:v", "filter_units=remove_types=6", str(dst_p)] if codec == "h264" else [*base_cmd, str(dst_p)]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
    if res.returncode != 0 and codec == "h264":
        res = subprocess.run([*base_cmd, str(dst_p)], capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
    if res.returncode != 0:
        raise RuntimeError(res.stderr or "ffmpeg falhou")
    exiftool_clean(dst_p)


def clean_image(src: str | Path, dst: str | Path) -> None:
    """Regrava pixels da imagem sem EXIF/GPS/software e limpa via ExifTool."""
    from PIL import Image, ImageOps

    dst_p = Path(dst)
    dst_p.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)
        fmt = "PNG" if dst_p.suffix.lower() == ".png" else "JPEG"
        if fmt == "JPEG" and "A" in im.getbands():
            im = im.convert("RGB")
        clean_im = Image.frombytes(im.mode, im.size, im.tobytes())
        clean_im.save(dst_p, format=fmt, quality=95)
    exiftool_clean(dst_p)


def clean_name(out_dir: str | Path, src: str | Path) -> Path:
    src_p = Path(src)
    ext = ".mp4" if src_p.suffix.lower() in VIDEO_EXT else (".png" if src_p.suffix.lower() == ".png" else ".jpg")
    cand = Path(out_dir) / f"{src_p.stem}_limpo{ext}"
    n = 2
    while cand.exists():
        cand = Path(out_dir) / f"{src_p.stem}_limpo_{n}{ext}"
        n += 1
    return cand


def pair_photos(reels: list, photos: list[str], mode: str = "ordem") -> list[tuple[object, str]]:
    """Distribui fotos entre os Reels: 'ordem', 'aleatoria' ou 'todas'."""
    if not reels or not photos:
        return []
    if mode == "todas":
        return [(r, p) for r in reels for p in photos]
    if mode == "aleatoria":
        pool = list(photos)
        out = []
        for r in reels:
            if not pool:
                pool = list(photos)
            choice = random.choice(pool)
            pool.remove(choice)
            out.append((r, choice))
        return out
    return [(r, photos[i % len(photos)]) for i, r in enumerate(reels)]


def output_name(out_dir: str | Path, reel_path: str | Path, photo_path: str | Path) -> Path:
    r_stem = Path(reel_path).stem
    p_stem = Path(photo_path).stem
    cand = Path(out_dir) / f"{r_stem}__{p_stem}.mp4"
    n = 2
    while cand.exists():
        cand = Path(out_dir) / f"{r_stem}__{p_stem}_{n}.mp4"
        n += 1
    return cand
