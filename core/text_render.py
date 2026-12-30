"""Renderização de camadas de texto com emojis coloridos, quebra em até 3 linhas e sincronia FFmpeg (Fase 4 — Etapa 5)."""
from __future__ import annotations

import hashlib
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from PIL import Image, ImageDraw, ImageFont

import app_logging
import emojis

logger = app_logging.get_logger(__name__)

RAIZ = Path(__file__).resolve().parents[1]
ASSETS_FONTS_DIR = RAIZ / "assets" / "fonts"

_SYSTEM_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/google-noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
)

_COLOR_EMOJI_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
    "/usr/share/fonts/google-noto-emoji/NotoColorEmoji.ttf",
    "/usr/share/fonts/noto-color-emoji/NotoColorEmoji.ttf",
    "/usr/share/fonts/truetype/seguiemj.ttf",
    "C:/Windows/Fonts/seguiemj.ttf",
)

# Paleta vibrante determinística para fallback headless de emojis (nunca caixa vazia/tofu)
_EMOJI_COLOR_HINTS: dict[str, tuple[tuple[int, int, int], tuple[int, int, int], str]] = {
    "🔥": ((255, 115, 29), (255, 224, 71), "flame"),
    "👀": ((248, 250, 252), (59, 130, 246), "eyes"),
    "✨": ((250, 204, 21), (254, 249, 195), "spark"),
    "👇": ((251, 191, 36), (217, 119, 6), "down"),
    "😏": ((251, 191, 36), (180, 83, 9), "smile"),
    "🤭": ((251, 191, 36), (244, 114, 182), "smile"),
    "⚡": ((250, 204, 21), (234, 88, 12), "bolt"),
    "🎯": ((239, 68, 68), (248, 250, 252), "target"),
    "💬": ((96, 165, 250), (241, 245, 249), "bubble"),
    "❤": ((239, 68, 68), (254, 202, 202), "heart"),
    "🤍": ((241, 245, 249), (148, 163, 184), "heart"),
    "🖤": ((51, 65, 85), (148, 163, 184), "heart"),
    "📌": ((239, 68, 68), (203, 213, 225), "pin"),
}


@dataclass
class RenderedTrackOverlay:
    track_id: int
    png_path: str
    x: int
    y: int
    w: int
    h: int
    t_start: float
    t_end: float
    lines: list[str]
    font_size: int
    font_path: str
    max_line_width: float


def list_font_pool(fonts_dir: str | Path = ASSETS_FONTS_DIR) -> list[str]:
    """Retorna pool de fontes em `assets/fonts/` + fallbacks bold do sistema."""
    pool: list[str] = []
    d = Path(fonts_dir)
    if d.is_dir():
        for ext in ("*.ttf", "*.otf"):
            for fp in sorted(d.glob(ext)):
                pool.append(str(fp))
    if not pool:
        for cand in _SYSTEM_FONT_CANDIDATES:
            if Path(cand).is_file():
                pool.append(cand)
    if not pool:
        try:
            res = subprocess.run(
                ["fc-match", "-f", "%{file}", "sans:bold"],
                capture_output=True,
                text=True,
                timeout=4,
            )
            p = (res.stdout or "").strip()
            if p and Path(p).is_file():
                pool.append(p)
        except Exception as exc:
            logger.debug("fc-match indisponível para pool de fontes: %s", exc)
    return pool


def pick_video_font(video_seed: str | int, *, fonts_dir: str | Path = ASSETS_FONTS_DIR, variant_offset: int = 0) -> str:
    """Seleciona de forma consistente (determinística) uma fonte do pool para o vídeo."""
    pool = list_font_pool(fonts_dir)
    if not pool:
        return ""
    digest = hashlib.sha256(f"{video_seed}:{variant_offset}".encode("utf-8")).digest()
    idx = int.from_bytes(digest[:4], "big") % len(pool)
    return pool[idx]


def _load_pil_font(font_path: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    sz = max(10, int(size))
    if font_path and Path(font_path).is_file():
        try:
            return ImageFont.truetype(font_path, sz)
        except Exception as exc:
            logger.debug("Falha ao abrir fonte '%s' tamanho %d: %s", font_path, sz, exc)
    for cand in _SYSTEM_FONT_CANDIDATES:
        if Path(cand).is_file():
            try:
                return ImageFont.truetype(cand, sz)
            except Exception as exc:
                logger.debug("Falha ao abrir fallback de fonte '%s': %s", cand, exc)
    return ImageFont.load_default()


def _render_emoji_rgba(cluster: str, px: int) -> Image.Image:
    """Renderiza cluster de emoji em RGBA colorido (Qt6 COLRv1 → NotoColorEmoji → fallback gráfico colorido).

    Garante que o emoji nunca saia como caixa vazia/tofu nem monocromático sem cor.
    """
    sz = max(16, int(px))

    # 1) Preferência: Qt6 `_qt_render_emoji` (COLRv1/CBDT nativo no Fedora/Windows)
    try:
        from core import _cv_pipeline

        qt_img = _cv_pipeline._qt_render_emoji(cluster, sz)
        if qt_img is not None:
            arr = qt_img.convert("RGBA")
            if arr.getbbox() is not None:
                return arr.resize((sz, sz), Image.Resampling.LANCZOS)
    except Exception as exc:
        logger.debug("Qt6 _qt_render_emoji indisponível neste ambiente: %s", exc)

    # 2) Fonte colorida bitmap (NotoColorEmoji / Segoe UI Emoji via PIL embedded_color)
    for epath in _COLOR_EMOJI_FONT_CANDIDATES:
        if not Path(epath).is_file():
            continue
        for try_sz in (109, sz):
            try:
                efont = ImageFont.truetype(epath, try_sz)
                canvas = Image.new("RGBA", (try_sz + 16, try_sz + 16), (0, 0, 0, 0))
                d = ImageDraw.Draw(canvas)
                d.text((8, 8), cluster, font=efont, embedded_color=True)
                bbox = canvas.getbbox()
                if bbox is not None:
                    cropped = canvas.crop(bbox)
                    return cropped.resize((sz, sz), Image.Resampling.LANCZOS)
            except Exception as exc:
                logger.debug("Fonte emoji '%s' falhou em %dpx: %s", epath, try_sz, exc)

    # 3) Fallback vetorial colorido em RGBA (nunca caixa vazia/tofu mesmo em ambiente headless puro)
    base = emojis.strip_emoji_modifiers(cluster)
    hint = _EMOJI_COLOR_HINTS.get(cluster) or _EMOJI_COLOR_HINTS.get(base)
    if hint is None:
        hval = int.from_bytes(hashlib.sha256(cluster.encode("utf-8")).digest()[:3], "big")
        c1 = (80 + (hval & 0x7F), 90 + ((hval >> 8) & 0x7F), 100 + ((hval >> 16) & 0x7F))
        c2 = (min(255, c1[0] + 65), min(255, c1[1] + 55), min(255, c1[2] + 35))
        shape = "spark"
    else:
        c1, c2, shape = hint

    img = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = max(1, sz // 10)
    x0, y0, x1, y1 = pad, pad, sz - pad, sz - pad
    cx, cy = sz // 2, sz // 2

    if shape == "flame":
        d.polygon([(cx, y0), (x1, cy + sz // 8), (cx + sz // 5, y1), (cx - sz // 5, y1), (x0, cy + sz // 8)], fill=(*c1, 255))
        d.ellipse([cx - sz // 5, cy - sz // 10, cx + sz // 5, y1 - pad], fill=(*c2, 255))
    elif shape == "eyes":
        ew = max(4, (x1 - x0) // 2 - 1)
        d.ellipse([x0, y0 + sz // 8, x0 + ew, y1 - sz // 8], fill=(*c1, 255), outline=(30, 41, 59, 255), width=max(1, sz // 16))
        d.ellipse([x1 - ew, y0 + sz // 8, x1, y1 - sz // 8], fill=(*c1, 255), outline=(30, 41, 59, 255), width=max(1, sz // 16))
        pr = max(2, ew // 3)
        d.ellipse([x0 + ew // 2 - pr // 2, cy - pr, x0 + ew // 2 + pr, cy + pr], fill=(*c2, 255))
        d.ellipse([x1 - ew // 2 - pr // 2, cy - pr, x1 - ew // 2 + pr, cy + pr], fill=(*c2, 255))
    elif shape == "heart":
        r = max(3, (x1 - x0) // 4)
        d.ellipse([x0, y0, x0 + 2 * r, y0 + 2 * r], fill=(*c1, 255))
        d.ellipse([x1 - 2 * r, y0, x1, y0 + 2 * r], fill=(*c1, 255))
        d.polygon([(x0, y0 + r), (x1, y0 + r), (cx, y1)], fill=(*c1, 255))
        d.ellipse([x0 + r // 2, y0 + r // 3, x0 + r, y0 + r], fill=(*c2, 200))
    else:
        d.ellipse([x0, y0, x1, y1], fill=(*c1, 255), outline=(*c2, 255), width=max(1, sz // 12))
        d.ellipse([cx - sz // 5, cy - sz // 5, cx + sz // 5, cy + sz // 5], fill=(*c2, 240))
    return img


def measure_segment_line(
    line: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    font_size: int,
    draw: ImageDraw.ImageDraw,
) -> float:
    total = 0.0
    for seg, is_e in emojis.split_text_and_emojis(line):
        if is_e:
            total += len(emojis.extract_emoji_clusters(seg)) * float(font_size) * 1.08
        else:
            total += float(draw.textlength(seg, font=font))
    return total


def wrap_text_max_lines(
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    font_size: int,
    max_width: float,
    *,
    max_lines: int = 3,
) -> tuple[list[str], float, bool]:
    """Quebra texto em até `max_lines` linhas respeitando `max_width`.

    Retorna `(linhas, largura_max_obtida, coube_sem_overflow)`.
    """
    draw = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    raw = str(text or "").replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    if not raw.strip():
        return [], 0.0, True

    lines: list[str] = []
    for para in raw.split("\n"):
        clean_para = " ".join(para.split())
        if not clean_para:
            lines.append("")
            continue
        words = clean_para.split(" ")
        cur = ""
        for w in words:
            cand = f"{cur} {w}".strip() if cur else w
            if measure_segment_line(cand, font, font_size, draw) <= max_width:
                cur = cand
            else:
                if cur:
                    lines.append(cur)
                    cur = w
                else:
                    lines.append(w)
                    cur = ""
        if cur:
            lines.append(cur)

    # Quando o texto tem parágrafos explícitos, permite respeitar o número de linhas do usuário
    explicit_lines = len(raw.split("\n"))
    eff_max_lines = max(max_lines, explicit_lines)
    fits = len(lines) <= eff_max_lines
    if not fits:
        merged = lines[: eff_max_lines - 1] + [" ".join(ln for ln in lines[eff_max_lines - 1 :] if ln)]
        lines = merged

    max_w_used = max((measure_segment_line(ln, font, font_size, draw) for ln in lines if ln), default=0.0)
    fits = fits and (max_w_used <= max_width + 0.5)
    return lines, max_w_used, fits


def fit_text_to_box(
    text: str,
    box_w: int,
    box_h: int,
    font_path: str,
    *,
    width_ratio: float = 0.90,
    min_font_px: int = 28,
    max_font_px: int = 84,
    max_lines: int = 3,
) -> tuple[int, list[str], float, bool]:
    """Calcula maior tamanho de fonte que cabe em `width_ratio` da largura do box em até `max_lines` linhas."""
    target_w = max(40.0, float(box_w) * float(width_ratio))
    target_h = max(40.0, float(box_h) * 1.35)
    start_sz = max(min_font_px, min(max_font_px, int(round(max(box_h * 0.48, min_font_px)))))

    best: tuple[int, list[str], float, bool] | None = None
    # Busca decrescente até min_font_px primeiro
    for sz in range(start_sz, min_font_px - 1, -2):
        font = _load_pil_font(font_path, sz)
        lines, lw, fits = wrap_text_max_lines(text, font, sz, target_w, max_lines=max_lines)
        total_h = len(lines) * int(round(sz * 1.24))
        if fits and total_h <= max(target_h, len(lines) * sz * 1.24):
            return sz, lines, lw, True
        best = (sz, lines, lw, False)

    # Se texto muito longo em box estreito não coube nem em min_font_px, reduz suavemente para não vazar 90%
    for sz in range(min_font_px - 2, 13, -2):
        font = _load_pil_font(font_path, sz)
        lines, lw, fits = wrap_text_max_lines(text, font, sz, target_w, max_lines=max_lines)
        if fits:
            return sz, lines, lw, True
        best = (sz, lines, lw, False)

    assert best is not None
    return best


def render_track_image(
    text: str,
    box_x: int,
    box_y: int,
    box_w: int,
    box_h: int,
    frame_w: int,
    frame_h: int,
    *,
    video_seed: str | int = "default",
    style: str = "outline",  # "outline" | "pill"
    text_color: tuple[int, int, int] = (255, 255, 255),
    stroke_color: tuple[int, int, int] = (0, 0, 0),
    pill_color: tuple[int, int, int] = (15, 17, 23),
    pill_opacity: float = 0.75,
    stroke_width: int = 3,
    min_font_px: int = 28,
    max_lines: int = 3,
    horizontal_jitter_px: int = 0,
    font_path: str = "",
    variant_offset: int = 0,
) -> tuple[Image.Image, dict]:
    """Renderiza imagem RGBA recortada com tipografia nítida, contorno 3px ou pílula 0.75 e emojis coloridos."""
    chosen_font = font_path or pick_video_font(video_seed, variant_offset=variant_offset)
    fit_w = max(120, min(frame_w, int(box_w)))
    fit_h = max(44, min(frame_h, int(box_h)))
    font_px, lines, max_lw, fits = fit_text_to_box(
        text,
        fit_w,
        fit_h,
        chosen_font,
        width_ratio=0.90,
        min_font_px=min_font_px,
        max_lines=max_lines,
    )
    font = _load_pil_font(chosen_font, font_px)
    line_h = int(round(font_px * 1.24))
    pad_x = max(16, int(round(font_px * 0.45)))
    pad_y = max(10, int(round(font_px * 0.30)))

    canvas_w = max(2, min(frame_w, int(round(max_lw + pad_x * 2 + stroke_width * 2))))
    canvas_h = max(2, min(frame_h, int(round(len(lines) * line_h + pad_y * 2 + stroke_width * 2))))
    img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if style == "pill":
        alpha = max(0, min(255, int(round(float(pill_opacity) * 255))))
        radius = max(10, min(24, canvas_h // 4))
        draw.rounded_rectangle([0, 0, canvas_w - 1, canvas_h - 1], radius=radius, fill=(*pill_color, alpha))

    y_cursor = pad_y
    sw = max(1, int(stroke_width)) if style != "pill" else 0
    for ln in lines:
        lw = measure_segment_line(ln, font, font_px, draw)
        x_cursor = max(float(pad_x), (canvas_w - lw) / 2.0)
        for seg, is_e in emojis.split_text_and_emojis(ln):
            if is_e:
                for cl in emojis.extract_emoji_clusters(seg):
                    e_sz = max(16, int(round(font_px * 1.02)))
                    e_img = _render_emoji_rgba(cl, e_sz)
                    ey = int(round(y_cursor + (line_h - e_sz) / 2.0))
                    img.alpha_composite(e_img, (int(round(x_cursor)), max(0, ey)))
                    x_cursor += float(font_px) * 1.08
            else:
                draw.text(
                    (x_cursor, y_cursor),
                    seg,
                    font=font,
                    fill=(*text_color, 255),
                    stroke_width=sw,
                    stroke_fill=(*stroke_color, 255) if sw > 0 else None,
                )
                x_cursor += float(draw.textlength(seg, font=font))
        y_cursor += line_h

    # Posição na mesma faixa vertical do box original e até ±60px horizontal
    jitter = max(-60, min(60, int(horizontal_jitter_px)))
    orig_cx = box_x + box_w / 2.0 + jitter
    orig_cy = box_y + box_h / 2.0
    out_x = int(round(max(0.0, min(float(frame_w - canvas_w), orig_cx - canvas_w / 2.0))))
    out_y = int(round(max(0.0, min(float(frame_h - canvas_h), orig_cy - canvas_h / 2.0))))

    meta = {
        "x": out_x,
        "y": out_y,
        "w": canvas_w,
        "h": canvas_h,
        "lines": lines,
        "font_size": font_px,
        "font_path": chosen_font,
        "max_line_width": round(max_lw, 2),
        "fits": fits,
    }
    return img, meta


def render_tracks_to_overlays(
    tracks: Sequence,
    out_dir: str | Path,
    frame_w: int,
    frame_h: int,
    *,
    video_seed: str | int = "default",
    style: str = "outline",
) -> list[RenderedTrackOverlay]:
    """Renderiza cada track em PNG RGBA pronto para `overlay` sincronizado no FFmpeg."""
    d = Path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    results: list[RenderedTrackOverlay] = []

    for tr in tracks:
        txt = (getattr(tr, "rewritten", "") or "").strip() or (tr.primary_text() if hasattr(tr, "primary_text") else "")
        if not txt:
            continue
        use_alt = bool(getattr(tr, "fallback_style", False))
        t_color = (255, 240, 175) if use_alt else (255, 255, 255)
        img, meta = render_track_image(
            txt,
            int(tr.x),
            int(tr.y),
            int(tr.w),
            int(tr.h),
            frame_w,
            frame_h,
            video_seed=video_seed,
            style="pill" if use_alt else style,
            text_color=t_color,
            variant_offset=1 if use_alt else 0,
        )
        png_path = d / f"track_{int(tr.track_id):02d}.png"
        img.save(png_path, format="PNG")
        results.append(
            RenderedTrackOverlay(
                track_id=int(tr.track_id),
                png_path=str(png_path),
                x=int(meta["x"]),
                y=int(meta["y"]),
                w=int(meta["w"]),
                h=int(meta["h"]),
                t_start=float(tr.t_start),
                t_end=float(tr.t_end),
                lines=list(meta["lines"]),
                font_size=int(meta["font_size"]),
                font_path=str(meta["font_path"]),
                max_line_width=float(meta["max_line_width"]),
            )
        )
    return results


def build_overlay_filters(
    overlays: Sequence[RenderedTrackOverlay],
    video_in_label: str,
    first_overlay_input_idx: int,
    *,
    prefix: str = "txtov",
) -> tuple[list[str], str]:
    """Encadeia filtros `overlay` com `enable='between(t,t_start,t_end)'` após o color grading."""
    if not overlays:
        return [], video_in_label
    parts: list[str] = []
    cur = video_in_label
    for i, ov in enumerate(overlays):
        in_idx = first_overlay_input_idx + i
        out_lbl = f"[{prefix}_{i}]"
        parts.append(
            f"{cur}[{in_idx}:v]overlay=x={int(ov.x)}:y={int(ov.y)}:"
            f"enable='between(t,{ov.t_start:.3f},{ov.t_end:.3f})'{out_lbl}"
        )
        cur = out_lbl
    return parts, cur
