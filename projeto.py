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
from dataclasses import asdict, fields
from pathlib import Path

import core

FORMATO = "editor-de-reels/projeto"
VERSAO = 1
EXTENSAO = ".reelsproj"

_TEXT_FIELDS = {f.name for f in fields(core.TextSettings)}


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
        reel=_abs(d["reel"], base),
        photo=_abs(d.get("photo", ""), base),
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
