"""Harness de validação objetiva do motor Anti-Cópia (Fase 1.1).

Mede de forma determinística e sem dependência de OpenCV/Qt:
- Vídeo: pHash DCT-II 64 bits em 5 frames-chave (distância de Hamming 0..64; meta >= 14).
- Áudio: correlação espectral STFT com busca de lag curto (±0.4s) e perfil espectral médio
  (meta: correlação espectral < 0.85).
"""
from __future__ import annotations

import logging
import math
import os
import statistics
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

# Matriz DCT-II ortogonal 32x32 pré-calculada para pHash rápido sem SciPy
_N_DCT = 32
_K = np.arange(_N_DCT, dtype=np.float64)[:, None]
_N = np.arange(_N_DCT, dtype=np.float64)[None, :]
_DCT_32 = np.cos(math.pi * (2.0 * _N + 1.0) * _K / (2.0 * _N_DCT))
_DCT_32[0, :] *= math.sqrt(1.0 / _N_DCT)
_DCT_32[1:, :] *= math.sqrt(2.0 / _N_DCT)


@dataclass
class AntiCopyMetrics:
    phash_distances: list[int] = field(default_factory=list)
    phash_mean: float = 0.0
    phash_min: int = 0
    phash_median: float = 0.0
    audio_spectral_corr: float | None = None
    audio_profile_corr: float | None = None
    video_passed: bool = False
    audio_passed: bool = True
    passed: bool = False
    min_phash_target: int = 14
    max_audio_corr_target: float = 0.85
    attempt: int = 1
    notes: list[str] = field(default_factory=list)

    def summary(self) -> str:
        aud = "sem áudio" if self.audio_spectral_corr is None else f"{self.audio_spectral_corr:.3f}"
        status = "APROVADO" if self.passed else "REPROVADO"
        return (
            f"[{status} tent.{self.attempt}] "
            f"pHash média={self.phash_mean:.1f} med={self.phash_median:.1f} min={self.phash_min} "
            f"(meta >= {self.min_phash_target}) | "
            f"áudio corr={aud} (meta < {self.max_audio_corr_target:.2f})"
        )


def probe_duration_fast(video_path: str | Path, *, ffprobe_bin: str = "ffprobe") -> float:
    """Lê a duração do vídeo via ffprobe (retorna 0.0 se indisponível)."""
    cmd = [
        ffprobe_bin,
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(video_path),
    ]
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            creationflags=NO_WINDOW,
            timeout=15,
        )
        if res.returncode != 0:
            logger.warning("ffprobe falhou para %s (rc=%s): %s", video_path, res.returncode, (res.stderr or "").strip())
            return 0.0
        txt = (res.stdout or "").strip()
        return max(0.0, float(txt)) if txt else 0.0
    except Exception as exc:
        logger.warning("Erro ao consultar duração de %s via ffprobe: %s", video_path, exc)
        return 0.0


def compute_phash_from_gray32(gray32: np.ndarray) -> int:
    """Calcula pHash DCT-II de 64 bits a partir de uma matriz 32x32 em escala de cinza."""
    arr = np.asarray(gray32, dtype=np.float64)
    if arr.shape != (_N_DCT, _N_DCT):
        raise ValueError(f"Esperada imagem 32x32 para pHash, recebido {arr.shape}")
    dct = _DCT_32 @ arr @ _DCT_32.T
    low = dct[:8, :8].reshape(-1)
    # Mediana dos 63 coeficientes AC (exclui DC [0,0] sensível a brilho uniforme)
    med = float(np.median(low[1:]))
    bits = 0
    for idx, val in enumerate(low):
        if val > med:
            bits |= 1 << idx
    return bits


def hamming_distance_64(h1: int, h2: int) -> int:
    """Distância de Hamming entre dois hashes de 64 bits."""
    return int((int(h1) ^ int(h2)) & ((1 << 64) - 1)).bit_count()


def _extract_gray32_at(video_path: str | Path, ts: float, *, ffmpeg_bin: str = "ffmpeg") -> np.ndarray | None:
    cmd = [
        ffmpeg_bin,
        "-v", "error",
        "-ss", f"{max(0.0, ts):.4f}",
        "-i", str(video_path),
        "-frames:v", "1",
        "-vf", f"scale={_N_DCT}:{_N_DCT}:flags=area,format=gray",
        "-f", "rawvideo",
        "-",
    ]
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            creationflags=NO_WINDOW,
            timeout=20,
        )
        expected = _N_DCT * _N_DCT
        if res.returncode != 0 or len(res.stdout) < expected:
            return None
        return np.frombuffer(res.stdout[:expected], dtype=np.uint8).reshape((_N_DCT, _N_DCT))
    except Exception as exc:
        logger.warning("Erro ao extrair frame t=%.2fs de %s: %s", ts, video_path, exc)
        return None


def extract_keyframe_phashes(
    video_path: str | Path,
    *,
    n_frames: int = 5,
    duration: float | None = None,
    ffmpeg_bin: str = "ffmpeg",
    ffprobe_bin: str = "ffprobe",
) -> list[int]:
    """Extrai o pHash de 64 bits em `n_frames` pontos distribuídos (10%..90%) do vídeo."""
    dur = float(duration) if (duration is not None and duration > 0) else probe_duration_fast(video_path, ffprobe_bin=ffprobe_bin)
    if dur <= 0.1:
        dur = 1.0
    n = max(1, int(n_frames))
    if n == 1:
        fracs = [0.5]
    else:
        fracs = [0.10 + (0.80 * i / (n - 1)) for i in range(n)]

    hashes: list[int] = []
    for frac in fracs:
        ts = min(max(0.0, dur * frac), max(0.0, dur - 0.05))
        gray = _extract_gray32_at(video_path, ts, ffmpeg_bin=ffmpeg_bin)
        if gray is None:
            gray = _extract_gray32_at(video_path, 0.0, ffmpeg_bin=ffmpeg_bin)
        if gray is not None:
            hashes.append(compute_phash_from_gray32(gray))
    return hashes


def extract_mono_pcm(
    video_path: str | Path,
    *,
    sample_rate: int = 16000,
    max_seconds: float = 30.0,
    ffmpeg_bin: str = "ffmpeg",
) -> np.ndarray:
    """Extrai trilha de áudio mono float32 via ffmpeg (retorna vetor vazio se sem áudio)."""
    cmd = [
        ffmpeg_bin,
        "-v", "error",
        "-i", str(video_path),
        "-vn",
        "-t", f"{max(1.0, float(max_seconds)):.2f}",
        "-ac", "1",
        "-ar", str(int(sample_rate)),
        "-f", "f32le",
        "-",
    ]
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            creationflags=NO_WINDOW,
            timeout=25,
        )
        if res.returncode != 0 or not res.stdout:
            return np.empty(0, dtype=np.float32)
        usable = len(res.stdout) - (len(res.stdout) % 4)
        if usable <= 0:
            return np.empty(0, dtype=np.float32)
        return np.frombuffer(res.stdout[:usable], dtype="<f4")
    except Exception as exc:
        logger.warning("Erro ao extrair áudio PCM de %s: %s", video_path, exc)
        return np.empty(0, dtype=np.float32)


def _stft_log_mag(pcm: np.ndarray, n_fft: int = 1024, hop: int = 512, max_bin: int = 256) -> np.ndarray:
    """Computa matriz STFT log-magnitude (T, max_bin) em NumPy puro."""
    if pcm.size < n_fft:
        return np.empty((0, max_bin), dtype=np.float64)
    n_frames = 1 + (pcm.size - n_fft) // hop
    if n_frames < 2:
        return np.empty((0, max_bin), dtype=np.float64)
    strides = (pcm.strides[0] * hop, pcm.strides[0])
    frames = np.lib.stride_tricks.as_strided(pcm, shape=(n_frames, n_fft), strides=strides)
    win = np.hanning(n_fft).astype(np.float32)
    spec = np.abs(np.fft.rfft(frames * win[None, :], axis=1))[:, 1 : 1 + max_bin]
    return np.log1p(spec.astype(np.float64))


def _pearson(a: np.ndarray, b: np.ndarray) -> float:
    af = a.reshape(-1)
    bf = b.reshape(-1)
    if af.size < 2 or af.size != bf.size:
        return 0.0
    a0 = af - af.mean()
    b0 = bf - bf.mean()
    denom = float(np.linalg.norm(a0) * np.linalg.norm(b0))
    if denom <= 1e-12:
        return 0.0
    return float(max(-1.0, min(1.0, np.dot(a0, b0) / denom)))


def compute_audio_spectral_correlation(
    pcm_orig: np.ndarray,
    pcm_proc: np.ndarray,
    *,
    max_lag_frames: int = 12,
) -> tuple[float | None, float | None]:
    """Calcula `(correlacao_espectrograma_max_lag, correlacao_perfil_medio)` entre dois sinais PCM.

    A busca de lag curto (±`max_lag_frames`, ~±0.38s em 16kHz/hop=512) garante que um simples
    deslocamento de tempo sem alteração espectral real não mascare uma correlação alta.
    """
    if pcm_orig.size < 2048 or pcm_proc.size < 2048:
        return None, None
    if float(np.std(pcm_orig)) < 1e-5 or float(np.std(pcm_proc)) < 1e-5:
        return None, None

    sa = _stft_log_mag(pcm_orig)
    sb = _stft_log_mag(pcm_proc)
    if sa.shape[0] < 4 or sb.shape[0] < 4:
        return None, None

    profile_corr = _pearson(sa.mean(axis=0), sb.mean(axis=0))

    max_corr = -1.0
    t_a, t_b = sa.shape[0], sb.shape[0]
    lag_lim = min(int(max_lag_frames), max(0, min(t_a, t_b) // 3))
    for lag in range(-lag_lim, lag_lim + 1):
        if lag >= 0:
            a_slice = sa[lag:]
            b_slice = sb
        else:
            a_slice = sa
            b_slice = sb[-lag:]
        overlap = min(a_slice.shape[0], b_slice.shape[0])
        if overlap < 4:
            continue
        c = _pearson(a_slice[:overlap], b_slice[:overlap])
        if c > max_corr:
            max_corr = c

    if max_corr < -0.99:
        max_corr = 0.0
    return round(float(max_corr), 4), round(float(profile_corr), 4)


def evaluate_anti_copy_pair(
    orig_path: str | Path,
    proc_path: str | Path,
    *,
    min_phash: int = 14,
    max_audio_corr: float = 0.85,
    n_frames: int = 5,
    ffmpeg_bin: str = "ffmpeg",
    ffprobe_bin: str = "ffprobe",
    attempt: int = 1,
) -> AntiCopyMetrics:
    """Avalia um par `(original, processado)` contra os KPIs obrigatórios da Fase 1."""
    h_orig = extract_keyframe_phashes(orig_path, n_frames=n_frames, ffmpeg_bin=ffmpeg_bin, ffprobe_bin=ffprobe_bin)
    h_proc = extract_keyframe_phashes(proc_path, n_frames=n_frames, ffmpeg_bin=ffmpeg_bin, ffprobe_bin=ffprobe_bin)
    pair_n = min(len(h_orig), len(h_proc))
    dists = [hamming_distance_64(h_orig[i], h_proc[i]) for i in range(pair_n)]

    notes: list[str] = []
    if dists:
        p_mean = round(float(statistics.mean(dists)), 2)
        p_med = round(float(statistics.median(dists)), 2)
        p_min = int(min(dists))
        min_floor = max(8, int(min_phash) - 4)
        video_passed = (p_mean >= min_phash) and (p_med >= min_phash) and (p_min >= min_floor)
        if not video_passed:
            notes.append(
                f"pHash insuficiente: média={p_mean:.1f}, mediana={p_med:.1f}, min={p_min} "
                f"(meta >= {min_phash}, piso frame >= {min_floor})"
            )
    else:
        p_mean, p_med, p_min = 0.0, 0.0, 0
        video_passed = False
        notes.append("Não foi possível extrair frames-chave para pHash.")

    pcm_o = extract_mono_pcm(orig_path, ffmpeg_bin=ffmpeg_bin)
    pcm_p = extract_mono_pcm(proc_path, ffmpeg_bin=ffmpeg_bin)
    spec_corr, prof_corr = compute_audio_spectral_correlation(pcm_o, pcm_p)
    if spec_corr is None:
        audio_passed = True
    else:
        audio_passed = spec_corr < float(max_audio_corr)
        if not audio_passed:
            notes.append(f"Correlação espectral de áudio alta: {spec_corr:.3f} (meta < {max_audio_corr:.2f})")

    return AntiCopyMetrics(
        phash_distances=dists,
        phash_mean=p_mean,
        phash_min=p_min,
        phash_median=p_med,
        audio_spectral_corr=spec_corr,
        audio_profile_corr=prof_corr,
        video_passed=video_passed,
        audio_passed=audio_passed,
        passed=video_passed and audio_passed,
        min_phash_target=int(min_phash),
        max_audio_corr_target=float(max_audio_corr),
        attempt=int(attempt),
        notes=notes,
    )
