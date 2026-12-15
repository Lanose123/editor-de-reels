"""Motor de criação de Reels em lote a partir de áudios, imagens e legendas."""
from __future__ import annotations

import csv
import itertools
import os
import random
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

import core
import photo_editor

RAIZ = Path(__file__).resolve().parent
BUILTIN_AUDIOS_DIR = RAIZ / "assets" / "audios"
AUDIO_EXTS = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac")
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


@dataclass
class BatchItem:
    audio: str = ""
    image: str = ""
    caption: str = ""
    duration_mode: str = "audio"  # "audio" | "fixed"
    fixed_duration: float = 5.0
    fit: str = "cover"
    kenburns: bool = False
    text_offset_x: float = 0.0  # -0.5 a 0.5 da largura
    text_offset_y: float = 0.0  # -0.5 a 0.5 da altura
    photo_adj: photo_editor.PhotoAdjustments = field(default_factory=photo_editor.PhotoAdjustments)
    text: core.TextSettings = field(default_factory=lambda: core.TextSettings(mode="write"))


def list_builtin_audios() -> list[str]:
    if not BUILTIN_AUDIOS_DIR.exists():
        return []
    return sorted(str(p) for p in BUILTIN_AUDIOS_DIR.iterdir() if p.suffix.lower() in AUDIO_EXTS)


def probe_audio_duration(path: str | Path) -> float:
    if not path or not Path(path).exists():
        return 5.0
    try:
        res = subprocess.run(
            [
                core.FFPROBE, "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True, text=True, creationflags=NO_WINDOW,
        )
        val = float((res.stdout or "").strip() or 5.0)
        return max(0.5, val)
    except Exception:
        return 5.0


def load_captions_file(path: str | Path) -> list[str]:
    p = Path(path)
    if not p.exists():
        return []
    raw = p.read_text(encoding="utf-8", errors="ignore")
    if p.suffix.lower() == ".csv":
        out: list[str] = []
        for row in csv.reader(raw.splitlines()):
            if row and row[0].strip():
                out.append(row[0].strip())
        return out
    return [ln.strip() for ln in raw.splitlines() if ln.strip()]


def pair_batch_items(
    audios: list[str],
    images: list[str],
    captions: list[str],
    mode: str = "ordem",
) -> list[BatchItem]:
    if not images:
        return []
    auds = list(audios) or [""]
    caps = list(captions) or [""]
    imgs = list(images)

    if mode == "combinacoes":
        items = []
        for img, aud, cap in itertools.product(imgs, auds, caps):
            ts = core.TextSettings(mode="write", phrase=cap)
            items.append(BatchItem(audio=aud, image=img, caption=cap, text=ts))
        return items

    n = max(len(imgs), len(auds), len(caps))
    if mode == "aleatorio":
        imgs = imgs.copy()
        auds = auds.copy()
        caps = caps.copy()
        random.shuffle(imgs)
        random.shuffle(auds)
        random.shuffle(caps)

    items = []
    for i in range(n):
        img = imgs[i % len(imgs)]
        aud = auds[i % len(auds)]
        cap = caps[i % len(caps)]
        ts = core.TextSettings(mode="write", phrase=cap)
        items.append(BatchItem(audio=aud, image=img, caption=cap, text=ts))
    return items


def _wrap_responsive(text: str, max_chars: int = 26) -> str:
    import textwrap
    lines = []
    for para in text.splitlines():
        if not para.strip():
            lines.append("")
        else:
            lines.extend(textwrap.wrap(para, width=max_chars) or [para])
    return "\n".join(lines)


def preview_batch_item(
    item: BatchItem,
    wm: core.Watermark | None = None,
    width: int = 1080,
    height: int = 1920,
) -> np.ndarray:
    bgr = core.load_photo(item.image) if item.image and Path(item.image).exists() else np.zeros((height, width, 3), dtype=np.uint8)
    frame = photo_editor.apply_photo_adjustments(bgr, item.photo_adj, width, height, fit_mode=item.fit)
    item.text.mode = "write"
    wrapped = _wrap_responsive(item.caption, max_chars=24)
    item.text.phrase = wrapped
    if wrapped.strip():
        if not item.text.boxes:
            item.text.boxes = [(int(width * 0.08), int(height * 0.35), int(width * 0.92), int(height * 0.65))]
        layer = core.render_rewrite_layer(width, height, item.text)
        if layer is not None:
            if abs(item.text_offset_x) > 1e-3 or abs(item.text_offset_y) > 1e-3:
                dx = item.text_offset_x * width
                dy = item.text_offset_y * height
                m = np.float32([[1, 0, dx], [0, 1, dy]])
                layer = cv2.warpAffine(layer, m, (width, height), borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
            frame = core.apply_layer(frame, layer)
    if wm and wm.enabled:
        wm_layer = core.render_watermark(width, height, wm)
        if wm_layer is not None:
            frame = core.apply_layer(frame, wm_layer)
    return frame


def render_batch_item(
    item: BatchItem,
    out_path: str | Path,
    wm: core.Watermark | None = None,
    clean: bool = True,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    progress_cb: Callable[[float], None] | None = None,
    cancel_cb: Callable[[], bool] | None = None,
) -> Path:
    has_audio = bool(item.audio and Path(item.audio).exists())
    dur = item.fixed_duration if (item.duration_mode == "fixed" or not has_audio) else probe_audio_duration(item.audio)
    dur = max(0.5, float(dur))

    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="batch_reel_"))
    try:
        still_png = tmp_dir / "frame.png"
        frame = preview_batch_item(item, wm=wm, width=width, height=height)
        cv2.imwrite(str(still_png), frame)

        raw_mp4 = tmp_dir / "raw.mp4"
        cmd = [core.FFMPEG, "-y", "-v", "error", "-loop", "1", "-i", str(still_png)]
        has_audio = bool(item.audio and Path(item.audio).exists())
        if has_audio:
            cmd += ["-i", item.audio]
        cmd += ["-t", f"{dur:.3f}"]
        if item.kenburns:
            total_f = max(1, int(round(dur * fps)))
            cmd += [
                "-vf",
                f"zoompan=z='min(zoom+0.0008,1.08)':d={total_f}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}",
            ]
        else:
            cmd += ["-r", str(fps)]
        cmd += core.encode_args(clean=clean)
        if has_audio:
            cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
        cmd.append(str(raw_mp4))

        if cancel_cb and cancel_cb():
            raise core.Cancelled()
        res = subprocess.run(cmd, capture_output=True, text=True, creationflags=NO_WINDOW)
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or "Falha ao gerar vídeo em lote.")

        if progress_cb:
            progress_cb(0.85)
        if clean:
            core.clean_video(raw_mp4, out_p)
        else:
            shutil.copy2(raw_mp4, out_p)
        if progress_cb:
            progress_cb(1.0)
        return out_p
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
