"""Editor de Reels em massa — lógica de processamento (vídeo, imagem e metadados)."""
from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

RES_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

_ENCODER_CACHE: list[str] | None = None
_HW_ENCODERS = ("h264_nvenc", "h264_qsv", "h264_amf")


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


@dataclass
class VideoInfo:
    width: int
    height: int
    fps: float
    duration: float
    has_audio: bool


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
        cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore",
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
        except Exception:
            return 0.0

    fps = rate(vstream.get("avg_frame_rate")) or rate(vstream.get("r_frame_rate")) or 30.0
    width = int(vstream.get("width", 1080))
    height = int(vstream.get("height", 1920))
    duration = float(data.get("format", {}).get("duration") or 0.0)
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    return VideoInfo(width=width, height=height, fps=round(fps, 3), duration=duration, has_audio=has_audio)


def read_frame(path: str | Path, t: float) -> np.ndarray | None:
    """Lê um quadro (BGR) no tempo t (segundos) para pré-visualização."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return None
    try:
        cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t) * 1000.0)
        ok, frame = cap.read()
        return frame if ok else None
    finally:
        cap.release()


def _ffmpeg_frames(
    path: str | Path,
    w: int,
    h: int,
    vf: str,
    extra_args: list[str] | None = None,
    pix_fmt: str = "bgr24",
):
    """Gera quadros crus (numpy) decodificados pelo ffmpeg."""
    channels = 1 if pix_fmt == "gray" else 3
    frame_bytes = w * h * channels
    cmd = [FFMPEG, "-v", "error", *(extra_args or []), "-i", str(path), "-an", "-vf", vf, "-f", "rawvideo", "-pix_fmt", pix_fmt, "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
    try:
        assert proc.stdout is not None
        while True:
            raw = proc.stdout.read(frame_bytes)
            if len(raw) < frame_bytes:
                break
            arr = np.frombuffer(raw, dtype=np.uint8)
            yield arr.reshape((h, w)) if channels == 1 else arr.reshape((h, w, channels))
    finally:
        if proc.stdout:
            proc.stdout.close()
        if proc.poll() is None:
            proc.kill()
        proc.wait()


def detect_cut(path: str | Path, info: VideoInfo | None = None, sample_fps: float = 20.0) -> float:
    """Detecta o instante (s) em que a foto estática inicial termina e começa o vídeo."""
    info = info or probe(path)
    max_t = min(max(info.duration * 0.80, 1.5), 10.0)
    sw, sh = 160, max(90, int(round(160 * info.height / max(1, info.width))))
    if sh % 2:
        sh += 1
    vf = f"fps={sample_fps},scale={sw}:{sh},format=gray"
    frames = list(_ffmpeg_frames(path, sw, sh, vf, extra_args=["-t", f"{max_t:.2f}"], pix_fmt="gray"))
    if len(frames) < 4:
        return round(min(2.0, info.duration * 0.3), 2)

    f0 = frames[0].astype(np.int16)
    step_diffs = [
        float(np.mean(np.abs(frames[i].astype(np.int16) - frames[i - 1].astype(np.int16))))
        for i in range(1, len(frames))
    ]
    ref_diffs = [
        float(np.mean(np.abs(frames[i].astype(np.int16) - f0)))
        for i in range(1, len(frames))
    ]
    baseline = float(np.median(step_diffs[: min(8, len(step_diffs))]))
    step_thresh = max(baseline * 4.0 + 2.0, 3.5)
    ref_thresh = max(baseline * 5.0 + 3.0, 5.0)

    cut_idx: int | None = None
    for i in range(len(step_diffs)):
        # Hard cut: strong step jump; or gradual fade/motion: sustained drift from frame 0
        if step_diffs[i] > step_thresh:
            cut_idx = i + 1
            break
        if ref_diffs[i] > ref_thresh and (i + 1 < len(ref_diffs) and ref_diffs[i + 1] > ref_thresh):
            cut_idx = i + 1
            break

    if cut_idx is None:
        return round(min(2.0, info.duration * 0.3), 2)
    return round(max(0.2, cut_idx / sample_fps), 2)


def load_photo(path: str | Path) -> np.ndarray:
    """Carrega foto corrigindo orientação EXIF e converte para BGR."""
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)


def fit_photo(
    photo_bgr: np.ndarray,
    w: int,
    h: int,
    mode: str = "cover",
    pos_y: float = 0.5,
    zoom: float = 1.0,
) -> np.ndarray:
    """Encaixa a foto no tamanho (w, h). cover = preenche cortando; blur = inteira com fundo desfocado."""
    ph, pw = photo_bgr.shape[:2]
    if pw == 0 or ph == 0:
        return np.zeros((h, w, 3), dtype=np.uint8)

    if mode == "blur":
        bg = fit_photo(photo_bgr, w, h, mode="cover", pos_y=0.5, zoom=1.08)
        bg = cv2.GaussianBlur(bg, (0, 0), sigmaX=24, sigmaY=24)
        scale = min(w / pw, h / ph) * max(1.0, zoom)
        nw = max(1, int(round(pw * scale)))
        nh = max(1, int(round(ph * scale)))
        interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
        fg = cv2.resize(photo_bgr, (nw, nh), interpolation=interp)
        canvas = bg.copy()
        x0 = (w - nw) // 2
        y0 = int(round((h - nh) * min(1.0, max(0.0, pos_y))))
        sx0, sy0 = max(0, -x0), max(0, -y0)
        dx0, dy0 = max(0, x0), max(0, y0)
        cw = min(nw - sx0, w - dx0)
        ch = min(nh - sy0, h - dy0)
        if cw > 0 and ch > 0:
            canvas[dy0 : dy0 + ch, dx0 : dx0 + cw] = fg[sy0 : sy0 + ch, sx0 : sx0 + cw]
        return canvas

    scale = max(w / pw, h / ph) * max(1.0, zoom)
    nw = max(w, int(round(pw * scale)))
    nh = max(h, int(round(ph * scale)))
    interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
    resized = cv2.resize(photo_bgr, (nw, nh), interpolation=interp)
    x0 = max(0, (nw - w) // 2)
    y0 = max(0, min(nh - h, int(round((nh - h) * min(1.0, max(0.0, pos_y))))))
    return resized[y0 : y0 + h, x0 : x0 + w].copy()


@dataclass
class TextSettings:
    mode: str = "copy"  # 'copy', 'write', 'none'
    key_color: tuple[int, int, int] = (255, 255, 255)
    tolerance: int = 55
    outline: str = "auto"  # 'auto', 'on', 'off'
    boxed: bool = False
    boxes: list[tuple[int, int, int, int]] = field(default_factory=list)
    text: str = ""
    font_size: int = 54
    pos_y: float = 0.25
    color: tuple[int, int, int] = (255, 255, 255)
    style: str = "outline"  # 'outline', 'shadow', 'box'


def auto_text_boxes(frame_bgr: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Detecta caixas prováveis de legendas filtrando por traços de letras brancas (evita roupas/estampas)."""
    h, w = frame_bgr.shape[:2]
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    bright = ((gray >= 220) & (hsv[:, :, 1] <= 38)).astype(np.uint8)
    dark = (gray <= 85).astype(np.uint8)
    dark_near = cv2.dilate(dark, np.ones((5, 5), np.uint8), iterations=1)
    raw_mask = (bright & dark_near).astype(np.uint8)

    # Filter individual glyph components BEFORE horizontal merging so large white objects
    # (sleeves, walls, clothes) are discarded instead of merged into text lines.
    num_g, labels_g, stats_g, _ = cv2.connectedComponentsWithStats(raw_mask)
    glyph_mask = np.zeros_like(raw_mask)
    min_area = max(5, (w * h) // 160000)
    max_gh = max(14, int(h * 0.075))
    max_gw = max(20, int(w * 0.16))
    max_g_area = int(w * h * 0.012)
    for i in range(1, num_g):
        _, _, gw, gh, garea = stats_g[i]
        if garea < min_area or garea > max_g_area:
            continue
        if gh > max_gh or gw > max_gw:
            continue
        glyph_mask[labels_g == i] = 1

    # Merge glyphs horizontally into lines
    kx = max(14, w // 32)
    ky = max(3, h // 220)
    merged = cv2.dilate(glyph_mask, np.ones((ky, kx), np.uint8), iterations=1)

    num, _, stats, _ = cv2.connectedComponentsWithStats(merged)
    candidates: list[dict[str, float]] = []
    for i in range(1, num):
        x, y, bw, bh, area = stats[i]
        if bw < w * 0.09 or bh < h * 0.012 or bh > h * 0.35:
            continue
        if y < h * 0.05 or (y + bh) > h * 0.93:
            continue
        if area < 60:
            continue
        # Require enough actual glyph pixels inside the merged line box (rejects stray edges)
        glyph_px = int(np.sum(glyph_mask[y : y + bh, x : x + bw]))
        if glyph_px < max(25, int(bw * bh * 0.04)):
            continue
        candidates.append({
            "x0": float(x),
            "y0": float(y),
            "x1": float(x + bw),
            "y1": float(y + bh),
            "cy": y + bh / 2.0,
        })

    if not candidates:
        return []

    candidates.sort(key=lambda c: c["cy"])
    groups: list[list[dict[str, float]]] = []
    for c in candidates:
        if not groups or abs(c["cy"] - groups[-1][-1]["cy"]) > h * 0.065:
            groups.append([c])
        else:
            groups[-1].append(c)

    pad_x = max(22, w // 26)
    pad_y = max(12, h // 85)
    boxes: list[tuple[int, int, int, int]] = []
    for g in groups:
        x0 = max(0, int(min(c["x0"] for c in g)) - pad_x)
        y0 = max(0, int(min(c["y0"] for c in g)) - pad_y)
        x1 = min(w, int(max(c["x1"] for c in g)) + pad_x)
        y1 = min(h, int(max(c["y1"] for c in g)) + pad_y)
        boxes.append((x0, y0, x1, y1))
    return boxes


def _color_core(roi_bgr: np.ndarray, key_rgb: tuple[int, int, int], tolerance: int) -> np.ndarray:
    key_bgr = np.array([key_rgb[2], key_rgb[1], key_rgb[0]], dtype=np.int16)
    diff = np.abs(roi_bgr.astype(np.int16) - key_bgr)
    dist = np.max(diff, axis=2)
    return (dist <= max(5, tolerance)).astype(np.uint8)


def outline_is_dark(frame_bgr: np.ndarray, boxes: list[tuple[int, int, int, int]], key_rgb: tuple[int, int, int], tolerance: int) -> bool:
    """Decide automaticamente se o texto tem contorno/sombra escura ao redor."""
    h, w = frame_bgr.shape[:2]
    for box in boxes:
        clipped = _clip_box(box, w, h)
        if clipped is None:
            continue
        x0, y0, x1, y1 = clipped
        roi = frame_bgr[y0:y1, x0:x1]
        core = _color_core(roi, key_rgb, tolerance)
        if np.sum(core) < 10:
            continue
        ring = cv2.dilate(core, np.ones((5, 5), np.uint8), iterations=1) - core
        ring_pixels = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)[ring > 0]
        if ring_pixels.size > 0 and float(np.mean(ring_pixels)) < 90.0:
            return True
    return False


def _clip_box(box: tuple[int, int, int, int], w: int, h: int) -> tuple[int, int, int, int] | None:
    x0, y0, x1, y1 = (int(box[0]), int(box[1]), int(box[2]), int(box[3]))
    x0, x1 = max(0, min(x0, x1)), min(w, max(x0, x1))
    y0, y1 = max(0, min(y0, y1)), min(h, max(y0, y1))
    if x1 - x0 < 2 or y1 - y0 < 2:
        return None
    return (x0, y0, x1, y1)


def _box_alpha(
    roi_bgr: np.ndarray,
    key_rgb: tuple[int, int, int],
    tolerance: int,
    with_outline: bool,
    boxed: bool,
) -> tuple[np.ndarray, np.ndarray]:
    """Calcula máscara alpha (0..1) e foreground limpo das letras dentro de uma caixa."""
    if boxed:
        return np.ones(roi_bgr.shape[:2], dtype=np.float32), roi_bgr

    gray = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY)
    k_stroke = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))
    tophat = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, k_stroke)
    core = _color_core(roi_bgr, key_rgb, tolerance)
    core = (core & (tophat >= 28).astype(np.uint8)).astype(np.uint8)
    core = cv2.morphologyEx(core, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))

    num, labels, stats, _ = cv2.connectedComponentsWithStats(core)
    keep = np.zeros_like(core)
    rh, rw = roi_bgr.shape[:2]
    max_glyph_h = min(56, max(28, int(rh * 0.28)))
    max_glyph_w = min(68, max(32, int(rw * 0.22)))
    max_glyph_area = min(1400, max(500, int(rw * rh * 0.035)))
    for i in range(1, num):
        gx, gy, gw, gh, garea = stats[i]
        if garea < 4 or garea > max_glyph_area or gh > max_glyph_h or gw > max_glyph_w:
            continue
        touches_edge = gx <= 1 or gy <= 1 or (gx + gw) >= (rw - 1) or (gy + gh) >= (rh - 1)
        if touches_edge and garea > 150:
            continue
        keep[labels == i] = 1

    # Preserve compact high-saturation emojis (excluding skin/muted clothing tones)
    hsv = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2HSV)
    sat_mask = ((hsv[:, :, 1] >= 120) & (hsv[:, :, 2] >= 75)).astype(np.uint8)
    num_e, labels_e, stats_e, _ = cv2.connectedComponentsWithStats(sat_mask)
    max_emoji_dim = max(24, min(56, int(rh * 0.30)))
    for i in range(1, num_e):
        _, _, ew, eh, earea = stats_e[i]
        if 16 <= earea <= max_emoji_dim * max_emoji_dim and ew <= max_emoji_dim and eh <= max_emoji_dim:
            keep[labels_e == i] = 1

    if not with_outline:
        alpha = cv2.GaussianBlur(keep.astype(np.float32), (3, 3), 0)
        return alpha, roi_bgr

    dil = cv2.dilate(keep, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)), iterations=1)
    ring = (dil > 0) & (keep == 0)
    alpha = np.clip(keep.astype(np.float32) + ring.astype(np.float32) * 0.85, 0.0, 1.0)
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0)
    fg = roi_bgr.copy()
    fg[ring] = (0, 0, 0)
    return alpha, fg


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    fonts_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    for candidate in ("segoeuib.ttf", "arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"):
        p = fonts_dir / candidate
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                pass
    return ImageFont.load_default()


def render_text_layer(w: int, h: int, settings: TextSettings) -> np.ndarray | None:
    """Renderiza camada BGRA com o texto novo (modo 'write')."""
    txt = settings.text.strip()
    if not txt:
        return None
    font = _font(max(12, int(settings.font_size)))
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    lines = txt.split("\n")
    line_h = int(settings.font_size * 1.25)
    total_h = line_h * len(lines)
    start_y = int(round((h - total_h) * min(0.95, max(0.05, settings.pos_y))))

    r, g, b = settings.color
    if settings.style == "box":
        max_w = max(draw.textlength(line, font=font) for line in lines)
        pad_x, pad_y = 22, 14
        bx0 = int((w - max_w) / 2 - pad_x)
        by0 = start_y - pad_y
        bx1 = int((w + max_w) / 2 + pad_x)
        by1 = start_y + total_h + pad_y // 2
        draw.rounded_rectangle((bx0, by0, bx1, by1), radius=14, fill=(0, 0, 0, 185))

    for idx, line in enumerate(lines):
        lw = draw.textlength(line, font=font)
        x = (w - lw) / 2
        y = start_y + idx * line_h
        if settings.style == "shadow":
            draw.text((x + 3, y + 3), line, font=font, fill=(0, 0, 0, 210))
        elif settings.style == "outline":
            stroke_w = max(2, int(settings.font_size / 14))
            draw.text((x, y), line, font=font, fill=(r, g, b, 255), stroke_width=stroke_w, stroke_fill=(0, 0, 0, 255))
            continue
        draw.text((x, y), line, font=font, fill=(r, g, b, 255))

    return cv2.cvtColor(np.asarray(img), cv2.COLOR_RGBA2BGRA)


def resolve_outline(frame_bgr: np.ndarray, settings: TextSettings) -> bool:
    if settings.outline == "on":
        return True
    if settings.outline == "off":
        return False
    return outline_is_dark(frame_bgr, settings.boxes, settings.key_color, settings.tolerance)


def compose(
    new_bg_bgr: np.ndarray,
    orig_frame_bgr: np.ndarray,
    settings: TextSettings,
    text_layer: np.ndarray | None = None,
    with_outline: bool = True,
) -> np.ndarray:
    """Compõe a nova foto de fundo com a frase preservada ('copy') ou escrita ('write')."""
    out = new_bg_bgr.copy()
    h, w = out.shape[:2]

    if settings.mode == "copy":
        for box in settings.boxes:
            clipped = _clip_box(box, w, h)
            if clipped is None:
                continue
            x0, y0, x1, y1 = clipped
            roi = orig_frame_bgr[y0:y1, x0:x1]
            alpha_2d, fg = _box_alpha(roi, settings.key_color, settings.tolerance, with_outline, settings.boxed)
            alpha = alpha_2d[:, :, None]
            out[y0:y1, x0:x1] = (
                fg.astype(np.float32) * alpha + out[y0:y1, x0:x1].astype(np.float32) * (1.0 - alpha)
            ).astype(np.uint8)
    elif settings.mode == "write" and text_layer is not None:
        out = apply_layer(out, text_layer)
    return out


class ComposeCache:
    """Reaproveita a máscara da frase enquanto a área da frase não muda."""

    def __init__(self) -> None:
        self.boxes: dict[int, tuple[np.ndarray, np.ndarray]] = {}
        self.last_out: np.ndarray | None = None

    @staticmethod
    def _same(a: np.ndarray, b: np.ndarray) -> bool:
        if a.shape != b.shape:
            return False
        return int(np.max(cv2.absdiff(a, b))) <= 4

    def compose(
        self,
        new_bg_bgr: np.ndarray,
        orig_frame_bgr: np.ndarray,
        settings: TextSettings,
        text_layer: np.ndarray | None = None,
        with_outline: bool = True,
    ) -> np.ndarray:
        out = new_bg_bgr.copy()
        h, w = out.shape[:2]
        if settings.mode == "copy":
            for idx, box in enumerate(settings.boxes):
                clipped = _clip_box(box, w, h)
                if clipped is None:
                    continue
                x0, y0, x1, y1 = clipped
                roi = orig_frame_bgr[y0:y1, x0:x1]
                cached = self.boxes.get(idx)
                if cached is not None and self._same(cached[0], roi):
                    alpha, fg = cached[1], cached[2]
                else:
                    alpha_2d, fg = _box_alpha(roi, settings.key_color, settings.tolerance, with_outline, settings.boxed)
                    alpha = alpha_2d[:, :, None]
                    self.boxes[idx] = (roi.copy(), alpha, fg)
                out[y0:y1, x0:x1] = (
                    fg.astype(np.float32) * alpha + out[y0:y1, x0:x1].astype(np.float32) * (1.0 - alpha)
                ).astype(np.uint8)
        elif settings.mode == "write" and text_layer is not None:
            out = apply_layer(out, text_layer)
        self.last_out = out
        return out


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


def render_watermark(w: int, h: int, wm: Watermark) -> np.ndarray | None:
    """Renderiza camada BGRA com marca d'água semitransparente."""
    txt = wm.text.strip()
    if not wm.enabled or not txt:
        return None
    font = _font(max(12, int(wm.size)))
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    lw = draw.textlength(txt, font=font)
    ascent, descent = font.getmetrics() if hasattr(font, "getmetrics") else (wm.size, 4)
    th = ascent + descent
    x = max(12.0, (w - lw) / 2.0)
    y = min(h - th - 12.0, max(12.0, (h - th) * wm.pos_y))
    alpha = max(0, min(255, int(round(wm.opacity * 2.55))))
    draw.text((x + 1, y + 1), txt, font=font, fill=(0, 0, 0, alpha // 2))
    draw.text((x, y), txt, font=font, fill=(255, 255, 255, alpha))
    return cv2.cvtColor(np.asarray(img), cv2.COLOR_RGBA2BGRA)


def apply_layer(bgr: np.ndarray, layer_bgra: np.ndarray | None) -> np.ndarray:
    if layer_bgra is None:
        return bgr
    h, w = bgr.shape[:2]
    if layer_bgra.shape[:2] != (h, w):
        layer_bgra = cv2.resize(layer_bgra, (w, h), interpolation=cv2.INTER_LINEAR)
    alpha = (layer_bgra[:, :, 3:4].astype(np.float32)) / 255.0
    fg = layer_bgra[:, :, :3].astype(np.float32)
    bg = bgr.astype(np.float32)
    return (fg * alpha + bg * (1.0 - alpha)).astype(np.uint8)


_PHOTO_CACHE: dict[str, np.ndarray] = {}


def _cached_photo(path: str) -> np.ndarray:
    if path not in _PHOTO_CACHE:
        if len(_PHOTO_CACHE) > 24:
            _PHOTO_CACHE.clear()
        _PHOTO_CACHE[path] = load_photo(path)
    return _PHOTO_CACHE[path]


def preview(job: Job, t: float, wm: Watermark | None = None, photo_cache: dict[str, np.ndarray] | None = None) -> tuple[np.ndarray | None, np.ndarray | None]:
    """Retorna (quadro original, quadro resultado) no instante t."""
    info = job.info or probe(job.reel)
    orig = read_frame(job.reel, t)
    if orig is None:
        return None, None
    if t > job.cut or not job.photo:
        res = orig.copy()
    else:
        cache = photo_cache if photo_cache is not None else _PHOTO_CACHE
        if job.photo not in cache:
            cache[job.photo] = load_photo(job.photo)
        zoom = 1.0 + (0.06 * (t / max(0.1, job.cut))) if job.kenburns else 1.0
        bg = fit_photo(cache[job.photo], info.width, info.height, job.fit, job.pos_y, zoom=zoom)
        layer = render_text_layer(info.width, info.height, job.text) if job.text.mode == "write" else None
        with_out = resolve_outline(orig, job.text) if job.text.mode == "copy" else False
        res = compose(bg, orig, job.text, layer, with_out)

    if wm and wm.enabled:
        res = apply_layer(res, render_watermark(info.width, info.height, wm))
    return orig, res


def video_encoder() -> list[str]:
    """Escolhe o codificador H.264 mais rápido disponível nesta máquina."""
    global _ENCODER_CACHE
    if _ENCODER_CACHE is not None:
        return list(_ENCODER_CACHE)
    if os.environ.get("EDITOR_REELS_CPU") == "1":
        _ENCODER_CACHE = _encoder_opts("libx264")
        return list(_ENCODER_CACHE)

    for enc in _HW_ENCODERS:
        opts = _encoder_opts(enc)
        cmd = [FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=320x240:d=0.3", *opts, "-f", "null", "-"]
        try:
            r = subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW, timeout=8)
            if r.returncode == 0:
                _ENCODER_CACHE = opts
                return list(opts)
        except Exception:
            pass
    _ENCODER_CACHE = _encoder_opts("libx264")
    return list(_ENCODER_CACHE)


def _encoder_opts(enc: str, crf: int = 19) -> list[str]:
    if enc == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", str(crf), "-b:v", "0", "-profile:v", "high", "-pix_fmt", "yuv420p"]
    if enc == "h264_qsv":
        return ["-c:v", "h264_qsv", "-preset", "faster", "-global_quality", str(crf), "-pix_fmt", "nv12"]
    if enc == "h264_amf":
        return ["-c:v", "h264_amf", "-quality", "speed", "-rc", "cqp", "-qp_i", str(crf), "-qp_p", str(crf), "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p"]


def encode_args(clean: bool = True) -> list[str]:
    args = [*video_encoder(), "-movflags", "+faststart"]
    if clean:
        args += ["-map_metadata", "-1", "-map_chapters", "-1"]
    return args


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
    except OSError:
        pass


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
        capture_output=True, text=True, encoding="utf-8", errors="ignore",
        creationflags=NO_WINDOW,
    )
    try:
        arr = json.loads(res.stdout or "[]")
        if not arr:
            return {}
        return {k: str(v) for k, v in arr[0].items() if not k.startswith("SourceFile")}
    except Exception:
        return {}


def probe_codec(path: str | Path) -> str:
    res = subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="ignore",
        creationflags=NO_WINDOW,
    )
    return (res.stdout or "").strip().lower()


def clean_video(src: str | Path, dst: str | Path) -> None:
    """Limpeza completa de vídeo sem recodificar (cópia de fluxos + remoção de metadados)."""
    dst_p = Path(dst)
    dst_p.parent.mkdir(parents=True, exist_ok=True)
    codec = probe_codec(src)
    cmd = [
        FFMPEG, "-y", "-v", "error", "-i", str(src),
        "-map", "0:v:0", "-map", "0:a?",
        "-c", "copy",
        "-map_metadata", "-1", "-map_chapters", "-1",
        "-fflags", "+bitexact",
        "-metadata:s:v", "handler_name=",
        "-metadata:s:a", "handler_name=",
        "-movflags", "+faststart",
    ]
    if codec == "h264":
        cmd += ["-bsf:v", "filter_units=remove_types=6"]
    cmd.append(str(dst_p))
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
    if res.returncode != 0:
        raise RuntimeError(res.stderr or "ffmpeg falhou")
    exiftool_clean(dst_p)


def clean_image(src: str | Path, dst: str | Path) -> None:
    """Regrava pixels da imagem sem EXIF/GPS/software e limpa via ExifTool."""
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


def render(
    job: Job,
    out_path: str | Path,
    wm: Watermark | None = None,
    clean: bool = True,
    progress_cb: Callable[[float], None] | None = None,
    cancel_cb: Callable[[], bool] | None = None,
) -> Path:
    """Gera o Reels final: intro com foto nova + restante do vídeo original + áudio original."""
    info = job.info or probe(job.reel)
    cut = max(0.2, min(job.cut, max(0.3, info.duration - 0.1)))
    photo_bgr = load_photo(job.photo)
    text_layer = render_text_layer(info.width, info.height, job.text) if job.text.mode == "write" else None

    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="reels_"))
    intro_path = tmp_dir / "intro.mkv"

    try:
        total_intro = max(1, int(round(cut * info.fps)))
        enc_cmd = [
            FFMPEG, "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "bgr24",
            "-s", f"{info.width}x{info.height}", "-r", str(info.fps),
            "-i", "-",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "10", "-pix_fmt", "yuv420p",
            str(intro_path),
        ]
        enc_proc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW)
        assert enc_proc.stdin is not None

        cache = ComposeCache()
        with_out: bool | None = None
        vf = f"fps={info.fps},scale={info.width}:{info.height}"
        frames_gen = _ffmpeg_frames(job.reel, info.width, info.height, vf, extra_args=["-t", f"{cut:.3f}"])
        written = 0
        for idx, orig in enumerate(frames_gen):
            if cancel_cb and cancel_cb():
                enc_proc.kill()
                raise Cancelled()
            if with_out is None:
                with_out = resolve_outline(orig, job.text) if job.text.mode == "copy" else False
            zoom = 1.0 + (0.06 * (idx / max(1, total_intro - 1))) if job.kenburns else 1.0
            bg = fit_photo(photo_bgr, info.width, info.height, job.fit, job.pos_y, zoom=zoom)
            frame = cache.compose(bg, orig, job.text, text_layer, with_out)
            enc_proc.stdin.write(frame.tobytes())
            written += 1
            if progress_cb:
                progress_cb(min(0.6, 0.6 * (written / total_intro)))

        while written < total_intro and cache.last_out is not None:
            enc_proc.stdin.write(cache.last_out.tobytes())
            written += 1

        enc_proc.stdin.close()
        stderr_bytes = enc_proc.stderr.read() if enc_proc.stderr else b""
        if enc_proc.wait() != 0:
            raise RuntimeError(f"Falha ao montar a parte da foto: {stderr_bytes.decode('utf-8', 'ignore')}")

        if cancel_cb and cancel_cb():
            raise Cancelled()

        inputs = ["-i", str(intro_path), "-i", str(job.reel)]
        wm_layer = render_watermark(info.width, info.height, wm) if (wm and wm.enabled) else None
        fc = (
            f"[1:v]trim=start={cut:.4f},setpts=PTS-STARTPTS,fps={info.fps},setsar=1,format=yuv420p[b];"
            f"[0:v]setsar=1,format=yuv420p[a];[a][b]concat=n=2:v=1"
        )
        if wm_layer is not None:
            wm_path = tmp_dir / "marca.png"
            cv2.imwrite(str(wm_path), wm_layer)
            inputs += ["-loop", "1", "-i", str(wm_path)]
            fc += "[c];[c][2:v]overlay=0:0:shortest=1:format=auto,format=yuv420p[v]"
        else:
            fc += "[v]"

        final_cmd = [FFMPEG, "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[v]"]
        if info.has_audio:
            final_cmd += ["-map", "1:a:0", "-c:a", "copy"]
        final_cmd += [*encode_args(clean), str(out_p)]

        res = subprocess.run(final_cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
        if res.returncode != 0:
            raise RuntimeError(res.stderr or "Erro ao gerar vídeo final")
        if clean:
            exiftool_clean(out_p)
        if progress_cb:
            progress_cb(1.0)
        return out_p
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
