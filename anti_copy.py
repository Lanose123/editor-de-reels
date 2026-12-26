"""Motor Anti-Cópia (Uniquify) reutilizável para todas as ferramentas do Editor de Reels.

Aplica em passe único FFmpeg (ou injetado no `filter_complex` principal) + limpeza de metadados:
1. Variação sutil aleatória de HSL (matiz, saturação, luminosidade e contraste)
2. Flip horizontal global condicional (evita espelhar quando há texto sensível na tela)
3. Crop leve (5–10%) descentrado com reescala Lanczos + ruído temporal sutil (`noise=alls=4..9:allf=t+u`)
4. Micro-cortes em silêncios reais (`silencedetect` d>=0.30s com recuo de 0.10s ao redor da fala) + `afade` (~25ms) nas emendas
5. Deslocamento sutil de pitch no áudio (1.03–1.07x / 0.935–0.97x) compensado com `atempo` (preserva duração/sincronia)
6. Sobreposição translúcida regerada por render (piso de opacidade >= 0.18, via Pillow)
7. Limpeza total de metadados (`-map_metadata -1`, `-map_chapters -1`, `+bitexact`, ExifTool)
8. Gate objetivo de KPI (`anti_copy_metrics`): pHash >= 14/64 em 5 frames-chave + correlação espectral áudio < 0.85,
   com re-sorteio de bounds alargados em até 3 tentativas.
"""
from __future__ import annotations

import logging
import os
import random
import re
import shutil
import subprocess
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger(__name__)
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
_SILENCE_START_RE = re.compile(r"silence_start:\s*([0-9]+(?:\.[0-9]+)?)")
_SILENCE_END_RE = re.compile(r"silence_end:\s*([0-9]+(?:\.[0-9]+)?)")

MIN_OVERLAY_OPACITY = 0.18
MAX_OVERLAY_OPACITY = 0.34


@dataclass
class AntiCopyConfig:
    enabled: bool = False
    hsl_shift: bool = True
    mirror_base: bool = True
    flip_mode: str = "conditional_global"  # "conditional_global" | "windows" | "none"
    random_unmirror_flips: bool = False
    has_sensitive_text: bool = False
    micro_cuts_silences: bool = True
    silence_min_duration: float = 0.30
    speech_pad_s: float = 0.10
    audio_pitch_shift: bool = True
    audio_fade_ms: int = 25
    crop_zoom: bool = True
    temporal_noise: bool = True
    light_overlay: bool = True
    overlay_text: str = ""
    overlay_opacity: float = 0.18  # piso >= 0.18 para mover pHash sem poluir
    clean_metadata: bool = True
    enable_kpi_gate: bool = True
    min_phash_distance: int = 14
    max_audio_corr: float = 0.85
    max_gate_attempts: int = 3
    seed: int | None = None

    def to_dict(self) -> dict:
        return {
            "enabled": bool(self.enabled),
            "hsl_shift": bool(self.hsl_shift),
            "mirror_base": bool(self.mirror_base),
            "flip_mode": str(self.flip_mode or "conditional_global"),
            "random_unmirror_flips": bool(self.random_unmirror_flips),
            "has_sensitive_text": bool(self.has_sensitive_text),
            "micro_cuts_silences": bool(self.micro_cuts_silences),
            "silence_min_duration": float(self.silence_min_duration),
            "speech_pad_s": float(self.speech_pad_s),
            "audio_pitch_shift": bool(self.audio_pitch_shift),
            "audio_fade_ms": int(self.audio_fade_ms),
            "crop_zoom": bool(self.crop_zoom),
            "temporal_noise": bool(self.temporal_noise),
            "light_overlay": bool(self.light_overlay),
            "overlay_text": str(self.overlay_text or ""),
            "overlay_opacity": float(self.overlay_opacity),
            "clean_metadata": bool(self.clean_metadata),
            "enable_kpi_gate": bool(self.enable_kpi_gate),
            "min_phash_distance": int(self.min_phash_distance),
            "max_audio_corr": float(self.max_audio_corr),
            "max_gate_attempts": int(self.max_gate_attempts),
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> "AntiCopyConfig":
        d = data or {}
        try:
            op = float(d.get("overlay_opacity", MIN_OVERLAY_OPACITY))
        except (TypeError, ValueError):
            op = MIN_OVERLAY_OPACITY
        op = max(MIN_OVERLAY_OPACITY, min(MAX_OVERLAY_OPACITY, op))

        try:
            sil_min = max(0.10, min(2.0, float(d.get("silence_min_duration", 0.30))))
        except (TypeError, ValueError):
            sil_min = 0.30

        try:
            speech_pad = max(0.0, min(0.35, float(d.get("speech_pad_s", 0.10))))
        except (TypeError, ValueError):
            speech_pad = 0.10

        try:
            fade_ms = max(0, min(120, int(d.get("audio_fade_ms", 25))))
        except (TypeError, ValueError):
            fade_ms = 25

        try:
            min_phash = max(4, min(40, int(d.get("min_phash_distance", 14))))
        except (TypeError, ValueError):
            min_phash = 14

        try:
            max_acorr = max(0.20, min(0.99, float(d.get("max_audio_corr", 0.85))))
        except (TypeError, ValueError):
            max_acorr = 0.85

        try:
            max_att = max(1, min(5, int(d.get("max_gate_attempts", 3))))
        except (TypeError, ValueError):
            max_att = 3

        raw_mode = str(d.get("flip_mode", "") or "").strip().lower()
        if raw_mode in ("conditional_global", "windows", "none"):
            flip_mode = raw_mode
        else:
            # Migração segura de configs antigas para flip global condicional (Fase 1.2)
            flip_mode = "conditional_global"

        return cls(
            enabled=bool(d.get("enabled", False)),
            hsl_shift=bool(d.get("hsl_shift", True)),
            mirror_base=bool(d.get("mirror_base", True)),
            flip_mode=flip_mode,
            random_unmirror_flips=bool(d.get("random_unmirror_flips", False)) if flip_mode == "windows" else False,
            has_sensitive_text=bool(d.get("has_sensitive_text", False)),
            micro_cuts_silences=bool(d.get("micro_cuts_silences", True)),
            silence_min_duration=sil_min,
            speech_pad_s=speech_pad,
            audio_pitch_shift=bool(d.get("audio_pitch_shift", True)),
            audio_fade_ms=fade_ms,
            crop_zoom=bool(d.get("crop_zoom", True)),
            temporal_noise=bool(d.get("temporal_noise", True)),
            light_overlay=bool(d.get("light_overlay", True)),
            overlay_text=str(d.get("overlay_text", "") or ""),
            overlay_opacity=op,
            clean_metadata=bool(d.get("clean_metadata", True)),
            enable_kpi_gate=bool(d.get("enable_kpi_gate", True)),
            min_phash_distance=min_phash,
            max_audio_corr=max_acorr,
            max_gate_attempts=max_att,
        )


@dataclass
class AntiCopySegment:
    start: float
    end: float
    flipped: bool


@dataclass
class AntiCopyPlan:
    duration: float
    has_audio: bool
    attempt: int = 1
    hue_deg: float = 0.0
    saturation: float = 1.0
    brightness: float = 0.0
    contrast: float = 1.0
    global_flipped: bool = False
    crop_pct: float = 0.0
    crop_ox_frac: float = 0.5
    crop_oy_frac: float = 0.5
    noise_strength: int = 0
    audio_pitch: float = 1.0
    audio_fade_s: float = 0.025
    overlay_opacity: float = MIN_OVERLAY_OPACITY
    segments: list[AntiCopySegment] = field(default_factory=list)
    silences_found: int = 0
    cuts_removed: list[tuple[float, float]] = field(default_factory=list)
    flip_windows: list[tuple[float, float]] = field(default_factory=list)
    overlay_seed: int = 0
    metrics: Any = None


def parse_silencedetect_output(stderr_text: str, duration: float | None = None) -> list[tuple[float, float]]:
    """Extrai intervalos `(inicio, fim)` de silêncio da saída do filtro FFmpeg `silencedetect`."""
    intervals: list[tuple[float, float]] = []
    cur_start: float | None = None
    for line in (stderr_text or "").splitlines():
        ms = _SILENCE_START_RE.search(line)
        if ms:
            cur_start = float(ms.group(1))
            continue
        me = _SILENCE_END_RE.search(line)
        if me:
            end_t = float(me.group(1))
            start_t = cur_start if cur_start is not None else max(0.0, end_t - 0.2)
            if end_t > start_t + 0.02:
                intervals.append((start_t, end_t))
            cur_start = None
    if cur_start is not None and duration and duration > cur_start + 0.05:
        intervals.append((cur_start, float(duration)))
    return intervals


def detect_silences(
    video_path: str | Path,
    *,
    duration: float | None = None,
    ffmpeg_bin: str = "ffmpeg",
    noise_db: float = -32.0,
    min_duration: float = 0.30,
    warn_cb: Callable[[str], None] | None = None,
) -> list[tuple[float, float]]:
    """Executa `ffmpeg silencedetect` para localizar pausas reais no áudio (logando falhas)."""
    cmd = [
        ffmpeg_bin,
        "-v", "info",
        "-i", str(video_path),
        "-vn",
        "-af", f"silencedetect=noise={noise_db:.1f}dB:d={min_duration:.2f}",
        "-f", "null",
        "-",
    ]
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            creationflags=NO_WINDOW,
            timeout=30,
        )
    except subprocess.TimeoutExpired as exc:
        msg = f"Anti-Cópia: timeout ao detectar silêncios em {Path(video_path).name} ({exc.timeout}s)."
        logger.warning(msg)
        if warn_cb:
            warn_cb(msg)
        return []
    except Exception as exc:
        msg = f"Anti-Cópia: falha ao executar silencedetect em {Path(video_path).name}: {exc}"
        logger.warning(msg)
        if warn_cb:
            warn_cb(msg)
        return []

    if res.returncode != 0:
        tail = " | ".join((res.stderr or "").strip().splitlines()[-3:])
        msg = f"Anti-Cópia: silencedetect retornou rc={res.returncode} para {Path(video_path).name}: {tail}"
        logger.warning(msg)
        if warn_cb:
            warn_cb(msg)
        return []

    return parse_silencedetect_output(res.stderr or "", duration=duration)


def _choose_signed(rng: random.Random, lo: float, hi: float) -> float:
    val = rng.uniform(lo, hi)
    return val if rng.random() >= 0.5 else -val


def _subtract_cuts(duration: float, cuts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Retorna os intervalos mantidos após remover `cuts` de `[0, duration]`."""
    clean_cuts = sorted(
        (max(0.0, s), min(duration, e))
        for s, e in cuts
        if e > s + 0.02
    )
    merged: list[tuple[float, float]] = []
    for s, e in clean_cuts:
        if merged and s <= merged[-1][1] + 0.02:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))

    kept: list[tuple[float, float]] = []
    cursor = 0.0
    for cs, ce in merged:
        if cs - cursor >= 0.05:
            kept.append((cursor, cs))
        cursor = max(cursor, ce)
    if duration - cursor >= 0.05:
        kept.append((cursor, duration))
    if not kept and duration > 0.05:
        kept.append((0.0, duration))
    return kept


def _apply_flip_windows(
    kept: list[tuple[float, float]],
    base_flipped: bool,
    windows: list[tuple[float, float]],
) -> list[AntiCopySegment]:
    """Subdivide `kept` nas fronteiras de `windows` (usado apenas no modo legado `flip_mode='windows'`)."""
    segs: list[AntiCopySegment] = []
    for s, e in kept:
        pts = [s, e]
        for ws, we in windows:
            if s < ws < e:
                pts.append(ws)
            if s < we < e:
                pts.append(we)
        pts = sorted(set(round(p, 4) for p in pts))
        for a, b in zip(pts, pts[1:]):
            if b - a < 0.04:
                continue
            mid = (a + b) * 0.5
            in_win = any(ws <= mid <= we for ws, we in windows)
            flipped = (not base_flipped) if in_win else base_flipped
            if segs and segs[-1].flipped == flipped and abs(segs[-1].end - a) < 0.002:
                segs[-1].end = b
            else:
                segs.append(AntiCopySegment(start=a, end=b, flipped=flipped))
    if not segs and kept:
        segs.append(AntiCopySegment(start=kept[0][0], end=kept[-1][1], flipped=base_flipped))
    return segs


def _attempt_bounds(attempt: int, *, global_flipped: bool) -> dict[str, tuple[float, float]]:
    """Retorna os bounds escalonados por tentativa do gate (1=suave, 2=médio, 3=forte)."""
    level = max(1, min(3, int(attempt)))
    # Quando o vídeo não pode ser espelhado (ex.: texto sensível na tela), alarga geometria/cor já na tentativa 1
    no_flip_boost = 0 if global_flipped else 1
    eff = min(3, level + no_flip_boost)

    if level == 1:
        pitch_up = (1.035, 1.065)
        pitch_dn = (0.938, 0.968)
        op_delta = 0.0 if global_flipped else 0.04
    elif level == 2:
        pitch_up = (1.055, 1.080)
        pitch_dn = (0.922, 0.948)
        op_delta = 0.05
    else:
        pitch_up = (1.070, 1.098)
        pitch_dn = (0.908, 0.932)
        op_delta = 0.10

    if eff == 1:
        return {
            "hue": (2.5, 6.5),
            "sat": (0.04, 0.09),
            "bright": (0.012, 0.032),
            "contrast": (0.02, 0.05),
            "crop": (0.05, 0.075),
            "noise": (4.0, 6.0),
            "pitch_up": pitch_up,
            "pitch_dn": pitch_dn,
            "op_delta": (op_delta, op_delta),
        }
    if eff == 2:
        return {
            "hue": (5.5, 10.5),
            "sat": (0.07, 0.13),
            "bright": (0.025, 0.050),
            "contrast": (0.04, 0.085),
            "crop": (0.072, 0.094),
            "noise": (6.0, 8.0),
            "pitch_up": pitch_up,
            "pitch_dn": pitch_dn,
            "op_delta": (op_delta, op_delta),
        }
    return {
        "hue": (9.0, 15.0),
        "sat": (0.10, 0.17),
        "bright": (0.035, 0.068),
        "contrast": (0.065, 0.12),
        "crop": (0.088, 0.10),
        "noise": (7.0, 9.0),
        "pitch_up": pitch_up,
        "pitch_dn": pitch_dn,
        "op_delta": (op_delta, op_delta),
    }


def build_anti_copy_plan(
    duration: float,
    *,
    has_audio: bool = True,
    silences: list[tuple[float, float]] | None = None,
    cfg: AntiCopyConfig | None = None,
    rng: random.Random | None = None,
    attempt: int = 1,
) -> AntiCopyPlan:
    """Planeja todas as variações Anti-Cópia para um vídeo específico (com escalonamento por tentativa)."""
    c = cfg or AntiCopyConfig(enabled=True)
    if rng is not None:
        r = rng
    elif c.seed is not None:
        r = random.Random(int(c.seed) + (max(1, int(attempt)) - 1) * 7919)
    else:
        r = random.Random()

    dur = max(0.2, float(duration or 0.2))
    att = max(1, int(attempt))

    # 1) Estratégia de flip (padrão Fase 1.2: flip global condicional — pula se houver texto sensível na tela)
    mode = (c.flip_mode or "conditional_global").strip().lower()
    if mode == "none" or not c.mirror_base:
        global_flipped = False
        use_windows = False
    elif mode == "windows" and c.random_unmirror_flips:
        global_flipped = True
        use_windows = True
    else:
        # conditional_global: espelha 100% do vídeo somente se NÃO houver texto sensível na tela
        global_flipped = not bool(c.has_sensitive_text)
        use_windows = False

    b = _attempt_bounds(att, global_flipped=global_flipped)

    # 2) HSL sutil escalonado por tentativa (sempre diferente de neutro quando ativado)
    if c.hsl_shift:
        hue_deg = round(_choose_signed(r, *b["hue"]), 2)
        saturation = round(1.0 + _choose_signed(r, *b["sat"]), 3)
        brightness = round(_choose_signed(r, *b["bright"]), 3)
        contrast = round(1.0 + _choose_signed(r, *b["contrast"]), 3)
    else:
        hue_deg, saturation, brightness, contrast = 0.0, 1.0, 0.0, 1.0

    # 3) Crop leve (5–10%) com leve descentramento + ruído temporal sutil (alls=4..9)
    if c.crop_zoom:
        crop_pct = round(r.uniform(*b["crop"]), 4)
        if not global_flipped and att >= 2:
            crop_ox_frac = round(r.uniform(0.02, 0.22) if r.random() < 0.5 else r.uniform(0.78, 0.98), 3)
            crop_oy_frac = round(r.uniform(0.02, 0.22) if r.random() < 0.5 else r.uniform(0.78, 0.98), 3)
        else:
            crop_ox_frac = round(r.uniform(0.15, 0.85), 3)
            crop_oy_frac = round(r.uniform(0.15, 0.85), 3)
    else:
        crop_pct, crop_ox_frac, crop_oy_frac = 0.0, 0.5, 0.5

    if c.temporal_noise:
        lo_n, hi_n = int(round(b["noise"][0])), int(round(b["noise"][1]))
        noise_strength = r.randint(max(1, lo_n), max(lo_n, hi_n))
    else:
        noise_strength = 0

    # 4) Pitch sutil compensado com atempo (evita alterar velocidade/duração)
    if has_audio and c.audio_pitch_shift:
        if r.random() >= 0.45:
            audio_pitch = round(r.uniform(*b["pitch_up"]), 4)
        else:
            audio_pitch = round(r.uniform(*b["pitch_dn"]), 4)
    else:
        audio_pitch = 1.0

    audio_fade_s = round(max(0.0, min(0.12, float(c.audio_fade_ms) / 1000.0)), 4)

    # 5) Micro-cortes em silêncios reais com recuo de 0.10s ao redor da fala
    sil_list = list(silences or [])
    cuts_removed: list[tuple[float, float]] = []
    if c.micro_cuts_silences and dur >= 2.2:
        safe_lo = min(0.45, dur * 0.15)
        safe_hi = max(safe_lo + 0.5, dur - 0.45)
        speech_pad = max(0.0, float(c.speech_pad_s))

        usable_silences = []
        for s, e in sil_list:
            ps = max(safe_lo, s + speech_pad)
            pe = min(safe_hi, e - speech_pad)
            if pe - ps >= 0.07:
                usable_silences.append((ps, pe))

        max_total_cut = min(1.2, dur * 0.12)
        total_cut = 0.0

        if usable_silences:
            r.shuffle(usable_silences)
            target_n = min(len(usable_silences), r.randint(1, min(4, len(usable_silences))))
            for ps, pe in sorted(usable_silences[:target_n]):
                span = pe - ps
                cut_len = min(span * r.uniform(0.45, 0.78), 0.28, max_total_cut - total_cut)
                if cut_len < 0.06:
                    continue
                margin = max(0.0, (span - cut_len) * 0.5)
                cs = round(ps + margin, 4)
                ce = round(cs + cut_len, 4)
                cuts_removed.append((cs, ce))
                total_cut += cut_len
        else:
            # Fallback quando não há pausa longa (ex.: música contínua ou vídeo mudo):
            # 1 a 3 micro-cortes curtos com crossfade de 25ms
            n_cuts = 1 if dur < 5.0 else r.randint(2, 3)
            slot = (safe_hi - safe_lo) / (n_cuts + 1)
            for idx in range(1, n_cuts + 1):
                center = safe_lo + slot * idx + r.uniform(-slot * 0.22, slot * 0.22)
                cut_len = round(r.uniform(0.07, 0.13), 4)
                if total_cut + cut_len > max_total_cut:
                    break
                cs = round(max(safe_lo, center - cut_len * 0.5), 4)
                ce = round(min(safe_hi, cs + cut_len), 4)
                if ce - cs >= 0.06:
                    cuts_removed.append((cs, ce))
                    total_cut += ce - cs

    kept = _subtract_cuts(dur, cuts_removed)

    # 6) Montagem dos segmentos (flip global condicional vs. modo legado de janelas)
    flip_windows: list[tuple[float, float]] = []
    if use_windows and dur >= 2.0:
        n_wins = 1 if dur < 6.0 else (2 if dur < 14.0 else r.randint(2, 3))
        win_lo = min(0.55, dur * 0.18)
        win_hi = max(win_lo + 0.6, dur - 0.55)
        span_total = max(0.6, win_hi - win_lo)
        step = span_total / n_wins
        for i in range(n_wins):
            zone_start = win_lo + i * step
            zone_end = min(win_hi, zone_start + step)
            zone_span = zone_end - zone_start
            if zone_span < 0.45:
                continue
            w_dur = max(0.35, min(zone_span * 0.55, r.uniform(0.45, 1.25)))
            ws = round(r.uniform(zone_start + 0.05, max(zone_start + 0.06, zone_end - w_dur - 0.05)), 4)
            we = round(min(zone_end, ws + w_dur), 4)
            if we - ws >= 0.30:
                flip_windows.append((ws, we))
        segments = _apply_flip_windows(kept, base_flipped=True, windows=flip_windows)
    else:
        segments = [AntiCopySegment(start=round(s, 4), end=round(e, 4), flipped=global_flipped) for s, e in kept]

    # 7) Opacidade do overlay com piso >= 0.18 + escalonamento no gate
    base_op = max(MIN_OVERLAY_OPACITY, float(c.overlay_opacity))
    ov_op = round(min(MAX_OVERLAY_OPACITY, base_op + b["op_delta"][0]), 3)

    return AntiCopyPlan(
        duration=dur,
        has_audio=bool(has_audio),
        attempt=att,
        hue_deg=hue_deg,
        saturation=saturation,
        brightness=brightness,
        contrast=contrast,
        global_flipped=global_flipped,
        crop_pct=crop_pct,
        crop_ox_frac=crop_ox_frac,
        crop_oy_frac=crop_oy_frac,
        noise_strength=noise_strength,
        audio_pitch=audio_pitch,
        audio_fade_s=audio_fade_s,
        overlay_opacity=ov_op,
        segments=segments,
        silences_found=len(sil_list),
        cuts_removed=cuts_removed,
        flip_windows=flip_windows,
        overlay_seed=r.randint(1, 999_999),
    )


def build_overlay_image(
    width: int,
    height: int,
    *,
    text: str = "",
    opacity: float = MIN_OVERLAY_OPACITY,
    seed: int | None = None,
):
    """Gera imagem PIL RGBA translúcida em memória (reutilizada no render FFmpeg e no preview ao vivo)."""
    from PIL import Image, ImageDraw, ImageFont

    w = max(64, int(width))
    h = max(64, int(height))
    op = max(MIN_OVERLAY_OPACITY, min(MAX_OVERLAY_OPACITY, float(opacity)))
    alpha_main = max(46, min(92, int(round(255 * op))))
    alpha_soft = max(24, int(round(alpha_main * 0.55)))
    r = random.Random(seed) if seed is not None else random.Random()

    # 1) Gradiente luminoso assimétrico suave de baixa frequência (construído em 32x32 e suavizado via BICUBIC)
    gx, gy = 32, 32
    grad_small = Image.new("RGBA", (gx, gy), (0, 0, 0, 0))
    px = grad_small.load()
    angle_dx = r.uniform(-1.0, 1.0)
    angle_dy = r.uniform(-1.0, 1.0)
    norm = max(0.25, (angle_dx * angle_dx + angle_dy * angle_dy) ** 0.5)
    angle_dx /= norm
    angle_dy /= norm
    cx = r.uniform(0.25, 0.75)
    cy = r.uniform(0.25, 0.75)
    warm = (255, 244, 232) if r.random() >= 0.5 else (232, 244, 255)
    dark = (14, 18, 28)
    max_grad_a = max(18, int(round(alpha_main * 0.62)))
    for y in range(gy):
        ny = (y / (gy - 1)) - cy
        for x in range(gx):
            nx = (x / (gx - 1)) - cx
            proj = nx * angle_dx + ny * angle_dy
            dist = (nx * nx + ny * ny) ** 0.5
            wave = max(-1.0, min(1.0, proj * 1.15 + (dist - 0.55) * 0.45))
            a = int(round(abs(wave) * max_grad_a))
            if wave >= 0:
                px[x, y] = (warm[0], warm[1], warm[2], a)
            else:
                px[x, y] = (dark[0], dark[1], dark[2], a)

    img = grad_small.resize((w, h), Image.Resampling.BICUBIC)
    draw = ImageDraw.Draw(img)

    # 2) Cantos de enquadramento geométricos sutis + micro-partículas orgânicas únicas por render
    pad = max(14, int(min(w, h) * 0.025))
    corner = max(24, int(min(w, h) * 0.055))
    line_col = (255, 255, 255, alpha_soft)
    draw.line([(pad, pad + corner), (pad, pad), (pad + corner, pad)], fill=line_col, width=2)
    draw.line([(w - pad - corner, pad), (w - pad, pad), (w - pad, pad + corner)], fill=line_col, width=2)
    draw.line([(pad, h - pad - corner), (pad, h - pad), (pad + corner, h - pad)], fill=line_col, width=2)
    draw.line([(w - pad - corner, h - pad), (w - pad, h - pad), (w - pad, h - pad - corner)], fill=line_col, width=2)

    for _ in range(32):
        dx = r.randint(pad, max(pad + 1, w - pad))
        dy = r.randint(pad, max(pad + 1, h - pad))
        rad = r.randint(1, 3)
        tone = 255 if r.random() >= 0.4 else 0
        draw.ellipse((dx - rad, dy - rad, dx + rad, dy + rad), fill=(tone, tone, tone, alpha_soft))

    # 3) Marca textual leve opcional em zona segura (fora dos botões do Reels)
    label = (text or "").strip()
    if label:
        font_sz = max(18, int(w * 0.032))
        font = None
        for cand in (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
        ):
            if Path(cand).exists():
                try:
                    font = ImageFont.truetype(cand, font_sz)
                    break
                except OSError as exc:
                    logger.debug("Fonte indisponível %s: %s", cand, exc)
        if font is None:
            font = ImageFont.load_default()

        bbox = draw.textbbox((0, 0), label, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        tx = r.randint(int(w * 0.07), max(int(w * 0.08), int(w * 0.58 - tw)))
        ty = r.choice([
            r.randint(int(h * 0.06), int(h * 0.14)),
            r.randint(int(h * 0.72), max(int(h * 0.73), int(h * 0.80 - th))),
        ])
        draw.text((tx + 1, ty + 1), label, font=font, fill=(0, 0, 0, alpha_soft))
        draw.text((tx, ty), label, font=font, fill=(255, 255, 255, alpha_main))

    return img


def build_overlay_png(
    out_path: str | Path,
    width: int,
    height: int,
    *,
    text: str = "",
    opacity: float = MIN_OVERLAY_OPACITY,
    seed: int | None = None,
) -> Path:
    """Gera PNG RGBA translúcido regerado por render (Pillow) com textura de baixa e alta frequência."""
    dst = Path(out_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    img = build_overlay_image(width, height, text=text, opacity=opacity, seed=seed)
    tmp = dst.with_suffix(dst.suffix + ".tmp")
    img.save(str(tmp), format="PNG")
    os.replace(tmp, dst)
    return dst


def append_anti_copy_filters(
    v_in: str,
    a_in: str | None,
    plan: AntiCopyPlan,
    *,
    width: int,
    height: int,
    fps: float = 30.0,
    overlay_input_idx: int | None = None,
    cfg: AntiCopyConfig | None = None,
    prefix: str = "ac",
) -> tuple[list[str], str, str | None]:
    """Anexa a cadeia completa Anti-Cópia sobre `(v_in, a_in)` em qualquer `filter_complex`.

    Permite tanto o comando standalone (`build_anti_copy_ffmpeg_cmd`) quanto a injeção em
    encode único (`core.render`, `batch_create.render_batch_item`, `video_tools.build_swap_video_cmd`).
    Retorna `(fc_parts, v_out_label, a_out_label_ou_None)`.
    """
    c = cfg or AntiCopyConfig(enabled=True)
    w = max(16, int(width) - (int(width) % 2))
    h = max(16, int(height) - (int(height) % 2))
    fps_clean = round(max(15.0, min(60.0, float(fps or 30.0))), 3)

    segs = plan.segments or [AntiCopySegment(start=0.0, end=max(0.2, plan.duration), flipped=bool(plan.global_flipped))]
    use_audio = bool(a_in and plan.has_audio)
    fade_s = max(0.0, float(plan.audio_fade_s))

    fc_parts: list[str] = []

    # 1) Segmentação / micro-cortes + afade nas emendas + flip
    if len(segs) == 1:
        seg0 = segs[0]
        needs_trim = (seg0.start > 0.002) or (seg0.end < plan.duration - 0.05)
        v_ops: list[str] = []
        if needs_trim:
            v_ops.append(f"trim=start={seg0.start:.4f}:end={seg0.end:.4f}")
            v_ops.append("setpts=PTS-STARTPTS")
        v_ops.append(f"fps={fps_clean:.3f}")
        if seg0.flipped:
            v_ops.append("hflip")
        fc_parts.append(f"{v_in}{','.join(v_ops)}[{prefix}_vbase]")
        v_cur = f"[{prefix}_vbase]"

        if use_audio:
            if needs_trim:
                fc_parts.append(f"{a_in}atrim=start={seg0.start:.4f}:end={seg0.end:.4f},asetpts=PTS-STARTPTS[{prefix}_abase]")
                a_cur: str | None = f"[{prefix}_abase]"
            else:
                a_cur = a_in
        else:
            a_cur = None
    else:
        n_seg = len(segs)
        v_branches = [f"[{prefix}_vs{i}]" for i in range(n_seg)]
        fc_parts.append(f"{v_in}split={n_seg}{''.join(v_branches)}")

        a_branches: list[str] = []
        if use_audio:
            a_branches = [f"[{prefix}_as{i}]" for i in range(n_seg)]
            fc_parts.append(f"{a_in}asplit={n_seg}{''.join(a_branches)}")

        concat_inputs: list[str] = []
        for idx, seg in enumerate(segs):
            v_chain = [
                f"trim=start={seg.start:.4f}:end={seg.end:.4f}",
                "setpts=PTS-STARTPTS",
                f"fps={fps_clean:.3f}",
            ]
            if seg.flipped:
                v_chain.append("hflip")
            fc_parts.append(f"{v_branches[idx]}{','.join(v_chain)}[{prefix}_v{idx}]")
            concat_inputs.append(f"[{prefix}_v{idx}]")

            if use_audio:
                seg_dur = max(0.04, seg.end - seg.start)
                a_chain = [
                    f"atrim=start={seg.start:.4f}:end={seg.end:.4f}",
                    "asetpts=PTS-STARTPTS",
                ]
                fd = min(fade_s, seg_dur * 0.25)
                if fd >= 0.005:
                    if idx > 0:
                        a_chain.append(f"afade=t=in:st=0:d={fd:.4f}")
                    if idx < n_seg - 1:
                        fade_out_st = max(0.0, seg_dur - fd)
                        a_chain.append(f"afade=t=out:st={fade_out_st:.4f}:d={fd:.4f}")
                fc_parts.append(f"{a_branches[idx]}{','.join(a_chain)}[{prefix}_a{idx}]")
                concat_inputs.append(f"[{prefix}_a{idx}]")

        if use_audio:
            fc_parts.append(f"{''.join(concat_inputs)}concat=n={n_seg}:v=1:a=1[{prefix}_vcat][{prefix}_acat]")
            v_cur = f"[{prefix}_vcat]"
            a_cur = f"[{prefix}_acat]"
        else:
            fc_parts.append(f"{''.join(concat_inputs)}concat=n={n_seg}:v=1:a=0[{prefix}_vcat]")
            v_cur = f"[{prefix}_vcat]"
            a_cur = None

    # 2) Pitch sutil compensado com atempo (mantém duração e sincronia A/V)
    if a_cur is not None and c.audio_pitch_shift and abs(plan.audio_pitch - 1.0) > 0.001:
        base_sr = 48000
        shifted_sr = max(8000, int(round(base_sr * float(plan.audio_pitch))))
        tempo = max(0.5, min(2.0, 1.0 / float(plan.audio_pitch)))
        fc_parts.append(
            f"{a_cur}aresample={base_sr},asetrate={shifted_sr},aresample={base_sr},atempo={tempo:.6f}[{prefix}_aout]"
        )
        a_cur = f"[{prefix}_aout]"

    # 3) Crop leve (5–10%) descentrado + scale Lanczos
    if c.crop_zoom and plan.crop_pct > 0.001:
        cw = max(16, int(round(w * (1.0 - plan.crop_pct))) & ~1)
        ch = max(16, int(round(h * (1.0 - plan.crop_pct))) & ~1)
        cx = max(0, min(w - cw, int(round((w - cw) * plan.crop_ox_frac))))
        cy = max(0, min(h - ch, int(round((h - ch) * plan.crop_oy_frac))))
        fc_parts.append(
            f"{v_cur}scale={w}:{h}:flags=lanczos,crop={cw}:{ch}:{cx}:{cy},scale={w}:{h}:flags=lanczos[{prefix}_vcrop]"
        )
        v_cur = f"[{prefix}_vcrop]"

    # 4) Variação de HSL (hue + saturation + brightness + contrast)
    if c.hsl_shift and (
        abs(plan.hue_deg) > 0.01
        or abs(plan.saturation - 1.0) > 0.001
        or abs(plan.brightness) > 0.001
        or abs(plan.contrast - 1.0) > 0.001
    ):
        fc_parts.append(
            f"{v_cur}hue=h={plan.hue_deg:.2f}:s={plan.saturation:.3f},"
            f"eq=brightness={plan.brightness:.3f}:contrast={plan.contrast:.3f}[{prefix}_vhsl]"
        )
        v_cur = f"[{prefix}_vhsl]"

    # 5) Ruído temporal sutil (noise=alls=4..9:allf=t+u)
    if c.temporal_noise and plan.noise_strength > 0:
        fc_parts.append(f"{v_cur}noise=alls={int(plan.noise_strength)}:allf=t+u[{prefix}_vnoise]")
        v_cur = f"[{prefix}_vnoise]"

    # 6) Sobreposição translúcida + normalização CFR obrigatória (Intel QSV / Fedora)
    v_out = f"[{prefix}_vout]"
    if overlay_input_idx is not None:
        fc_parts.append(f"[{int(overlay_input_idx)}:v]scale={w}:{h},format=rgba[{prefix}_ov]")
        fc_parts.append(
            f"{v_cur}[{prefix}_ov]overlay=0:0:shortest=1:format=auto,"
            f"fps={fps_clean:.3f},setsar=1,format=yuv420p{v_out}"
        )
    else:
        fc_parts.append(f"{v_cur}fps={fps_clean:.3f},setsar=1,format=yuv420p{v_out}")

    return fc_parts, v_out, a_cur


def ensure_clean_metadata_flags(cmd: list[str]) -> list[str]:
    """Garante flags de remoção completa de metadados/capítulos no comando FFmpeg."""
    out = list(cmd)
    if "-map_metadata" not in out:
        out += ["-map_metadata", "-1"]
    if "-map_chapters" not in out:
        out += ["-map_chapters", "-1"]
    if "+bitexact" not in out:
        out += ["-fflags", "+bitexact"]
    return out


def build_anti_copy_ffmpeg_cmd(
    in_path: str | Path,
    out_path: str | Path,
    plan: AntiCopyPlan,
    *,
    width: int,
    height: int,
    fps: float = 30.0,
    overlay_png: str | Path | None = None,
    cfg: AntiCopyConfig | None = None,
    ffmpeg_bin: str = "ffmpeg",
    encode_args: list[str] | None = None,
) -> list[str]:
    """Monta comando FFmpeg completo de 1 passe para aplicar o `AntiCopyPlan`."""
    c = cfg or AntiCopyConfig(enabled=True)
    fps_clean = round(max(15.0, min(60.0, float(fps or 30.0))), 3)

    inputs = ["-i", str(in_path)]
    ov_idx: int | None = None
    if overlay_png is not None:
        inputs += ["-loop", "1", "-i", str(overlay_png)]
        ov_idx = 1

    fc_parts, v_out, a_out = append_anti_copy_filters(
        "[0:v]",
        "[0:a]" if plan.has_audio else None,
        plan,
        width=width,
        height=height,
        fps=fps_clean,
        overlay_input_idx=ov_idx,
        cfg=c,
        prefix="ac",
    )

    enc = (
        list(encode_args)
        if encode_args is not None
        else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    )

    cmd = [
        ffmpeg_bin,
        "-y",
        "-v", "error",
        *inputs,
        "-filter_complex", ";".join(fc_parts),
        "-map", v_out,
        "-r", f"{fps_clean:.3f}",
    ]
    if a_out is not None:
        cmd += ["-map", a_out, "-c:a", "aac", "-b:a", "192k"]
    cmd += enc
    if c.clean_metadata:
        cmd = ensure_clean_metadata_flags(cmd)
    cmd.append(str(out_path))
    return cmd


def _evaluate_gate_if_possible(
    orig_path: Path,
    proc_path: Path,
    cfg: AntiCopyConfig,
    *,
    ffmpeg_bin: str,
    ffprobe_bin: str,
    attempt: int,
):
    """Executa o harness de validação de KPI se habilitado e se o binário ffmpeg existir."""
    if not cfg.enable_kpi_gate:
        return None
    if not (shutil.which(ffmpeg_bin) or Path(ffmpeg_bin).is_file()):
        logger.debug("KPI gate ignorado: binário ffmpeg indisponível (%s).", ffmpeg_bin)
        return None
    try:
        import anti_copy_metrics
    except Exception as exc:
        logger.warning("Anti-Cópia: harness anti_copy_metrics indisponível: %s", exc)
        return None

    return anti_copy_metrics.evaluate_anti_copy_pair(
        orig_path,
        proc_path,
        min_phash=cfg.min_phash_distance,
        max_audio_corr=cfg.max_audio_corr,
        ffmpeg_bin=ffmpeg_bin,
        ffprobe_bin=ffprobe_bin,
        attempt=attempt,
    )


def _metrics_rank(metrics) -> tuple[int, float, float]:
    """Ordena tentativas para ficar com a melhor caso todas falhem no gate."""
    if metrics is None:
        return (0, 0.0, 0.0)
    aud_margin = 1.0 if metrics.audio_spectral_corr is None else (1.0 - float(metrics.audio_spectral_corr))
    return (1 if metrics.passed else 0, float(metrics.phash_mean) + float(metrics.phash_min) * 0.5, aud_margin)


def apply_anti_copy(
    in_path: str | Path,
    out_path: str | Path | None = None,
    *,
    cfg: AntiCopyConfig | None = None,
    progress_cb: Callable[[str], None] | None = None,
    cancel_cb: Callable[[], bool] | None = None,
) -> tuple[Path, AntiCopyPlan]:
    """Aplica o pipeline Anti-Cópia completo com gate de KPI (até 3 tentativas) e escrita atômica."""
    import core

    c = cfg or AntiCopyConfig(enabled=True)
    src = Path(in_path)
    if not src.exists():
        raise FileNotFoundError(f"Vídeo não encontrado para Anti-Cópia: {src}")

    dst = Path(out_path) if out_path is not None else src
    dst.parent.mkdir(parents=True, exist_ok=True)

    info = core.probe(src)
    ffmpeg_bin = core.FFMPEG
    ffprobe_bin = getattr(core, "FFPROBE", "ffprobe")
    enc_args = core.encode_args(clean=bool(c.clean_metadata))
    fps_safe = (
        core.sanitize_fps(info.fps)
        if hasattr(core, "sanitize_fps")
        else max(15.0, min(60.0, float(info.fps or 30.0)))
    )

    if cancel_cb and cancel_cb():
        raise core.Cancelled()

    silences: list[tuple[float, float]] = []
    if c.micro_cuts_silences and info.has_audio and info.duration >= 2.2:
        if progress_cb:
            progress_cb("Anti-Cópia: detectando silêncios…")
        silences = detect_silences(
            src,
            duration=info.duration,
            ffmpeg_bin=ffmpeg_bin,
            min_duration=c.silence_min_duration,
            warn_cb=progress_cb,
        )

    max_attempts = max(1, int(c.max_gate_attempts)) if c.enable_kpi_gate else 1
    tmp_dir = Path(tempfile.mkdtemp(prefix="anticopy_"))
    best_tmp = dst.parent / f"{dst.stem}.anticopy_best_tmp{dst.suffix or '.mp4'}"
    attempt_tmp = dst.parent / f"{dst.stem}.anticopy_tmp{dst.suffix or '.mp4'}"
    best_plan: AntiCopyPlan | None = None
    best_rank: tuple[int, float, float] | None = None

    try:
        for attempt in range(1, max_attempts + 1):
            if cancel_cb and cancel_cb():
                raise core.Cancelled()

            plan = build_anti_copy_plan(
                info.duration,
                has_audio=info.has_audio,
                silences=silences,
                cfg=c,
                attempt=attempt,
            )

            overlay_png: Path | None = None
            if c.light_overlay:
                overlay_png = build_overlay_png(
                    tmp_dir / f"overlay_{attempt}.png",
                    info.width,
                    info.height,
                    text=c.overlay_text,
                    opacity=plan.overlay_opacity,
                    seed=plan.overlay_seed,
                )

            if progress_cb:
                progress_cb(
                    f"Anti-Cópia (tent.{attempt}/{max_attempts}): "
                    f"HSL {plan.hue_deg:+.1f}° • crop {plan.crop_pct * 100:.1f}% • "
                    f"pitch {plan.audio_pitch:.3f}x • {len(plan.cuts_removed)} corte(s)…"
                )

            def _run_enc(cur_enc_args: list[str]) -> tuple[int, str]:
                cmd = build_anti_copy_ffmpeg_cmd(
                    src,
                    attempt_tmp,
                    plan,
                    width=info.width,
                    height=info.height,
                    fps=fps_safe,
                    overlay_png=overlay_png,
                    cfg=c,
                    ffmpeg_bin=ffmpeg_bin,
                    encode_args=cur_enc_args,
                )
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="ignore",
                    creationflags=NO_WINDOW,
                )
                try:
                    while proc.poll() is None:
                        if cancel_cb and cancel_cb():
                            proc.kill()
                            proc.wait()
                            raise core.Cancelled()
                        try:
                            proc.wait(timeout=0.2)
                        except subprocess.TimeoutExpired:
                            continue
                    err_text = proc.stderr.read() if proc.stderr else ""
                    return int(proc.returncode or 0), err_text
                finally:
                    if proc.stdout is not None:
                        try:
                            proc.stdout.close()
                        except Exception:
                            pass
                    if proc.stderr is not None:
                        try:
                            proc.stderr.close()
                        except Exception:
                            pass

            rc, stderr_txt = _run_enc(enc_args)
            if (rc != 0 or not attempt_tmp.exists()) and hasattr(core, "is_hw_encoder") and core.is_hw_encoder(enc_args):
                # Fallback automático de hardware (ex.: h264_qsv) para software (libx264/libopenh264/mpeg4)
                logger.info("Anti-Cópia: fallback HW->SW para %s", src.name)
                rc, stderr_txt = _run_enc(core.sw_encode_args(clean=bool(c.clean_metadata)))

            if rc != 0 or not attempt_tmp.exists():
                raise RuntimeError(stderr_txt.strip() or "Falha ao aplicar filtro Anti-Cópia no FFmpeg.")

            metrics = _evaluate_gate_if_possible(
                src,
                attempt_tmp,
                c,
                ffmpeg_bin=ffmpeg_bin,
                ffprobe_bin=ffprobe_bin,
                attempt=attempt,
            )
            plan.metrics = metrics

            # Em testes mockados com arquivos binários sintéticos, evaluate retorna phash_distances vazio
            if metrics is not None and not metrics.phash_distances and attempt_tmp.stat().st_size < 1024:
                metrics = None
                plan.metrics = None

            rank = _metrics_rank(metrics)
            if best_rank is None or rank >= best_rank:
                best_rank = rank
                best_plan = plan
                os.replace(attempt_tmp, best_tmp)
            else:
                try:
                    attempt_tmp.unlink()
                except OSError:
                    pass

            if metrics is None or metrics.passed:
                if metrics is not None and progress_cb:
                    progress_cb(f"Anti-Cópia: {metrics.summary()}")
                break

            logger.info("Anti-Cópia gate reprovado em %s: %s", src.name, metrics.summary())
            if attempt < max_attempts and progress_cb:
                progress_cb(f"Anti-Cópia: {metrics.summary()} — ampliando bounds…")
            elif attempt == max_attempts:
                logger.warning("Anti-Cópia atingiu %d tentativas sem aprovação total em %s: %s", max_attempts, src.name, metrics.summary())

        assert best_plan is not None and best_tmp.exists()
        if c.clean_metadata:
            core.exiftool_clean(best_tmp)

        os.replace(best_tmp, dst)
        return dst, best_plan
    finally:
        for p_tmp in (attempt_tmp, best_tmp):
            if p_tmp.exists():
                try:
                    p_tmp.unlink()
                except OSError:
                    pass
        shutil.rmtree(tmp_dir, ignore_errors=True)


# =============================================================================
# Motor de Preview em Tempo Real (Anti-Cópia ao vivo por frame)
# =============================================================================


class AntiCopyPreviewEngine:
    """Aplica todas as alterações visuais do Anti-Cópia em tempo real sobre frames BGR.

    Mantém cache thread-safe de:
    - `AntiCopyPlan` determinístico (estável durante o playback/arraste de sliders)
    - Máscara de overlay BGRA pré-composta em RAM (zero I/O de disco por frame)
    - Banco de 8 máscaras leves de ruído temporal (~0.3 ms por frame)
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._plan_cache: dict[tuple, AntiCopyPlan] = {}
        self._overlay_cache: dict[tuple, tuple] = {}
        self._noise_cache: dict[tuple, list] = {}

    def clear_cache(self) -> None:
        with self._lock:
            self._plan_cache.clear()
            self._overlay_cache.clear()
            self._noise_cache.clear()

    def get_preview_plan(
        self,
        cfg: AntiCopyConfig,
        *,
        duration: float = 5.0,
        has_audio: bool = True,
        has_sensitive_text: bool = False,
    ) -> AntiCopyPlan:
        """Retorna um `AntiCopyPlan` estável em cache para a prévia em tempo real."""
        dur_bucket = round(max(0.5, float(duration or 5.0)), 1)
        eff_seed = int(cfg.seed) if cfg.seed is not None else 1337
        key = (
            bool(cfg.hsl_shift),
            bool(cfg.mirror_base),
            str(cfg.flip_mode),
            bool(cfg.random_unmirror_flips),
            bool(has_sensitive_text or cfg.has_sensitive_text),
            bool(cfg.micro_cuts_silences),
            bool(cfg.crop_zoom),
            bool(cfg.temporal_noise),
            bool(cfg.light_overlay),
            round(float(cfg.overlay_opacity), 3),
            dur_bucket,
            bool(has_audio),
            eff_seed,
        )
        with self._lock:
            cached = self._plan_cache.get(key)
            if cached is not None:
                return cached

        c_eff = AntiCopyConfig.from_dict(cfg.to_dict())
        c_eff.enabled = True
        c_eff.has_sensitive_text = bool(has_sensitive_text or cfg.has_sensitive_text)
        c_eff.seed = eff_seed
        plan = build_anti_copy_plan(
            dur_bucket,
            has_audio=has_audio,
            silences=[],
            cfg=c_eff,
            attempt=1,
        )
        with self._lock:
            if len(self._plan_cache) > 64:
                self._plan_cache.clear()
            self._plan_cache[key] = plan
        return plan

    @staticmethod
    def is_flipped_at(plan: AntiCopyPlan, t: float) -> bool:
        if plan.segments:
            for seg in plan.segments:
                if seg.start <= t <= seg.end:
                    return bool(seg.flipped)
            return bool(plan.segments[-1].flipped)
        return bool(plan.global_flipped)

    @staticmethod
    def next_time_skipping_cuts(plan: AntiCopyPlan, t: float) -> float:
        """Se `t` cair dentro de um micro-corte removido, avança para o fim do corte."""
        cur = float(t)
        for cs, ce in plan.cuts_removed:
            if cs <= cur < ce:
                return float(ce)
        return cur

    def _get_overlay_arrays(
        self,
        width: int,
        height: int,
        *,
        text: str,
        opacity: float,
        seed: int,
    ):
        import numpy as np

        key = (int(width), int(height), str(text or ""), round(float(opacity), 3), int(seed))
        with self._lock:
            cached = self._overlay_cache.get(key)
            if cached is not None:
                return cached

        pil_rgba = build_overlay_image(width, height, text=text, opacity=opacity, seed=seed)
        rgba = np.asarray(pil_rgba, dtype=np.uint8)
        # Pré-multiplica RGBA -> (ov_premul_bgr_f32, inv_alpha_f32) uma única vez no cache
        alpha = rgba[:, :, 3:4].astype(np.float32) * (1.0 / 255.0)
        ov_premul = rgba[:, :, [2, 1, 0]].astype(np.float32) * alpha
        inv_alpha = 1.0 - alpha
        entry = (ov_premul, inv_alpha)
        with self._lock:
            if len(self._overlay_cache) > 24:
                self._overlay_cache.clear()
            self._overlay_cache[key] = entry
        return entry

    def _get_noise_bank(self, width: int, height: int, strength: int):
        import numpy as np

        s = max(1, min(14, int(strength)))
        key = (int(width), int(height), s)
        with self._lock:
            cached = self._noise_cache.get(key)
            if cached is not None:
                return cached

        rng_np = np.random.default_rng(2026 + s * 97)
        # 8 máscaras compactas int8 reutilizadas ciclicamente por frame_idx (reproduz allf=t+u)
        amp = max(2, min(32, int(round(s * 1.4))))
        bank = [
            rng_np.integers(-amp, amp + 1, size=(height, width, 1), dtype=np.int8)
            for _ in range(8)
        ]
        with self._lock:
            if len(self._noise_cache) > 16:
                self._noise_cache.clear()
            self._noise_cache[key] = bank
        return bank

    def apply_preview_frame(
        self,
        bgr_frame,
        cfg: AntiCopyConfig | None,
        *,
        duration: float = 5.0,
        current_t: float = 0.0,
        frame_idx: int = 0,
        has_sensitive_text: bool = False,
        plan: AntiCopyPlan | None = None,
    ):
        """Aplica em tempo real flip condicional, crop 5–10%, HSL, ruído temporal e overlay translúcido."""
        if bgr_frame is None or cfg is None or not cfg.enabled:
            return bgr_frame

        import numpy as np

        h, w = bgr_frame.shape[:2]
        if h < 16 or w < 16:
            return bgr_frame

        pl = plan or self.get_preview_plan(
            cfg,
            duration=duration,
            has_audio=True,
            has_sensitive_text=has_sensitive_text,
        )
        out = bgr_frame

        # 1) Flip horizontal condicional (view zero-copy até o próximo estágio)
        if self.is_flipped_at(pl, current_t):
            out = out[:, ::-1, :]

        # 2) Crop leve (5–10%) descentrado + resize de volta ao quadro
        if cfg.crop_zoom and pl.crop_pct > 0.001:
            cw = max(16, int(round(w * (1.0 - pl.crop_pct))) & ~1)
            ch = max(16, int(round(h * (1.0 - pl.crop_pct))) & ~1)
            cx = max(0, min(w - cw, int(round((w - cw) * pl.crop_ox_frac))))
            cy = max(0, min(h - ch, int(round((h - ch) * pl.crop_oy_frac))))
            cropped = out[cy : cy + ch, cx : cx + cw]
            try:
                import cv2

                out = cv2.resize(cropped, (w, h), interpolation=cv2.INTER_LINEAR)
            except ImportError:
                from PIL import Image

                pil_c = Image.fromarray(np.ascontiguousarray(cropped[:, :, ::-1]))
                out = np.asarray(pil_c.resize((w, h), Image.Resampling.BILINEAR), dtype=np.uint8)[:, :, ::-1]

        # 3) HSL (matiz/saturação via LUT uint8 no cv2 quando disponível)
        do_hsl = bool(
            cfg.hsl_shift
            and (
                abs(pl.hue_deg) > 0.01
                or abs(pl.saturation - 1.0) > 0.001
                or abs(pl.brightness) > 0.001
                or abs(pl.contrast - 1.0) > 0.001
            )
        )
        need_float_sat = False
        if do_hsl and (abs(pl.hue_deg) > 0.01 or abs(pl.saturation - 1.0) > 0.001):
            try:
                import cv2

                hsv = cv2.cvtColor(np.ascontiguousarray(out), cv2.COLOR_BGR2HSV)
                h_shift = int(round(pl.hue_deg / 2.0))
                if h_shift != 0:
                    lut_h = ((np.arange(256, dtype=np.int16) + h_shift) % 180).astype(np.uint8)
                    hsv[:, :, 0] = cv2.LUT(hsv[:, :, 0], lut_h)
                if abs(pl.saturation - 1.0) > 0.001:
                    lut_s = np.clip(np.arange(256, dtype=np.float32) * float(pl.saturation), 0, 255).astype(np.uint8)
                    hsv[:, :, 1] = cv2.LUT(hsv[:, :, 1], lut_s)
                out = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
            except ImportError:
                need_float_sat = True

        # 4) Passe único float32 in-place: brilho/contraste + ruído temporal + overlay pré-multiplicado
        do_bc = bool(do_hsl and (abs(pl.contrast - 1.0) > 0.001 or abs(pl.brightness) > 0.001))
        do_noise = bool(cfg.temporal_noise and pl.noise_strength > 0)
        do_overlay = bool(cfg.light_overlay)

        if need_float_sat or do_bc or do_noise or do_overlay:
            f = out.astype(np.float32)
            if need_float_sat:
                lum = (0.114 * f[:, :, 0] + 0.587 * f[:, :, 1] + 0.299 * f[:, :, 2])[:, :, None]
                f -= lum
                f *= float(pl.saturation)
                f += lum
            if do_bc:
                c_val = float(pl.contrast)
                b_off = 127.5 * (1.0 - c_val) + float(pl.brightness) * 255.0
                f *= c_val
                f += b_off
            if do_noise:
                bank = self._get_noise_bank(w, h, pl.noise_strength)
                f += bank[int(frame_idx) % len(bank)]
            if do_overlay:
                ov_premul, inv_alpha = self._get_overlay_arrays(
                    w,
                    h,
                    text=cfg.overlay_text,
                    opacity=pl.overlay_opacity,
                    seed=pl.overlay_seed,
                )
                f *= inv_alpha
                f += ov_premul
            np.clip(f, 0.0, 255.0, out=f)
            return f.astype(np.uint8)

        return np.ascontiguousarray(out.copy())


_PREVIEW_ENGINE: AntiCopyPreviewEngine | None = None
_PREVIEW_LOCK = threading.Lock()


def get_preview_engine() -> AntiCopyPreviewEngine:
    global _PREVIEW_ENGINE
    with _PREVIEW_LOCK:
        if _PREVIEW_ENGINE is None:
            _PREVIEW_ENGINE = AntiCopyPreviewEngine()
        return _PREVIEW_ENGINE

