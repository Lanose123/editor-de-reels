"""Motor de criação de Reels em lote a partir de áudios, imagens e legendas."""
from __future__ import annotations

import csv
import io
import itertools
import json
import os
import random
import re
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
import projeto

RAIZ = Path(__file__).resolve().parent
BUILTIN_AUDIOS_DIR = RAIZ / "assets" / "audios"
REELS_SOURCE_DIRS = (RAIZ / "reels-a-serem-utilizados", RAIZ / "reels-a-serem-usados")
AUDIO_EXTS = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac")
VIDEO_EXTS = (".mp4", ".mov", ".m4v", ".webm", ".mkv")
MEDIA_AUDIO_EXTS = AUDIO_EXTS + VIDEO_EXTS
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


def list_reels_audio_sources(base_dir: str | Path | None = None) -> list[str]:
    """Lista áudios e vídeos com faixa de áudio em `reels-a-serem-utilizados` / `reels-a-serem-usados`."""
    dirs = (Path(base_dir),) if base_dir else REELS_SOURCE_DIRS
    found: list[str] = []
    seen: set[str] = set()
    for d in dirs:
        if not d.exists() or not d.is_dir():
            continue
        for p in sorted(d.rglob("*")):
            if p.is_file() and p.suffix.lower() in MEDIA_AUDIO_EXTS:
                rp = str(p)
                if rp not in seen:
                    seen.add(rp)
                    found.append(rp)
    return found


def resolve_audio_source(path_str: str, base_dir: str | Path | None = None) -> str:
    """Resolve caminho de áudio de forma retrocompatível entre pastas legadas e `reels-a-serem-utilizados`."""
    if not path_str:
        return ""
    p = Path(path_str)
    if p.exists():
        return str(p)
    name = p.name
    if not name:
        return path_str
    search_dirs = list((Path(base_dir),) if base_dir else REELS_SOURCE_DIRS) + [BUILTIN_AUDIOS_DIR]
    for d in search_dirs:
        if not d.exists():
            continue
        direct = d / name
        if direct.is_file():
            return str(direct)
        for cand in d.rglob(name):
            if cand.is_file():
                return str(cand)
    return path_str


def link_reels_audios(
    items: list[BatchItem],
    audios: list[str] | None = None,
    only_missing: bool = True,
) -> int:
    """Vincula áudios de `reels-a-serem-utilizados` / `reels-a-serem-usados` aos itens do lote."""
    pool = list(audios) if audios else list_reels_audio_sources()
    if not pool:
        return 0
    linked = 0
    for idx, it in enumerate(items):
        cur = resolve_audio_source(it.audio) if it.audio else ""
        if cur and Path(cur).exists():
            it.audio = cur
            if only_missing:
                continue
        it.audio = pool[idx % len(pool)]
        linked += 1
    return linked


def probe_audio_duration(path: str | Path) -> float:
    resolved = resolve_audio_source(str(path)) if path else ""
    if not resolved or not Path(resolved).exists():
        return 5.0
    try:
        res = subprocess.run(
            [
                core.FFPROBE, "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                resolved,
            ],
            capture_output=True, text=True, creationflags=NO_WINDOW,
        )
        val = float((res.stdout or "").strip() or 5.0)
        return max(0.5, val)
    except Exception:
        return 5.0


def _normalize_linebreaks(text: str) -> str:
    """Normaliza CRLF e marcadores literais de quebra (\\n ou /n) preservando parágrafos."""
    s = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"[ \t]*\\n[ \t]*", "\n", s)
    s = re.sub(r"(?<!\w)[ \t]*/n(?=\s|$|[A-ZÀ-Úa-zà-ú0-9“\"'(])[ \t]*", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s


def _clean_caption(text: str, sanitize: bool = True) -> str:
    txt = _normalize_linebreaks(text).strip()
    if not txt:
        return ""
    if sanitize and projeto.has_leetspeak_or_spam(txt):
        txt = projeto.sanitize_hook_phrase(txt)
    return txt.strip()


def load_captions_file(path: str | Path, sanitize: bool = True) -> list[str]:
    """Importa legendas de TXT, CSV, JSON ou .reelsproj com sanitização anti-leetspeak."""
    p = Path(path)
    if not p.exists():
        return []
    raw = p.read_text(encoding="utf-8", errors="ignore")
    suf = p.suffix.lower()
    out: list[str] = []

    if suf in (".json", ".reelsproj"):
        data = json.loads(raw)
        if isinstance(data, list):
            for entry in data:
                if isinstance(entry, dict):
                    val = entry.get("phrase") or entry.get("caption") or entry.get("legenda") or ""
                else:
                    val = str(entry)
                c = _clean_caption(val, sanitize=sanitize)
                if c:
                    out.append(c)
        elif isinstance(data, dict):
            if "reels" in data and isinstance(data.get("reels"), list):
                for item in data.get("reels", []):
                    if not isinstance(item, dict):
                        continue
                    t = item.get("text") or {}
                    c = _clean_caption(str(t.get("phrase", "") or item.get("caption", "")), sanitize=sanitize)
                    if c:
                        out.append(c)
            elif "captions" in data and isinstance(data.get("captions"), list):
                for entry in data.get("captions", []):
                    val = entry.get("phrase", "") if isinstance(entry, dict) else str(entry)
                    c = _clean_caption(val, sanitize=sanitize)
                    if c:
                        out.append(c)
            else:
                batch_items = ((data.get("info") or {}).get("batch") or {}).get("items") or []
                for b_item in batch_items:
                    if not isinstance(b_item, dict):
                        continue
                    blocks = b_item.get("text_blocks") or []
                    txt = "\n".join(str(b.get("text", "")).strip() for b in blocks if str(b.get("text", "")).strip())
                    if not txt:
                        txt = str(b_item.get("caption", ""))
                    c = _clean_caption(txt, sanitize=sanitize)
                    if c:
                        out.append(c)
        return out

    if suf == ".csv":
        # StringIO com newline="" preserva quebras de linha e parágrafos dentro de células entre aspas
        rows = list(csv.reader(io.StringIO(raw, newline="")))
        if not rows:
            return []
        col_idx = 0
        start = 0
        hdr = [h.strip().lower() for h in rows[0]]
        for key in ("phrase", "caption", "legenda", "texto", "hook"):
            if key in hdr:
                col_idx = hdr.index(key)
                start = 1
                break
        if start == 0 and hdr and hdr[0] in ("index", "idx", "id", "#") and len(hdr) > 1:
            col_idx = 1
            start = 1
        for row in rows[start:]:
            if len(row) > col_idx and row[col_idx].strip():
                c = _clean_caption(row[col_idx], sanitize=sanitize)
                if c:
                    out.append(c)
        return out

    # TXT: suporta blocos separados por '---' ou linhas simples
    if "\n---\n" in raw:
        chunks = [blk.strip() for blk in raw.split("\n---\n")]
    else:
        chunks = [ln.strip() for ln in raw.splitlines()]
    for ch in chunks:
        c = _clean_caption(ch, sanitize=sanitize)
        if c:
            out.append(c)
    return out


def export_captions_file(path: str | Path, captions: list[str], sanitize: bool = True) -> Path:
    """Exporta legendas para TXT, CSV ou JSON usando escrita atômica (.tmp + os.replace())."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    cleaned = [c for c in (_clean_caption(x, sanitize=sanitize) for x in captions) if c]
    suf = p.suffix.lower()

    if suf == ".json":
        content = json.dumps({"versao": 1, "captions": cleaned}, ensure_ascii=False, indent=2)
    elif suf == ".csv":
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["index", "phrase"])
        for idx, cap in enumerate(cleaned):
            w.writerow([idx, cap])
        content = buf.getvalue()
    else:
        if any("\n" in c for c in cleaned):
            content = "\n---\n".join(cleaned) + ("\n---\n" if len(cleaned) == 1 else "\n")
        else:
            content = "\n".join(cleaned) + ("\n" if cleaned else "")

    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, p)
    return p


def import_captions_into_reelsproj(
    captions_path: str | Path,
    reelsproj_path: str | Path,
    dst_path: str | Path | None = None,
    sanitize: bool = True,
    min_cut_kenburns: float = 3.5,
) -> dict:
    """Importa legendas (TXT/CSV/JSON/.reelsproj) para dentro de um `.reelsproj` preservando layout/mídia."""
    caps = load_captions_file(captions_path, sanitize=sanitize)
    if not caps:
        raise ValueError("Nenhuma legenda válida encontrada no arquivo informado.")
    phrases_map = {idx: cap for idx, cap in enumerate(caps)}
    return projeto.processar_ganchos_reelsproj(
        src_path=reelsproj_path,
        dst_path=dst_path or reelsproj_path,
        phrases_by_index=phrases_map,
        min_cut_kenburns=min_cut_kenburns,
        sanitize=sanitize,
    )


def export_captions_from_reelsproj(
    reelsproj_path: str | Path,
    out_path: str | Path,
    sanitize: bool = True,
) -> dict:
    """Extrai todas as legendas de um `.reelsproj` e exporta para TXT/CSV/JSON de forma atômica."""
    src = Path(reelsproj_path)
    data = json.loads(src.read_text(encoding="utf-8"))
    if data.get("formato") != projeto.FORMATO:
        raise ValueError("Este arquivo não é um projeto do Editor de Reels.")
    caps: list[str] = []
    for item in data.get("reels") or []:
        if not isinstance(item, dict):
            continue
        t = item.get("text") or {}
        caps.append(str(t.get("phrase", "")))
    out = export_captions_file(out_path, caps, sanitize=sanitize)
    return {"total": len(caps), "output_path": str(out)}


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
_TEXT_LAYER_CACHE: OrderedDict[tuple, tuple[np.ndarray, list[tuple[float, float, float, float]]]] = OrderedDict()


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


def _apply_kenburns_zoom(frame: np.ndarray, zoom: float) -> np.ndarray:
    """Aplica zoom suave centralizado (Ken Burns ao vivo) mantendo dimensões originais."""
    if zoom <= 1.0005:
        return frame
    h, w = frame.shape[:2]
    cw = max(16, int(round(w / zoom)))
    ch = max(16, int(round(h / zoom)))
    x0 = max(0, (w - cw) // 2)
    y0 = max(0, (h - ch) // 2)
    crop = frame[y0 : y0 + ch, x0 : x0 + cw]
    return cv2.resize(crop, (w, h), interpolation=cv2.INTER_LINEAR)


def _get_blocks_layer(
    blocks: list[TextBlock],
    width: int,
    height: int,
) -> tuple[np.ndarray, list[tuple[float, float, float, float]]]:
    from PIL import Image, ImageDraw

    key = (
        int(width),
        int(height),
        tuple(
            (
                b.text,
                round(float(b.offset_x), 4),
                round(float(b.offset_y), 4),
                round(float(b.font_scale), 3),
                tuple(b.color),
            )
            for b in blocks
        ),
    )
    hit = _TEXT_LAYER_CACHE.get(key)
    if hit is not None:
        _TEXT_LAYER_CACHE.move_to_end(key)
        return hit

    layer_pil = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer_pil)
    rects: list[tuple[float, float, float, float]] = []
    for blk in blocks:
        wrapped = _wrap_responsive(blk.text, max_chars=24)
        lines = [ln for ln in wrapped.splitlines()]
        if not any(ln.strip() for ln in lines):
            rects.append(blk.rect)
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
        rects.append(
            (
                max(0.0, (min_x - pad_x) / width),
                max(0.0, (min_y - pad_y) / height),
                min(1.0, (max_x + pad_x) / width),
                min(1.0, (max_y + pad_y) / height),
            )
        )
    rgba = np.asarray(layer_pil)
    bgra = cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA)
    entry = (bgra, rects)
    _TEXT_LAYER_CACHE[key] = entry
    if len(_TEXT_LAYER_CACHE) > 32:
        _TEXT_LAYER_CACHE.popitem(last=False)
    return entry


def preview_batch_item(
    item: BatchItem,
    wm: core.Watermark | None = None,
    width: int = 1080,
    height: int = 1920,
    *,
    current_t: float = 0.0,
    duration: float = 5.0,
    anti_copy_cfg=None,
    frame_idx: int = 0,
) -> np.ndarray:
    frame = _get_adjusted_bg(item, width, height)
    if item.kenburns and current_t > 0.0:
        frac = max(0.0, min(1.0, float(current_t) / max(0.2, float(duration or 5.0))))
        frame = _apply_kenburns_zoom(frame, 1.0 + 0.08 * frac)

    blocks = item.ensure_blocks()
    if blocks:
        bgra, rects = _get_blocks_layer(blocks, width, height)
        for blk, r in zip(blocks, rects):
            blk.rect = r
        frame = core.apply_layer(frame, bgra)
    if wm and wm.enabled:
        wm_layer = core.render_watermark(width, height, wm)
        if wm_layer is not None:
            frame = core.apply_layer(frame, wm_layer)

    if anti_copy_cfg is not None and getattr(anti_copy_cfg, "enabled", False):
        import anti_copy

        frame = anti_copy.get_preview_engine().apply_preview_frame(
            frame,
            anti_copy_cfg,
            duration=max(0.5, float(duration or 5.0)),
            current_t=float(current_t),
            frame_idx=int(frame_idx),
            has_sensitive_text=bool(blocks),
        )
    return frame


def select_rotated_audios(
    count: int,
    *,
    scope: str = "default",
    cooldown_hours: float = 168.0,
    extra_files: list[str] | None = None,
) -> list[str]:
    """Seleciona faixas do catálogo unificado com rotação e cooldown anti-repetição."""
    import audio_catalog

    cat = audio_catalog.get_catalog()
    cat.scan_sources(extra_files=extra_files or [], probe_durations=False, save_after=True)
    tracks = cat.select_tracks(count, scope=scope, cooldown_hours=cooldown_hours, allow_fallback=True)
    return [t.path for t in tracks]


def render_batch_item(
    item: BatchItem,
    out_path: str | Path,
    wm: core.Watermark | None = None,
    clean: bool = True,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    anti_copy_cfg=None,
    normalize_audio: bool = True,
    progress_cb: Callable[[float], None] | None = None,
    cancel_cb: Callable[[], bool] | None = None,
) -> Path:
    if not (shutil.which(core.FFMPEG) or Path(core.FFMPEG).is_file()):
        raise RuntimeError("ffmpeg não encontrado no PATH. Instale o ffmpeg (ex.: sudo dnf install ffmpeg).")

    resolved_audio = resolve_audio_source(item.audio) if item.audio else ""
    has_audio = bool(resolved_audio and Path(resolved_audio).exists())
    dur = item.fixed_duration if (item.duration_mode == "fixed" or not has_audio) else probe_audio_duration(resolved_audio)
    dur = max(0.5, float(dur))

    import audio_catalog

    audio_norm_af = audio_catalog.build_audio_norm_filter(dur) if (has_audio and normalize_audio) else ""

    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="batch_reel_"))
    try:
        still_png = tmp_dir / "frame.png"
        frame = preview_batch_item(item, wm=wm, width=width, height=height)
        if not cv2.imwrite(str(still_png), frame):
            raise RuntimeError("Falha ao gravar frame temporário para exportação.")

        use_ac = bool(anti_copy_cfg is not None and getattr(anti_copy_cfg, "enabled", False))
        clean_eff = bool(clean or (use_ac and getattr(anti_copy_cfg, "clean_metadata", True)))
        enc_opts = core.encode_args(clean=clean_eff)

        if not use_ac:
            raw_mp4 = tmp_dir / "raw.mp4"

            def _build_cmd(cur_enc: list[str]) -> list[str]:
                if item.kenburns:
                    c_list = [core.FFMPEG, "-y", "-v", "error", "-i", str(still_png)]
                else:
                    c_list = [core.FFMPEG, "-y", "-v", "error", "-loop", "1", "-framerate", str(fps), "-i", str(still_png)]
                if has_audio:
                    c_list += ["-i", resolved_audio]
                c_list += ["-map", "0:v:0"]
                if has_audio:
                    c_list += ["-map", "1:a:0?"]
                if item.kenburns:
                    total_f = max(1, int(round(dur * fps)))
                    c_list += [
                        "-vf",
                        f"zoompan=z='min(zoom+0.0008,1.08)':d={total_f}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}",
                    ]
                c_list += ["-r", str(fps), "-t", f"{dur:.3f}"]
                c_list += cur_enc
                if has_audio:
                    if audio_norm_af:
                        c_list += ["-af", audio_norm_af]
                    c_list += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
                c_list.append(str(raw_mp4))
                return c_list

            if cancel_cb and cancel_cb():
                raise core.Cancelled()
            res = subprocess.run(_build_cmd(enc_opts), capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
            if res.returncode != 0 and hasattr(core, "is_hw_encoder") and core.is_hw_encoder(enc_opts):
                res = subprocess.run(_build_cmd(core.sw_encode_args(clean=clean_eff)), capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
            if res.returncode != 0:
                raise RuntimeError(res.stderr.strip() or f"ffmpeg retornou código {res.returncode}.")

            if progress_cb:
                progress_cb(0.85)
            if clean_eff:
                core.clean_video(raw_mp4, out_p)
            else:
                shutil.copy2(raw_mp4, out_p)
            if progress_cb:
                progress_cb(1.0)
            return out_p

        # Encode único com Anti-Cópia injetado no filter_complex (elimina raw->clean->anticopy)
        import anti_copy

        has_text = bool(anti_copy_cfg.has_sensitive_text) or bool(item.ensure_blocks())
        ac_eff = anti_copy.AntiCopyConfig.from_dict(anti_copy_cfg.to_dict())
        ac_eff.enabled = True
        ac_eff.has_sensitive_text = has_text
        ac_eff.seed = anti_copy_cfg.seed

        silences: list[tuple[float, float]] = []
        if ac_eff.micro_cuts_silences and has_audio and dur >= 2.2:
            silences = anti_copy.detect_silences(
                resolved_audio,
                duration=dur,
                ffmpeg_bin=core.FFMPEG,
                min_duration=ac_eff.silence_min_duration,
            )

        plan = anti_copy.build_anti_copy_plan(
            dur,
            has_audio=has_audio,
            silences=silences,
            cfg=ac_eff,
            attempt=1,
        )

        inputs: list[str] = (
            ["-i", str(still_png)]
            if item.kenburns
            else ["-loop", "1", "-framerate", str(fps), "-i", str(still_png)]
        )
        next_idx = 1
        if has_audio:
            inputs += ["-i", resolved_audio]
            audio_idx = next_idx
            next_idx += 1
        else:
            audio_idx = None

        ov_idx: int | None = None
        if ac_eff.light_overlay:
            ac_ov = anti_copy.build_overlay_png(
                tmp_dir / "ac_ov.png",
                width,
                height,
                text=ac_eff.overlay_text,
                opacity=plan.overlay_opacity,
                seed=plan.overlay_seed,
            )
            inputs += ["-loop", "1", "-i", str(ac_ov)]
            ov_idx = next_idx

        base_parts: list[str] = []
        if item.kenburns:
            total_f = max(1, int(round(dur * fps)))
            base_parts.append(
                f"[0:v]zoompan=z='min(zoom+0.0008,1.08)':d={total_f}:"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps},"
                f"setsar=1,format=yuv420p[v_base]"
            )
        else:
            base_parts.append(
                f"[0:v]trim=duration={dur:.4f},setpts=PTS-STARTPTS,"
                f"fps={fps},scale={width}:{height},setsar=1,format=yuv420p[v_base]"
            )

        a_base_label: str | None = None
        if audio_idx is not None:
            if audio_norm_af:
                base_parts.append(f"[{audio_idx}:a:0]{audio_norm_af}[a_base]")
            else:
                base_parts.append(f"[{audio_idx}:a:0]atrim=duration={dur:.4f},asetpts=PTS-STARTPTS[a_base]")
            a_base_label = "[a_base]"

        ac_parts, v_out, a_out = anti_copy.append_anti_copy_filters(
            "[v_base]",
            a_base_label,
            plan,
            width=width,
            height=height,
            fps=float(fps),
            overlay_input_idx=ov_idx,
            cfg=ac_eff,
            prefix="ac",
        )
        full_fc = ";".join(base_parts + ac_parts)
        tmp_out = out_p.parent / f"{out_p.stem}.batch_ac_tmp{out_p.suffix or '.mp4'}"

        def _build_ac_cmd(cur_enc: list[str]) -> list[str]:
            cmd = [
                core.FFMPEG, "-y", "-v", "error",
                *inputs,
                "-filter_complex", full_fc,
                "-map", v_out,
                "-r", str(fps),
            ]
            if a_out is not None:
                cmd += ["-map", a_out, "-c:a", "aac", "-b:a", "192k"]
            cmd += list(cur_enc)
            if clean_eff:
                cmd = anti_copy.ensure_clean_metadata_flags(cmd)
            cmd.append(str(tmp_out))
            return cmd

        try:
            if cancel_cb and cancel_cb():
                raise core.Cancelled()
            res = subprocess.run(_build_ac_cmd(enc_opts), capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
            if res.returncode != 0 and hasattr(core, "is_hw_encoder") and core.is_hw_encoder(enc_opts):
                res = subprocess.run(_build_ac_cmd(core.sw_encode_args(clean=clean_eff)), capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
            if res.returncode != 0 or not tmp_out.exists():
                raise RuntimeError(res.stderr.strip() or f"ffmpeg retornou código {res.returncode}.")
            if clean_eff:
                core.exiftool_clean(tmp_out)
            os.replace(tmp_out, out_p)
            if progress_cb:
                progress_cb(1.0)
            return out_p
        finally:
            if tmp_out.exists():
                try:
                    tmp_out.unlink()
                except OSError:
                    pass
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
