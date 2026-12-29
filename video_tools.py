"""Motor de Separador de Cena (vídeos de 2 tempos) e Trocar Vídeo em lote.

- Separador de Cena: detecta o corte automático via `core.detect_cut` e exporta
  a 2ª cena (e opcionalmente a 1ª cena) com precisão de frame e limpeza de metadados.
- Trocar Vídeo: substitui a 1ª cena (antes do corte) ou a 2ª cena (depois do corte)
  de um Reel de referência por um vídeo da modelo, ajustando proporção 9:16,
  preservando o áudio do Reel original e aplicando legenda opcional.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
VIDEO_EXTS = (".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi")


@dataclass
class SceneSplitItem:
    video_path: str
    cut: float = 0.0
    duration: float = 0.0
    caption: str = ""
    caption_font_size: int = 54
    caption_pos_y: float = 0.25
    caption_style: str = "outline"
    caption_color: tuple[int, int, int] = (255, 255, 255)
    remove_original_text: bool = True
    detected_text_boxes: list[tuple[int, int, int, int]] = field(default_factory=list)
    ref_width: int = 1080
    ref_height: int = 1920
    status: str = "Pendente"  # Pendente | Pronto | Erro
    out_second_path: str = ""
    out_first_path: str = ""
    error: str = ""


@dataclass
class SwapVideoItem:
    ref_reel: str
    model_video: str
    cut: float = 0.0
    replace_part: str = "first"       # "first" (1ª cena) | "second" (2ª cena)
    fit: str = "cover"                # "cover" | "contain"
    keep_ref_audio: bool = True
    duration_mode: str = "match_ref"  # "match_ref" | "model_full"
    caption: str = ""
    caption_font_size: int = 54
    caption_pos_y: float = 0.25
    caption_style: str = "outline"    # "outline" | "shadow" | "box"
    caption_color: tuple[int, int, int] = (255, 255, 255)
    remove_original_text: bool = True
    detected_text_boxes: list[tuple[int, int, int, int]] = field(default_factory=list)
    ref_width: int = 1080
    ref_height: int = 1920
    status: str = "Pendente"
    out_path: str = ""
    error: str = ""


def list_videos_in_dir(folder: str | Path) -> list[str]:
    p = Path(folder)
    if not p.exists() or not p.is_dir():
        return []
    return sorted(
        str(f) for f in p.rglob("*")
        if f.is_file() and f.suffix.lower() in VIDEO_EXTS
    )


def _ensure_ffmpeg() -> tuple[str, list[str]]:
    import core

    if not (shutil.which(core.FFMPEG) or Path(core.FFMPEG).is_file()):
        raise RuntimeError("ffmpeg não encontrado no PATH. Instale o ffmpeg.")
    return core.FFMPEG, core.encode_args(clean=True)


def detect_scene_cut(video_path: str | Path) -> tuple[float, object]:
    """Retorna (cut_seconds, VideoInfo) para um vídeo de 2 tempos."""
    import core

    p = Path(video_path)
    if not p.exists():
        raise FileNotFoundError(f"Vídeo não encontrado: {p}")
    info = core.probe(p)
    cut = core.detect_cut(p, info=info)
    return float(cut), info


def detect_video_text(video_path: str | Path, sample_time: float = 0.5) -> dict:
    """Identifica texto original no vídeo via OCR (sem recortar pixels) e retorna texto, caixas e estilo estimado."""
    import core

    p = Path(video_path)
    if not p.exists():
        raise FileNotFoundError(f"Vídeo não encontrado: {p}")
    info = core.probe(p)
    dur = max(0.1, float(info.duration or 1.0))
    t = max(0.0, min(float(sample_time), max(0.0, dur - 0.05)))
    frame = core.read_frame(p, t)
    if frame is None:
        return {
            "text": "",
            "boxes": [],
            "pos_y": 0.25,
            "font_size": 54,
            "color": (255, 255, 255),
            "width": int(info.width),
            "height": int(info.height),
        }

    h, w = frame.shape[:2]
    boxes = core.auto_text_boxes(frame)
    ts = core.TextSettings(mode="copy", boxes=list(boxes), rewrite=True)
    phrase, layouts = core.read_phrase(frame, ts)
    clean_boxes = core.drop_wordless_boxes(boxes, layouts) if layouts else boxes

    pos_y = 0.25
    font_size = 54
    color = (255, 255, 255)
    if layouts:
        first_lay = layouts[0]
        top_px = float(first_lay.get("top", h * 0.25))
        pos_y = round(max(0.05, min(0.90, top_px / max(1, h))), 3)
        font_size = max(20, min(110, int(round(float(first_lay.get("size", 54))))))
        raw_col = first_lay.get("color")
        if raw_col and len(raw_col) >= 3:
            color = (int(raw_col[0]), int(raw_col[1]), int(raw_col[2]))
    elif clean_boxes:
        y0 = min(int(b[1]) for b in clean_boxes if len(b) >= 4)
        pos_y = round(max(0.05, min(0.90, y0 / max(1, h))), 3)

    norm_boxes = [
        (int(b[0]), int(b[1]), int(b[2]), int(b[3]))
        for b in clean_boxes
        if len(b) >= 4 and int(b[2]) > int(b[0]) + 4 and int(b[3]) > int(b[1]) + 4
    ]
    return {
        "text": (phrase or "").strip(),
        "boxes": norm_boxes,
        "pos_y": pos_y,
        "font_size": font_size,
        "color": color,
        "width": int(w),
        "height": int(h),
    }


def build_delogo_chain_for_boxes(
    boxes: list[tuple[int, int, int, int]] | None,
    width: int,
    height: int,
    *,
    margin: int = 2,
) -> str:
    """Constrói cadeia `delogo` segura com margem de 2px e guardrail text_heavy (>35%); retorna '' se vazio."""
    if not boxes:
        return ""
    w_lim = max(16, int(width))
    h_lim = max(16, int(height))
    total_area = float(w_lim * h_lim)
    covered = 0.0
    parts: list[str] = []
    for box in boxes:
        if len(box) < 4:
            continue
        x0 = max(1, int(box[0]) - margin)
        y0 = max(1, int(box[1]) - margin)
        x1 = min(w_lim - 2, int(box[2]) + margin)
        y1 = min(h_lim - 2, int(box[3]) + margin)
        bw = x1 - x0
        bh = y1 - y0
        if bw < 6 or bh < 6:
            continue
        covered += float(bw * bh)
        parts.append(f"delogo=x={x0}:y={y0}:w={bw}:h={bh}")
    if not parts or (covered / max(1.0, total_area)) > 0.35:
        return ""
    return ",".join(parts)


def build_fit_filter(width: int, height: int, fps: float, fit: str = "cover") -> str:
    """Filtro ffmpeg para ajustar qualquer vídeo de entrada ao quadro destino (ex.: 1080x1920)."""
    w = max(16, int(width) - (int(width) % 2))
    h = max(16, int(height) - (int(height) % 2))
    fps_val = max(1.0, float(fps or 30.0))
    if fit == "contain":
        scale_part = (
            f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black"
        )
    else:
        scale_part = (
            f"scale={w}:{h}:force_original_aspect_ratio=increase,"
            f"crop={w}:{h}"
        )
    return f"{scale_part},fps={fps_val:.3f},setsar=1,format=yuv420p"


def build_extract_scene_cmd(
    video_path: str | Path,
    start: float,
    end: float | None,
    out_path: str | Path,
    *,
    keep_audio: bool = True,
    clean: bool = True,
    ffmpeg_bin: str | None = None,
    encode_args: list[str] | None = None,
    width: int | None = None,
    height: int | None = None,
    fps: float | None = None,
    overlay_png: str | Path | None = None,
    remove_boxes: list[tuple[int, int, int, int]] | None = None,
    anti_copy_plan=None,
    anti_copy_overlay_png: str | Path | None = None,
    anti_copy_cfg=None,
) -> list[str]:
    """Monta comando ffmpeg com corte preciso de frame (re-encode limpo, remoção/texto editável e Anti-Cópia em passe único)."""
    if ffmpeg_bin is None or encode_args is None:
        import core

        ffmpeg_bin = ffmpeg_bin or core.FFMPEG
        encode_args = encode_args if encode_args is not None else core.encode_args(clean=clean)

    st = max(0.0, float(start))
    inputs = ["-ss", f"{st:.4f}", "-i", str(video_path)]
    dur_args: list[str] = []
    if end is not None and float(end) > st + 0.05:
        dur_args = ["-t", f"{float(end) - st:.4f}"]

    w = int(width or 1080)
    h = int(height or 1920)
    fps_val = float(fps or 30.0)
    delogo_chain = build_delogo_chain_for_boxes(remove_boxes, w, h)

    if anti_copy_plan is None:
        if not delogo_chain and overlay_png is None:
            cmd = [ffmpeg_bin, "-y", "-v", "error", *inputs, *dur_args, "-map", "0:v:0"]
            if keep_audio:
                cmd += ["-map", "0:a:0?", "-c:a", "aac", "-b:a", "192k"]
            else:
                cmd += ["-an"]
            cmd += [*encode_args, str(out_path)]
            return cmd

        fc_parts: list[str] = []
        v_cur = "[0:v]"
        if delogo_chain:
            fc_parts.append(f"{v_cur}{delogo_chain}[v_delogo]")
            v_cur = "[v_delogo]"
        if overlay_png is not None:
            inputs += ["-loop", "1", "-i", str(overlay_png)]
            fc_parts.append(f"{v_cur}[1:v]overlay=0:0:shortest=1:format=auto,fps={fps_val:.3f},setsar=1,format=yuv420p[v_out]")
        else:
            fc_parts.append(f"{v_cur}fps={fps_val:.3f},setsar=1,format=yuv420p[v_out]")

        cmd = [ffmpeg_bin, "-y", "-v", "error", *inputs, *dur_args, "-filter_complex", ";".join(fc_parts), "-map", "[v_out]", "-r", f"{fps_val:.3f}"]
        if keep_audio:
            cmd += ["-map", "0:a:0?", "-c:a", "aac", "-b:a", "192k"]
        else:
            cmd += ["-an"]
        cmd += [*encode_args, str(out_path)]
        return cmd

    import anti_copy

    pre_parts: list[str] = []
    v_in_ac = "[0:v]"
    next_idx = 1
    if delogo_chain:
        pre_parts.append(f"{v_in_ac}{delogo_chain}[v_delogo]")
        v_in_ac = "[v_delogo]"
    if overlay_png is not None:
        inputs += ["-loop", "1", "-i", str(overlay_png)]
        pre_parts.append(f"{v_in_ac}[{next_idx}:v]overlay=0:0:shortest=1:format=auto[v_cap]")
        v_in_ac = "[v_cap]"
        next_idx += 1

    ov_idx: int | None = None
    if anti_copy_overlay_png is not None:
        inputs += ["-loop", "1", "-i", str(anti_copy_overlay_png)]
        ov_idx = next_idx

    use_audio = bool(keep_audio and anti_copy_plan.has_audio)
    ac_parts, v_out, a_out = anti_copy.append_anti_copy_filters(
        v_in_ac,
        "[0:a]" if use_audio else None,
        anti_copy_plan,
        width=w,
        height=h,
        fps=fps_val,
        overlay_input_idx=ov_idx,
        cfg=anti_copy_cfg,
        prefix="ac",
    )

    cmd = [
        ffmpeg_bin, "-y", "-v", "error",
        *inputs,
        "-filter_complex", ";".join(pre_parts + ac_parts),
        "-map", v_out,
        "-r", f"{fps_val:.3f}",
    ]
    if a_out is not None:
        cmd += ["-map", a_out, "-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-an"]
    if dur_args:
        cmd += dur_args
    cmd += list(encode_args)
    if clean or (anti_copy_cfg is not None and getattr(anti_copy_cfg, "clean_metadata", True)):
        cmd = anti_copy.ensure_clean_metadata_flags(cmd)
    cmd.append(str(out_path))
    return cmd


def split_second_scene(
    video_path: str | Path,
    out_dir: str | Path,
    *,
    cut: float | None = None,
    export_first: bool = False,
    keep_audio: bool = True,
    clean: bool = True,
    caption: str = "",
    caption_font_size: int = 54,
    caption_pos_y: float = 0.25,
    caption_style: str = "outline",
    caption_color: tuple[int, int, int] = (255, 255, 255),
    remove_boxes: list[tuple[int, int, int, int]] | None = None,
    anti_copy_cfg=None,
    cancel_cb: Callable[[], bool] | None = None,
) -> tuple[Path, Path | None, float]:
    """Separa e exporta a 2ª cena (e opcionalmente a 1ª cena) de um vídeo de 2 tempos.

    Suporta remoção de texto original (`remove_boxes`), reescrita de legenda editável (`caption`)
    e filtros Anti-Cópia em passe único.
    Retorna `(caminho_cena2, caminho_cena1_ou_None, cut_usado)`.
    """
    import core

    src = Path(video_path)
    if not src.exists():
        raise FileNotFoundError(f"Vídeo não encontrado: {src}")

    if cancel_cb and cancel_cb():
        raise core.Cancelled()

    info = core.probe(src)
    dur = float(info.duration or 0.0)
    cut_val = float(cut) if (cut is not None and cut > 0.0) else float(core.detect_cut(src, info=info))

    if dur <= 0.2:
        raise RuntimeError(f"Duração inválida para {src.name}.")
    if cut_val >= dur - 0.15:
        raise RuntimeError(
            f"Vídeo {src.name} não possui 2ª cena detectável (corte em {cut_val:.2f}s / duração {dur:.2f}s)."
        )
    cut_val = max(0.1, min(cut_val, dur - 0.15))
    fps_safe = core.sanitize_fps(info.fps) if hasattr(core, "sanitize_fps") else float(info.fps or 30.0)

    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    out_second = out_root / f"{src.stem}_cena2.mp4"
    out_first: Path | None = (out_root / f"{src.stem}_cena1.mp4") if export_first else None

    use_ac = bool(anti_copy_cfg is not None and getattr(anti_copy_cfg, "enabled", False))
    clean_eff = bool(clean or (use_ac and getattr(anti_copy_cfg, "clean_metadata", True)))
    enc_args = core.encode_args(clean=clean_eff)

    cap_tmp_dir: Path | None = None
    cap_overlay_png: Path | None = None
    if (caption or "").strip():
        import cv2

        ts = core.TextSettings(
            mode="write",
            text=caption.strip(),
            font_size=max(16, int(caption_font_size or 54)),
            pos_y=max(0.05, min(0.95, float(caption_pos_y or 0.25))),
            style=str(caption_style or "outline"),
            color=tuple(caption_color or (255, 255, 255))[:3],
        )
        layer = core.render_text_layer(info.width, info.height, ts)
        if layer is not None:
            cap_tmp_dir = Path(tempfile.mkdtemp(prefix="split_cap_"))
            cap_overlay_png = cap_tmp_dir / "caption.png"
            cv2.imwrite(str(cap_overlay_png), layer)

    def _render_slice(st: float, en: float | None, dst_p: Path, label: str) -> None:
        if not use_ac:
            cmd = build_extract_scene_cmd(
                src,
                start=st,
                end=en,
                out_path=dst_p,
                keep_audio=keep_audio,
                clean=clean_eff,
                ffmpeg_bin=core.FFMPEG,
                encode_args=enc_args,
                width=info.width,
                height=info.height,
                fps=fps_safe,
                overlay_png=cap_overlay_png,
                remove_boxes=remove_boxes,
            )
            res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
            if res.returncode != 0 and hasattr(core, "is_hw_encoder") and core.is_hw_encoder(enc_args):
                cmd_sw = build_extract_scene_cmd(
                    src,
                    start=st,
                    end=en,
                    out_path=dst_p,
                    keep_audio=keep_audio,
                    clean=clean_eff,
                    ffmpeg_bin=core.FFMPEG,
                    encode_args=core.sw_encode_args(clean=clean_eff),
                    width=info.width,
                    height=info.height,
                    fps=fps_safe,
                    overlay_png=cap_overlay_png,
                    remove_boxes=remove_boxes,
                )
                res = subprocess.run(cmd_sw, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
            if res.returncode != 0:
                raise RuntimeError(res.stderr.strip() or f"Erro ao extrair {label} de {src.name}")
            if clean_eff:
                core.exiftool_clean(dst_p)
            return

        import anti_copy

        slice_dur = max(0.2, (float(en) - st) if en is not None else (dur - st))
        ac_eff = anti_copy.AntiCopyConfig.from_dict(anti_copy_cfg.to_dict())
        ac_eff.enabled = True
        ac_eff.has_sensitive_text = bool(anti_copy_cfg.has_sensitive_text) or bool((caption or "").strip())
        ac_eff.seed = anti_copy_cfg.seed

        tmp_dir = Path(tempfile.mkdtemp(prefix="split_ac_"))
        tmp_out = dst_p.parent / f"{dst_p.stem}.split_ac_tmp{dst_p.suffix or '.mp4'}"
        try:
            plan = anti_copy.build_anti_copy_plan(
                slice_dur,
                has_audio=bool(keep_audio and info.has_audio),
                silences=[],
                cfg=ac_eff,
                attempt=1,
            )
            ac_ov: Path | None = None
            if ac_eff.light_overlay:
                ac_ov = anti_copy.build_overlay_png(
                    tmp_dir / "ac_ov.png",
                    info.width,
                    info.height,
                    text=ac_eff.overlay_text,
                    opacity=plan.overlay_opacity,
                    seed=plan.overlay_seed,
                )

            def _run_slice(cur_enc: list[str]):
                c_s = build_extract_scene_cmd(
                    src,
                    start=st,
                    end=en,
                    out_path=tmp_out,
                    keep_audio=keep_audio,
                    clean=clean_eff,
                    ffmpeg_bin=core.FFMPEG,
                    encode_args=cur_enc,
                    width=info.width,
                    height=info.height,
                    fps=fps_safe,
                    overlay_png=cap_overlay_png,
                    remove_boxes=remove_boxes,
                    anti_copy_plan=plan,
                    anti_copy_overlay_png=ac_ov,
                    anti_copy_cfg=ac_eff,
                )
                return subprocess.run(c_s, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)

            res = _run_slice(enc_args)
            if res.returncode != 0 and hasattr(core, "is_hw_encoder") and core.is_hw_encoder(enc_args):
                res = _run_slice(core.sw_encode_args(clean=clean_eff))
            if res.returncode != 0 or not tmp_out.exists():
                raise RuntimeError(res.stderr.strip() or f"Erro ao extrair {label} com Anti-Cópia de {src.name}")
            if clean_eff:
                core.exiftool_clean(tmp_out)
            os.replace(tmp_out, dst_p)
        finally:
            if tmp_out.exists():
                try:
                    tmp_out.unlink()
                except OSError:
                    pass
            shutil.rmtree(tmp_dir, ignore_errors=True)

    try:
        _render_slice(cut_val, None, out_second, "2ª cena")

        if out_first is not None:
            if cancel_cb and cancel_cb():
                raise core.Cancelled()
            _render_slice(0.0, cut_val, out_first, "1ª cena")
    finally:
        if cap_tmp_dir is not None:
            shutil.rmtree(cap_tmp_dir, ignore_errors=True)

    return out_second, out_first, cut_val


def split_scenes_batch(
    items: list[SceneSplitItem],
    out_dir: str | Path,
    *,
    export_first: bool = False,
    keep_audio: bool = True,
    clean: bool = True,
    anti_copy_cfg=None,
    progress_cb: Callable[[float], None] | None = None,
    cancel_cb: Callable[[], bool] | None = None,
) -> dict:
    """Processa uma lista de vídeos separando a 2ª cena de cada um em lote."""
    total = len(items)
    ok = 0
    failed = 0
    outputs: list[str] = []

    for idx, item in enumerate(items):
        if cancel_cb and cancel_cb():
            break
        try:
            rem_boxes = (
                list(getattr(item, "detected_text_boxes", []) or [])
                if getattr(item, "remove_original_text", True)
                else None
            )
            p2, p1, used_cut = split_second_scene(
                item.video_path,
                out_dir,
                cut=item.cut if item.cut > 0 else None,
                export_first=export_first,
                keep_audio=keep_audio,
                clean=clean,
                caption=str(getattr(item, "caption", "") or ""),
                caption_font_size=int(getattr(item, "caption_font_size", 54) or 54),
                caption_pos_y=float(getattr(item, "caption_pos_y", 0.25) or 0.25),
                caption_style=str(getattr(item, "caption_style", "outline") or "outline"),
                caption_color=tuple(getattr(item, "caption_color", (255, 255, 255)) or (255, 255, 255))[:3],
                remove_boxes=rem_boxes,
                anti_copy_cfg=anti_copy_cfg,
                cancel_cb=cancel_cb,
            )
            item.cut = used_cut
            item.out_second_path = str(p2)
            item.out_first_path = str(p1) if p1 else ""
            item.status = "Pronto"
            item.error = ""
            outputs.append(str(p2))
            if p1:
                outputs.append(str(p1))
            ok += 1
        except Exception as exc:
            item.status = "Erro"
            item.error = str(exc)
            failed += 1
        if progress_cb and total > 0:
            progress_cb((idx + 1) / total)

    return {"total": total, "ok": ok, "failed": failed, "outputs": outputs}


def build_swap_video_cmd(
    ref_reel: str | Path,
    model_video: str | Path,
    out_path: str | Path,
    *,
    width: int,
    height: int,
    fps: float,
    ref_duration: float,
    model_duration: float,
    cut: float,
    replace_part: str = "first",
    fit: str = "cover",
    keep_ref_audio: bool = True,
    ref_has_audio: bool = True,
    duration_mode: str = "match_ref",
    overlay_png: str | Path | None = None,
    remove_boxes: list[tuple[int, int, int, int]] | None = None,
    clean: bool = True,
    ffmpeg_bin: str | None = None,
    encode_args: list[str] | None = None,
    anti_copy_plan=None,
    anti_copy_overlay_png: str | Path | None = None,
    anti_copy_cfg=None,
) -> list[str]:
    """Constrói o comando `ffmpeg` completo para o modo Trocar Vídeo (1ª ou 2ª cena), com suporte a Anti-Cópia em passe único."""
    if ffmpeg_bin is None or encode_args is None:
        import core

        ffmpeg_bin = ffmpeg_bin or core.FFMPEG
        encode_args = encode_args if encode_args is not None else core.encode_args(clean=clean)

    part = replace_part if replace_part in ("first", "second") else "first"
    dur_ref = max(0.5, float(ref_duration or 5.0))
    cut_val = max(0.2, min(float(cut), max(0.25, dur_ref - 0.15)))
    full_ref = cut_val >= dur_ref - 0.16

    fit_f = build_fit_filter(width, height, fps, fit=fit)
    delogo_chain = build_delogo_chain_for_boxes(remove_boxes, width, height)
    ref_norm = (
        f"scale={width}:{height},{delogo_chain},fps={fps:.3f},setsar=1,format=yuv420p"
        if delogo_chain
        else f"scale={width}:{height},fps={fps:.3f},setsar=1,format=yuv420p"
    )

    # Decide se precisa fazer loop no vídeo da modelo para cobrir o trecho substituído
    if part == "first":
        target_model_dur = dur_ref if full_ref else cut_val
    else:
        rem = max(0.2, dur_ref - cut_val)
        target_model_dur = rem if duration_mode == "match_ref" else max(0.2, float(model_duration or rem))

    needs_loop = bool(model_duration > 0 and model_duration < target_model_dur - 0.05)

    inputs: list[str] = ["-i", str(ref_reel)]
    if needs_loop:
        inputs += ["-stream_loop", "-1"]
    inputs += ["-i", str(model_video)]
    next_idx = 2

    if part == "first":
        if full_ref:
            fc = f"[1:v]trim=duration={target_model_dur:.4f},setpts=PTS-STARTPTS,{fit_f}[base]"
        else:
            fc = (
                f"[1:v]trim=duration={target_model_dur:.4f},setpts=PTS-STARTPTS,{fit_f}[v_new];"
                f"[0:v]trim=start={cut_val:.4f},setpts=PTS-STARTPTS,{ref_norm}[v_keep];"
                f"[v_new][v_keep]concat=n=2:v=1:a=0[base]"
            )
        final_dur = dur_ref
    else:
        fc = (
            f"[0:v]trim=start=0:end={cut_val:.4f},setpts=PTS-STARTPTS,{ref_norm}[v_keep];"
            f"[1:v]trim=duration={target_model_dur:.4f},setpts=PTS-STARTPTS,{fit_f}[v_new];"
            f"[v_keep][v_new]concat=n=2:v=1:a=0[base]"
        )
        final_dur = cut_val + target_model_dur

    if overlay_png is not None:
        inputs += ["-loop", "1", "-i", str(overlay_png)]
        fc += f";[base][{next_idx}:v]overlay=0:0:shortest=1:format=auto,fps={fps:.3f},setsar=1,format=yuv420p[v_pre]"
        next_idx += 1
    else:
        fc += f";[base]fps={fps:.3f},setsar=1,format=yuv420p[v_pre]"

    if anti_copy_plan is None:
        fc = fc.replace("[v_pre]", "[v]")
        cmd = [ffmpeg_bin, "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[v]", "-r", f"{fps:.3f}"]
        if keep_ref_audio and ref_has_audio:
            cmd += ["-map", "0:a:0?", "-c:a", "aac", "-b:a", "192k", "-t", f"{final_dur:.4f}"]
        elif not keep_ref_audio:
            cmd += ["-map", "1:a:0?", "-c:a", "aac", "-b:a", "192k", "-t", f"{final_dur:.4f}"]
        else:
            cmd += ["-an", "-t", f"{final_dur:.4f}"]
        cmd += [*encode_args, str(out_path)]
        return cmd

    import anti_copy

    a_pre_label: str | None = None
    if keep_ref_audio and ref_has_audio and anti_copy_plan.has_audio:
        fc += f";[0:a:0]atrim=duration={final_dur:.4f},asetpts=PTS-STARTPTS[a_pre]"
        a_pre_label = "[a_pre]"
    elif (not keep_ref_audio) and anti_copy_plan.has_audio:
        fc += f";[1:a:0]atrim=duration={final_dur:.4f},asetpts=PTS-STARTPTS[a_pre]"
        a_pre_label = "[a_pre]"

    ov_idx: int | None = None
    if anti_copy_overlay_png is not None:
        inputs += ["-loop", "1", "-i", str(anti_copy_overlay_png)]
        ov_idx = next_idx

    ac_parts, v_out, a_out = anti_copy.append_anti_copy_filters(
        "[v_pre]",
        a_pre_label,
        anti_copy_plan,
        width=width,
        height=height,
        fps=fps,
        overlay_input_idx=ov_idx,
        cfg=anti_copy_cfg,
        prefix="ac",
    )
    fc += ";" + ";".join(ac_parts)

    cmd = [ffmpeg_bin, "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", v_out, "-r", f"{fps:.3f}"]
    if a_out is not None:
        cmd += ["-map", a_out, "-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-an"]
    cmd += list(encode_args)
    if clean or (anti_copy_cfg is not None and getattr(anti_copy_cfg, "clean_metadata", True)):
        cmd = anti_copy.ensure_clean_metadata_flags(cmd)
    cmd.append(str(out_path))
    return cmd


def render_swap_video(
    item: SwapVideoItem,
    out_path: str | Path,
    *,
    clean: bool = True,
    anti_copy_cfg=None,
    progress_cb: Callable[[float], None] | None = None,
    cancel_cb: Callable[[], bool] | None = None,
) -> Path:
    """Renderiza um item do modo Trocar Vídeo (substituindo 1ª ou 2ª cena), com Anti-Cópia em passe único."""
    import core

    ref_p = Path(item.ref_reel)
    mod_p = Path(item.model_video)
    if not ref_p.exists():
        raise FileNotFoundError(f"Reel de referência não encontrado: {ref_p}")
    if not mod_p.exists():
        raise FileNotFoundError(f"Vídeo da modelo não encontrado: {mod_p}")

    if cancel_cb and cancel_cb():
        raise core.Cancelled()

    ref_info = core.probe(ref_p)
    mod_info = core.probe(mod_p)
    cut_val = float(item.cut) if item.cut > 0 else float(core.detect_cut(ref_p, info=ref_info))
    fps_safe = core.sanitize_fps(ref_info.fps) if hasattr(core, "sanitize_fps") else float(ref_info.fps or 30.0)

    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="swap_vid_"))
    try:
        overlay_png: Path | None = None
        if (item.caption or "").strip():
            import cv2

            ts = core.TextSettings(
                mode="write",
                text=item.caption.strip(),
                font_size=max(16, int(getattr(item, "caption_font_size", 54) or 54)),
                pos_y=max(0.05, min(0.95, float(getattr(item, "caption_pos_y", 0.25) or 0.25))),
                style=str(getattr(item, "caption_style", "outline") or "outline"),
                color=tuple(getattr(item, "caption_color", (255, 255, 255)) or (255, 255, 255))[:3],
            )
            layer = core.render_text_layer(ref_info.width, ref_info.height, ts)
            if layer is not None:
                overlay_png = tmp_dir / "caption.png"
                cv2.imwrite(str(overlay_png), layer)

        rem_boxes = (
            list(getattr(item, "detected_text_boxes", []) or [])
            if getattr(item, "remove_original_text", True)
            else None
        )

        if progress_cb:
            progress_cb(0.25)

        use_ac = bool(anti_copy_cfg is not None and getattr(anti_copy_cfg, "enabled", False))
        clean_eff = bool(clean or (use_ac and getattr(anti_copy_cfg, "clean_metadata", True)))
        enc_args = core.encode_args(clean=clean_eff)

        if not use_ac:
            cmd = build_swap_video_cmd(
                ref_p,
                mod_p,
                out_p,
                width=ref_info.width,
                height=ref_info.height,
                fps=fps_safe,
                ref_duration=ref_info.duration,
                model_duration=mod_info.duration,
                cut=cut_val,
                replace_part=item.replace_part,
                fit=item.fit,
                keep_ref_audio=item.keep_ref_audio,
                ref_has_audio=ref_info.has_audio,
                duration_mode=item.duration_mode,
                overlay_png=overlay_png,
                remove_boxes=rem_boxes,
                clean=clean_eff,
                ffmpeg_bin=core.FFMPEG,
                encode_args=enc_args,
            )
            if cancel_cb and cancel_cb():
                raise core.Cancelled()
            res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
            if res.returncode != 0 and hasattr(core, "is_hw_encoder") and core.is_hw_encoder(enc_args):
                cmd_sw = build_swap_video_cmd(
                    ref_p,
                    mod_p,
                    out_p,
                    width=ref_info.width,
                    height=ref_info.height,
                    fps=fps_safe,
                    ref_duration=ref_info.duration,
                    model_duration=mod_info.duration,
                    cut=cut_val,
                    replace_part=item.replace_part,
                    fit=item.fit,
                    keep_ref_audio=item.keep_ref_audio,
                    ref_has_audio=ref_info.has_audio,
                    duration_mode=item.duration_mode,
                    overlay_png=overlay_png,
                    remove_boxes=rem_boxes,
                    clean=clean_eff,
                    ffmpeg_bin=core.FFMPEG,
                    encode_args=core.sw_encode_args(clean=clean_eff),
                )
                res = subprocess.run(cmd_sw, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
            if res.returncode != 0:
                raise RuntimeError(res.stderr.strip() or f"Erro ao renderizar Trocar Vídeo ({ref_p.name})")
            if clean_eff:
                core.exiftool_clean(out_p)
        else:
            import anti_copy

            has_audio_eff = bool(ref_info.has_audio) if item.keep_ref_audio else bool(mod_info.has_audio)
            audio_src = ref_p if item.keep_ref_audio else mod_p
            dur_ref = max(0.5, float(ref_info.duration or 5.0))
            if item.replace_part == "second" and item.duration_mode != "match_ref":
                est_dur = cut_val + max(0.2, float(mod_info.duration or 1.0))
            else:
                est_dur = dur_ref

            ac_eff = anti_copy.AntiCopyConfig.from_dict(anti_copy_cfg.to_dict())
            ac_eff.enabled = True
            ac_eff.has_sensitive_text = bool(anti_copy_cfg.has_sensitive_text) or bool((item.caption or "").strip())
            ac_eff.seed = anti_copy_cfg.seed

            silences: list[tuple[float, float]] = []
            if ac_eff.micro_cuts_silences and has_audio_eff and est_dur >= 2.2:
                silences = anti_copy.detect_silences(
                    audio_src,
                    duration=est_dur,
                    ffmpeg_bin=core.FFMPEG,
                    min_duration=ac_eff.silence_min_duration,
                )

            max_attempts = max(1, int(ac_eff.max_gate_attempts)) if ac_eff.enable_kpi_gate else 1
            best_tmp = out_p.parent / f"{out_p.stem}.swap_ac_best{out_p.suffix or '.mp4'}"
            attempt_tmp = out_p.parent / f"{out_p.stem}.swap_ac_tmp{out_p.suffix or '.mp4'}"
            best_rank: tuple[int, float, float] | None = None
            ffprobe_bin = getattr(core, "FFPROBE", "ffprobe")

            try:
                for attempt in range(1, max_attempts + 1):
                    if cancel_cb and cancel_cb():
                        raise core.Cancelled()
                    plan = anti_copy.build_anti_copy_plan(
                        est_dur,
                        has_audio=has_audio_eff,
                        silences=silences,
                        cfg=ac_eff,
                        attempt=attempt,
                    )
                    ac_ov: Path | None = None
                    if ac_eff.light_overlay:
                        ac_ov = anti_copy.build_overlay_png(
                            tmp_dir / f"ac_ov_{attempt}.png",
                            ref_info.width,
                            ref_info.height,
                            text=ac_eff.overlay_text,
                            opacity=plan.overlay_opacity,
                            seed=plan.overlay_seed,
                        )

                    def _run_swap(cur_enc: list[str]):
                        c_sw = build_swap_video_cmd(
                            ref_p,
                            mod_p,
                            attempt_tmp,
                            width=ref_info.width,
                            height=ref_info.height,
                            fps=fps_safe,
                            ref_duration=ref_info.duration,
                            model_duration=mod_info.duration,
                            cut=cut_val,
                            replace_part=item.replace_part,
                            fit=item.fit,
                            keep_ref_audio=item.keep_ref_audio,
                            ref_has_audio=ref_info.has_audio,
                            duration_mode=item.duration_mode,
                            overlay_png=overlay_png,
                            remove_boxes=rem_boxes,
                            clean=clean_eff,
                            ffmpeg_bin=core.FFMPEG,
                            encode_args=cur_enc,
                            anti_copy_plan=plan,
                            anti_copy_overlay_png=ac_ov,
                            anti_copy_cfg=ac_eff,
                        )
                        return subprocess.run(c_sw, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)

                    res = _run_swap(enc_args)
                    if res.returncode != 0 and hasattr(core, "is_hw_encoder") and core.is_hw_encoder(enc_args):
                        res = _run_swap(core.sw_encode_args(clean=clean_eff))
                    if res.returncode != 0 or not attempt_tmp.exists():
                        raise RuntimeError(res.stderr.strip() or f"Erro ao renderizar Trocar Vídeo com Anti-Cópia ({ref_p.name})")

                    metrics = anti_copy._evaluate_gate_if_possible(
                        ref_p,
                        attempt_tmp,
                        ac_eff,
                        ffmpeg_bin=core.FFMPEG,
                        ffprobe_bin=ffprobe_bin,
                        attempt=attempt,
                    )
                    rank = anti_copy._metrics_rank(metrics)
                    if best_rank is None or rank >= best_rank:
                        best_rank = rank
                        os.replace(attempt_tmp, best_tmp)
                    elif attempt_tmp.exists():
                        try:
                            attempt_tmp.unlink()
                        except OSError:
                            pass

                    if metrics is None or metrics.passed:
                        break

                if clean_eff:
                    core.exiftool_clean(best_tmp)
                os.replace(best_tmp, out_p)
            finally:
                for p_tmp in (attempt_tmp, best_tmp):
                    if p_tmp.exists():
                        try:
                            p_tmp.unlink()
                        except OSError:
                            pass

        if progress_cb:
            progress_cb(1.0)
        item.cut = cut_val
        item.out_path = str(out_p)
        item.status = "Pronto"
        item.error = ""
        return out_p
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
