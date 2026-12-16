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


def test_font_scale_shrinks_rewrite_layer_and_persists(tmp_path: Path) -> None:
    lay = [{"cx": 360.0, "top": 300.0, "cap": 42.0, "pitch": 56.0, "size": 58, "outline": True, "color": [255, 255, 255]}]
    ts_full = core.TextSettings(mode="copy", rewrite=True, phrase="Frase de teste", layouts=lay, font_scale=1.0)
    ts_small = core.TextSettings(mode="copy", rewrite=True, phrase="Frase de teste", layouts=lay, font_scale=0.65)

    layer_full = core.render_rewrite_layer(720, 1280, ts_full)
    layer_small = core.render_rewrite_layer(720, 1280, ts_small)
    assert layer_full is not None and layer_small is not None

    ys_full, xs_full = (layer_full[:, :, 3] > 20).nonzero()
    ys_small, xs_small = (layer_small[:, :, 3] > 20).nonzero()
    assert (xs_small.max() - xs_small.min()) < (xs_full.max() - xs_full.min()) * 0.8
    assert (ys_small.max() - ys_small.min()) < (ys_full.max() - ys_full.min()) * 0.8

    proj = tmp_path / "escala.reelsproj"
    projeto.salvar(proj, [core.Job(reel=str(tmp_path / "a.mp4"), text=ts_small)])
    jobs, _, _ = projeto.carregar(proj)
    assert jobs[0].text.font_scale == pytest.approx(0.65)


def test_processar_ganchos_reelsproj_preserves_layout_and_sanitizes(tmp_path: Path) -> None:
    import json

    src = tmp_path / "projeto.reelsproj"
    dst = tmp_path / "projeto_ganchos_v2.reelsproj"
    payload = {
        "formato": projeto.FORMATO,
        "versao": 1,
        "info": {"reels": "reels", "fotos": "fotos"},
        "reels": [
            {
                "reel": "reels/r1.mp4",
                "photo": "fotos/f1.jpg",
                "cut": 4.154,
                "fit": "cover",
                "pos_y": 0.5,
                "kenburns": False,
                "text": {
                    "mode": "copy",
                    "boxes": [[0, 434, 720, 738]],
                    "layouts": [{"cx": 360.0, "top": 434.0, "size": 54}],
                    "font_size": 54,
                    "color": [255, 255, 255],
                    "rewrite": False,
                    "phrase": "Comente o tam@nh da\nsu4 🐍 se eu curtir",
                },
            },
            {
                "reel": "reels/r2.mp4",
                "photo": "fotos/f2.jpg",
                "cut": 2.1,
                "kenburns": False,
                "text": {
                    "boxes": [[10, 20, 300, 120]],
                    "layouts": [{"cx": 150.0, "top": 20.0, "size": 48}],
                    "font_size": 48,
                    "color": [255, 255, 0],
                    "phrase": "Original",
                },
            },
        ],
    }
    src.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    res = projeto.processar_ganchos_reelsproj(
        src,
        dst_path=dst,
        phrases_by_index={1: "Ela tem cara de quem tem nojinho...\nA resposta tá na bio 👀"},
    )
    assert res["total"] == 2
    assert res["kenburns_ativados"] == 1
    assert res["leetspeak_removidos"] == 1
    assert not dst.with_suffix(dst.suffix + ".tmp").exists()

    out = json.loads(dst.read_text(encoding="utf-8"))
    r0, r1 = out["reels"]
    assert r0["kenburns"] is True
    assert r0["text"]["rewrite"] is True
    assert r0["text"]["boxes"] == [[0, 434, 720, 738]]
    assert r0["text"]["layouts"] == [{"cx": 360.0, "top": 434.0, "size": 54}]
    assert r0["text"]["font_size"] == 54
    assert r0["text"]["color"] == [255, 255, 255]
    assert r0["reel"] == "reels/r1.mp4"
    assert r0["photo"] == "fotos/f1.jpg"
    assert not projeto.has_leetspeak_or_spam(r0["text"]["phrase"])
    assert "tamanho" in r0["text"]["phrase"] and "sua" in r0["text"]["phrase"]

    assert r1["kenburns"] is False
    assert r1["text"]["rewrite"] is True
    assert "bio 👀" in r1["text"]["phrase"]
