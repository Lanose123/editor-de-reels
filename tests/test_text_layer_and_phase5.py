"""Testes de aceite das Fases 4 (Camada de Texto) e 5 (Modularização `core/` sem cv2 no import)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

from core import coords, text_layer, text_render

RAIZ = Path(__file__).resolve().parent.parent


class TestPhase4And5(unittest.TestCase):
    # --- Etapa 2: coords.py (3 casos calculados à mão) ---

    def test_coords_three_hand_computed_cases(self) -> None:
        # Caso 1: sem flip, crop 5% em 1080x1920 -> 1080x1920
        # x1 = 200 - 54 = 146; y1 = 400 - 96 = 304; s = 1080 / (1080 * 0.9) = 10/9
        # x2 = 162.22 -> 162; y2 = 337.78 -> 338; x2+w2 = 606.67 -> w=444; y2+h2 = 448.89 -> h=111
        p1 = coords.TransformPlan(src_width=1080, src_height=1920, crop_pct=0.05, hflip=False, out_width=1080, out_height=1920)
        b1 = coords.transform_box(200, 400, 400, 100, p1)
        self.assertEqual((b1.x, b1.y, b1.w, b1.h), (162, 338, 444, 111))

        # Caso 2: com hflip=True, crop 0% em 720x1280 -> 1080x1920 (s = 1.5)
        # x2 = 150, y2 = 450, w2 = 300, h2 = 120 -> flip: x = 1080 - 150 - 300 = 630
        p2 = coords.TransformPlan(src_width=720, src_height=1280, crop_pct=0.0, hflip=True, out_width=1080, out_height=1920)
        b2 = coords.transform_box(100, 300, 200, 80, p2)
        self.assertEqual((b2.x, b2.y, b2.w, b2.h), (630, 450, 300, 120))

        # Caso 3: crop alto (15%) em 1000x2000 -> 1080x1920 com clamp na borda superior-esquerda
        # x1 = 100 - 150 = -50; y1 = 250 - 300 = -50; s = 1080 / 700 = 1.542857...
        # x2 = -77.143, x2+w2 = 231.429 -> clamped [0, 231]; y2 = -77.143, y2+h2 = 77.143 -> clamped [0, 77]
        p3 = coords.TransformPlan(src_width=1000, src_height=2000, crop_pct=0.15, hflip=False, out_width=1080, out_height=1920)
        b3 = coords.transform_box(100, 250, 200, 100, p3)
        self.assertEqual((b3.x, b3.y, b3.w, b3.h), (0, 0, 231, 77))

    # --- Etapa 1: Tracking e filtros de ruído ---

    def test_tracking_fixed_2s_caption_produces_single_track_and_filters_noise(self) -> None:
        dets: list[text_layer.TextDetection] = []
        # Legenda fixa por exatamente 2.0s (t = 0.50 .. 2.50 em passos de 0.25s = 9 frames)
        for i in range(9):
            t = round(0.50 + i * 0.25, 2)
            dets.append(text_layer.TextDetection(t=t, x=140, y=500, w=800, h=90, text="3 truques que ninguém te conta", confidence=0.92))
            # Ruídos que devem ser descartados:
            dets.append(text_layer.TextDetection(t=t, x=140, y=500, w=800, h=90, text="baixa conf", confidence=0.40))
            dets.append(text_layer.TextDetection(t=t, x=140, y=700, w=50, h=40, text="estreito", confidence=0.95))
            dets.append(text_layer.TextDetection(t=t, x=140, y=700, w=200, h=20, text="baixo", confidence=0.95))
            dets.append(text_layer.TextDetection(t=t, x=140, y=60, w=400, h=60, text="topo 10%", confidence=0.95))
            dets.append(text_layer.TextDetection(t=t, x=140, y=1650, w=400, h=80, text="base 18%", confidence=0.95))

        tracks = text_layer.group_detections_to_tracks(dets, frame_w=1080, frame_h=1920)
        self.assertEqual(len(tracks), 1)
        self.assertEqual(tracks[0].track_id, 1)
        self.assertAlmostEqual(tracks[0].t_start, 0.50, places=2)
        self.assertAlmostEqual(tracks[0].t_end, 2.50, places=2)
        self.assertEqual(tracks[0].primary_text(), "3 truques que ninguém te conta")

    def test_tracking_splits_on_displacement_over_40px_and_caps_at_6(self) -> None:
        dets: list[text_layer.TextDetection] = []
        # Subtrack A (0.0..0.75) em y=400; desloca +65px (>40px) em t=1.0..1.75 -> Subtrack B
        for i in range(4):
            dets.append(text_layer.TextDetection(t=i * 0.25, x=200, y=400, w=500, h=80, text="Parte 1", confidence=0.9))
        for i in range(4):
            dets.append(text_layer.TextDetection(t=1.0 + i * 0.25, x=200, y=465, w=500, h=80, text="Parte 2", confidence=0.9))
        tracks = text_layer.group_detections_to_tracks(dets, frame_w=1080, frame_h=1920)
        self.assertEqual(len(tracks), 2)

        # Limite máximo de 6 tracks de maior confiança
        many: list[text_layer.TextDetection] = []
        for k in range(8):
            for i in range(4):
                many.append(
                    text_layer.TextDetection(
                        t=i * 0.25,
                        x=100 + (k % 2) * 420,
                        y=250 + (k // 2) * 140,
                        w=360,
                        h=70,
                        text=f"Bloco {k}",
                        confidence=0.60 + k * 0.04,
                    )
                )
        top6 = text_layer.group_detections_to_tracks(many, frame_w=1080, frame_h=1920)
        self.assertEqual(len(top6), 6)

    # --- Etapa 3: delogo, fallback blur, text_heavy e regressão sem texto ---

    def test_removal_regression_no_delogo_when_empty_or_text_heavy_and_blur_fallback(self) -> None:
        # Regressão: vídeo sem texto não pode conter delogo
        parts_empty, lbl_empty, methods_empty = text_layer.build_removal_filters([], 1080, 1920)
        self.assertEqual(parts_empty, [])
        self.assertEqual(lbl_empty, "[0:v]")
        self.assertEqual(methods_empty, {})

        # Guardrail text_heavy (>35% da área do quadro)
        giant = [text_layer.TextTrack(track_id=1, x=40, y=200, w=1000, h=850, t_start=0.0, t_end=2.0, texts=["Texto enorme"])]
        self.assertTrue(text_layer.is_text_heavy(giant, 1080, 1920))
        parts_heavy, _, _ = text_layer.build_removal_filters(giant, 1080, 1920)
        self.assertEqual(parts_heavy, [])

        # Track 1 limpo (std=18 -> delogo) e Track 2 com artefato (std=55 -> blur_cover)
        tracks = [
            text_layer.TextTrack(track_id=1, x=150, y=420, w=600, h=80, t_start=0.25, t_end=2.0, texts=["A"]),
            text_layer.TextTrack(track_id=2, x=150, y=620, w=600, h=80, t_start=2.25, t_end=4.0, texts=["B"]),
        ]
        parts, out_lbl, methods = text_layer.build_removal_filters(
            tracks,
            1080,
            1920,
            std_evaluator=lambda tr: 18.0 if tr.track_id == 1 else 55.0,
        )
        fc = ";".join(parts)
        self.assertEqual(methods, {1: "delogo", 2: "blur_cover"})
        self.assertIn("delogo=x=148:y=418:w=604:h=84:enable='between(t,0.250,2.000)'", fc)
        self.assertIn("boxblur=8:1", fc)
        self.assertIn("colorchannelmixer=aa=0.88", fc)
        self.assertNotEqual(out_lbl, "[0:v]")

    # --- Etapas 4 & 6: LLM estrito e fallback determinístico ---

    def test_llm_rewrite_strict_json_and_deterministic_fallback_on_api_error(self) -> None:
        tr_ok = text_layer.TextTrack(track_id=1, x=100, y=400, w=700, h=90, t_start=0.0, t_end=2.0, texts=["3 truques que ninguém te conta"])
        fake_json = json.dumps(
            {
                "tracks": [
                    {
                        "track_id": 1,
                        "original": "3 truques que ninguém te conta",
                        "rewritten": "3 truques que quase ninguém revela 🔥",
                        "emoji_count": 1,
                    }
                ]
            },
            ensure_ascii=False,
        )
        text_layer.rewrite_tracks_llm([tr_ok], provider_fn=lambda _p: fake_json)
        self.assertEqual(tr_ok.rewritten, "3 truques que quase ninguém revela 🔥")
        self.assertEqual(tr_ok.emoji_count, 1)
        self.assertFalse(tr_ok.fallback_style)

        # Simulação de erro de API: devolve texto mutado e não vazio via sinonimos_pt.json + emojis.json
        tr_fb = text_layer.TextTrack(track_id=1, x=100, y=400, w=700, h=90, t_start=0.0, t_end=2.0, texts=["3 truques que ninguém te conta"])

        def _boom(_prompt: str) -> str:
            raise RuntimeError("API 503 simulada")

        text_layer.rewrite_tracks_llm([tr_fb], provider_fn=_boom, seed=3)
        self.assertTrue(bool(tr_fb.rewritten.strip()))
        self.assertNotEqual(tr_fb.rewritten, "3 truques que ninguém te conta")
        self.assertIn("3", tr_fb.rewritten)
        self.assertGreaterEqual(tr_fb.emoji_count, 1)

    # --- Etapa 5: Renderização colorida de emoji e fit de texto longo (120 chars) ---

    def test_render_color_emoji_never_empty_and_fit_120_chars_in_3_lines(self) -> None:
        # 1) Emoji renderizado em cor (pixels RGBA com variação cromática R != B ou saturação real)
        img_em, meta_em = text_render.render_track_image(
            "Olha esse truque 🔥👀",
            box_x=100,
            box_y=400,
            box_w=880,
            box_h=120,
            frame_w=1080,
            frame_h=1920,
            video_seed="vid_emoji_test",
            style="outline",
        )
        arr = np.asarray(img_em, dtype=np.uint8)
        vis = arr[arr[:, :, 3] > 20]
        self.assertGreater(len(vis), 50)
        # Verifica existência real de pixels coloridos (não apenas branco/preto/cinza)
        chroma = np.max(vis[:, :3], axis=1) - np.min(vis[:, :3], axis=1)
        self.assertGreater(int((chroma >= 40).sum()), 20, "Emoji deveria conter pixels coloridos reais")
        self.assertGreaterEqual(meta_em["font_size"], 28)

        # 2) Fit de texto longo (120 chars) em <= 3 linhas cabendo em <= 90% da largura do box
        long_txt = (
            "Quando ele acha que eu sou quietinha na sala mas descobre o que acontece "
            "depois que a câmera desliga no final do vídeo"
        )
        self.assertGreaterEqual(len(long_txt), 118)
        box_w = 960
        img_long, meta_long = text_render.render_track_image(
            long_txt,
            box_x=60,
            box_y=500,
            box_w=box_w,
            box_h=180,
            frame_w=1080,
            frame_h=1920,
            video_seed="vid_long_test",
            style="pill",
        )
        self.assertLessEqual(len(meta_long["lines"]), 3)
        self.assertLessEqual(meta_long["max_line_width"], box_w * 0.90 + 1.0)
        self.assertGreater(img_long.width, 100)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg indisponível")
    def test_real_ffmpeg_removal_plus_overlay_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            tr = text_layer.TextTrack(
                track_id=1,
                x=60,
                y=200,
                w=240,
                h=60,
                t_start=0.2,
                t_end=1.4,
                texts=["Teste real"],
                rewritten="Segredo real 🔥",
                emoji_count=1,
            )
            rm_parts, rm_lbl, _ = text_layer.build_removal_filters([tr], 360, 640, video_in_label="[0:v]")
            ovs = text_render.render_tracks_to_overlays([tr], tdir, 360, 640, video_seed="smoke")
            ov_parts, final_lbl = text_render.build_overlay_filters(ovs, rm_lbl, first_overlay_input_idx=1)

            out_mp4 = tdir / "text_layer_out.mp4"
            cmd = [
                "ffmpeg", "-y", "-v", "error",
                "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=25:duration=1.8",
                "-i", ovs[0].png_path,
                "-filter_complex", ";".join(rm_parts + ov_parts),
                "-map", final_lbl,
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                str(out_mp4),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertTrue(out_mp4.exists() and out_mp4.stat().st_size > 1000)

    # --- Fase 5: Modularização `core/` sem cv2/numpy/PIL no import ---

    def test_phase5_core_package_imports_without_cv2_numpy_or_pil(self) -> None:
        code = (
            "import sys, core, core.encode, core.clean, core.video, core.coords, projeto; "
            "assert 'cv2' not in sys.modules; "
            "assert 'numpy' not in sys.modules; "
            "assert 'PIL' not in sys.modules; "
            "assert core.sanitize_fps(29.97) == 29.97; "
            "print('OK')"
        )
        res = subprocess.run([sys.executable, "-c", code], cwd=str(RAIZ), capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("OK", res.stdout)


if __name__ == "__main__":
    unittest.main()
