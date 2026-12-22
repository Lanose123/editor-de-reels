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
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
VIDEO_EXTS = (".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi")


@dataclass
class SceneSplitItem:
    video_path: str
    cut: float = 0.0
    duration: float = 0.0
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
) -> list[str]:
    """Monta comando ffmpeg com corte preciso de frame (re-encode limpo)."""
    if ffmpeg_bin is None or encode_args is None:
        import core

        ffmpeg_bin = ffmpeg_bin or core.FFMPEG
        encode_args = encode_args if encode_args is not None else core.encode_args(clean=clean)

    st = max(0.0, float(start))
    cmd = [ffmpeg_bin, "-y", "-v", "error", "-ss", f"{st:.4f}", "-i", str(video_path)]
    if end is not None and float(end) > st + 0.05:
        cmd += ["-t", f"{float(end) - st:.4f}"]
    cmd += ["-map", "0:v:0"]
    if keep_audio:
        cmd += ["-map", "0:a:0?", "-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-an"]
    cmd += [*encode_args, str(out_path)]
    return cmd


def split_second_scene(
    video_path: str | Path,
    out_dir: str | Path,
    *,
    cut: float | None = None,
    export_first: bool = False,
    keep_audio: bool = True,
    clean: bool = True,
    anti_copy_cfg=None,
    cancel_cb: Callable[[], bool] | None = None,
) -> tuple[Path, Path | None, float]:
    """Separa e exporta a 2ª cena (e opcionalmente a 1ª cena) de um vídeo de 2 tempos.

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

    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    out_second = out_root / f"{src.stem}_cena2.mp4"
    out_first: Path | None = (out_root / f"{src.stem}_cena1.mp4") if export_first else None

    enc_args = core.encode_args(clean=clean)
    cmd2 = build_extract_scene_cmd(
        src,
        start=cut_val,
        end=None,
        out_path=out_second,
        keep_audio=keep_audio,
        clean=clean,
        ffmpeg_bin=core.FFMPEG,
        encode_args=enc_args,
    )
    res2 = subprocess.run(cmd2, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
    if res2.returncode != 0 and hasattr(core, "is_hw_encoder") and core.is_hw_encoder(enc_args):
        cmd2_sw = build_extract_scene_cmd(
            src,
            start=cut_val,
            end=None,
            out_path=out_second,
            keep_audio=keep_audio,
            clean=clean,
            ffmpeg_bin=core.FFMPEG,
            encode_args=core.sw_encode_args(clean=clean),
        )
        res2 = subprocess.run(cmd2_sw, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
    if res2.returncode != 0:
        raise RuntimeError(res2.stderr.strip() or f"Erro ao extrair 2ª cena de {src.name}")
    if clean:
        core.exiftool_clean(out_second)
    if anti_copy_cfg is not None and anti_copy_cfg.enabled:
        import anti_copy

        anti_copy.apply_anti_copy(out_second, cfg=anti_copy_cfg, cancel_cb=cancel_cb)

    if out_first is not None:
        if cancel_cb and cancel_cb():
            raise core.Cancelled()
        cmd1 = build_extract_scene_cmd(
            src,
            start=0.0,
            end=cut_val,
            out_path=out_first,
            keep_audio=keep_audio,
            clean=clean,
            ffmpeg_bin=core.FFMPEG,
            encode_args=enc_args,
        )
        res1 = subprocess.run(cmd1, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
        if res1.returncode != 0 and hasattr(core, "is_hw_encoder") and core.is_hw_encoder(enc_args):
            cmd1_sw = build_extract_scene_cmd(
                src,
                start=0.0,
                end=cut_val,
                out_path=out_first,
                keep_audio=keep_audio,
                clean=clean,
                ffmpeg_bin=core.FFMPEG,
                encode_args=core.sw_encode_args(clean=clean),
            )
            res1 = subprocess.run(cmd1_sw, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
        if res1.returncode != 0:
            raise RuntimeError(res1.stderr.strip() or f"Erro ao extrair 1ª cena de {src.name}")
        if clean:
            core.exiftool_clean(out_first)
        if anti_copy_cfg is not None and anti_copy_cfg.enabled:
            import anti_copy

            anti_copy.apply_anti_copy(out_first, cfg=anti_copy_cfg, cancel_cb=cancel_cb)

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
            p2, p1, used_cut = split_second_scene(
                item.video_path,
                out_dir,
                cut=item.cut if item.cut > 0 else None,
                export_first=export_first,
                keep_audio=keep_audio,
                clean=clean,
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
    clean: bool = True,
    ffmpeg_bin: str | None = None,
    encode_args: list[str] | None = None,
) -> list[str]:
    """Constrói o comando `ffmpeg` completo para o modo Trocar Vídeo (1ª ou 2ª cena)."""
    if ffmpeg_bin is None or encode_args is None:
        import core

        ffmpeg_bin = ffmpeg_bin or core.FFMPEG
        encode_args = encode_args if encode_args is not None else core.encode_args(clean=clean)

    part = replace_part if replace_part in ("first", "second") else "first"
    dur_ref = max(0.5, float(ref_duration or 5.0))
    cut_val = max(0.2, min(float(cut), max(0.25, dur_ref - 0.15)))
    full_ref = cut_val >= dur_ref - 0.16

    fit_f = build_fit_filter(width, height, fps, fit=fit)
    ref_norm = f"scale={width}:{height},fps={fps:.3f},setsar=1,format=yuv420p"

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
        fc += f";[base][2:v]overlay=0:0:shortest=1:format=auto,fps={fps:.3f},setsar=1,format=yuv420p[v]"
    else:
        fc += f";[base]fps={fps:.3f},setsar=1,format=yuv420p[v]"

    cmd = [ffmpeg_bin, "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[v]", "-r", f"{fps:.3f}"]
    if keep_ref_audio and ref_has_audio:
        cmd += ["-map", "0:a:0?", "-c:a", "aac", "-b:a", "192k", "-t", f"{final_dur:.4f}"]
    elif not keep_ref_audio:
        cmd += ["-map", "1:a:0?", "-c:a", "aac", "-b:a", "192k", "-t", f"{final_dur:.4f}"]
    else:
        cmd += ["-an", "-t", f"{final_dur:.4f}"]
    cmd += [*encode_args, str(out_path)]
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
    """Renderiza um item do modo Trocar Vídeo (substituindo 1ª ou 2ª cena)."""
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

            ts = core.TextSettings(mode="write", text=item.caption.strip())
            layer = core.render_text_layer(ref_info.width, ref_info.height, ts)
            if layer is not None:
                overlay_png = tmp_dir / "caption.png"
                cv2.imwrite(str(overlay_png), layer)

        if progress_cb:
            progress_cb(0.25)

        enc_args = core.encode_args(clean=clean)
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
            clean=clean,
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
                clean=clean,
                ffmpeg_bin=core.FFMPEG,
                encode_args=core.sw_encode_args(clean=clean),
            )
            res = subprocess.run(cmd_sw, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or f"Erro ao renderizar Trocar Vídeo ({ref_p.name})")
        if clean:
            core.exiftool_clean(out_p)
        if anti_copy_cfg is not None and anti_copy_cfg.enabled:
            import anti_copy

            anti_copy.apply_anti_copy(out_p, cfg=anti_copy_cfg, cancel_cb=cancel_cb)
        if progress_cb:
            progress_cb(1.0)
        item.cut = cut_val
        item.out_path = str(out_p)
        item.status = "Pronto"
        item.error = ""
        return out_p
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
