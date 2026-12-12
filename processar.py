"""Processa uma pasta de Reels de uma vez e gera um projeto de edição (.reelsproj).

Uso:
    python processar.py                       # pastas padrão do repositório
    python processar.py --reels PASTA --fotos PASTA --saida edicoes/projeto.reelsproj
    python processar.py --so-revisao          # só reaplica edicoes/revisao/*.json no projeto

Para cada Reels: acha o fim da foto (corte), as caixas da frase, lê a frase (OCR),
reconhece os emojis (guarda o recorte original, desenho do iPhone), escolhe a foto nova
(em rodízio) e grava uma prévia em edicoes/previews/<nome>.jpg:
    [quadro original com as caixas | resultado com a foto nova].

Revisão manual: edicoes/revisao/<nome>.json pode trocar qualquer campo, por exemplo
    {"phrase": "Frase certa 😅", "notas": "emoji conferido"}
    {"rewrite": false}            -> copia os pixels da frase em vez de reescrever
    {"mode": "none"}              -> sem frase
    {"cut": 1.8}                  -> foto até 1,8 s
    {"boxes": [[x0, y0, x1, y1]]} -> caixas da frase (lê de novo a frase)
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

import core
import projeto

RAIZ = Path(__file__).resolve().parent
VIDEOS = (".mp4", ".mov", ".m4v", ".webm")
FOTOS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")


def nome(reel: str | Path) -> str:
    return Path(reel).stem


def analisar(reel: str) -> dict:
    """Análise de um Reels (roda em processo separado)."""
    job = core.Job(reel=reel)
    info = core.probe(reel)
    job.info = info
    job.cut = core.detect_cut(reel, info)
    t = max(0.1, job.cut * 0.75)
    frame = core.read_frame(reel, t)
    ts = job.text
    if frame is not None:
        ts.boxes = core.auto_text_boxes(frame)
        try:
            ts.phrase, ts.layouts = core.read_phrase(frame, ts)
        except Exception as e:  # OCR ausente etc.
            ts.phrase, ts.layouts = "", []
            print(f"  aviso: OCR falhou em {nome(reel)}: {e}", file=sys.stderr)
        ts.ocr_text = ts.phrase
        ts.boxes = core.drop_wordless_boxes(ts.boxes, ts.layouts)
        if not ts.boxes:
            ts.mode = "none"
    return {"reel": reel, "cut": job.cut, "text": ts, "t": t}


def aplicar_revisao(job: core.Job, rev: dict) -> None:
    ts = job.text
    if "boxes" in rev:
        ts.boxes = [tuple(int(v) for v in b) for b in rev["boxes"]]
        frame = core.read_frame(job.reel, max(0.1, job.cut * 0.75))
        if frame is not None:
            ts.phrase, ts.layouts = core.read_phrase(frame, ts)
            ts.ocr_text = ts.phrase
    for k in ("cut", "fit", "pos_y", "kenburns", "photo"):
        if k in rev:
            setattr(job, k, rev[k])
    for k in ("phrase", "rewrite", "mode", "key_color", "tolerance", "outline", "font_scale"):
        if k in rev:
            setattr(ts, k, tuple(rev[k]) if k == "key_color" else rev[k])


def gravar_previa(job: core.Job, destino: Path) -> None:
    info = job.info or core.probe(job.reel)
    job.info = info
    t = max(0.1, job.cut * 0.75)
    orig, res = core.preview(job, t)
    if orig is None:
        return
    o = orig.copy()
    for b in job.text.boxes:
        cor = (255, 160, 0) if core.is_fix_box(b) else (0, 230, 255)
        cv2.rectangle(o, (int(b[0]), int(b[1])), (int(b[2]), int(b[3])), cor, 3)
    if res is None:
        res = orig
    h = 720
    a = cv2.resize(o, (int(o.shape[1] * h / o.shape[0]), h))
    b = cv2.resize(res, (int(res.shape[1] * h / res.shape[0]), h))
    destino.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(destino), np.hstack([a, b]), [cv2.IMWRITE_JPEG_QUALITY, 85])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reels", default=str(RAIZ / "reels-a-serem-usados"))
    ap.add_argument("--fotos", default=str(RAIZ / "fotos-a-serem-usadas"))
    ap.add_argument("--saida", default=str(RAIZ / "edicoes" / "projeto.reelsproj"))
    ap.add_argument("--so-revisao", action="store_true", help="não analisa de novo, só aplica as revisões")
    ap.add_argument("--sem-previas", action="store_true")
    ap.add_argument("--processos", type=int, default=0)
    args = ap.parse_args()

    saida = Path(args.saida)
    pasta_ed = saida.parent
    revisao = pasta_ed / "revisao"
    previas = pasta_ed / "previews"

    if args.so_revisao and saida.exists():
        jobs, raw, info = projeto.carregar(saida)
        extras = [{k: v for k, v in r.items() if k in ("notas", "revisado")} for r in raw]
    else:
        reels = sorted(p for p in Path(args.reels).rglob("*") if p.suffix.lower() in VIDEOS)
        fotos = sorted(p for p in Path(args.fotos).rglob("*") if p.suffix.lower() in FOTOS)
        if not reels:
            print("Nenhum vídeo em", args.reels)
            return 1
        print(f"{len(reels)} Reels, {len(fotos)} fotos")
        jobs, extras = [], []
        with ProcessPoolExecutor(max_workers=args.processos or None) as ex:
            for i, r in enumerate(ex.map(analisar, [str(p) for p in reels])):
                job = core.Job(reel=r["reel"], cut=r["cut"], text=r["text"])
                if fotos:
                    job.photo = str(fotos[i % len(fotos)])
                jobs.append(job)
                extras.append({})
                print(f"[{i + 1}/{len(reels)}] {nome(job.reel)}  corte {job.cut:.2f}s  frase: {job.text.phrase!r}")

    for job, ex in zip(jobs, extras):
        f = revisao / f"{nome(job.reel)}.json"
        if f.exists():
            rev = json.loads(f.read_text(encoding="utf-8"))
            aplicar_revisao(job, rev)
            ex["revisado"] = True
            if rev.get("notas"):
                ex["notas"] = rev["notas"]

    projeto.salvar(saida, jobs, extras, {"reels": str(Path(args.reels)), "fotos": str(Path(args.fotos))})
    print("Projeto salvo em", saida)
    if not args.sem_previas:
        for job in jobs:
            gravar_previa(job, previas / f"{nome(job.reel)}.jpg")
        print("Prévias em", previas)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
