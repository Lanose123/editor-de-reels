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
class TextBlock:
    text: str = ""
    offset_x: float = 0.0
    offset_y: float = -0.08
    font_scale: float = 1.0
    color: tuple[int, int, int] = (255, 255, 255)
    rect: tuple[float, float, float, float] = (0.15, 0.35, 0.85, 0.49)


@dataclass
class BatchItem:
    audio: str = ""
    image: str = ""
    caption: str = ""
    duration_mode: str = "audio"  # "audio" | "fixed"
    fixed_duration: float = 5.0
    fit: str = "cover"
    kenburns: bool = False
    status: str = "Pronto"
    text_offset_x: float = 0.0  # legado / compatibilidade
    text_offset_y: float = 0.0
    text_blocks: list[TextBlock] = field(default_factory=list)
    photo_adj: photo_editor.PhotoAdjustments = field(default_factory=photo_editor.PhotoAdjustments)
    text: core.TextSettings = field(default_factory=lambda: core.TextSettings(mode="write"))

    def ensure_blocks(self) -> list[TextBlock]:
        if not self.text_blocks and self.caption.strip():
            self.text_blocks = [TextBlock(text=self.caption, offset_x=self.text_offset_x, offset_y=-0.08 + self.text_offset_y, font_scale=self.text.font_scale)]
        return self.text_blocks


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


from collections import OrderedDict
from dataclasses import astuple as _astuple

_PHOTO_CACHE: OrderedDict[tuple[str, float], np.ndarray] = OrderedDict()
_BG_CACHE: OrderedDict[tuple, np.ndarray] = OrderedDict()


def _load_photo_cached(path: str) -> np.ndarray | None:
    if not path:
        return None
    p = Path(path)
    if not p.exists():
        return None
    try:
        mtime = p.stat().st_mtime
    except OSError:
        mtime = 0.0
    key = (str(p), mtime)
    hit = _PHOTO_CACHE.get(key)
    if hit is not None:
        _PHOTO_CACHE.move_to_end(key)
        return hit
    bgr = core.load_photo(p)
    _PHOTO_CACHE[key] = bgr
    if len(_PHOTO_CACHE) > 24:
        _PHOTO_CACHE.popitem(last=False)
    return bgr


def _get_adjusted_bg(item: BatchItem, width: int, height: int) -> np.ndarray:
    p = Path(item.image) if item.image else None
    mtime = p.stat().st_mtime if (p and p.exists()) else 0.0
    key = (item.image, mtime, width, height, item.fit, _astuple(item.photo_adj))
    hit = _BG_CACHE.get(key)
    if hit is not None:
        _BG_CACHE.move_to_end(key)
        return hit.copy()
    bgr = _load_photo_cached(item.image)
    if bgr is None:
        bg = np.zeros((height, width, 3), dtype=np.uint8)
    else:
        bg = photo_editor.apply_photo_adjustments(bgr, item.photo_adj, width, height, fit_mode=item.fit)
    _BG_CACHE[key] = bg
    if len(_BG_CACHE) > 16:
        _BG_CACHE.popitem(last=False)
    return bg.copy()


def preview_batch_item(
    item: BatchItem,
    wm: core.Watermark | None = None,
    width: int = 1080,
    height: int = 1920,
) -> np.ndarray:
    from PIL import Image, ImageDraw

    frame = _get_adjusted_bg(item, width, height)
    blocks = item.ensure_blocks()
    if blocks:
        layer_pil = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer_pil)
        for blk in blocks:
            wrapped = _wrap_responsive(blk.text, max_chars=24)
            lines = [ln for ln in wrapped.splitlines()]
            if not any(ln.strip() for ln in lines):
                continue
            font_px = max(22, int(height * 0.044 * blk.font_scale))
            font = core._font(font_px)
            efont = core._emoji_font(font_px)
            stroke = max(2, int(font_px * 0.09))
            line_h = int(font_px * 1.28)
            total_h = line_h * len(lines)
            cx = width * (0.5 + blk.offset_x)
            cy = height * (0.5 + blk.offset_y)
            top_y = cy - total_h / 2.0
            r, g, b = blk.color

            min_x, max_x = width, 0.0
            min_y, max_y = top_y, top_y + total_h
            for li, ln in enumerate(lines):
                segs = core._segments(ln)
                line_w = 0.0
                for seg, is_e in segs:
                    if is_e:
                        line_w += len(core._emoji_clusters(seg)) * font_px * 1.15
                    else:
                        line_w += draw.textlength(seg, font=font)
                cur_x = cx - line_w / 2.0
                min_x = min(min_x, cur_x)
                max_x = max(max_x, cur_x + line_w)
                base_y = top_y + li * line_h + font_px * 0.92
                for seg, is_e in segs:
                    if is_e:
                        core._draw_emoji(layer_pil, seg, efont, cur_x, base_y, font_px)
                        cur_x += len(core._emoji_clusters(seg)) * font_px * 1.15
                    else:
                        draw.text(
                            (cur_x, top_y + li * line_h),
                            seg,
                            font=font,
                            fill=(r, g, b, 255),
                            stroke_width=stroke,
                            stroke_fill=(0, 0, 0, 255),
                        )
                        cur_x += draw.textlength(seg, font=font)

            pad_x = max(14.0, font_px * 0.35)
            pad_y = max(10.0, font_px * 0.25)
            blk.rect = (
                max(0.0, (min_x - pad_x) / width),
                max(0.0, (min_y - pad_y) / height),
                min(1.0, (max_x + pad_x) / width),
                min(1.0, (max_y + pad_y) / height),
            )
        rgba = np.asarray(layer_pil)
        bgra = cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA)
        frame = core.apply_layer(frame, bgra)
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
    if not (shutil.which(core.FFMPEG) or Path(core.FFMPEG).is_file()):
        raise RuntimeError("ffmpeg não encontrado no PATH. Instale o ffmpeg (ex.: sudo dnf install ffmpeg).")

    has_audio = bool(item.audio and Path(item.audio).exists())
    dur = item.fixed_duration if (item.duration_mode == "fixed" or not has_audio) else probe_audio_duration(item.audio)
    dur = max(0.5, float(dur))

    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="batch_reel_"))
    try:
        still_png = tmp_dir / "frame.png"
        frame = preview_batch_item(item, wm=wm, width=width, height=height)
        if not cv2.imwrite(str(still_png), frame):
            raise RuntimeError("Falha ao gravar frame temporário para exportação.")

        raw_mp4 = tmp_dir / "raw.mp4"
        if item.kenburns:
            cmd = [core.FFMPEG, "-y", "-v", "error", "-i", str(still_png)]
        else:
            cmd = [core.FFMPEG, "-y", "-v", "error", "-loop", "1", "-framerate", str(fps), "-i", str(still_png)]
        if has_audio:
            cmd += ["-i", str(item.audio)]
        cmd += ["-map", "0:v:0"]
        if has_audio:
            cmd += ["-map", "1:a:0?"]
        if item.kenburns:
            total_f = max(1, int(round(dur * fps)))
            cmd += [
                "-vf",
                f"zoompan=z='min(zoom+0.0008,1.08)':d={total_f}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}",
            ]
        cmd += ["-t", f"{dur:.3f}"]
        cmd += core.encode_args(clean=clean)
        if has_audio:
            cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
        cmd.append(str(raw_mp4))

        if cancel_cb and cancel_cb():
            raise core.Cancelled()
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or f"ffmpeg retornou código {res.returncode}.")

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
