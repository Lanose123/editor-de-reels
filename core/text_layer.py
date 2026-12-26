"""Camada completa de detecção, tracking, remoção e reescrita de texto em vídeo (Fase 4 — Etapas 1, 3, 4 e 6).

- Etapa 1: amostragem adaptativa (0.25s em transições com teto), OCR plugável (`ocr.py` / opcional `PaddleOCR`),
  filtros de ruído (conf>=0.55, h>=24, w>=60, margem topo 10% / base 18%), agrupamento IoU>=0.4,
  quebra em subtrack se deslocamento >40px, descarte <0.6s ou <3 frames, máximo 6 tracks.
- Etapa 3: remoção via `delogo` (+2px margem, `enable='between(t,t_start,t_end)'`), fallback para
  cobertura blur (`crop` + `boxblur=8` + overlay opacidade 0.88) se std pós-delogo >40, guardrail
  `text_heavy` (>35% da área) e garantia de regressão zero `delogo` quando não há texto.
- Etapa 4: reescrita em 1 chamada JSON estrito por vídeo via catálogo unificado de modelos (timeout 25s).
- Etapa 6: fallback determinístico local usando `assets/sinonimos_pt.json` + `assets/emojis.json`.
"""
from __future__ import annotations

import json
import math
import os
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

import app_logging
import emojis
from core.coords import TransformPlan, transform_box

logger = app_logging.get_logger(__name__)

RAIZ = Path(__file__).resolve().parents[1]
SYNONYMS_ASSET = RAIZ / "assets" / "sinonimos_pt.json"
EMOJIS_ASSET = RAIZ / "assets" / "emojis.json"

_NUM_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")


@dataclass
class TextDetection:
    t: float
    x: int
    y: int
    w: int
    h: int
    text: str
    confidence: float = 0.90
    emoji_hits: list[str] = field(default_factory=list)


@dataclass
class TextTrack:
    track_id: int
    x: int
    y: int
    w: int
    h: int
    t_start: float
    t_end: float
    texts: list[str] = field(default_factory=list)
    confidence: float = 0.0
    emoji_hits: list[str] = field(default_factory=list)
    frame_count: int = 0
    rewritten: str = ""
    emoji_count: int = 0
    fallback_style: bool = False

    def primary_text(self) -> str:
        clean = [t.strip() for t in self.texts if (t or "").strip()]
        if not clean:
            return ""
        return Counter(clean).most_common(1)[0][0]

    @property
    def duration(self) -> float:
        return max(0.0, float(self.t_end) - float(self.t_start))


# =============================================================================
# Etapa 1 — Amostragem adaptativa, OCR plugável, filtros de ruído e Tracking
# =============================================================================


def adaptive_sample_times(
    duration: float,
    *,
    base_step: float = 0.25,
    change_times: Sequence[float] = (),
    window_around_change: float = 1.5,
    max_frames: int = 120,
) -> list[float]:
    """Gera instantes de amostragem priorizando `0.25 s` em transições sem varrer 100% de vídeos longos."""
    dur = max(0.0, float(duration or 0.0))
    if dur <= 0.0:
        return []
    step = max(0.10, float(base_step))
    cap = max(4, int(max_frames))

    # Vídeo curto: amostragem densa completa já fica dentro do teto
    if int(math.ceil(dur / step)) + 1 <= cap:
        times = [round(min(dur, i * step), 3) for i in range(int(math.floor(dur / step)) + 1)]
        return sorted(set(times))

    # Vídeo longo: denso (0.25s) em torno das transições + grade grossa no restante
    picked: set[float] = {0.0, round(dur, 3)}
    for ct in change_times:
        st = max(0.0, float(ct) - window_around_change)
        en = min(dur, float(ct) + window_around_change)
        cur = st
        while cur <= en + 1e-6 and len(picked) < cap:
            picked.add(round(cur, 3))
            cur += step

    remaining = max(0, cap - len(picked))
    if remaining > 0:
        coarse_step = dur / float(remaining + 1)
        for i in range(1, remaining + 1):
            picked.add(round(min(dur, i * coarse_step), 3))

    return sorted(picked)[:cap]


def compute_iou(box_a: tuple[float, float, float, float], box_b: tuple[float, float, float, float]) -> float:
    ax, ay, aw, ah = box_a
    bx, by, bw, bh = box_b
    ax2, ay2 = ax + aw, ay + ah
    bx2, by2 = bx + bw, by + bh
    ix1 = max(ax, bx)
    iy1 = max(ay, by)
    ix2 = min(ax2, bx2)
    iy2 = min(ay2, by2)
    iw = max(0.0, ix2 - ix1)
    ih = max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    union = max(1e-6, aw * ah + bw * bh - inter)
    return inter / union


def filter_detections(
    detections: Sequence[TextDetection],
    frame_w: int,
    frame_h: int,
    *,
    min_confidence: float = 0.55,
    min_h: int = 24,
    min_w: int = 60,
    top_margin_frac: float = 0.10,
    bottom_margin_frac: float = 0.18,
) -> list[TextDetection]:
    """Aplica todos os filtros de ruído da Etapa 1 (confiança, dimensões mínimas e margens de UI)."""
    top_cut = float(frame_h) * float(top_margin_frac)
    bot_cut = float(frame_h) * (1.0 - float(bottom_margin_frac))
    out: list[TextDetection] = []
    for d in detections:
        if float(d.confidence) < min_confidence:
            continue
        if int(d.h) < min_h or int(d.w) < min_w:
            continue
        if float(d.y) < top_cut or float(d.y + d.h) > bot_cut:
            continue
        if not (d.text or "").strip():
            continue
        out.append(d)
    return out


def group_detections_to_tracks(
    detections: Sequence[TextDetection],
    frame_w: int,
    frame_h: int,
    *,
    iou_threshold: float = 0.40,
    max_shift_px: float = 40.0,
    min_duration: float = 0.60,
    min_frames: int = 3,
    max_tracks: int = 6,
    max_gap_s: float = 0.55,
) -> list[TextTrack]:
    """Agrupa detecções por IoU >= 0.4, quebra subtrack se deslocar > 40px, filtra <0.6s/<3 frames e limita a 6."""
    filtered = filter_detections(detections, frame_w, frame_h)
    if not filtered:
        return []

    by_time: dict[float, list[TextDetection]] = {}
    for det in filtered:
        by_time.setdefault(round(float(det.t), 4), []).append(det)

    active: list[dict[str, Any]] = []
    finished: list[dict[str, Any]] = []

    for t_key in sorted(by_time.keys()):
        dets = by_time[t_key]
        still_active: list[dict[str, Any]] = []
        for tr in active:
            if (t_key - tr["t_end"]) > max_gap_s:
                finished.append(tr)
            else:
                still_active.append(tr)
        active = still_active

        used_tracks: set[int] = set()
        for det in dets:
            dcx = det.x + det.w / 2.0
            dcy = det.y + det.h / 2.0
            best_idx = -1
            best_iou = 0.0
            for idx, tr in enumerate(active):
                if idx in used_tracks:
                    continue
                tcx = tr["last_x"] + tr["last_w"] / 2.0
                tcy = tr["last_y"] + tr["last_h"] / 2.0
                shift = math.hypot(dcx - tcx, dcy - tcy)
                if shift > max_shift_px:
                    continue  # Deslocamento > 40px: quebra em subtrack
                iou = compute_iou((det.x, det.y, det.w, det.h), (tr["last_x"], tr["last_y"], tr["last_w"], tr["last_h"]))
                if iou >= iou_threshold and iou > best_iou:
                    best_iou = iou
                    best_idx = idx

            em_hits = list(det.emoji_hits or emojis.extract_emoji_clusters(det.text))
            if best_idx >= 0:
                tr = active[best_idx]
                used_tracks.add(best_idx)
                tr["boxes"].append((det.x, det.y, det.w, det.h))
                tr["last_x"], tr["last_y"], tr["last_w"], tr["last_h"] = det.x, det.y, det.w, det.h
                tr["t_end"] = t_key
                tr["texts"].append(det.text.strip())
                tr["confs"].append(float(det.confidence))
                tr["emoji_hits"].extend(em_hits)
                tr["frame_count"] += 1
            else:
                active.append(
                    {
                        "boxes": [(det.x, det.y, det.w, det.h)],
                        "last_x": det.x,
                        "last_y": det.y,
                        "last_w": det.w,
                        "last_h": det.h,
                        "t_start": t_key,
                        "t_end": t_key,
                        "texts": [det.text.strip()],
                        "confs": [float(det.confidence)],
                        "emoji_hits": list(em_hits),
                        "frame_count": 1,
                    }
                )

    finished.extend(active)
    valid_tracks: list[TextTrack] = []
    for raw in finished:
        dur = float(raw["t_end"]) - float(raw["t_start"])
        if dur < min_duration - 1e-6 or int(raw["frame_count"]) < min_frames:
            continue
        xs = [b[0] for b in raw["boxes"]]
        ys = [b[1] for b in raw["boxes"]]
        ws = [b[2] for b in raw["boxes"]]
        hs = [b[3] for b in raw["boxes"]]
        avg_conf = sum(raw["confs"]) / max(1, len(raw["confs"]))
        uniq_emojis = list(dict.fromkeys(raw["emoji_hits"]))
        valid_tracks.append(
            TextTrack(
                track_id=0,
                x=int(round(sum(xs) / len(xs))),
                y=int(round(sum(ys) / len(ys))),
                w=int(round(sum(ws) / len(ws))),
                h=int(round(sum(hs) / len(hs))),
                t_start=round(float(raw["t_start"]), 3),
                t_end=round(float(raw["t_end"]), 3),
                texts=list(raw["texts"]),
                confidence=round(avg_conf, 4),
                emoji_hits=uniq_emojis,
                frame_count=int(raw["frame_count"]),
            )
        )

    # Mantém no máximo 6 tracks de maior confiança, ordenando cronologicamente
    valid_tracks.sort(key=lambda tr: (-tr.confidence, -tr.duration, tr.t_start))
    top_tracks = valid_tracks[: max(1, int(max_tracks))]
    top_tracks.sort(key=lambda tr: (tr.t_start, tr.y, tr.x))
    for i, tr in enumerate(top_tracks, 1):
        tr.track_id = i
    return top_tracks


def detect_frame_with_backend(frame_bgr, t: float, *, backend: str = "auto") -> list[TextDetection]:
    """Detecta caixas de texto em 1 frame usando OCR nativo (`ocr.py`) ou opcional `PaddleOCR(lang='pt')`."""
    if backend == "paddle":
        try:
            from paddleocr import PaddleOCR  # type: ignore

            ocr_engine = PaddleOCR(use_angle_cls=True, lang="pt", show_log=False)
            res = ocr_engine.ocr(frame_bgr, cls=True)
            out: list[TextDetection] = []
            for block in (res or []):
                for item in (block or []):
                    pts, (txt, conf) = item[0], item[1]
                    xs = [int(p[0]) for p in pts]
                    ys = [int(p[1]) for p in pts]
                    x0, x1 = min(xs), max(xs)
                    y0, y1 = min(ys), max(ys)
                    out.append(
                        TextDetection(
                            t=t,
                            x=x0,
                            y=y0,
                            w=max(1, x1 - x0),
                            h=max(1, y1 - y0),
                            text=str(txt or "").strip(),
                            confidence=float(conf or 0.0),
                            emoji_hits=emojis.extract_emoji_clusters(str(txt or "")),
                        )
                    )
            return out
        except Exception as exc:
            logger.debug("PaddleOCR indisponível, caindo para ocr.py padrão: %s", exc)

    # Backend padrão reaproveitando core.auto_text_boxes + ocr.read_lines
    try:
        import core
        import cv2
        import ocr

        boxes = core.auto_text_boxes(frame_bgr)
        out_dets: list[TextDetection] = []
        for b in boxes:
            x0, y0, x1, y1 = int(b[0]), int(b[1]), int(b[2]), int(b[3])
            crop = frame_bgr[max(0, y0) : max(0, y1), max(0, x0) : max(0, x1)]
            if crop.size == 0:
                continue
            gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
            lines = ocr.read_lines(gray)
            txt = " ".join(lines).strip()
            if txt:
                out_dets.append(
                    TextDetection(
                        t=t,
                        x=x0,
                        y=y0,
                        w=max(1, x1 - x0),
                        h=max(1, y1 - y0),
                        text=txt,
                        confidence=0.80,
                        emoji_hits=emojis.extract_emoji_clusters(txt),
                    )
                )
        return out_dets
    except Exception as exc:
        logger.warning("Falha no OCR nativo do frame t=%.2fs: %s", t, exc)
        return []


def detect_text_tracks(
    video_path: str | Path,
    *,
    duration: float | None = None,
    frame_w: int = 1080,
    frame_h: int = 1920,
    base_step: float = 0.25,
    change_times: Sequence[float] = (),
    max_frames: int = 120,
    backend: str = "auto",
    detector_fn: Callable[[float], list[TextDetection]] | None = None,
) -> list[TextTrack]:
    """Pipeline completa de detecção e agrupamento de `TextTrack` sobre um vídeo."""
    dur = float(duration) if duration is not None else 0.0
    if dur <= 0.0 and detector_fn is None:
        import core

        info = core.probe(video_path)
        dur = float(info.duration or 0.0)
        frame_w = int(info.width)
        frame_h = int(info.height)

    times = adaptive_sample_times(dur, base_step=base_step, change_times=change_times, max_frames=max_frames)
    all_dets: list[TextDetection] = []

    if detector_fn is not None:
        for t in times:
            all_dets.extend(detector_fn(t) or [])
    else:
        import core

        for t in times:
            fr = core.read_frame(video_path, t)
            if fr is not None:
                all_dets.extend(detect_frame_with_backend(fr, t, backend=backend))

    return group_detections_to_tracks(all_dets, frame_w, frame_h)


def transform_tracks_coords(tracks: Sequence[TextTrack], plan: TransformPlan) -> list[TextTrack]:
    """Retorna cópias dos tracks com coordenadas transformadas via `core.coords.transform_box`."""
    out: list[TextTrack] = []
    for tr in tracks:
        bb = transform_box(tr.x, tr.y, tr.w, tr.h, plan)
        out.append(
            TextTrack(
                track_id=tr.track_id,
                x=bb.x,
                y=bb.y,
                w=bb.w,
                h=bb.h,
                t_start=tr.t_start,
                t_end=tr.t_end,
                texts=list(tr.texts),
                confidence=tr.confidence,
                emoji_hits=list(tr.emoji_hits),
                frame_count=tr.frame_count,
                rewritten=tr.rewritten,
                emoji_count=tr.emoji_count,
                fallback_style=tr.fallback_style,
            )
        )
    return out


# =============================================================================
# Etapa 3 — Guardrail text_heavy e Remoção (`delogo` + fallback blur)
# =============================================================================


def is_text_heavy(
    tracks: Sequence[TextTrack],
    frame_w: int,
    frame_h: int,
    *,
    max_area_ratio: float = 0.35,
) -> bool:
    """Guardrail: retorna True se os tracks ocuparem > 35% da área do quadro."""
    total_area = float(max(1, int(frame_w) * int(frame_h)))
    covered = sum(max(0, int(tr.w)) * max(0, int(tr.h)) for tr in tracks)
    return (covered / total_area) > float(max_area_ratio)


def build_removal_filters(
    tracks: Sequence[TextTrack],
    frame_w: int,
    frame_h: int,
    *,
    video_in_label: str = "[0:v]",
    margin_px: int = 2,
    std_evaluator: Callable[[TextTrack], float] | None = None,
    artifact_std_threshold: float = 40.0,
    prefix: str = "txtrm",
) -> tuple[list[str], str, dict[int, str]]:
    """Constrói filtros FFmpeg de remoção de texto original.

    - Vídeo sem texto (`tracks` vazio) ou `text_heavy`: retorna `([], video_in_label, {})` (ZERO `delogo` no argv!).
    - Padrão por track: `delogo` com margem de 2 px e `enable='between(t,t_start,t_end)'`.
    - Se `std_evaluator(track) > 40.0`, aplica fallback (`crop` + `boxblur=8` + cobertura opacidade 0.88).
    """
    if not tracks or is_text_heavy(tracks, frame_w, frame_h):
        return [], video_in_label, {}

    fw = max(16, int(frame_w))
    fh = max(16, int(frame_h))
    m = max(0, int(margin_px))
    parts: list[str] = []
    methods: dict[int, str] = {}
    cur = video_in_label

    for idx, tr in enumerate(tracks):
        # delogo exige x>=1, y>=1 e x+w <= fw-1, y+h <= fh-1
        x = max(1, min(fw - 4, int(tr.x) - m))
        y = max(1, min(fh - 4, int(tr.y) - m))
        w = max(2, min(fw - 1 - x, int(tr.w) + 2 * m))
        h = max(2, min(fh - 1 - y, int(tr.h) + 2 * m))
        enable_expr = f"between(t,{tr.t_start:.3f},{tr.t_end:.3f})"

        std_val = 0.0
        if std_evaluator is not None:
            try:
                std_val = float(std_evaluator(tr))
            except Exception as exc:
                logger.debug("Falha em std_evaluator do track %d: %s", tr.track_id, exc)
                std_val = 0.0

        nxt = f"[{prefix}_{idx}]"
        if std_val > float(artifact_std_threshold):
            # Fallback: crop da região + boxblur=8 + camada translúcida 0.88 sincronizada
            b_main = f"[{prefix}_m{idx}]"
            b_crop = f"[{prefix}_c{idx}]"
            b_blur = f"[{prefix}_b{idx}]"
            parts.append(f"{cur}split=2{b_main}{b_crop}")
            parts.append(
                f"{b_crop}crop={w}:{h}:{x}:{y},boxblur=8:1,format=rgba,"
                f"colorchannelmixer=aa=0.88{b_blur}"
            )
            parts.append(f"{b_main}{b_blur}overlay=x={x}:y={y}:enable='{enable_expr}'{nxt}")
            methods[int(tr.track_id)] = "blur_cover"
        else:
            parts.append(f"{cur}delogo=x={x}:y={y}:w={w}:h={h}:enable='{enable_expr}'{nxt}")
            methods[int(tr.track_id)] = "delogo"
        cur = nxt

    return parts, cur, methods


# =============================================================================
# Etapa 6 — Fallback Determinístico (assets/sinonimos_pt.json + assets/emojis.json)
# =============================================================================


def _load_synonyms(path: Path = SYNONYMS_ASSET) -> dict[str, list[str]]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        raw = data.get("sinonimos", data)
        if isinstance(raw, dict):
            return {str(k).lower(): [str(v) for v in vs if str(v).strip()] for k, vs in raw.items() if isinstance(vs, list)}
    except Exception as exc:
        logger.warning("Falha ao ler sinonimos_pt.json (%s): %s", path, exc)
    return {}


def _load_emoji_pool(path: Path = EMOJIS_ASSET) -> list[str]:
    if not path.is_file():
        return ["🔥", "👀", "✨"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        arr = data.get("emojis", data) if isinstance(data, dict) else data
        if isinstance(arr, list):
            clean = [str(x).strip() for x in arr if str(x).strip()]
            if clean:
                return clean
    except Exception as exc:
        logger.warning("Falha ao ler emojis.json (%s): %s", path, exc)
    return ["🔥", "👀", "✨"]


def _preserve_case(original_word: str, replacement: str) -> str:
    if not original_word or not replacement:
        return replacement
    if original_word.isupper() and len(original_word) > 1:
        return replacement.upper()
    if original_word[0].isupper():
        return replacement[0].upper() + replacement[1:]
    return replacement


def deterministic_fallback_rewrite(
    text: str,
    *,
    seed: int = 0,
    synonyms_path: Path = SYNONYMS_ASSET,
    emojis_path: Path = EMOJIS_ASSET,
) -> tuple[str, int]:
    """Mutação determinística local em PT-BR (sinônimos + leve inversão + 1 emoji limpo)."""
    orig = " ".join((text or "").split())
    if not orig:
        return "", 0

    syn_map = _load_synonyms(synonyms_path)
    em_pool = _load_emoji_pool(emojis_path)
    orig_emojis = emojis.extract_emoji_clusters(orig)

    tokens = re.findall(r"[A-Za-zÀ-ÿ]+|[^A-Za-zÀ-ÿ]+", orig)
    mutated = False
    out_tokens: list[str] = []
    for idx, tok in enumerate(tokens):
        low = tok.lower()
        if low in syn_map and syn_map[low]:
            choices = syn_map[low]
            rep = choices[(int(seed) + idx) % len(choices)]
            out_tokens.append(_preserve_case(tok, rep))
            mutated = True
        else:
            out_tokens.append(tok)

    result = "".join(out_tokens).strip()

    # Inversão leve de cláusulas separadas por vírgula ou " — " se nenhum sinônimo bateu
    if not mutated:
        if " — " in result:
            p1, p2 = result.split(" — ", 1)
            result = f"{p2.strip()} — {p1.strip()}"
            mutated = True
        elif ", " in result and len(result.split(", ")) == 2:
            p1, p2 = result.split(", ", 1)
            if len(p1.split()) >= 2 and len(p2.split()) >= 2:
                result = f"{p2.strip().capitalize()}, {p1.strip().lower()}"
                mutated = True

    # Adiciona 1 emoji limpo no fim (nunca no meio de palavra) se o texto original não tinha emoji
    if not orig_emojis and em_pool:
        em = em_pool[abs(int(seed)) % len(em_pool)]
        result = f"{result} {em}".strip()
        mutated = True
    elif not mutated and em_pool:
        em = em_pool[(abs(int(seed)) + 1) % len(em_pool)]
        if em not in result:
            result = f"{result} {em}".strip()

    final_emojis = emojis.extract_emoji_clusters(result)
    return result, len(final_emojis)


# =============================================================================
# Etapa 4 — Reescrita via LLM (1 chamada JSON estrito + validação + fallback)
# =============================================================================


def _has_mid_word_emoji(text: str) -> bool:
    segs = emojis.split_text_and_emojis(text)
    for i, (seg, is_e) in enumerate(segs):
        if not is_e:
            continue
        prev_txt = segs[i - 1][0] if i > 0 else ""
        next_txt = segs[i + 1][0] if i + 1 < len(segs) else ""
        if prev_txt and prev_txt[-1].isalnum() and next_txt and next_txt[0].isalnum():
            return True
    return False


def _extract_json_block(raw: str) -> dict | None:
    s = (raw or "").strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s)
        s = re.sub(r"\s*```$", "", s)
    start = s.find("{")
    end = s.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        parsed = json.loads(s[start : end + 1])
        return parsed if isinstance(parsed, dict) else None
    except Exception as exc:
        logger.debug("JSON inválido retornado pelo LLM de texto: %s", exc)
        return None


def _validate_rewrite(original: str, rewritten: str) -> bool:
    orig = " ".join((original or "").split())
    rew = " ".join((rewritten or "").split())
    if not rew or _has_mid_word_emoji(rew):
        return False
    # Preserva todos os números do gancho original
    for num in _NUM_RE.findall(orig):
        if num not in rew:
            return False
    # Controle de tamanho ±30% (com folga mínima de 8 chars para frases curtas)
    o_len = max(1, len(orig))
    r_len = len(rew)
    lo = min(o_len - 8, int(round(o_len * 0.70)))
    hi = max(o_len + 8, int(round(o_len * 1.30)))
    if not (max(2, lo) <= r_len <= hi):
        return False
    # Regra de emojis: sem emoji original -> 0..3 permitidos; com emoji original -> próximo
    o_em = len(emojis.extract_emoji_clusters(orig))
    r_em = len(emojis.extract_emoji_clusters(rew))
    if o_em == 0 and r_em > 3:
        return False
    if o_em > 0 and abs(r_em - o_em) > 2:
        return False
    return True


def _default_llm_call(prompt: str, *, profile=None, timeout: float = 25.0) -> str:
    """Roteia reescrita de tracks pelo catálogo unificado (`gemini_helper`) ou provedor por env."""
    env_url = os.environ.get("EDITOR_REELS_TEXT_LLM_URL", "").strip()
    if env_url:
        import urllib.request

        payload = json.dumps({"prompt": prompt}).encode("utf-8")
        req = urllib.request.Request(env_url, data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=float(timeout)) as resp:
            return resp.read().decode("utf-8", errors="ignore")

    import gemini_helper

    return gemini_helper.call_for_task(prompt, task="copy_rewrite", profile=profile)


def rewrite_tracks_llm(
    tracks: Sequence[TextTrack],
    *,
    provider_fn: Callable[[str], str] | None = None,
    profile=None,
    timeout: float = 25.0,
    seed: int = 0,
) -> list[TextTrack]:
    """Reescreve todos os tracks de um vídeo em 1 chamada JSON estrito com fallback determinístico automático."""
    if not tracks:
        return []

    in_payload = {
        "tracks": [
            {
                "track_id": int(tr.track_id),
                "original": tr.primary_text(),
                "emoji_count": len(emojis.extract_emoji_clusters(tr.primary_text())),
            }
            for tr in tracks
        ]
    }
    prompt = (
        "Reescreva os ganchos/legendas de vídeo em PT-BR mantendo EXATAMENTE o mesmo significado, "
        "números, nomes e promessa, com variação de tamanho de no máximo ±30%.\n"
        "Regras obrigatórias:\n"
        "- Nunca use leetspeak ou números substituindo letras.\n"
        "- Nunca insira emoji no meio de uma palavra.\n"
        "- Se o original não tiver emoji, adicione de 1 a 3 emojis limpos; se tiver, mantenha contagem próxima.\n"
        "- Traduza para PT-BR natural caso o original esteja em outro idioma.\n"
        "- Retorne APENAS JSON estrito no formato:\n"
        '{"tracks": [{"track_id": 1, "original": "...", "rewritten": "...", "emoji_count": 1}]}\n\n'
        f"Entrada:\n{json.dumps(in_payload, ensure_ascii=False)}"
    )

    parsed_map: dict[int, dict] = {}
    try:
        raw = provider_fn(prompt) if provider_fn is not None else _default_llm_call(prompt, profile=profile, timeout=timeout)
        parsed = _extract_json_block(raw)
        if parsed and isinstance(parsed.get("tracks"), list):
            for entry in parsed["tracks"]:
                if isinstance(entry, dict) and entry.get("track_id") is not None:
                    parsed_map[int(entry["track_id"])] = entry
    except Exception as exc:
        logger.warning("Reescrita LLM indisponível/falhou (%s); ativando fallback determinístico.", exc)

    for idx, tr in enumerate(tracks):
        orig = tr.primary_text()
        entry = parsed_map.get(int(tr.track_id))
        rew = str(entry.get("rewritten", "")).strip() if entry else ""
        if rew and _validate_rewrite(orig, rew):
            tr.rewritten = rew
            tr.emoji_count = len(emojis.extract_emoji_clusters(rew))
            tr.fallback_style = False
        else:
            fb_txt, fb_em = deterministic_fallback_rewrite(orig, seed=seed + idx + int(tr.track_id))
            tr.rewritten = fb_txt or orig
            tr.emoji_count = fb_em
            tr.fallback_style = (tr.rewritten == orig)
    return list(tracks)
