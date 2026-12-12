"""Testes de serialização de projetos (.reelsproj)."""
from __future__ import annotations

from pathlib import Path

import pytest

import core

projeto = pytest.importorskip("projeto")


def test_projeto_save_and_load_roundtrip(tmp_path: Path) -> None:
    reel_path = (tmp_path / "reels" / "reel01.mp4").resolve()
    photo_path = (tmp_path / "fotos" / "foto01.jpg").resolve()
    proj_path = tmp_path / "edicoes" / "projeto.reelsproj"
    proj_path.parent.mkdir(parents=True, exist_ok=True)

    ts = core.TextSettings(
        mode="copy",
        boxes=[(50, 120, 680, 260), (100, 400, 500, 700, 1)],
        key_color=(250, 250, 250),
        tolerance=55,
        outline="on",
        boxed=False,
        rewrite=True,
        phrase="Frase revisada 😅",
        ocr_text="Frase original",
        layouts=[{"box": [50, 120, 680, 260], "size": 48, "emoji_imgs": []}],
        text="",
        font_size=54,
        pos_y=0.25,
        style="outline",
        color=(255, 255, 255),
    )
    job = core.Job(
        reel=str(reel_path),
        photo=str(photo_path),
        cut=1.75,
        fit="blur",
        pos_y=0.35,
        kenburns=True,
        text=ts,
    )
    extras = [{"revisado": True, "notas": "emoji ok"}]
    info = {"reels": "reels", "fotos": "fotos"}

    projeto.salvar(proj_path, [job], extras=extras, info=info)
    jobs, raw, loaded_info = projeto.carregar(proj_path)

    assert len(jobs) == 1
    got = jobs[0]
    assert Path(got.reel) == reel_path
    assert Path(got.photo) == photo_path
    assert got.cut == pytest.approx(1.75)
    assert got.fit == "blur"
    assert got.pos_y == pytest.approx(0.35)
    assert got.kenburns is True
    assert got.text.mode == "copy"
    assert got.text.boxes == [(50, 120, 680, 260), (100, 400, 500, 700, 1)]
    assert got.text.key_color == (250, 250, 250)
    assert got.text.phrase == "Frase revisada 😅"
    assert got.text.layouts == ts.layouts
    assert raw[0]["revisado"] is True
    assert raw[0]["notas"] == "emoji ok"
    assert loaded_info == info


def test_projeto_invalid_format_raises(tmp_path: Path) -> None:
    bad = tmp_path / "invalido.reelsproj"
    bad.write_text('{"formato": "outro", "versao": 1}', encoding="utf-8")
    with pytest.raises(ValueError):
        projeto.carregar(bad)
