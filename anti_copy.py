"""Motor Anti-Cópia (Uniquify) reutilizável para todas as ferramentas do Editor de Reels.

Aplica em um único passe FFmpeg + limpeza de metadados:
1. Variação sutil aleatória de HSL (matiz, saturação, luminosidade e contraste)
2. Espelhamento horizontal base (`hflip`)
3. Micro-cortes em silêncios aleatórios detectados via `silencedetect` (ou micro-cortes seguros se não houver silêncio)
4. Alternância aleatória de espelhamento (volta à posição original em janelas curtas e espelha novamente)
5. Sobreposição de marca leve translúcida na tela (PNG RGBA sem depender de `drawtext`/fontes)
6. Limpeza total de metadados (`-map_metadata -1`, `-map_chapters -1`, `+bitexact`, zeramento de header MP4 e ExifTool)
"""
from __future__ import annotations

import os
import random
import re
import shutil
import struct
import subprocess
import tempfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
_SILENCE_START_RE = re.compile(r"silence_start:\s*([0-9]+(?:\.[0-9]+)?)")
_SILENCE_END_RE = re.compile(r"silence_end:\s*([0-9]+(?:\.[0-9]+)?)")


@dataclass
class AntiCopyConfig:
    enabled: bool = False
    hsl_shift: bool = True
    mirror_base: bool = True
    random_unmirror_flips: bool = True
    micro_cuts_silences: bool = True
    light_overlay: bool = True
    overlay_text: str = ""
    overlay_opacity: float = 0.11  # 0.05..0.25 (marca bem leve na tela)
    clean_metadata: bool = True
    seed: int | None = None

    def to_dict(self) -> dict:
        return {
            "enabled": bool(self.enabled),
            "hsl_shift": bool(self.hsl_shift),
            "mirror_base": bool(self.mirror_base),
            "random_unmirror_flips": bool(self.random_unmirror_flips),
            "micro_cuts_silences": bool(self.micro_cuts_silences),
            "light_overlay": bool(self.light_overlay),
            "overlay_text": str(self.overlay_text or ""),
            "overlay_opacity": float(self.overlay_opacity),
            "clean_metadata": bool(self.clean_metadata),
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> "AntiCopyConfig":
        d = data or {}
        try:
            op = float(d.get("overlay_opacity", 0.11))
        except Exception:
            op = 0.11
        return cls(
            enabled=bool(d.get("enabled", False)),
            hsl_shift=bool(d.get("hsl_shift", True)),
            mirror_base=bool(d.get("mirror_base", True)),
            random_unmirror_flips=bool(d.get("random_unmirror_flips", True)),
            micro_cuts_silences=bool(d.get("micro_cuts_silences", True)),
            light_overlay=bool(d.get("light_overlay", True)),
            overlay_text=str(d.get("overlay_text", "") or ""),
            overlay_opacity=max(0.04, min(0.28, op)),
            clean_metadata=bool(d.get("clean_metadata", True)),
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
    hue_deg: float = 0.0
    saturation: float = 1.0
    brightness: float = 0.0
    contrast: float = 1.0
    segments: list[AntiCopySegment] = field(default_factory=list)
    silences_found: int = 0
    cuts_removed: list[tuple[float, float]] = field(default_factory=list)
    flip_windows: list[tuple[float, float]] = field(default_factory=list)
    overlay_seed: int = 0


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
    min_duration: float = 0.16,
) -> list[tuple[float, float]]:
    """Executa `ffmpeg silencedetect` rápido para localizar pausas/silêncios no áudio."""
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
        return parse_silencedetect_output(res.stderr or "", duration=duration)
    except Exception:
        return []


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
    """Subdivide `kept` nas fronteiras de `windows`, invertendo `flipped` dentro de cada janela."""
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


def build_anti_copy_plan(
    duration: float,
    *,
    has_audio: bool = True,
    silences: list[tuple[float, float]] | None = None,
    cfg: AntiCopyConfig | None = None,
    rng: random.Random | None = None,
) -> AntiCopyPlan:
    """Planeja todas as variações Anti-Cópia para um vídeo específico."""
    c = cfg or AntiCopyConfig(enabled=True)
    r = rng or (random.Random(c.seed) if c.seed is not None else random.Random())
    dur = max(0.2, float(duration or 0.2))

    # 1) HSL sutil (sempre diferente de neutro quando ativado)
    if c.hsl_shift:
        hue_deg = round(_choose_signed(r, 2.0, 6.5), 2)
        saturation = round(1.0 + _choose_signed(r, 0.03, 0.08), 3)
        brightness = round(_choose_signed(r, 0.01, 0.03), 3)
        contrast = round(1.0 + _choose_signed(r, 0.015, 0.045), 3)
    else:
        hue_deg, saturation, brightness, contrast = 0.0, 1.0, 0.0, 1.0

    # 2) Micro-cortes em silêncios aleatórios (preserva primeiros 0.45s e últimos 0.45s)
    sil_list = list(silences or [])
    cuts_removed: list[tuple[float, float]] = []
    if c.micro_cuts_silences and dur >= 2.2:
        safe_lo = min(0.45, dur * 0.15)
        safe_hi = max(safe_lo + 0.5, dur - 0.45)

        usable_silences = [
            (max(safe_lo, s), min(safe_hi, e))
            for s, e in sil_list
            if min(safe_hi, e) - max(safe_lo, s) >= 0.14
        ]
        max_total_cut = min(1.2, dur * 0.12)
        total_cut = 0.0

        if usable_silences:
            r.shuffle(usable_silences)
            target_n = min(len(usable_silences), r.randint(1, min(4, len(usable_silences))))
            for s, e in sorted(usable_silences[:target_n]):
                span = e - s
                cut_len = min(span * r.uniform(0.42, 0.68), 0.28, max_total_cut - total_cut)
                if cut_len < 0.07:
                    continue
                margin = max(0.0, (span - cut_len) * 0.5)
                cs = round(s + margin, 4)
                ce = round(cs + cut_len, 4)
                cuts_removed.append((cs, ce))
                total_cut += cut_len
        else:
            # Fallback quando não há silêncio (ex.: música contínua ou vídeo mudo):
            # 1 a 3 micro-cortes imperceptíveis de 0.07s a 0.13s em pontos aleatórios seguros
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

    # 3) Espelhamento base + janelas aleatórias de retorno à posição original e espelhamento novamente
    flip_windows: list[tuple[float, float]] = []
    if c.random_unmirror_flips and dur >= 2.0:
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
            w_dur = min(zone_span * 0.55, r.uniform(0.45, 1.25))
            w_dur = max(0.35, w_dur)
            ws = round(r.uniform(zone_start + 0.05, max(zone_start + 0.06, zone_end - w_dur - 0.05)), 4)
            we = round(min(zone_end, ws + w_dur), 4)
            if we - ws >= 0.30:
                flip_windows.append((ws, we))

    segments = _apply_flip_windows(kept, base_flipped=bool(c.mirror_base), windows=flip_windows)

    return AntiCopyPlan(
        duration=dur,
        has_audio=bool(has_audio),
        hue_deg=hue_deg,
        saturation=saturation,
        brightness=brightness,
        contrast=contrast,
        segments=segments,
        silences_found=len(sil_list),
        cuts_removed=cuts_removed,
        flip_windows=flip_windows,
        overlay_seed=r.randint(1, 999_999),
    )


def _write_pure_png_rgba(path: Path, width: int, height: int, rgba_rows: list[bytes]) -> None:
    """Escreve um PNG RGBA válido em Python puro (fallback quando Pillow não está disponível)."""
    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw = b"".join(b"\x00" + row for row in rgba_rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw, level=6))
        + _chunk(b"IEND", b"")
    )
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(png_bytes)
    os.replace(tmp, path)


def build_overlay_png(
    out_path: str | Path,
    width: int,
    height: int,
    *,
    text: str = "",
    opacity: float = 0.11,
    seed: int | None = None,
) -> Path:
    """Gera PNG RGBA translúcido com marca leve + micro-textura para sobreposição Anti-Cópia."""
    dst = Path(out_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    w = max(64, int(width))
    h = max(64, int(height))
    op = max(0.04, min(0.28, float(opacity)))
    alpha_main = max(10, min(72, int(round(255 * op))))
    alpha_soft = max(6, int(round(alpha_main * 0.55)))
    r = random.Random(seed) if seed is not None else random.Random()

    try:
        from PIL import Image, ImageDraw, ImageFont

        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # 1) Moldura/vinheta geométrica ultraleve + traços diagonais translúcidos (altera pHash sem poluir)
        pad = max(14, int(min(w, h) * 0.025))
        corner = max(24, int(min(w, h) * 0.055))
        line_col = (255, 255, 255, alpha_soft)
        # Cantos sutis de enquadramento
        draw.line([(pad, pad + corner), (pad, pad), (pad + corner, pad)], fill=line_col, width=2)
        draw.line([(w - pad - corner, pad), (w - pad, pad), (w - pad, pad + corner)], fill=line_col, width=2)
        draw.line([(pad, h - pad - corner), (pad, h - pad), (pad + corner, h - pad)], fill=line_col, width=2)
        draw.line([(w - pad - corner, h - pad), (w - pad, h - pad), (w - pad, h - pad - corner)], fill=line_col, width=2)

        # Micro-partículas / pontos de grão translúcidos únicos por vídeo
        n_dots = 28
        for _ in range(n_dots):
            dx = r.randint(pad, max(pad + 1, w - pad))
            dy = r.randint(pad, max(pad + 1, h - pad))
            rad = r.randint(1, 3)
            tone = 255 if r.random() >= 0.4 else 0
            draw.ellipse((dx - rad, dy - rad, dx + rad, dy + rad), fill=(tone, tone, tone, alpha_soft))

        # 2) Marca textual leve opcional (ou selo minimalista) em área segura longe dos botões do Reels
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
                    except Exception:
                        pass
            if font is None:
                font = ImageFont.load_default()

            bbox = draw.textbbox((0, 0), label, font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            # Posição aleatória em zona segura (superior ou inferior-esquerda, nunca nos botões direitos do IG)
            tx = r.randint(int(w * 0.07), max(int(w * 0.08), int(w * 0.58 - tw)))
            ty = r.choice([
                r.randint(int(h * 0.06), int(h * 0.14)),
                r.randint(int(h * 0.72), max(int(h * 0.73), int(h * 0.80 - th))),
            ])
            draw.text((tx + 1, ty + 1), label, font=font, fill=(0, 0, 0, alpha_soft))
            draw.text((tx, ty), label, font=font, fill=(255, 255, 255, alpha_main))

        tmp = dst.with_suffix(dst.suffix + ".tmp")
        img.save(str(tmp), format="PNG")
        os.replace(tmp, dst)
        return dst
    except Exception:
        # Fallback puro em Python (sem Pillow): PNG RGBA com cantos/grade sutil translúcida
        empty_row = b"\x00\x00\x00\x00" * w
        rows = [bytearray(empty_row) for _ in range(h)]
        pad = max(8, min(w, h) // 32)
        dot_px = bytes((255, 255, 255, alpha_soft))
        # Linha horizontal leve no topo e base (1px translúcido)
        for x in range(pad, max(pad + 1, w - pad), 4):
            off = x * 4
            rows[pad][off : off + 4] = dot_px
            rows[h - pad - 1][off : off + 4] = dot_px
        # Pontos aleatórios sutis
        for _ in range(24):
            dx = r.randint(0, w - 1)
            dy = r.randint(0, h - 1)
            off = dx * 4
            rows[dy][off : off + 4] = bytes((255, 255, 255, alpha_main))
        _write_pure_png_rgba(dst, w, h, [bytes(row) for row in rows])
        return dst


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
    fps_val = max(1.0, float(fps or 30.0))
    segs = plan.segments or [AntiCopySegment(start=0.0, end=max(0.2, plan.duration), flipped=bool(c.mirror_base))]

    inputs = ["-i", str(in_path)]
    if overlay_png is not None:
        inputs += ["-loop", "1", "-i", str(overlay_png)]

    fc_parts: list[str] = []
    concat_inputs: list[str] = []

    for idx, seg in enumerate(segs):
        v_chain = [
            f"trim=start={seg.start:.4f}:end={seg.end:.4f}",
            "setpts=PTS-STARTPTS",
            f"fps={fps_val:.3f}",
        ]
        if seg.flipped:
            v_chain.append("hflip")
        fc_parts.append(f"[0:v]{','.join(v_chain)}[v{idx}]")
        concat_inputs.append(f"[v{idx}]")
        if plan.has_audio:
            fc_parts.append(
                f"[0:a]atrim=start={seg.start:.4f}:end={seg.end:.4f},asetpts=PTS-STARTPTS[a{idx}]"
            )
            concat_inputs.append(f"[a{idx}]")

    if len(segs) == 1:
        v_cur = "[v0]"
        a_out = "[a0]" if plan.has_audio else None
    else:
        if plan.has_audio:
            fc_parts.append(f"{''.join(concat_inputs)}concat=n={len(segs)}:v=1:a=1[vcat][aout]")
            a_out = "[aout]"
        else:
            fc_parts.append(f"{''.join(concat_inputs)}concat=n={len(segs)}:v=1:a=0[vcat]")
            a_out = None
        v_cur = "[vcat]"

    # Aplica variação sutil de HSL (hue + saturation + brightness + contrast)
    if c.hsl_shift and (
        abs(plan.hue_deg) > 0.01
        or abs(plan.saturation - 1.0) > 0.001
        or abs(plan.brightness) > 0.001
        or abs(plan.contrast - 1.0) > 0.001
    ):
        fc_parts.append(
            f"{v_cur}hue=h={plan.hue_deg:.2f}:s={plan.saturation:.3f},"
            f"eq=brightness={plan.brightness:.3f}:contrast={plan.contrast:.3f}[vhsl]"
        )
        v_cur = "[vhsl]"

    # Sobreposição de marca leve na tela + garante CFR limpo pós-concat (evita erro no h264_qsv)
    fps_clean = round(max(15.0, min(60.0, fps_val)), 3)
    if overlay_png is not None:
        fc_parts.append(f"[1:v]scale={int(width)}:{int(height)},format=rgba[ov]")
        fc_parts.append(f"{v_cur}[ov]overlay=0:0:shortest=1:format=auto,fps={fps_clean:.3f},setsar=1,format=yuv420p[vout]")
    else:
        fc_parts.append(f"{v_cur}fps={fps_clean:.3f},setsar=1,format=yuv420p[vout]")

    enc = list(encode_args) if encode_args is not None else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]

    cmd = [
        ffmpeg_bin,
        "-y",
        "-v", "error",
        *inputs,
        "-filter_complex", ";".join(fc_parts),
        "-map", "[vout]",
        "-r", f"{fps_clean:.3f}",
    ]
    if a_out is not None:
        cmd += ["-map", a_out, "-c:a", "aac", "-b:a", "192k"]
    cmd += enc
    if c.clean_metadata:
        if "-map_metadata" not in cmd:
            cmd += ["-map_metadata", "-1"]
        if "-map_chapters" not in cmd:
            cmd += ["-map_chapters", "-1"]
        cmd += ["-fflags", "+bitexact"]
    cmd.append(str(out_path))
    return cmd


def apply_anti_copy(
    in_path: str | Path,
    out_path: str | Path | None = None,
    *,
    cfg: AntiCopyConfig | None = None,
    progress_cb: Callable[[str], None] | None = None,
    cancel_cb: Callable[[], bool] | None = None,
) -> tuple[Path, AntiCopyPlan]:
    """Aplica o pipeline Anti-Cópia completo em `in_path`, salvando atomicamente em `out_path` (ou in-place)."""
    import core

    c = cfg or AntiCopyConfig(enabled=True)
    src = Path(in_path)
    if not src.exists():
        raise FileNotFoundError(f"Vídeo não encontrado para Anti-Cópia: {src}")

    dst = Path(out_path) if out_path is not None else src
    dst.parent.mkdir(parents=True, exist_ok=True)

    info = core.probe(src)
    ffmpeg_bin = core.FFMPEG
    enc_args = core.encode_args(clean=bool(c.clean_metadata))
    fps_safe = core.sanitize_fps(info.fps) if hasattr(core, "sanitize_fps") else max(15.0, min(60.0, float(info.fps or 30.0)))

    if cancel_cb and cancel_cb():
        raise core.Cancelled()

    silences: list[tuple[float, float]] = []
    if c.micro_cuts_silences and info.has_audio and info.duration >= 2.2:
        if progress_cb:
            progress_cb("Anti-Cópia: detectando silêncios…")
        silences = detect_silences(src, duration=info.duration, ffmpeg_bin=ffmpeg_bin)

    plan = build_anti_copy_plan(
        info.duration,
        has_audio=info.has_audio,
        silences=silences,
        cfg=c,
    )

    if cancel_cb and cancel_cb():
        raise core.Cancelled()

    tmp_dir = Path(tempfile.mkdtemp(prefix="anticopy_"))
    tmp_out = dst.parent / f"{dst.stem}.anticopy_tmp{dst.suffix or '.mp4'}"
    try:
        overlay_png: Path | None = None
        if c.light_overlay:
            overlay_png = build_overlay_png(
                tmp_dir / "overlay.png",
                info.width,
                info.height,
                text=c.overlay_text,
                opacity=c.overlay_opacity,
                seed=plan.overlay_seed,
            )

        if progress_cb:
            progress_cb(
                f"Anti-Cópia: HSL ({plan.hue_deg:+.1f}°) • "
                f"{len(plan.cuts_removed)} micro-corte(s) • "
                f"{len(plan.flip_windows)} troca(s) de espelho…"
            )

        def _run_enc(cur_enc_args: list[str]) -> tuple[int, str]:
            cmd = build_anti_copy_ffmpeg_cmd(
                src,
                tmp_out,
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
            while proc.poll() is None:
                if cancel_cb and cancel_cb():
                    proc.kill()
                    proc.wait()
                    raise core.Cancelled()
                try:
                    proc.wait(timeout=0.2)
                except subprocess.TimeoutExpired:
                    continue
            return int(proc.returncode or 0), (proc.stderr.read() if proc.stderr else "")

        rc, stderr_txt = _run_enc(enc_args)
        if (rc != 0 or not tmp_out.exists()) and hasattr(core, "is_hw_encoder") and core.is_hw_encoder(enc_args):
            # Fallback automático de hardware (ex.: h264_qsv) para software (libx264/libopenh264/mpeg4)
            rc, stderr_txt = _run_enc(core.sw_encode_args(clean=bool(c.clean_metadata)))

        if rc != 0 or not tmp_out.exists():
            raise RuntimeError(stderr_txt.strip() or "Falha ao aplicar filtro Anti-Cópia no FFmpeg.")

        if c.clean_metadata:
            core.exiftool_clean(tmp_out)

        os.replace(tmp_out, dst)
        return dst, plan
    finally:
        if tmp_out.exists():
            try:
                tmp_out.unlink()
            except OSError:
                pass
        shutil.rmtree(tmp_dir, ignore_errors=True)
