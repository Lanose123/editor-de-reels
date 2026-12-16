"""Projeto de edição do Editor de Reels (.reelsproj).

Um projeto guarda, para cada Reels, tudo o que foi decidido na edição: qual foto nova
entra, até onde vai a foto (corte), as caixas da frase, a frase revisada, os emojis
originais recortados (desenho do iPhone) e o estilo. Ao abrir o projeto no app, os vídeos
e as fotos voltam exatamente como foram editados.

Formato: JSON (UTF-8) com caminhos RELATIVOS à pasta do arquivo .reelsproj, para que o
mesmo projeto funcione em qualquer computador depois de um `git pull`.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, fields
from pathlib import Path
from typing import Callable

import core

FORMATO = "editor-de-reels/projeto"
VERSAO = 1
EXTENSAO = ".reelsproj"

_TEXT_FIELDS = {f.name for f in fields(core.TextSettings)}

_BLOCKED_EMOJIS = ("🐍", "🐸", "👌🏻", "🐣")
_LEET_WORD_MAP = {
    "b10": "bio",
    "su4": "sua",
    "va1": "vai",
    "b0c@": "boca",
    "tam@nh": "tamanho",
    "cmsinh@": "camisinha",
    "p4l_": "isso",
    "p_4l": "isso",
    "g0z0l": "gozou",
    "trnz": "transa",
    "gzd": "gostosa",
    "gstz": "gostosa",
    "menin0": "menino",
    "minh4": "minha",
    "tom4ndo": "tomando",
}
_LEET_INLINE_RE = re.compile(r"\b[a-zA-ZçÇãõáéíóúâêô]+[0-9@_][a-zA-Z0-9@_çÇãõáéíóúâêô]*\b")


def has_leetspeak_or_spam(text: str) -> bool:
    if not text:
        return False
    if any(em in text for em in _BLOCKED_EMOJIS):
        return True
    low = text.lower()
    if any(k in low for k in _LEET_WORD_MAP):
        return True
    return bool(_LEET_INLINE_RE.search(text))


def sanitize_hook_phrase(text: str) -> str:
    """Remove leetspeak e emojis de gatilho preservando quebras de linha e pontuação."""
    if not text:
        return ""
    out = text
    for em in _BLOCKED_EMOJIS:
        out = out.replace(em, "")
    for bad, clean in _LEET_WORD_MAP.items():
        out = re.sub(re.escape(bad), clean, out, flags=re.IGNORECASE)
    lines = [re.sub(r"[ \t]{2,}", " ", ln).strip() for ln in out.splitlines()]
    return "\n".join(ln for ln in lines if ln).strip()


def _rel(path: str, base: Path) -> str:
    if not path:
        return ""
    try:
        return Path(os.path.relpath(Path(path).resolve(), base.resolve())).as_posix()
    except ValueError:  # outro disco no Windows
        return Path(path).as_posix()


def _abs(path: str, base: Path) -> str:
    if not path:
        return ""
    p = Path(path)
    return str(p if p.is_absolute() else (base / p).resolve())


def job_to_dict(job: core.Job, base: Path, extra: dict | None = None) -> dict:
    t = asdict(job.text)
    t["boxes"] = [list(map(int, b)) for b in job.text.boxes]
    t["layouts"] = [{k: v for k, v in lay.items() if not k.startswith("_")} for lay in job.text.layouts]
    d = {
        "reel": _rel(job.reel, base),
        "photo": _rel(job.photo, base),
        "cut": round(float(job.cut), 3),
        "fit": job.fit,
        "pos_y": job.pos_y,
        "kenburns": job.kenburns,
        "text": t,
    }
    if extra:
        d.update(extra)
    return d


def job_from_dict(d: dict, base: Path) -> core.Job:
    t = {k: v for k, v in (d.get("text") or {}).items() if k in _TEXT_FIELDS}
    for k in ("key_color", "color"):
        if k in t and t[k] is not None:
            t[k] = tuple(t[k])
    t["boxes"] = [tuple(int(v) for v in b) for b in t.get("boxes", [])]
    return core.Job(
        reel=_abs(str(d.get("reel", "")), base),
        photo=_abs(str(d.get("photo", "")), base),
        cut=float(d.get("cut", 2.0)),
        fit=d.get("fit", "cover"),
        pos_y=float(d.get("pos_y", 0.5)),
        kenburns=bool(d.get("kenburns", False)),
        text=core.TextSettings(**t),
    )


def salvar(path: str | Path, jobs: list[core.Job], extras: list[dict] | None = None, info: dict | None = None) -> None:
    """Grava o projeto. `extras[i]` vai junto do Reels i (ex.: notas da revisão)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    base = path.parent
    data = {
        "formato": FORMATO,
        "versao": VERSAO,
        "info": info or {},
        "reels": [job_to_dict(j, base, (extras[i] if extras and i < len(extras) else None)) for i, j in enumerate(jobs)],
    }
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def carregar(path: str | Path) -> tuple[list[core.Job], list[dict], dict]:
    """Lê o projeto. Devolve (jobs, dados crus de cada Reels, info do projeto)."""
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("formato") != FORMATO:
        raise ValueError("Este arquivo não é um projeto do Editor de Reels.")
    if int(data.get("versao", 0)) > VERSAO:
        raise ValueError("Projeto feito numa versão mais nova do app. Dê git pull.")
    base = path.parent
    raw = data.get("reels", [])
    return [job_from_dict(d, base) for d in raw], raw, data.get("info", {})


def processar_ganchos_reelsproj(
    src_path: str | Path,
    dst_path: str | Path | None = None,
    phrases_by_index: dict[int, str] | None = None,
    phrase_updater: Callable[[int, dict], str | None] | None = None,
    min_cut_kenburns: float = 3.5,
    sanitize: bool = True,
) -> dict:
    """Atualiza ganchos (`text.phrase`) e `kenburns` em lote mantendo boxes, layouts, fontes, cores e mídias intactos.

    Garante `text.rewrite = True`, `kenburns = True` quando `cut >= min_cut_kenburns`,
    limpeza anti-leetspeak opcional e escrita atômica (`.tmp` + `os.replace()`).
    """
    src = Path(src_path)
    dst = Path(dst_path) if dst_path else src
    data = json.loads(src.read_text(encoding="utf-8"))
    if data.get("formato") != FORMATO:
        raise ValueError("Este arquivo não é um projeto do Editor de Reels.")

    reels = data.get("reels") or []
    kenburns_ativados = 0
    frases_atualizadas = 0
    leetspeak_removidos = 0

    for idx, item in enumerate(reels):
        if not isinstance(item, dict):
            continue

        cut_val = float(item.get("cut", 0.0) or 0.0)
        if cut_val >= min_cut_kenburns and not bool(item.get("kenburns", False)):
            item["kenburns"] = True
            kenburns_ativados += 1

        text_cfg = dict(item.get("text") or {})
        old_phrase = str(text_cfg.get("phrase", ""))
        new_phrase: str | None = None

        if phrases_by_index is not None and idx in phrases_by_index:
            new_phrase = str(phrases_by_index[idx])
        elif phrase_updater is not None:
            cand = phrase_updater(idx, item)
            if cand is not None:
                new_phrase = str(cand)

        target_phrase = old_phrase if new_phrase is None else new_phrase
        if sanitize and has_leetspeak_or_spam(target_phrase):
            cleaned = sanitize_hook_phrase(target_phrase)
            if cleaned != target_phrase:
                leetspeak_removidos += 1
            target_phrase = cleaned

        if target_phrase != old_phrase or new_phrase is not None:
            text_cfg["phrase"] = target_phrase
            frases_atualizadas += 1

        text_cfg["rewrite"] = True
        item["text"] = text_cfg

    data["reels"] = reels
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, dst)

    return {
        "total": len(reels),
        "kenburns_ativados": kenburns_ativados,
        "frases_atualizadas": frases_atualizadas,
        "leetspeak_removidos": leetspeak_removidos,
        "output_path": str(dst),
    }
