"""Editor de Reels em massa — lógica de processamento (vídeo, imagem e metadados)."""
from __future__ import annotations

import base64
import json
import os
import re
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

import app_logging

logger = app_logging.get_logger(__name__)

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
        except Exception as exc:
            logger.debug("Taxa de quadros inválida %r em ffprobe: %s", val, exc)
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


def detect_cut(path: str | Path, info: VideoInfo | None = None, search: float = 20.0) -> float:
    """Momento (s) em que a foto do começo acaba e entra o vídeo.

    Igual ao original: a foto é parada, então compara cada quadro com um quadro de
    referência da própria foto (o 4º quadro, já depois de qualquer fade-in do texto) e
    conta a FRAÇÃO de pixels que mudaram de verdade (> 28 níveis). Ruído de compressão
    e reels totalmente estáticos não disparam; quando entra o vídeo quase a imagem
    inteira muda (> 45%). Em transição suave (fade) volta até o começo dela.
    """
    info = info or probe(path)
    fps = 30.0
    w, h = 72, 128
    limit = min(search, info.duration or search)
    vf = f"fps={fps},scale={w}:{h},format=gray"
    frames = list(_ffmpeg_frames(path, w, h, vf, extra_args=["-t", str(limit)], pix_fmt="gray"))
    if len(frames) < 4:
        return round(min(3.0, info.duration / 2), 2)

    ref = frames[min(3, len(frames) - 1)].astype(np.int16)
    diffs = [float(np.mean(np.abs(f.astype(np.int16) - ref) > 28)) for f in frames]
    hit = next((i for i, d in enumerate(diffs) if i > 6 and d > 0.45), None)
    if hit is None:
        # Nada mudou de verdade: o Reels é todo parado. A foto nova vai até o fim.
        return round(info.duration, 3) if info.duration else round(len(frames) / fps, 3)

    base = float(np.median(diffs[3 : max(4, hit - 3)])) if hit > 8 else 0.0
    i = hit
    while i > 4 and diffs[i - 1] > base + 0.03:
        i -= 1
    return round(i / fps, 3)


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
    tolerance: int = 60
    outline: str = "auto"  # 'auto', 'on', 'off'
    boxed: bool = False
    boxes: list[tuple[int, int, int, int]] = field(default_factory=list)
    text: str = ""
    font_size: int = 54
    pos_y: float = 0.25
    color: tuple[int, int, int] = (255, 255, 255)
    style: str = "outline"  # 'outline', 'shadow', 'box'
    # Modo 'copy' com reescrita: a frase lida do Reels (OCR), editável pelo usuário, é
    # escrita de novo na foto nova no mesmo lugar/tamanho/estilo do original.
    rewrite: bool = True
    font_scale: float = 1.0  # escala da fonte na reescrita (ex.: 0.8 = 80% do tamanho original)
    phrase: str = ""  # texto que vai pro vídeo (editado pelo usuário); blocos separados por linha vazia
    ocr_text: str = ""  # o que o OCR leu, para saber se o usuário mexeu
    layouts: list[dict] = field(default_factory=list)  # posição/tamanho/estilo de cada bloco


def auto_text_boxes(frame_bgr: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Acha TODAS as frases: letras claras com borda escura (contorno/sombra), alinhadas em linhas.

    Mesma lógica do programa original:
    1) candidatos: manchas claras e pouco coloridas do tamanho de letra (tamanho relativo
       à altura do vídeo, sem limites fixos em pixels);
    2) só fica o que tem "cara de letra": a borda em volta é bem mais escura que o miolo
       (contorno/sombra) — roupa branca, parede ou tela de celular não passam;
    3) letras viram linhas (vizinhas na horizontal e com altura parecida) e linhas viram blocos;
    4) devolve os blocos com pelo menos 2 letras (frases curtas como "Eu:"), sem limite.
    Retorna caixas (x0, y0, x1, y1).
    """
    H, W = frame_bgr.shape[:2]
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    mn = frame_bgr.min(axis=2).astype(np.int16)
    mx = frame_bgr.max(axis=2).astype(np.int16)
    light = ((mn > 195) & ((mx - mn) < 60)).astype(np.uint8)
    max_h, min_h = H * 0.075, max(7, H // 160)
    ring_k = np.ones((5, 5), np.uint8)

    def candidates(mask: np.ndarray):
        n, lab, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        found: list[tuple[int, int, int, int, int, int]] = []
        for i in range(1, n):
            x, y, w, h, a = (int(v) for v in stats[i])
            if a < 15 or h < min_h or h > max_h or w > W * 0.25 or w > h * 4.5:
                continue
            fill = a / float(w * h)
            if fill > 0.85 and a > 300:  # retângulo cheio (tela, papel), não letra
                continue
            x0, y0, x1, y1 = max(0, x - 3), max(0, y - 3), min(W, x + w + 3), min(H, y + h + 3)
            m = (lab[y0:y1, x0:x1] == i).astype(np.uint8)
            ring = cv2.dilate(m, ring_k) & (1 - m)
            if ring.sum() == 0:
                continue
            g = gray[y0:y1, x0:x1]
            core_lum = float(g[m > 0].mean())
            ring_lum = float(g[ring > 0].mean())
            dark_ratio = float((g[ring > 0] < 110).mean())
            if dark_ratio < 0.3 and core_lum - ring_lum < 70:
                continue  # borda não é escura: roupa, parede, reflexo
            found.append((x, y, w, h, a, i))
        return found, lab

    letters, lab0 = candidates(light)
    # 2ª passada: letras encostadas em fundo claro (roupa branca, parede) se soltam
    # quando as áreas bem mais largas que o traço saem da máscara.
    half = _stroke_half(light, lab0, [t[5] for t in letters]) if len(letters) >= 3 else 0.0
    if half <= 0:
        half = max(2.5, H * 0.0035)
    extra, _ = candidates(_strip_wide(light, half * 1.5 + 1))
    for L in extra:
        if not any(
            L[0] < t[0] + t[2] and t[0] < L[0] + L[2] and L[1] < t[1] + t[3] and t[1] < L[1] + L[3]
            for t in letters
        ):
            letters.append(L)

    if len(letters) < 2:
        return []

    letters.sort(key=lambda t: (t[1] + t[3] / 2, t[0]))
    lines: list[dict] = []
    for L in letters:
        cx, cy = L[0] + L[2] / 2, L[1] + L[3] / 2
        best = None
        for ln in lines:
            hmed = float(np.median([t[3] for t in ln["l"]]))
            if (
                abs(cy - ln["cy"]) < hmed * 0.6
                and 0.45 < L[3] / hmed < 2.2
                and L[0] < ln["x1"] + hmed * 2.2
                and L[0] + L[2] > ln["x0"] - hmed * 2.2
            ):
                best = ln
                break
        if best is None:
            lines.append({"l": [L], "cy": cy, "x0": L[0], "x1": L[0] + L[2]})
        else:
            best["l"].append(L)
            best["cy"] = float(np.mean([t[1] + t[3] / 2 for t in best["l"]]))
            best["x0"] = min(best["x0"], L[0])
            best["x1"] = max(best["x1"], L[0] + L[2])

    good: list[list[float]] = []
    for ln in lines:
        if len(ln["l"]) < 2:
            continue
        hs = [t[3] for t in ln["l"]]
        y0 = min(t[1] for t in ln["l"])
        y1 = max(t[1] + t[3] for t in ln["l"])
        if len(ln["l"]) >= 3 and (ln["x1"] - ln["x0"]) < (y1 - y0) * 1.4:
            continue  # pilha vertical de manchas, não é uma linha de texto
        if len(ln["l"]) == 2 and any(t[2] > t[3] * 1.3 for t in ln["l"]):
            continue  # só 2 manchas compridas (listras, reflexos): não é palavra
        good.append([ln["x0"], y0, ln["x1"], y1, float(np.median(hs)), len(ln["l"])])
    if not good:
        return []

    # Números/marcadores isolados de 1 dígito com contorno escuro forte (ex.: 0, 1, 2, 3, 4 na foto)
    ref_h = float(np.median([g[4] for g in good]))
    singles: list[tuple[int, int, int, int]] = []
    for ln in lines:
        if len(ln["l"]) != 1:
            continue
        x, y, w, h, a, _ = ln["l"][0]
        if not (0.65 * ref_h <= h <= 1.35 * ref_h and 0.25 * h <= w <= 1.15 * h):
            continue
        if any(x < g[2] and g[0] < x + w and y < g[3] and g[1] < y + h for g in good):
            continue
        x0, y0, x1, y1 = max(0, x - 4), max(0, y - 4), min(W, x + w + 4), min(H, y + h + 4)
        m = light[y0:y1, x0:x1]
        ring = cv2.dilate(m, np.ones((7, 7), np.uint8)) & (1 - cv2.dilate(m, np.ones((3, 3), np.uint8)))
        if not m.any() or not ring.any():
            continue
        g_roi = gray[y0:y1, x0:x1]
        core_lum = float(g_roi[m > 0].mean())
        ring_lum = float(g_roi[ring > 0].mean())
        dark_ratio = float((g_roi[ring > 0] < 95).mean())
        if dark_ratio >= 0.55 and core_lum >= 210 and core_lum - ring_lum >= 100:
            px, py = int(max(10, h * 0.35)), int(max(8, h * 0.35))
            singles.append((max(0, x - px), max(0, y - py), min(W, x + w + px), min(H, y + h + py)))

    good.sort(key=lambda g: g[1])
    blocks: list[list[float]] = []
    for g in good:
        for b in blocks:
            gap = g[1] - b[3]
            overlap = min(b[2], g[2]) - max(b[0], g[0])
            if gap < max(b[4], g[4]) * 1.6 and overlap > -max(b[4], g[4]) * 2:
                b[0], b[1], b[2], b[3] = min(b[0], g[0]), min(b[1], g[1]), max(b[2], g[2]), max(b[3], g[3])
                b[4] = max(b[4], g[4])
                b[5] += g[5]
                break
        else:
            blocks.append(list(g))

    out: list[tuple[int, int, int, int]] = []
    for x0, y0, x1, y1, hmed, cnt in blocks:
        if cnt < 2 or (x1 - x0) < W * 0.04:  # "Eu:" já é uma frase
            continue
        # folga lateral: cabe um emoji colado no começo/fim da frase
        px, py = int(max(14, hmed * 3.0)), int(max(8, hmed * 0.55))
        out.append((
            max(0, int(x0) - px),
            max(0, int(y0) - py),
            min(W, int(x1) + px),
            min(H, int(y1) + py),
        ))
    out.extend(singles)
    # Junta caixas que se sobrepõem (evita copiar a mesma frase duas vezes).
    merged = True
    while merged:
        merged = False
        for a in range(len(out)):
            for b in range(a + 1, len(out)):
                A, B = out[a], out[b]
                if A[0] < B[2] and B[0] < A[2] and A[1] < B[3] and B[1] < A[3]:
                    out[a] = (min(A[0], B[0]), min(A[1], B[1]), max(A[2], B[2]), max(A[3], B[3]))
                    out.pop(b)
                    merged = True
                    break
            if merged:
                break
    return out


def _strip_wide(mask: np.ndarray, half: float) -> np.ndarray:
    """Tira da máscara as áreas claras bem mais largas que o traço de uma letra.

    Roupa branca, parede ou céu encostados nas letras viravam uma mancha só com elas
    (e a letra inteira era descartada). Tudo que fica a mais de ~1,5 traço da borda é
    "fundo"; esse fundo é removido e as letras encostadas nele se soltam.
    """
    if half <= 0 or not mask.any():
        return mask
    dt = cv2.distanceTransform(mask, cv2.DIST_L2, 3)
    seeds = (dt > half).astype(np.uint8)
    if not seeds.any():
        return mask
    r = int(np.ceil(half)) + 1
    wide = cv2.dilate(seeds, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
    return mask & (1 - wide)


def _open2(mask: np.ndarray) -> np.ndarray:
    """Abertura 2x2 sem deslocar a máscara (o morphologyEx do OpenCV com kernel par
    empurra tudo 1 px e acabava pegando o contorno de um dos lados das letras)."""
    k = np.ones((2, 2), np.uint8)
    return cv2.dilate(cv2.erode(mask, k, anchor=(0, 0)), k, anchor=(1, 1))


def _otsu(vals: np.ndarray) -> float:
    hist = np.bincount(vals.astype(np.int64).ravel(), minlength=256).astype(np.float64)
    tot = hist.sum()
    if tot == 0:
        return 0.0
    w0 = np.cumsum(hist)
    m = np.cumsum(hist * np.arange(256))
    w1 = tot - w0
    with np.errstate(divide="ignore", invalid="ignore"):
        between = (m[-1] * w0 / tot - m) ** 2 / (w0 * w1)
    between[~np.isfinite(between)] = 0
    return float(np.argmax(between))


def _stroke_half(mask: np.ndarray, labels: np.ndarray, ids) -> float:
    """Meia-largura típica do traço das letras (máximo da distância à borda, mediana)."""
    ids = list(ids)
    if not ids:
        return 0.0
    dt = cv2.distanceTransform(mask, cv2.DIST_L2, 3)
    vals = [float(dt[labels == i].max()) for i in ids[:60]]
    return float(np.median(vals)) if vals else 0.0


def _color_core(roi_bgr: np.ndarray, key_rgb: tuple[int, int, int], tolerance: int) -> np.ndarray:
    key = np.array(key_rgb[::-1], dtype=np.int16)
    d = np.abs(roi_bgr.astype(np.int16) - key).max(axis=2)
    return (d <= tolerance).astype(np.uint8)


def outline_is_dark(frame_bgr: np.ndarray, boxes: list[tuple[int, int, int, int]], key_rgb: tuple[int, int, int], tolerance: int) -> bool:
    """Decide sozinho se as letras têm contorno/sombra escura em volta (somando todas as caixas).

    Mede só em volta das letras de verdade (máscara da frase). Antes media em volta de
    tudo que era claro na caixa (roupa, parede), e frases com contorno ou sombra
    eram tidas como "sem contorno", e a cópia saía sem a borda.
    """
    h, w = frame_bgr.shape[:2]
    dark = total = 0
    for box in boxes:
        clipped = _clip_box(box, w, h)
        if clipped is None or is_fix_box(box):
            continue
        x0, y0, x1, y1 = clipped
        roi = frame_bgr[y0:y1, x0:x1]
        alpha, _ = _box_alpha(roi, key_rgb, tolerance, False, False, (w, h))
        core = ((alpha > 0.97) & (_color_core(roi, key_rgb, tolerance) > 0)).astype(np.uint8)
        if not core.any():
            continue
        ring = cv2.dilate(core, np.ones((5, 5), np.uint8)) & (1 - cv2.dilate(core, np.ones((3, 3), np.uint8)))
        lum = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        dark += int(((lum < 95) & (ring > 0)).sum())
        total += int(ring.sum())
    return total > 0 and dark / total > 0.35


def _clip_box(box: tuple[int, int, int, int], w: int, h: int) -> tuple[int, int, int, int] | None:
    x0, y0, x1, y1 = (int(box[0]), int(box[1]), int(box[2]), int(box[3]))
    x0, x1 = max(0, min(x0, x1)), min(w, max(x0, x1))
    y0, y1 = max(0, min(y0, y1)), min(h, max(y0, y1))
    if x1 - x0 < 2 or y1 - y0 < 2:
        return None
    return (x0, y0, x1, y1)


def is_fix_box(box) -> bool:
    """Caixa de correção manual ([corrigir]): copia a área inteira do quadro original.

    Caixas normais são (x0, y0, x1, y1); a de correção tem um 5º valor verdadeiro,
    igual à caixa "inteira" do programa original. Pode ter 9 elementos
    (sx0, sy0, sx1, sy1, 1, dx0, dy0, dx1, dy1) quando movida/redimensionada no resultado.
    """
    return len(box) > 4 and bool(box[4])


def fix_box_dst(box) -> tuple[int, int, int, int]:
    """Retângulo de destino (dx0, dy0, dx1, dy1) onde uma caixa de imagem é colada no resultado."""
    if is_fix_box(box) and len(box) >= 9:
        return (int(box[5]), int(box[6]), int(box[7]), int(box[8]))
    return (int(box[0]), int(box[1]), int(box[2]), int(box[3]))


def inside_image(box, images: list) -> bool:
    """A caixa de frase está (pelo menos metade) dentro de alguma área de imagem marcada?"""
    x0, y0, x1, y1 = (int(v) for v in box[:4])
    area = max(1, (x1 - x0) * (y1 - y0))
    for im in images:
        ix0, iy0, ix1, iy1 = (int(v) for v in im[:4])
        iw = max(0, min(x1, ix1) - max(x0, ix0))
        ih = max(0, min(y1, iy1) - max(y0, iy0))
        if iw * ih >= 0.5 * area:
            return True
    return False


def _fix_alpha(shape: tuple[int, int]) -> np.ndarray:
    """Alpha da caixa de correção: área inteira, com borda suavizada de poucos pixels."""
    h, w = shape
    a = np.ones((h, w), np.float32)
    f = max(1, min(3, h // 6, w // 6))
    ramp = np.linspace(0.0, 1.0, f + 2, dtype=np.float32)[1:-1]
    for i, v in enumerate(ramp):
        a[i, :] *= v
        a[h - 1 - i, :] *= v
        a[:, i] *= v
        a[:, w - 1 - i] *= v
    return a


def missing_hints(
    frame_bgr: np.ndarray,
    boxes: list,
    key_rgb: tuple[int, int, int] = (255, 255, 255),
    tolerance: int = 60,
    with_outline: bool = True,
) -> list[tuple[int, int, int, int]]:
    """Trechos que provavelmente faltaram na frase (ex.: emoji em cima de estampa).

    Procura, na faixa das linhas de texto de cada caixa, manchas coloridas ou claras
    do tamanho de uma letra/emoji, ao lado das letras, que ficaram de fora da máscara.
    Cada trecho volta como (x0, y0, x1, y1) para o usuário marcar com [corrigir].
    """
    H, W = frame_bgr.shape[:2]
    fixes = [b for b in boxes if is_fix_box(b)]
    hints: list[tuple[int, int, int, int]] = []
    for box in boxes:
        if is_fix_box(box):
            continue
        clipped = _clip_box(box, W, H)
        if clipped is None:
            continue
        bx0, by0, bx1, by1 = clipped
        roi = frame_bgr[by0:by1, bx0:bx1]
        rh, rw = roi.shape[:2]
        alpha, _ = _box_alpha(roi, key_rgb, tolerance, with_outline, False, (W, H))
        letters = (alpha > 0.5).astype(np.uint8)
        n, _, st, _ = cv2.connectedComponentsWithStats(letters, connectivity=8)
        big = st[1:, cv2.CC_STAT_HEIGHT][st[1:, cv2.CC_STAT_AREA] >= 20]
        if len(big) < 1:
            hints.append((bx0, by0, bx1, by1))  # caixa sem letra nenhuma reconhecida
            continue
        lh = float(np.percentile(big, 75))
        real = [
            j for j in range(1, n)
            if st[j, 4] >= 20 and 0.6 * lh <= st[j, 3] <= 1.4 * lh
        ]
        if not real:
            hints.append((bx0, by0, bx1, by1))
            continue
        cnt = np.zeros(rh, np.int32)
        for j in real:
            cnt[st[j, 1] : st[j, 1] + st[j, 3]] += 1
        band = cnt >= min(3, len(real))
        real = [j for j in real if band[st[j, 1] : st[j, 1] + st[j, 3]].any()]
        lst = st[real]
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        colorful = ((hsv[:, :, 1] >= 90) & (hsv[:, :, 2] >= 70)).astype(np.uint8)
        colorful = cv2.morphologyEx(colorful, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        nf, labf, sf, _ = cv2.connectedComponentsWithStats(colorful, connectivity=8)
        cand = colorful & band[:, None].astype(np.uint8)
        ne, lab, se, _ = cv2.connectedComponentsWithStats(cand, connectivity=8)
        for i in range(1, ne):
            x, y, w, h, a = (int(v) for v in se[i])
            if a < 0.2 * lh * lh or h < 0.5 * lh or w < 0.4 * lh or w > 3.0 * lh:
                continue
            comp = lab[y : y + h, x : x + w] == i
            if float(alpha[y : y + h, x : x + w][comp].mean()) > 0.3:
                continue  # já está na máscara
            cy, cx = y + h / 2.0, x + w / 2.0
            near = (
                (np.abs(lst[:, 1] + lst[:, 3] / 2.0 - cy) < lh * 0.7)
                & (lst[:, 0] + lst[:, 2] > x - 1.2 * lh)
                & (lst[:, 0] < x + w + 1.2 * lh)
            )
            if not near.any():
                continue
            half = lh * 0.85
            hx0, hx1 = int(max(0, min(x, cx - half))), int(min(rw, max(x + w, cx + half)))
            hy0, hy1 = int(max(0, cy - half)), int(min(rh, cy + half))
            # a mancha colorida inteira (fora da faixa também) precisa caber quase toda na
            # janela do emoji; fundo, braço ou estampa grande não viram aviso
            ids = np.unique(labf[y : y + h, x : x + w][comp])
            ids = ids[ids > 0]
            total = float(sum(sf[k, 4] for k in ids))
            inside = float(np.isin(labf[hy0:hy1, hx0:hx1], ids).sum())
            if total <= 0 or inside / total < 0.35:
                continue
            r = (bx0 + hx0, by0 + hy0, bx0 + hx1, by0 + hy1)
            covered = any(f[0] <= r[0] and f[1] <= r[1] and f[2] >= r[2] and f[3] >= r[3] for f in fixes)
            if not covered:
                hints.append(r)
    return hints


def _gap_emojis(roi_bgr: np.ndarray, lst: np.ndarray, lh: float, out: np.ndarray, rects: list | None) -> None:
    """Emoji num buraco da linha (entre palavras, no começo ou no fim) sobre fundo
    colorido, onde a cor sozinha não separa o emoji da foto: recorta com GrabCut."""
    rh, rw = roi_bgr.shape[:2]
    big = [r for r in lst if r[4] >= 20 and 0.5 * lh <= r[3] <= 1.5 * lh]
    if len(big) < 2:
        return
    big.sort(key=lambda r: r[1] + r[3] / 2)
    lines: list[list] = []
    for r in big:
        cy = r[1] + r[3] / 2
        if lines and abs(cy - lines[-1][-1][0]) < lh * 0.6:
            lines[-1].append((cy, r))
        else:
            lines.append([(cy, r)])
    for ln in lines:
        if len(ln) < 2:
            continue
        rs = sorted((r for _, r in ln), key=lambda r: r[0])
        top = int(min(r[1] for r in rs))
        bot = int(max(r[1] + r[3] for r in rs))
        gaps = []
        for a, b in zip(rs, rs[1:]):
            g0, g1 = a[0] + a[2], b[0]
            if g1 - g0 >= 1.1 * lh:
                gaps.append((g0, g1))
        x_end = rs[-1][0] + rs[-1][2]
        gaps.append((x_end, min(rw, int(x_end + 3.2 * lh))))
        for g0, g1 in gaps:
            x0, x1 = int(g0 + 0.15 * lh), int(g1 - 0.15 * lh)
            y0, y1 = max(0, int(top - 0.45 * lh)), min(rh, int(bot + 0.45 * lh))
            if x1 - x0 < 0.8 * lh or y1 - y0 < 0.8 * lh or out[y0:y1, x0:x1].any():
                continue
            crop = roi_bgr[y0:y1, x0:x1]
            if float(cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)[:, :, 1].mean()) < 40:
                continue  # nada colorido no buraco: é só espaço
            try:
                gm = np.zeros(crop.shape[:2], np.uint8)
                bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
                cv2.grabCut(crop, gm, (1, 1, crop.shape[1] - 2, crop.shape[0] - 2), bgd, fgd, 3, cv2.GC_INIT_WITH_RECT)
            except cv2.error as exc:
                logger.debug("grabCut falhou em candidato de caixa de texto: %s", exc)
                continue
            fg = ((gm == cv2.GC_FGD) | (gm == cv2.GC_PR_FGD)).astype(np.uint8)
            n, lab, st, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
            if n < 2:
                continue
            k = 1 + int(np.argmax(st[1:, 4]))
            # partes do mesmo emoji (os dois olhos de 👀, as gotas de 💦) entram juntas
            parts = [j for j in range(1, n) if st[j, 4] >= 0.15 * st[k, 4]]
            px0 = min(int(st[j, 0]) for j in parts)
            py0 = min(int(st[j, 1]) for j in parts)
            px1 = max(int(st[j, 0] + st[j, 2]) for j in parts)
            py1 = max(int(st[j, 1] + st[j, 3]) for j in parts)
            x, y, w, h = px0, py0, px1 - px0, py1 - py0
            a = int(sum(st[j, 4] for j in parts))
            ch, cw = fg.shape
            if x <= 0 or y <= 0 or x + w >= cw or y + h >= ch:
                continue  # encosta na borda do buraco: é fundo, não um emoji solto
            if not (0.85 * lh <= max(w, h) <= 2.2 * lh and 0.6 <= w / float(h) <= 1.6 and a >= 0.3 * w * h):
                continue
            comp = np.isin(lab, parts)
            sat = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)[:, :, 1].astype(np.float32)
            s_in = float(sat[comp].mean())
            s_out = float(sat[~comp].mean()) if (~comp).any() else 0.0
            if s_in < 100 or s_in < s_out + 25:
                continue  # emoji é bem mais vivo que o fundo (mão, pele e roupa não passam)
            sub = out[y0:y1, x0:x1]
            sub[comp] = 1
            if rects is not None:
                rects.append((x0 + x, y0 + y, w, h))


def _emoji_mask(roi_bgr: np.ndarray, letters: np.ndarray, rects: list | None = None) -> np.ndarray:
    """Emojis coloridos na mesma linha das letras (o original simplesmente os perdia).

    Só aceita manchas coloridas compactas, do tamanho das letras vizinhas, que não
    encostam na borda da caixa e ficam na faixa vertical de uma linha de texto —
    assim estampa de roupa, pele e fundo não entram.
    """
    rh, rw = roi_bgr.shape[:2]
    out = np.zeros((rh, rw), np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(letters, connectivity=8)
    if n < 3:
        return out
    hs = st[1:, cv2.CC_STAT_HEIGHT]
    big = hs[st[1:, cv2.CC_STAT_AREA] >= 20]
    lh = float(np.percentile(big, 75)) if len(big) else 0.0
    if lh < 6:
        return out
    rows = letters.any(axis=1)
    hsv = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2HSV)
    colorful = ((hsv[:, :, 1] >= 90) & (hsv[:, :, 2] >= 70)).astype(np.uint8)
    colorful = cv2.morphologyEx(colorful, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    lx = st[1:, cv2.CC_STAT_LEFT]
    lxr = lx + st[1:, cv2.CC_STAT_WIDTH]
    ly = st[1:, cv2.CC_STAT_TOP] + hs / 2.0
    # 1º as manchas coloridas inteiras; depois separadas por tom (um emoji verde encostado
    # numa listra amarela da roupa virava uma mancha só, grande demais).
    layers = [colorful]
    hue = hsv[:, :, 0].astype(np.int16)
    for h0 in range(0, 180, 15):
        hm = (colorful & (((hue - h0) % 180) < 22)).astype(np.uint8)
        if hm.sum() > 30:
            layers.append(cv2.morphologyEx(hm, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)))
    cands = []
    for layer in layers:
        ne, lab, se, _ = cv2.connectedComponentsWithStats(layer, connectivity=8)
        for i in range(1, ne):
            cands.append((tuple(int(v) for v in se[i]), lab == i))
    # 1º os buracos da linha (recorte mais justo com GrabCut), depois as manchas de cor
    _gap_emojis(roi_bgr, st[1:], lh, out, rects)
    for (x, y, w, h, a), comp in cands:
        if out[y:y + h, x:x + w].any():
            continue  # já aceito por outra camada
        if x <= 1 or y <= 1 or x + w >= rw - 1 or y + h >= rh - 1:
            continue
        # emoji é quase quadrado e do tamanho de uma letra alta (ou um pouco maior)
        if not (0.95 * lh <= max(w, h) <= 2.0 * lh and 0.7 <= w / float(h) <= 1.4):
            continue
        if a < 0.45 * w * h:
            continue
        cy = y + h / 2.0
        if not rows[min(rh - 1, int(cy))]:
            continue
        # precisa ter uma letra na mesma linha logo ao lado (até ~1,5 letra de distância)
        same = np.abs(ly - cy) < lh * 0.7
        near = (lxr > x - 1.5 * lh) & (lx < x + w + 1.5 * lh)
        if not np.any(same & near):
            continue
        out[comp] = 1
        if rects is not None:
            rects.append((x, y, w, h))
    if out.any():
        filled = out.copy()
        cnts, _ = cv2.findContours(out, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(filled, cnts, -1, 1, -1)
        out = cv2.dilate(filled, np.ones((3, 3), np.uint8))
    return out


def _box_alpha(
    roi_bgr: np.ndarray,
    key_rgb: tuple[int, int, int],
    tolerance: int,
    with_outline: bool,
    boxed: bool,
    frame_size: tuple[int, int] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Máscara 0..1 das letras dentro de uma área do quadro original (lógica do original).

    - letras = pixels da cor das letras (sem filtro top-hat e sem limites fixos em
      pixels, que quebravam letras grossas como "j", "h", "d");
    - descarta manchas que encostam na borda da caixa (roupa/fundo cortados), muito
      altas ou grandes demais, e sujeira pequena;
    - o contorno só entra onde ele É escuro no quadro original (antes pintava de preto
      um anel em volta de tudo, inclusive da roupa);
    - emojis coloridos ao lado das letras são preservados.
    """
    if boxed:
        return np.ones(roi_bgr.shape[:2], dtype=np.float32), roi_bgr

    core = _color_core(roi_bgr, key_rgb, tolerance)
    core = _open2(core)
    rh, rw = core.shape
    n, lab, st, _ = cv2.connectedComponentsWithStats(core, connectivity=8)
    freed: set[int] = set()  # letras soltas de um fundo claro (já conferidas)
    bright_t = None  # tom que separa letras de um fundo claro, quando há
    # Fundo claro encostado nas letras (roupa branca, parede): só as manchas grandes
    # demais / cortadas pela borda são "descascadas"; as letras que estavam grudadas
    # nelas se soltam e voltam. As letras já separadas não são mexidas.
    if n > 2:
        def edge(i):
            return st[i, 0] == 0 or st[i, 1] == 0 or st[i, 0] + st[i, 2] >= rw or st[i, 1] + st[i, 3] >= rh
        hs0 = [int(st[i, 3]) for i in range(1, n) if st[i, 4] >= 20 and not edge(i)]
        lh0 = float(np.median(hs0)) if hs0 else 0.0
        if lh0 >= 6:
            big_ids = [
                i for i in range(1, n)
                if st[i, 4] >= 20 and (edge(i) or st[i, 3] > lh0 * 2.0 or st[i, 2] > lh0 * 2.5)
            ]
            ok_ids = [
                i for i in range(1, n)
                if i not in big_ids and st[i, 4] >= 20 and 0.6 * lh0 <= st[i, 3] <= 1.6 * lh0
            ]
            if big_ids and len(ok_ids) >= 2:
                half = _stroke_half(core, lab, ok_ids)
                med_a = float(np.median([st[i, 4] for i in ok_ids]))
                blob = np.isin(lab, big_ids).astype(np.uint8)
                # Fundo claro costuma ser um pouco menos branco que as letras: separa os
                # dois tons (Otsu) e fica só com o mais claro, crescendo 1 px de volta.
                mnc = roi_bgr.min(axis=2)
                vals = mnc[blob > 0]
                if len(vals) > 200:
                    t = _otsu(vals)
                    letter_lvl = float(np.median(mnc[np.isin(lab, ok_ids)]))
                    if t < letter_lvl - 6:
                        bright_t = t
                        t2 = (t + letter_lvl) / 2.0
                        bright = _open2((blob & (mnc > t2)).astype(np.uint8))
                        mid = (blob & (mnc > t)).astype(np.uint8)
                        blob = cv2.dilate(bright, np.ones((3, 3), np.uint8)) & mid
                        blob = cv2.dilate(blob, np.ones((3, 3), np.uint8)) & mid
                gray0 = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY)
                keep = np.zeros_like(core)
                rest = blob
                # descasca em etapas: o que ainda ficou grudado no fundo (ou na borda)
                # é descascado de novo com um corte mais fino
                for mult in (1.5, 1.15, 0.85):
                    pieces = _strip_wide(rest, half * mult + 1)
                    pn, pl, ps, _ = cv2.connectedComponentsWithStats(pieces, connectivity=8)
                    rest = np.zeros_like(core)
                    for j in range(1, pn):
                        x, y, w, h, a = (int(v) for v in ps[j])
                        fill = a / float(w * h)
                        wide_ok = w <= 2.5 * lh0 or (w <= 9 * lh0 and 0.15 <= fill <= 0.75)  # letras grudadas
                        on_edge = x == 0 or y == 0 or x + w >= rw or y + h >= rh
                        if on_edge or h > 2.0 * lh0 or not wide_ok:
                            rest[pl == j] = 1  # tenta de novo na próxima etapa
                            continue
                        if not (0.55 * lh0 <= h and a >= 0.3 * med_a):
                            continue
                        # precisa ter um pouco de sombra/contorno escuro em volta (letra, não tecido)
                        pm = (pl[max(0, y - 3):y + h + 3, max(0, x - 3):x + w + 3] == j).astype(np.uint8)
                        ring = cv2.dilate(pm, np.ones((5, 5), np.uint8)) & (1 - pm)
                        g = gray0[max(0, y - 3):y + h + 3, max(0, x - 3):x + w + 3]
                        if ring.sum() and float((g[ring > 0] < 110).mean()) >= 0.12:
                            keep[pl == j] = 1
                    if not rest.any():
                        break
                core = (core & (1 - np.isin(lab, big_ids).astype(np.uint8))) | keep
                n, lab, st, _ = cv2.connectedComponentsWithStats(core, connectivity=8)
                freed = set(int(v) for v in np.unique(lab[keep > 0]) if v)
    # Sujeira mínima medida pelo tamanho das letras (no original era 12% da altura da
    # caixa, o que apagava acentos e pingos em caixas com várias linhas).
    big = st[1:, cv2.CC_STAT_HEIGHT][st[1:, cv2.CC_STAT_AREA] >= 20]
    lh = float(np.percentile(big, 75)) if len(big) else 0.0
    min_area = max(8.0, 0.02 * lh * lh)
    bad = [
        i for i in range(1, n)
        if st[i, 0] == 0 or st[i, 1] == 0
        or st[i, 0] + st[i, 2] >= rw or st[i, 1] + st[i, 3] >= rh
        or st[i, 3] > max(40, rh * 0.8)
        or st[i, 4] > max(rw * rh * 0.12, lh * lh * 0.85)
        or st[i, 4] < min_area
        or (lh > 0 and st[i, 3] > lh * 2.2)
        or (lh > 0 and st[i, 2] > lh * 2.5 and i not in freed)  # mancha larga demais para uma letra
    ]
    if bright_t is not None:
        # com fundo claro na caixa, mancha menos branca que as letras é tecido/parede
        mnc_all = roi_bgr.min(axis=2)
        for i in range(1, n):
            if st[i, 4] >= 8 and float(np.median(mnc_all[lab == i])) <= bright_t:
                bad.append(i)
    # Igual ao detector: só é letra o que tem borda escura (contorno/sombra) em volta.
    # Pedaços de roupa branca, parede ou reflexo dentro da caixa não passam.
    gray = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY)
    ring_k = np.ones((5, 5), np.uint8)
    bad_set = set(bad)
    feats: dict[int, tuple[float, float]] = {}
    for i in range(1, n):
        if i in bad_set:
            continue
        x, y, w, h = (int(v) for v in st[i, :4])
        x0, y0, x1, y1 = max(0, x - 3), max(0, y - 3), min(rw, x + w + 3), min(rh, y + h + 3)
        m_i = (lab[y0:y1, x0:x1] == i).astype(np.uint8)
        ring = cv2.dilate(m_i, ring_k) & (1 - m_i) & (1 - core[y0:y1, x0:x1])
        if ring.sum() == 0:
            continue
        g = gray[y0:y1, x0:x1]
        dark_ratio = float((g[ring > 0] < 110).mean())
        contrast = float(g[m_i > 0].mean()) - float(g[ring > 0].mean())
        if i in freed:
            continue
        if dark_ratio < 0.3 and contrast < 70:
            bad.append(i)
        else:
            feats[i] = (dark_ratio, contrast)
    # As letras de uma mesma frase têm contorno parecido. Manchas com borda bem menos
    # escura que a da frase (pedaço de manga encostado no cabelo, etc.) saem.
    if len(feats) >= 4:
        med_dark = float(np.median([f[0] for f in feats.values()]))
        med_con = float(np.median([f[1] for f in feats.values()]))
        for i, (dr, con) in feats.items():
            if con < med_con * 0.6 or (dr < med_dark * 0.6 and con < med_con * 0.75):
                bad.append(i)
    # Letras "de verdade" (altura de letra) definem as faixas das linhas da frase.
    # Qualquer mancha fora dessas faixas (estampa acima/abaixo do texto) sai, e manchas
    # muito maiores que uma letra típica (pedaço de manga, gola) também.
    bad_set = set(bad)
    real = [i for i in feats if i not in bad_set and lh > 0 and 0.6 * lh <= st[i, 3] <= 1.4 * lh]
    if len(real) >= 3:
        med_area = float(np.median([st[i, 4] for i in real]))
        cnt = np.zeros(rh, np.int32)
        for i in real:
            cnt[st[i, 1] : st[i, 1] + st[i, 3]] += 1
        # linha de texto = várias letras na mesma altura (e não 3-4 letrinhas de estampa
        # perto de uma linha com muitas letras)
        band = cnt >= max(min(3, len(real)), 0.25 * float(cnt.max()))
        strict = band.copy()
        tp = max(1, int(round(lh * 0.3)))  # descendentes (g, p, q) passam um pouco da faixa
        tight = cv2.dilate(band.astype(np.uint8)[:, None], np.ones((2 * tp + 1, 1), np.uint8))[:, 0] > 0
        pad = max(2, int(round(lh * 0.5)))  # acentos e pingos ficam um pouco acima
        band = cv2.dilate(band.astype(np.uint8)[:, None], np.ones((2 * pad + 1, 1), np.uint8))[:, 0] > 0
        for i in range(1, n):
            if i in bad_set:
                continue
            y, h, a = int(st[i, 1]), int(st[i, 3]), float(st[i, 4])
            if i in freed:
                # pedaço solto do fundo: precisa estar no meio da linha e ter tamanho de letra
                if not strict[min(rh - 1, y + h // 2)] or a < 0.3 * med_area:
                    bad.append(i)
                else:
                    # o que sobrou do fundo grudado acima/abaixo da linha sai
                    outside = ~tight[y : y + h]
                    if outside.any():
                        sub = lab[y : y + h] == i
                        core[y : y + h][sub & outside[:, None]] = 0
            elif not band[y : y + h].any() or a > med_area * 3.5:
                bad.append(i)
    else:
        bad.extend(freed)  # sem letras "de verdade" por perto, pedaço solto não entra
    if bad:
        core[np.isin(lab, bad)] = 0

    m = core.copy()
    if with_outline:
        W, H = frame_size if frame_size else (rw, rh)
        k = max(3, round(min(W, H) / 270)) * 2 + 1
        ring = cv2.dilate(core, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))) & (1 - core)
        lum = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY)
        m = m | (ring & (lum < 95).astype(np.uint8))

    m = m | _emoji_mask(roi_bgr, core)

    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    small = np.where(stats[:, cv2.CC_STAT_AREA] < 8)[0]
    small = small[small > 0]
    if len(small):
        m[np.isin(lab, small)] = 0
    m = cv2.dilate(m, np.ones((3, 3), np.uint8)).astype(np.float32)
    return cv2.GaussianBlur(m, (3, 3), 0), roi_bgr


_FONT_DIRS = [
    Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
    Path.home() / "AppData" / "Local" / "Microsoft" / "Windows" / "Fonts",
    Path("/usr/share/fonts"),
    Path("/usr/local/share/fonts"),
    Path.home() / ".local" / "share" / "fonts",
    Path.home() / ".fonts",
    Path("/System/Library/Fonts"),
]
_FONT_CACHE: dict[tuple[str, ...], str | None] = {}


def _fc_match(pattern: str) -> str | None:
    if os.name == "nt":
        return None
    fc = shutil.which("fc-match")
    if not fc:
        return None
    try:
        out = subprocess.check_output(
            [fc, "-f", "%{file}\n", pattern],
            stderr=subprocess.DEVNULL, text=True, timeout=2,
        ).strip()
        if out and Path(out).is_file():
            return out
    except Exception as exc:
        logger.debug("fc-match indisponível ao localizar fonte: %s", exc)
    return None


def _font_path(candidates: tuple[str, ...], fc_patterns: tuple[str, ...] = ()) -> str | None:
    key = candidates + fc_patterns
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    # 1) Busca direta nas pastas conhecidas (rápido no Windows/macOS)
    for d in _FONT_DIRS:
        if not d.exists():
            continue
        for c in candidates:
            p = d / c
            if p.is_file():
                _FONT_CACHE[key] = str(p)
                return str(p)
    # 2) Fontconfig no Linux (Fedora, Ubuntu, Arch, etc.)
    for pat in fc_patterns:
        found = _fc_match(pat)
        if found:
            _FONT_CACHE[key] = found
            return found
    # 3) Busca recursiva em /usr/share/fonts e pastas de usuário
    cand_low = {c.lower() for c in candidates}
    for d in _FONT_DIRS:
        if not d.exists():
            continue
        try:
            for p in d.rglob("*"):
                if p.is_file() and p.name.lower() in cand_low:
                    _FONT_CACHE[key] = str(p)
                    return str(p)
        except Exception as exc:
            logger.debug("Erro ao varrer pasta de fontes %s: %s", d, exc)
            continue
    _FONT_CACHE[key] = None
    return None


from functools import lru_cache as _lru_cache


@_lru_cache(maxsize=64)
def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    p = _font_path(
        (
            "segoeuib.ttf", "arialbd.ttf", "arial.ttf",
            "Inter-Bold.ttf", "Inter-Bold.otf",
            "NotoSans-Bold.ttf", "LiberationSans-Bold.ttf",
            "DejaVuSans-Bold.ttf", "Cantarell-Bold.otf",
            "Roboto-Bold.ttf", "FreeSansBold.ttf",
        ),
        fc_patterns=("sans-serif:bold", "DejaVu Sans:bold", "Liberation Sans:bold", "Noto Sans:bold"),
    )
    if p:
        try:
            return ImageFont.truetype(p, size)
        except Exception as exc:
            logger.warning("Falha ao carregar fonte TrueType %s (size=%s): %s", p, size, exc)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


@_lru_cache(maxsize=32)
def _emoji_font(size: int) -> ImageFont.FreeTypeFont | None:
    p = _font_path(
        ("seguiemj.ttf", "NotoColorEmoji.ttf", "Noto-COLRv1.ttf", "Apple Color Emoji.ttc", "TwemojiMozilla.ttf"),
        fc_patterns=("Noto Color Emoji", "emoji"),
    )
    if not p:
        return None
    sizes = (109, 128, size, 64) if "notocoloremoji" in p.lower() else (size, 109, 128, 64)
    for sz in sizes:
        try:
            return ImageFont.truetype(p, sz)
        except Exception as exc:
            logger.debug("Falha ao abrir fonte de emoji %s em size=%s: %s", p, sz, exc)
            continue
    return None


def _is_emoji(ch: str) -> bool:
    import emojis

    return emojis.is_emoji_codepoint(ch)


def _segments(line: str) -> list[tuple[str, bool]]:
    import emojis

    return emojis.split_text_and_emojis(line)


# ---------- Frase lida (OCR) e reescrita ----------

def phrase_layout(frame_bgr: np.ndarray, box, key_rgb=(255, 255, 255), tolerance: int = 60) -> dict | None:
    """Mede, dentro de uma caixa, onde estão as linhas da frase e o estilo das letras."""
    H, W = frame_bgr.shape[:2]
    clipped = _clip_box(box, W, H)
    if clipped is None:
        return None
    bx0, by0, bx1, by1 = clipped
    roi = frame_bgr[by0:by1, bx0:bx1]
    alpha, _ = _box_alpha(roi, key_rgb, tolerance, False, False, (W, H))
    letters = (alpha > 0.5).astype(np.uint8) & _color_core(roi, key_rgb, tolerance)
    n, _, st, _ = cv2.connectedComponentsWithStats(letters, connectivity=8)
    big = st[1:, cv2.CC_STAT_HEIGHT][st[1:, cv2.CC_STAT_AREA] >= 20]
    if len(big) == 0:
        return None
    lh = float(np.percentile(big, 75))
    real = [j for j in range(1, n) if st[j, 4] >= 20 and 0.6 * lh <= st[j, 3] <= 1.4 * lh]
    if not real:
        return None
    rows = np.zeros(by1 - by0, np.int32)
    for j in real:
        rows[st[j, 1] : st[j, 1] + st[j, 3]] += 1
    band = rows >= min(2, len(real))
    lines: list[tuple[int, int]] = []
    y = 0
    while y < len(band):
        if band[y]:
            y0 = y
            while y < len(band) and band[y]:
                y += 1
            lines.append((y0, y))
        y += 1
    lines = [ln for ln in lines if ln[1] - ln[0] >= lh * 0.4] or [(int(st[real, 1].min()), int((st[real, 1] + st[real, 3]).max()))]
    # altura das maiúsculas: letras bem mais altas que a altura-x (C, t, h, d...)
    hs = np.array([st[j, 3] for j in real], float)
    xh = float(np.median(hs))
    tall_ids = [j for j in real if st[j, 3] > xh * 1.18]
    cap = float(np.median([st[j, 3] for j in tall_ids])) if tall_ids else xh
    ref_ids = tall_ids or real
    # topo das maiúsculas de cada linha
    tops = []
    for (a, b) in lines:
        ts = [st[j, 1] for j in ref_ids if a - cap * 0.3 <= st[j, 1] + st[j, 3] / 2 <= b + cap * 0.3]
        if not ts:
            ts = [st[j, 1] for j in real if a <= st[j, 1] + st[j, 3] / 2 <= b]
        tops.append(int(np.median(ts)) if ts else a)
    xs0 = min(int(st[j, 0]) for j in real)
    xs1 = max(int(st[j, 0] + st[j, 2]) for j in real)
    line_x = []
    for (a, b) in lines:
        ids = [j for j in real if a - cap * 0.3 <= st[j, 1] + st[j, 3] / 2 <= b + cap * 0.3]
        if ids:
            line_x.append((bx0 + min(int(st[j, 0]) for j in ids), bx0 + max(int(st[j, 0] + st[j, 2]) for j in ids)))
        else:
            line_x.append((bx0 + xs0, bx0 + xs1))
    pitch = float(np.median(np.diff(tops))) if len(tops) > 1 else cap * 1.45
    ys, xs = np.nonzero(letters)
    color = tuple(int(v) for v in np.median(roi[ys, xs], axis=0)[::-1]) if len(ys) else tuple(key_rgb)
    return {
        "cx": bx0 + (xs0 + xs1) / 2.0,
        "top": by0 + tops[0],
        "cap": cap,
        "pitch": pitch,
        "lines": len(lines),
        "tops": [by0 + t for t in tops],
        "line_x": line_x,
        "width": float(xs1 - xs0),
        "outline": bool(outline_is_dark(frame_bgr, [box], key_rgb, tolerance)),
        "color": color,
    }


def drop_wordless_boxes(boxes: list, layouts: list[dict]) -> list:
    """Tira as caixas achadas sozinhas em que o OCR não leu nenhuma palavra (lixo do
    cenário). Sem OCR instalado não mexe em nada. Imagens marcadas sempre ficam."""
    import ocr

    if not ocr.available():
        return boxes
    kept = {tuple(l.get("box", ())) for l in layouts}
    return [b for b in boxes if is_fix_box(b) or tuple(int(v) for v in b[:4]) in kept]


def read_phrase(frame_bgr: np.ndarray, settings: TextSettings) -> tuple[str, list[dict]]:
    """Lê a frase de cada caixa (OCR) e mede o layout. Blocos separados por linha vazia."""
    import ocr

    H, W = frame_bgr.shape[:2]
    texts: list[str] = []
    layouts: list[dict] = []
    images = [b for b in settings.boxes if is_fix_box(b)]
    for box in settings.boxes:
        if is_fix_box(box) or inside_image(box, images):
            continue  # texto dentro de uma imagem marcada fica como está na imagem
        lay = phrase_layout(frame_bgr, box, settings.key_color, settings.tolerance)
        if lay is None:
            continue
        x0, y0, x1, y1 = _clip_box(box, W, H)
        roi = frame_bgr[y0:y1, x0:x1]
        alpha, _ = _box_alpha(roi, settings.key_color, settings.tolerance, False, False, (W, H))
        # emojis fora da imagem do OCR (o branco dos olhos vira "—" ou "o")
        letters_m = (alpha > 0.5).astype(np.uint8) & _color_core(roi, settings.key_color, settings.tolerance)
        em = cv2.dilate(_emoji_mask(roi, letters_m), np.ones((5, 5), np.uint8))
        ocr_alpha = alpha * (1 - em.astype(np.float32))
        lines = ocr.read_lines(ocr.clean_text_image(roi, ocr_alpha, settings.key_color, settings.tolerance))
        # calibra o tamanho da fonte pela largura real da linha mais larga
        base = _fit_font_size(lay["cap"])
        size = base
        if lines:
            f = _font(base)
            widest = max(ImageDraw.Draw(Image.new("L", (1, 1))).textlength(ln, font=f) for ln in lines)
            if widest > 0:
                size = int(round(base * min(1.35, max(0.85, lay["width"] / widest))))
        lay["size"] = size
        lines = _insert_emojis(roi, alpha, (x0, y0), lay, lines, settings)
        # caixa que não tem nenhuma palavra (lixo do cenário que parecia letra): ignora
        # (aceita também dígito isolado como "0", "1", "2", "3", "4")
        wordy = [
            bool(re.search(r"[0-9A-Za-zÀ-ÿ]{2}", ln) or re.fullmatch(r"\d+", ln.strip()) or any(_is_emoji(c) for c in ln))
            for ln in lines
        ]
        if not lines or sum(wordy) * 2 < len(wordy):
            continue  # maioria das linhas sem palavra: rabisco do cenário, não frase
        lay["box"] = [int(v) for v in box[:4]]
        texts.append("\n".join(lines))
        layouts.append(lay)
    return "\n\n".join(texts), layouts


def _insert_emojis(roi: np.ndarray, alpha: np.ndarray, origin: tuple[int, int], lay: dict,
                   lines: list[str], settings: TextSettings) -> list[str]:
    """Reconhece os emojis da frase original e coloca o mais parecido no lugar certo do texto."""
    import emojis

    if not lines:
        return lines
    efont = _emoji_font(64)
    if efont is None:
        return lines
    letters = (alpha > 0.5).astype(np.uint8) & _color_core(roi, settings.key_color, settings.tolerance)
    rects: list = []
    emask = _emoji_mask(roi, letters, rects)
    if not rects:
        return lines
    ox, oy = origin
    tops = lay.get("tops") or [lay["top"]]
    line_x = lay.get("line_x") or []
    cap = lay["cap"]
    found: list[tuple[int, float, str, bool, bool]] = []  # (linha, x, emoji, espaço antes, espaço depois)
    rh, rw = roi.shape[:2]
    for (x, y, w, h) in rects:
        pad = max(1, int(max(w, h) * 0.04))  # recorte justo, como os emojis de referência
        cx0, cy0, cx1, cy1 = max(0, x - pad), max(0, y - pad), min(rw, x + w + pad), min(rh, y + h + pad)
        crop = cv2.cvtColor(roi[cy0:cy1, cx0:cx1], cv2.COLOR_BGR2RGB)
        a = (emask[cy0:cy1, cx0:cx1] * 255).astype(np.uint8)
        side = max(crop.shape[0], crop.shape[1])
        sq = np.zeros((side, side, 4), np.uint8)
        oy2, ox2 = (side - crop.shape[0]) // 2, (side - crop.shape[1]) // 2
        sq[oy2 : oy2 + crop.shape[0], ox2 : ox2 + crop.shape[1], :3] = crop
        sq[oy2 : oy2 + crop.shape[0], ox2 : ox2 + crop.shape[1], 3] = a
        m = emojis.match(sq, efont)
        if m is None or m[1] > emojis.MATCH_MAX:
            continue
        cy = oy + y + h / 2.0
        k = int(np.argmin([abs(cy - (t + cap / 2.0)) for t in tops]))
        k = min(k, len(lines) - 1)
        ex0, ex1 = ox + x, ox + x + w
        lx0, lx1 = line_x[k] if k < len(line_x) else (ex0, ex1)
        found.append((k, (ex0 + ex1) / 2.0, m[0], ex0 - lx0, lx1 - ex1))
        # guarda o emoji ORIGINAL (desenho do iPhone) pra colar na reescrita no lugar
        # do desenho do Windows
        soft = cv2.GaussianBlur(cv2.erode(a, np.ones((2, 2), np.uint8), anchor=(0, 0)), (3, 3), 0)
        rgba = np.dstack([crop, soft]).astype(np.uint8)
        ok, buf = cv2.imencode(".png", cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA))
        if ok:
            lay.setdefault("emoji_imgs", []).append(
                {"e": _emoji_key(m[0]), "png": base64.b64encode(buf.tobytes()).decode("ascii")}
            )
    out = list(lines)
    mfont = _font(int(lay.get("size") or _fit_font_size(cap)))
    meas = ImageDraw.Draw(Image.new("L", (1, 1)))
    for k, cx, e, left_px, right_px in sorted(found, key=lambda f: -f[1]):  # da direita p/ esquerda
        line = out[k]
        x0l, x1l = line_x[k] if k < len(line_x) else (cx, cx)
        if cx >= x1l - cap * 0.2 or not line:
            out[k] = (line + ("" if line.endswith((".", "!", "?")) or not line else " ") + e).strip()
        elif cx <= x0l + cap * 0.2:
            out[k] = e + " " + line
        else:
            # fração do texto que fica à esquerda do emoji (sem contar a largura dele)
            f = left_px / max(1.0, left_px + right_px)
            pos = int(round(f * len(line)))
            spaces = [i for i, ch in enumerate(line) if ch == " "]
            if spaces:
                total = max(1.0, meas.textlength(line.replace(" ", ""), font=mfont))
                pos = min(spaces, key=lambda i: abs(meas.textlength(line[:i].replace(" ", ""), font=mfont) / total - f))
                out[k] = line[:pos] + " " + e + line[pos:]
            else:
                out[k] = line[:pos] + e + line[pos:]
    return out


def _fit_font_size(cap_px: float) -> int:
    """Tamanho de fonte cuja altura de maiúscula ("H") é cap_px."""
    probe_size = 100
    f = _font(probe_size)
    try:
        b = f.getbbox("H")
        cap100 = max(1, b[3] - b[1])
    except Exception:
        cap100 = 72
    return max(8, int(round(probe_size * cap_px / cap100)))


def _emoji_clusters(seg: str) -> list[str]:
    """Agrupa sequências de emoji (modificador de tom de pele, VS16, ZWJ, keycap, bandeira) em clusters."""
    import emojis

    return emojis.extract_emoji_clusters(seg)


def render_rewrite_layer(w: int, h: int, settings: TextSettings) -> np.ndarray | None:
    """Camada BGRA com a frase editada, no lugar, tamanho e estilo da frase original."""
    txt = settings.phrase.strip("\n")
    if not txt.strip():
        return None
    blocks = [b for b in txt.split("\n\n") if b.strip()]
    layouts = settings.layouts or []
    if len(layouts) < len(blocks) and layouts:
        # mais blocos que caixas: o que sobrar vai no último bloco
        blocks = blocks[: len(layouts) - 1] + ["\n".join(blocks[len(layouts) - 1 :])]
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    sdraw = ImageDraw.Draw(shadow)
    scale = max(0.3, min(2.0, float(getattr(settings, "font_scale", 1.0))))
    for i, block in enumerate(blocks):
        lay = layouts[i] if i < len(layouts) else {
            "cx": w / 2.0, "top": h * settings.pos_y, "cap": settings.font_size * 0.72,
            "pitch": settings.font_size * 1.25, "outline": True, "color": settings.color,
        }
        orig_cap = float(lay["cap"])
        orig_pitch = float(lay["pitch"])
        cap = orig_cap * scale
        pitch = orig_pitch * scale
        size = max(10, int(round((lay.get("size") or _fit_font_size(orig_cap)) * scale)))
        font = _font(size)
        efont = _emoji_font(size)
        pool = [dict(it) for it in (lay.get("emoji_imgs") or [])]
        r, g, b = (tuple(lay.get("color") or settings.key_color) + (255, 255, 255))[:3]
        stroke = max(2, int(round(cap * 0.13))) if lay.get("outline") else 0
        lines = block.split("\n")
        orig_h = (len(lines) - 1) * orig_pitch + orig_cap
        total_h = (len(lines) - 1) * pitch + cap
        top = float(lay["top"]) + (orig_h - total_h) / 2.0
        box = lay.get("box")
        if box and len(box) >= 4:
            by0, by1 = float(box[1]), float(box[3])
            if top + total_h > by1 + cap * 0.5:
                top = by0 + max(0.0, ((by1 - by0) - total_h) / 2.0)
        if top + total_h > h - 12:
            top = max(12.0, h - 12.0 - total_h)
        for k, line in enumerate(lines):
            base_y = top + cap + k * pitch
            segs = _segments(line)
            widths = []
            for seg, is_e in segs:
                if is_e and (efont is not None or pool):
                    widths.append(len(_emoji_clusters(seg)) * size * 1.15)
                else:
                    widths.append(draw.textlength(seg, font=font))
            x = lay["cx"] - sum(widths) / 2.0
            for (seg, is_e), sw in zip(segs, widths):
                if is_e and (efont is not None or pool):
                    _draw_emoji(img, seg, efont, x, base_y, size, pool)
                else:
                    if stroke:
                        draw.text((x, base_y), seg, font=font, anchor="ls", fill=(r, g, b, 255),
                                  stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
                    else:
                        # sombra (estilo "clássico" do Reels): forte o bastante pra ler em fundo claro
                        off = max(2, int(round(cap * 0.08)))
                        thin = max(1, int(round(cap * 0.05)))
                        sdraw.text((x, base_y), seg, font=font, anchor="ls", fill=(0, 0, 0, 170),
                                   stroke_width=thin, stroke_fill=(0, 0, 0, 170))
                        sdraw.text((x + off, base_y + off), seg, font=font, anchor="ls", fill=(0, 0, 0, 230))
                        draw.text((x, base_y), seg, font=font, anchor="ls", fill=(r, g, b, 255))
                x += sw
    arr = np.asarray(img).copy()
    sh = np.asarray(shadow)
    if sh[:, :, 3].any():
        sh = cv2.GaussianBlur(sh, (0, 0), 1.0)
        a_t = arr[:, :, 3:4].astype(np.float32) / 255.0
        a_s = sh[:, :, 3:4].astype(np.float32) / 255.0
        out_a = a_t + a_s * (1 - a_t)
        rgb = (arr[:, :, :3] * a_t + sh[:, :, :3] * a_s * (1 - a_t)) / np.maximum(out_a, 1e-6)
        arr = np.dstack([rgb, out_a * 255.0]).astype(np.uint8)
    return cv2.cvtColor(arr, cv2.COLOR_RGBA2BGRA)


def _emoji_key(e: str) -> str:
    return "".join(c for c in e if ord(c) not in (0xFE0F, 0x200D))


def _emoji_base_key(e: str) -> str:
    return "".join(c for c in e if ord(c) not in (0xFE0F, 0x200D) and not (0x1F3FB <= ord(c) <= 0x1F3FF))


def _original_emoji(pool: list | None, ch: str) -> Image.Image | None:
    """Tira da lista o recorte do emoji original (do vídeo) igual a este, se houver."""
    if not pool:
        return None
    key = _emoji_key(ch)
    base_key = _emoji_base_key(ch)
    for target in (key, base_key):
        for item in pool:
            item_e = item.get("e", "")
            if not item.get("_used") and (item_e == target or _emoji_base_key(item_e) == target):
                item["_used"] = True
                try:
                    raw = np.frombuffer(base64.b64decode(item["png"]), np.uint8)
                    bgra = cv2.imdecode(raw, cv2.IMREAD_UNCHANGED)
                    if bgra is None or bgra.ndim != 3 or bgra.shape[2] != 4:
                        return None
                    im = Image.fromarray(cv2.cvtColor(bgra, cv2.COLOR_BGRA2RGBA))
                    bb = im.getbbox()
                    return im.crop(bb) if bb else None
                except Exception as exc:
                    logger.debug("Falha ao decodificar PNG de emoji original (%r): %s", item_e, exc)
                    return None
    return None


_EMOJI_FALLBACK = {"🫢": "😱", "🥹": "🥺", "🫣": "🙈", "🫠": "😅", "🫡": "👍", "🫶": "❤️", "🫦": "👄"}
_EMOJI_IMG_CACHE: dict[str, Image.Image | None] = {}


def _qt_render_emoji(cluster: str, size: int = 128) -> Image.Image | None:
    """Renderiza emoji colorido via Qt6 (suporta COLRv1 no Fedora, CBDT no Ubuntu, Segoe UI Emoji e Apple Color Emoji)."""
    try:
        from PySide6.QtCore import QCoreApplication, Qt, QThread
        from PySide6.QtGui import QFont, QImage, QPainter

        app = QCoreApplication.instance()
        if app is None or QThread.currentThread() != app.thread():
            return None
        dim = max(64, int(size * 1.45))
        qimg = QImage(dim, dim, QImage.Format.Format_RGBA8888)
        qimg.fill(Qt.GlobalColor.transparent)
        p = QPainter(qimg)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        font = QFont()
        font.setFamilies(["Noto Color Emoji", "Segoe UI Emoji", "Apple Color Emoji", "Twemoji Mozilla", "emoji"])
        font.setPixelSize(size)
        p.setFont(font)
        p.drawText(qimg.rect(), Qt.AlignmentFlag.AlignCenter, cluster)
        p.end()

        arr = np.frombuffer(qimg.constBits(), dtype=np.uint8).reshape((dim, dim, 4)).copy()
        im = Image.fromarray(arr, mode="RGBA")
        bb = im.getbbox()
        if not bb:
            return None
        return im.crop(bb)
    except Exception as exc:
        logger.debug("Falha ao recortar imagem de emoji renderizado: %s", exc)
        return None


def _render_sys_emoji(cluster: str, efont) -> Image.Image | None:
    if cluster in _EMOJI_IMG_CACHE:
        return _EMOJI_IMG_CACHE[cluster]

    # 1) No Linux/Fedora (Noto-COLRv1) ou onde Qt6 estiver ativo, Qt6 renderiza emojis coloridos nativamente
    qt_crop = _qt_render_emoji(cluster, size=128)
    if qt_crop is not None:
        arr = np.asarray(qt_crop)
        if arr.size > 0 and int(np.ptp(arr[:, :, :3], axis=2).max()) > 0:
            _EMOJI_IMG_CACHE[cluster] = qt_crop
            return qt_crop

    # 2) Fallback Pillow (Windows seguiemj.ttf / Ubuntu CBDT / headless)
    if efont is not None:
        from PIL import features

        candidates = [cluster]
        base = _emoji_base_key(cluster)
        if not features.check("raqm") and base != cluster:
            candidates = [base]
        elif base != cluster:
            candidates.append(base)
        fb = _EMOJI_FALLBACK.get(base)
        if fb:
            candidates.append(fb)
        for cand in candidates:
            try:
                tmp = Image.new("RGBA", (int(efont.size * 1.6), int(efont.size * 1.6)), (0, 0, 0, 0))
                ImageDraw.Draw(tmp).text((0, 0), cand, font=efont, embedded_color=True)
                bb = tmp.getbbox()
                if not bb:
                    continue
                crop = tmp.crop(bb)
                arr = np.asarray(crop)
                if cand != candidates[-1] and int(np.ptp(arr[:, :, :3], axis=2).max()) == 0:
                    continue
                _EMOJI_IMG_CACHE[cluster] = crop
                return crop
            except Exception as exc:
                logger.debug("Falha ao renderizar fallback Pillow do emoji %r: %s", cluster, exc)
                continue

    # Se Qt6 desenhou monocromático mas ainda assim válido, usa ele em vez de espaço vazio
    if qt_crop is not None:
        _EMOJI_IMG_CACHE[cluster] = qt_crop
        return qt_crop
    return None


def prewarm_emojis(text: str) -> None:
    """Pré-renderiza e guarda em cache (na thread principal) todos os emojis do texto antes de exportar em Worker."""
    if not text:
        return
    efont = _emoji_font(96)
    for seg, is_e in _segments(text):
        if is_e:
            for cluster in _emoji_clusters(seg):
                if cluster not in _EMOJI_IMG_CACHE:
                    _render_sys_emoji(cluster, efont)


def _draw_emoji(img: Image.Image, seg: str, efont, x: float, base_y: float, size: int,
                pool: list | None = None) -> None:
    """Desenha emojis do tamanho da letra. Se o mesmo emoji estava no Reels original,
    cola o recorte dele (desenho do iPhone); senão usa o renderizador colorido (Qt6/sistema)."""
    for cluster in _emoji_clusters(seg):
        crop = _original_emoji(pool, cluster)
        if crop is None:
            crop = _render_sys_emoji(cluster, efont)
        if crop is not None:
            target = int(size * 1.05)
            scale = min(target / max(1, crop.width), target / max(1, crop.height))
            nw = max(1, int(round(crop.width * scale)))
            nh = max(1, int(round(crop.height * scale)))
            crop = crop.resize((nw, nh), Image.LANCZOS)
            oy = int(base_y - target * 0.88 + (target - nh) / 2)
            ox = int(x + (target - nw) / 2)
            img.alpha_composite(crop, (ox, oy))
        x += size * 1.18


def uses_rewrite(settings: TextSettings) -> bool:
    return settings.mode == "copy" and settings.rewrite and bool(settings.phrase.strip())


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


_JOB_LAYER_CACHE: dict[tuple, np.ndarray | None] = {}


def _job_layer(info: "VideoInfo", ts: TextSettings) -> np.ndarray | None:
    if ts.mode == "write":
        key = (
            "write", info.width, info.height, ts.text, ts.font_size,
            round(float(ts.pos_y), 4), ts.style, tuple(ts.color),
        )
        if key not in _JOB_LAYER_CACHE:
            if len(_JOB_LAYER_CACHE) > 24:
                _JOB_LAYER_CACHE.clear()
            _JOB_LAYER_CACHE[key] = render_text_layer(info.width, info.height, ts)
        return _JOB_LAYER_CACHE[key]
    if uses_rewrite(ts):
        key = (
            "rewrite", info.width, info.height, ts.phrase,
            round(float(getattr(ts, "font_scale", 1.0)), 3),
            round(float(ts.pos_y), 4), ts.font_size, tuple(ts.color),
            ts.outline, json.dumps(ts.layouts or [], sort_keys=True, default=str),
        )
        if key not in _JOB_LAYER_CACHE:
            if len(_JOB_LAYER_CACHE) > 24:
                _JOB_LAYER_CACHE.clear()
            _JOB_LAYER_CACHE[key] = render_rewrite_layer(info.width, info.height, ts)
        return _JOB_LAYER_CACHE[key]
    return None


def resolve_outline(frame_bgr: np.ndarray, settings: TextSettings) -> bool:
    if settings.outline == "on":
        return True
    if settings.outline == "off":
        return False
    return outline_is_dark(frame_bgr, settings.boxes, settings.key_color, settings.tolerance)


def rewrite_block_rects(w: int, h: int, settings: TextSettings) -> list[tuple[int, int, int, int]]:
    """Retângulos (x0, y0, x1, y1) em coordenadas do vídeo de cada bloco de texto reescrito."""
    txt = settings.phrase.strip("\n")
    if not txt.strip():
        return []
    blocks = [b for b in txt.split("\n\n") if b.strip()]
    layouts = settings.layouts or []
    if len(layouts) < len(blocks) and layouts:
        blocks = blocks[: len(layouts) - 1] + ["\n".join(blocks[len(layouts) - 1 :])]
    scale = max(0.3, min(2.0, float(getattr(settings, "font_scale", 1.0))))
    dummy_draw = ImageDraw.Draw(Image.new("L", (1, 1)))
    rects: list[tuple[int, int, int, int]] = []
    for i, block in enumerate(blocks):
        lay = layouts[i] if i < len(layouts) else {
            "cx": w / 2.0, "top": h * settings.pos_y, "cap": settings.font_size * 0.72,
            "pitch": settings.font_size * 1.25, "outline": True, "color": settings.color,
        }
        orig_cap = float(lay["cap"])
        orig_pitch = float(lay["pitch"])
        cap = orig_cap * scale
        pitch = orig_pitch * scale
        size = max(10, int(round((lay.get("size") or _fit_font_size(orig_cap)) * scale)))
        font = _font(size)
        efont = _emoji_font(size)
        pool = lay.get("emoji_imgs") or []
        lines = block.split("\n")
        orig_h = (len(lines) - 1) * orig_pitch + orig_cap
        total_h = (len(lines) - 1) * pitch + cap
        top = float(lay["top"]) + (orig_h - total_h) / 2.0
        box = lay.get("box")
        if box and len(box) >= 4:
            by0, by1 = float(box[1]), float(box[3])
            if top + total_h > by1 + cap * 0.5:
                top = by0 + max(0.0, ((by1 - by0) - total_h) / 2.0)
        if top + total_h > h - 12:
            top = max(12.0, h - 12.0 - total_h)
        max_w = 0.0
        for line in lines:
            lw = 0.0
            for seg, is_e in _segments(line):
                if is_e and (efont is not None or pool):
                    lw += len(_emoji_clusters(seg)) * size * 1.15
                else:
                    lw += dummy_draw.textlength(seg, font=font)
            max_w = max(max_w, lw)
        pad = max(10.0, cap * 0.25)
        cx = float(lay["cx"])
        x0 = max(0, int(round(cx - max_w / 2.0 - pad)))
        x1 = min(w, int(round(cx + max_w / 2.0 + pad)))
        y0 = max(0, int(round(top - pad)))
        y1 = min(h, int(round(top + total_h + pad * 1.4)))
        rects.append((x0, y0, max(x0 + 20, x1), max(y0 + 20, y1)))
    return rects


def _paste_box(
    out: np.ndarray,
    fg: np.ndarray,
    alpha: np.ndarray,
    box,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    w: int,
    h: int,
) -> None:
    """Cola o recorte `fg` com máscara `alpha` no destino (suporta caixa de imagem movida/redimensionada)."""
    if is_fix_box(box) and len(box) >= 9:
        dx0, dy0, dx1, dy1 = int(box[5]), int(box[6]), int(box[7]), int(box[8])
        dw, dh = max(4, dx1 - dx0), max(4, dy1 - dy0)
        fg_r = cv2.resize(fg, (dw, dh), interpolation=cv2.INTER_AREA if dw < fg.shape[1] else cv2.INTER_CUBIC)
        a_r = cv2.resize(alpha[:, :, 0], (dw, dh), interpolation=cv2.INTER_LINEAR)[:, :, None]
        cx0, cy0 = max(0, dx0), max(0, dy0)
        cx1, cy1 = min(w, dx0 + dw), min(h, dy0 + dh)
        if cx1 <= cx0 or cy1 <= cy0:
            return
        sx0, sy0 = cx0 - dx0, cy0 - dy0
        sx1, sy1 = sx0 + (cx1 - cx0), sy0 + (cy1 - cy0)
        fg_c = fg_r[sy0:sy1, sx0:sx1]
        a_c = a_r[sy0:sy1, sx0:sx1]
        out[cy0:cy1, cx0:cx1] = (
            fg_c.astype(np.float32) * a_c + out[cy0:cy1, cx0:cx1].astype(np.float32) * (1.0 - a_c)
        ).astype(np.uint8)
    else:
        out[y0:y1, x0:x1] = (
            fg.astype(np.float32) * alpha + out[y0:y1, x0:x1].astype(np.float32) * (1.0 - alpha)
        ).astype(np.uint8)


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
            if uses_rewrite(settings) and not is_fix_box(box):
                continue  # a frase é reescrita; só as áreas de imagem são copiadas
            clipped = _clip_box(box, w, h)
            if clipped is None:
                continue
            x0, y0, x1, y1 = clipped
            roi = orig_frame_bgr[y0:y1, x0:x1]
            if is_fix_box(box):
                alpha_2d, fg = _fix_alpha(roi.shape[:2]), roi
            else:
                alpha_2d, fg = _box_alpha(roi, settings.key_color, settings.tolerance, with_outline, settings.boxed, (w, h))
            alpha = alpha_2d[:, :, None]
            _paste_box(out, fg, alpha, box, x0, y0, x1, y1, w, h)
    if text_layer is not None and (settings.mode == "write" or uses_rewrite(settings)):
        out = apply_layer(out, text_layer)
    return out


class ComposeCache:
    """Reaproveita a máscara da frase enquanto a área da frase não muda."""

    def __init__(self) -> None:
        self.boxes: dict[int, tuple[np.ndarray, np.ndarray]] = {}  # idx -> (roi, alpha)
        self.last_out: np.ndarray | None = None

    @staticmethod
    def _same(a: np.ndarray, b: np.ndarray) -> bool:
        if a.shape != b.shape:
            return False
        # Igual ao original: ruído de compressão não conta; só recalcula a máscara
        # quando uma parte visível da área muda (> 28 níveis em mais de 1/2000 dos pixels).
        diff = cv2.absdiff(a, b).max(axis=2)
        return int((diff > 28).sum()) <= max(4, (a.shape[0] * a.shape[1]) // 2000)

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
                if uses_rewrite(settings) and not is_fix_box(box):
                    continue
                clipped = _clip_box(box, w, h)
                if clipped is None:
                    continue
                x0, y0, x1, y1 = clipped
                roi = orig_frame_bgr[y0:y1, x0:x1]
                cached = self.boxes.get(idx)
                fg = roi
                if cached is not None and self._same(cached[0], roi):
                    alpha = cached[1]
                else:
                    if is_fix_box(box):
                        alpha_2d = _fix_alpha(roi.shape[:2])
                    else:
                        alpha_2d, _ = _box_alpha(
                            roi, settings.key_color, settings.tolerance, with_outline, settings.boxed, (w, h)
                        )
                    alpha = alpha_2d[:, :, None]
                    self.boxes[idx] = (roi.copy(), alpha)
                _paste_box(out, fg, alpha, box, x0, y0, x1, y1, w, h)
        if text_layer is not None and (settings.mode == "write" or uses_rewrite(settings)):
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


def preview(
    job: Job,
    t: float,
    wm: Watermark | None = None,
    photo_cache: dict[str, np.ndarray] | None = None,
    *,
    orig_frame: np.ndarray | None = None,
    anti_copy_cfg=None,
    frame_idx: int = 0,
) -> tuple[np.ndarray | None, np.ndarray | None]:
    """Retorna (quadro original, quadro resultado) no instante t, com Anti-Cópia ao vivo opcional."""
    info = job.info or probe(job.reel)
    orig = orig_frame if orig_frame is not None else read_frame(job.reel, t)
    if orig is None:
        return None, None
    if t > job.cut or not job.photo:
        res = orig.copy()
    else:
        cache = photo_cache if photo_cache is not None else _PHOTO_CACHE
        if job.photo not in cache:
            cache[job.photo] = load_photo(job.photo)
        zoom = 1.0 + (0.06 * (t / max(0.01, job.cut))) if job.kenburns else 1.0
        bg = fit_photo(cache[job.photo], info.width, info.height, job.fit, job.pos_y, zoom=zoom)
        layer = _job_layer(info, job.text)
        with_out = resolve_outline(orig, job.text) if job.text.mode == "copy" else False
        res = compose(bg, orig, job.text, layer, with_out)

    if wm and wm.enabled:
        res = apply_layer(res, render_watermark(info.width, info.height, wm))

    if anti_copy_cfg is not None and getattr(anti_copy_cfg, "enabled", False):
        import anti_copy

        has_sensitive = bool(getattr(anti_copy_cfg, "has_sensitive_text", False)) or (
            job.text.mode != "none" and bool((job.text.text or "").strip() or job.text.boxes)
        )
        res = anti_copy.get_preview_engine().apply_preview_frame(
            res,
            anti_copy_cfg,
            duration=float(info.duration or 5.0),
            current_t=float(t),
            frame_idx=int(frame_idx),
            has_sensitive_text=has_sensitive,
        )
    return orig, res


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


_SW_ENCODER_CACHE: list[str] | None = None
_STD_FPS_VALUES = (23.976, 24.0, 25.0, 29.97, 30.0, 50.0, 59.94, 60.0)


def sanitize_fps(fps: float | None, default: float = 30.0) -> float:
    """Normaliza FPS para um valor CFR limpo e suportado por encoders HW (ex.: h264_qsv)."""
    try:
        val = float(fps or default)
    except Exception:
        val = default
    if not (val > 0.0) or val != val:
        return default
    val = max(15.0, min(60.0, val))
    nearest = min(_STD_FPS_VALUES, key=lambda std: abs(val - std))
    if abs(val - nearest) <= 0.15:
        return nearest
    return round(val, 2)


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
        capture_output=True, text=True, encoding="utf-8", errors="ignore",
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
        capture_output=True, text=True, encoding="utf-8", errors="ignore",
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
    anti_copy_cfg=None,
    progress_cb: Callable[[float], None] | None = None,
    cancel_cb: Callable[[], bool] | None = None,
) -> Path:
    """Gera o Reels final: intro com foto nova + restante do vídeo original + áudio original.

    Quando `anti_copy_cfg` está habilitado, injeta os filtros Anti-Cópia diretamente no
    `filter_complex` final (encode único, eliminando o 2º passe de re-encode).
    """
    info = job.info or probe(job.reel)
    # Foto até o fim (Reels todo parado): o vídeo inteiro vira a foto nova, sem emenda.
    fps = sanitize_fps(info.fps or 30.0)
    fps_s = f"{fps:.3f}"
    full = bool(info.duration) and job.cut >= info.duration - 0.15
    max_cut = max(0.01, info.duration - 0.05) if info.duration else max(0.01, job.cut)
    cut = info.duration if full else max(0.01, min(job.cut, max_cut))
    photo_bgr = load_photo(job.photo)
    text_layer = _job_layer(info, job.text)

    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="reels_"))
    intro_path = tmp_dir / "intro.mkv"

    try:
        total_intro = max(1, int(round(cut * fps)))
        enc_cmd = [
            FFMPEG, "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "bgr24",
            "-s", f"{info.width}x{info.height}", "-r", fps_s,
            "-i", "-",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "10", "-pix_fmt", "yuv420p",
            str(intro_path),
        ]
        enc_proc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW)
        assert enc_proc.stdin is not None

        cache = ComposeCache()
        with_out: bool | None = None
        vf = f"fps={fps_s},scale={info.width}:{info.height}"
        # Para durações ultracurtas (ex.: 0.01s = 1 frame para capa), garante leitura de pelo menos 1 frame
        read_dur = max(cut, 2.0 / fps)
        frames_gen = _ffmpeg_frames(job.reel, info.width, info.height, vf, extra_args=["-t", f"{read_dur:.4f}"])
        written = 0
        for idx, orig in enumerate(frames_gen):
            if written >= total_intro:
                break
            if cancel_cb and cancel_cb():
                enc_proc.kill()
                raise Cancelled()
            if with_out is None:
                with_out = resolve_outline(orig, job.text) if job.text.mode == "copy" else False
            zoom = 1.0 + (0.06 * (idx / max(1, total_intro - 1))) if (job.kenburns and total_intro > 1) else 1.0
            bg = fit_photo(photo_bgr, info.width, info.height, job.fit, job.pos_y, zoom=zoom)
            frame = cache.compose(bg, orig, job.text, text_layer, with_out)
            enc_proc.stdin.write(frame.tobytes())
            written += 1
            if progress_cb:
                progress_cb(min(0.6, 0.6 * (written / total_intro)))

        # Fallback defensivo caso _ffmpeg_frames não retorne frame em cut ultracurto
        if written == 0:
            orig0 = read_frame(job.reel, 0.0)
            if orig0 is None:
                orig0 = np.zeros((info.height, info.width, 3), dtype=np.uint8)
            elif orig0.shape[1] != info.width or orig0.shape[0] != info.height:
                orig0 = cv2.resize(orig0, (info.width, info.height))
            with_out = resolve_outline(orig0, job.text) if job.text.mode == "copy" else False
            bg = fit_photo(photo_bgr, info.width, info.height, job.fit, job.pos_y, zoom=1.0)
            frame = cache.compose(bg, orig0, job.text, text_layer, with_out)
            enc_proc.stdin.write(frame.tobytes())
            written = 1

        while written < total_intro and cache.last_out is not None:
            enc_proc.stdin.write(cache.last_out.tobytes())
            written += 1

        enc_proc.stdin.close()
        stderr_bytes = enc_proc.stderr.read() if enc_proc.stderr else b""
        if enc_proc.wait() != 0:
            raise RuntimeError(f"Falha ao montar a parte da foto: {stderr_bytes.decode('utf-8', 'ignore')}")

        if cancel_cb and cancel_cb():
            raise Cancelled()

        base_inputs = ["-i", str(intro_path), "-i", str(job.reel)]
        wm_layer = render_watermark(info.width, info.height, wm) if (wm and wm.enabled) else None
        trim_start = max(cut, written / fps)
        if full or (bool(info.duration) and trim_start >= info.duration - 0.05):
            base_fc = f"[0:v]fps={fps_s},setsar=1,format=yuv420p"
        else:
            base_fc = (
                f"[1:v]trim=start={trim_start:.4f},setpts=PTS-STARTPTS,fps={fps_s},setsar=1,format=yuv420p[b];"
                f"[0:v]fps={fps_s},setsar=1,format=yuv420p[a];[a][b]concat=n=2:v=1,fps={fps_s}"
            )
        next_in_idx = 2
        if wm_layer is not None:
            wm_path = tmp_dir / "marca.png"
            cv2.imwrite(str(wm_path), wm_layer)
            base_inputs += ["-loop", "1", "-i", str(wm_path)]
            base_fc += f"[c];[c][2:v]overlay=0:0:shortest=1:format=auto,fps={fps_s},format=yuv420p[v_base]"
            next_in_idx = 3
        else:
            base_fc += "[v_base]"

        use_ac = bool(anti_copy_cfg is not None and getattr(anti_copy_cfg, "enabled", False))
        clean_eff = bool(clean or (use_ac and getattr(anti_copy_cfg, "clean_metadata", True)))
        enc_opts = encode_args(clean_eff)

        if not use_ac:
            def _build_final_cmd(cur_enc: list[str]) -> list[str]:
                cmd = [FFMPEG, "-y", "-v", "error", *base_inputs, "-filter_complex", base_fc, "-map", "[v_base]", "-r", fps_s]
                if info.has_audio:
                    cmd += ["-map", "1:a:0", "-c:a", "copy"]
                cmd += [*cur_enc, str(out_p)]
                return cmd

            res = subprocess.run(
                _build_final_cmd(enc_opts),
                capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW,
            )
            if res.returncode != 0 and is_hw_encoder(enc_opts):
                res = subprocess.run(
                    _build_final_cmd(sw_encode_args(clean_eff)),
                    capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW,
                )
            if res.returncode != 0:
                raise RuntimeError(res.stderr or "Erro ao gerar vídeo final")
            if clean_eff:
                exiftool_clean(out_p)
            if progress_cb:
                progress_cb(1.0)
            return out_p

        # Encode único com cadeia Anti-Cópia injetada diretamente no filter_complex + Gate KPI
        import anti_copy

        has_text = bool(anti_copy_cfg.has_sensitive_text) or (
            job.text.mode != "none" and bool((job.text.text or "").strip() or job.text.boxes)
        )
        ac_eff = anti_copy.AntiCopyConfig.from_dict(anti_copy_cfg.to_dict())
        ac_eff.enabled = True
        ac_eff.has_sensitive_text = has_text
        ac_eff.seed = anti_copy_cfg.seed

        silences: list[tuple[float, float]] = []
        if ac_eff.micro_cuts_silences and info.has_audio and info.duration >= 2.2:
            silences = anti_copy.detect_silences(
                job.reel,
                duration=info.duration,
                ffmpeg_bin=FFMPEG,
                min_duration=ac_eff.silence_min_duration,
            )

        max_attempts = max(1, int(ac_eff.max_gate_attempts)) if ac_eff.enable_kpi_gate else 1
        best_tmp = out_p.parent / f"{out_p.stem}.render_ac_best{out_p.suffix or '.mp4'}"
        attempt_tmp = out_p.parent / f"{out_p.stem}.render_ac_tmp{out_p.suffix or '.mp4'}"
        best_rank: tuple[int, float, float] | None = None

        try:
            for attempt in range(1, max_attempts + 1):
                if cancel_cb and cancel_cb():
                    raise Cancelled()
                plan = anti_copy.build_anti_copy_plan(
                    info.duration,
                    has_audio=info.has_audio,
                    silences=silences,
                    cfg=ac_eff,
                    attempt=attempt,
                )
                run_inputs = list(base_inputs)
                ov_idx: int | None = None
                if ac_eff.light_overlay:
                    ac_ov = anti_copy.build_overlay_png(
                        tmp_dir / f"ac_ov_{attempt}.png",
                        info.width,
                        info.height,
                        text=ac_eff.overlay_text,
                        opacity=plan.overlay_opacity,
                        seed=plan.overlay_seed,
                    )
                    run_inputs += ["-loop", "1", "-i", str(ac_ov)]
                    ov_idx = next_in_idx

                ac_parts, v_out, a_out = anti_copy.append_anti_copy_filters(
                    "[v_base]",
                    "[1:a:0]" if info.has_audio else None,
                    plan,
                    width=info.width,
                    height=info.height,
                    fps=fps,
                    overlay_input_idx=ov_idx,
                    cfg=ac_eff,
                    prefix="ac",
                )
                full_fc = f"{base_fc};{';'.join(ac_parts)}"

                def _build_ac_cmd(cur_enc: list[str]) -> list[str]:
                    cmd = [FFMPEG, "-y", "-v", "error", *run_inputs, "-filter_complex", full_fc, "-map", v_out, "-r", fps_s]
                    if a_out is not None:
                        cmd += ["-map", a_out, "-c:a", "aac", "-b:a", "192k"]
                    cmd += list(cur_enc)
                    if clean_eff:
                        cmd = anti_copy.ensure_clean_metadata_flags(cmd)
                    cmd.append(str(attempt_tmp))
                    return cmd

                res = subprocess.run(
                    _build_ac_cmd(enc_opts),
                    capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW,
                )
                if res.returncode != 0 and is_hw_encoder(enc_opts):
                    res = subprocess.run(
                        _build_ac_cmd(sw_encode_args(clean_eff)),
                        capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW,
                    )
                if res.returncode != 0 or not attempt_tmp.exists():
                    raise RuntimeError(res.stderr or "Erro ao gerar vídeo final com Anti-Cópia")

                metrics = anti_copy._evaluate_gate_if_possible(
                    Path(job.reel),
                    attempt_tmp,
                    ac_eff,
                    ffmpeg_bin=FFMPEG,
                    ffprobe_bin=FFPROBE,
                    attempt=attempt,
                )
                rank = anti_copy._metrics_rank(metrics)
                if best_rank is None or rank >= best_rank:
                    best_rank = rank
                    os.replace(attempt_tmp, best_tmp)
                elif attempt_tmp.exists():
                    try:
                        attempt_tmp.unlink()
                    except OSError as exc:
                        logger.debug("Falha ao remover temporário %s: %s", attempt_tmp, exc)

                if metrics is None or metrics.passed:
                    break

            if clean_eff:
                exiftool_clean(best_tmp)
            os.replace(best_tmp, out_p)
            if progress_cb:
                progress_cb(1.0)
            return out_p
        finally:
            for p_tmp in (attempt_tmp, best_tmp):
                if p_tmp.exists():
                    try:
                        p_tmp.unlink()
                    except OSError as exc:
                        logger.debug("Falha ao limpar temporário %s: %s", p_tmp, exc)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
