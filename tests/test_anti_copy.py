"""Testes unitários e de fumaça real (ffmpeg) do motor Anti-Cópia (Fase 1)."""
from __future__ import annotations

import dataclasses
import json
import logging
import random
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import anti_copy
import anti_copy_metrics
import video_tools


def _make_fake_core(*, real_probe: bool = False) -> types.ModuleType:
    c = types.ModuleType("core")

    class Cancelled(Exception):
        pass

    @dataclasses.dataclass
    class VideoInfo:
        width: int = 1080
        height: int = 1920
        fps: float = 30.0
        duration: float = 10.0
        has_audio: bool = True

    def _probe_real(path: str | Path) -> VideoInfo:
        pr = subprocess.run(
            [
                "ffprobe",
                "-v", "error",
                "-show_entries", "stream=width,height,r_frame_rate,codec_type:format=duration",
                "-of", "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        info = json.loads(pr.stdout)
        vs = next(s for s in info["streams"] if s["codec_type"] == "video")
        has_a = any(s["codec_type"] == "audio" for s in info["streams"])
        num, den = vs["r_frame_rate"].split("/")
        fps = float(num) / max(1.0, float(den))
        return VideoInfo(
            width=int(vs["width"]),
            height=int(vs["height"]),
            fps=fps,
            duration=float(info["format"]["duration"]),
            has_audio=has_a,
        )

    c.FFMPEG = "ffmpeg"
    c.FFPROBE = "ffprobe"
    c.Cancelled = Cancelled
    c.VideoInfo = VideoInfo
    c.sanitize_fps = lambda f: max(15.0, min(60.0, float(f or 30.0)))
    c.is_hw_encoder = lambda args: False
    c.sw_encode_args = lambda clean=True: ["-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    c.encode_args = lambda clean=True: ["-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-map_metadata", "-1"]
    c.probe = _probe_real if real_probe else (lambda path: VideoInfo(width=1080, height=1920, fps=30.0, duration=10.0, has_audio=True))
    c.exiftool_clean = lambda path: None
    return c


class TestAntiCopyEngine(unittest.TestCase):
    def test_parse_silencedetect_output(self) -> None:
        sample = (
            "[silencedetect @ 0x1] silence_start: 1.250\n"
            "[silencedetect @ 0x1] silence_end: 1.850 | silence_duration: 0.600\n"
            "[silencedetect @ 0x1] silence_start: 5.100\n"
            "[silencedetect @ 0x1] silence_end: 5.550 | silence_duration: 0.450\n"
        )
        res = anti_copy.parse_silencedetect_output(sample, duration=10.0)
        self.assertEqual(res, [(1.25, 1.85), (5.1, 5.55)])

    def test_detect_silences_logs_warning_on_failure(self) -> None:
        warnings_seen: list[str] = []
        with mock.patch("subprocess.run", side_effect=OSError("ffmpeg ausente")):
            with self.assertLogs("anti_copy", level=logging.WARNING) as cm:
                res = anti_copy.detect_silences("dummy.mp4", warn_cb=warnings_seen.append)
        self.assertEqual(res, [])
        self.assertTrue(any("silencedetect" in msg for msg in cm.output))
        self.assertEqual(len(warnings_seen), 1)

        bad_proc = mock.Mock(returncode=1, stderr="Invalid data found when processing input")
        with mock.patch("subprocess.run", return_value=bad_proc):
            with self.assertLogs("anti_copy", level=logging.WARNING) as cm2:
                res2 = anti_copy.detect_silences("corrupt.mp4")
        self.assertEqual(res2, [])
        self.assertTrue(any("rc=1" in msg for msg in cm2.output))

    def test_plan_conditional_global_flip_and_speech_pad(self) -> None:
        cfg = anti_copy.AntiCopyConfig(enabled=True, seed=42, has_sensitive_text=False)
        silences = [(1.4, 2.1), (4.5, 5.2), (7.2, 7.9)]
        plan = anti_copy.build_anti_copy_plan(
            10.0,
            has_audio=True,
            silences=silences,
            cfg=cfg,
            rng=random.Random(42),
        )

        # 1) HSL, crop 5-10%, ruído temporal 4..9, pitch != 1.0 e overlay >= 0.18
        self.assertGreaterEqual(abs(plan.hue_deg), 2.5)
        self.assertGreaterEqual(abs(plan.saturation - 1.0), 0.04)
        self.assertGreaterEqual(abs(plan.brightness), 0.012)
        self.assertGreaterEqual(plan.crop_pct, 0.05)
        self.assertLessEqual(plan.crop_pct, 0.10)
        self.assertGreaterEqual(plan.noise_strength, 4)
        self.assertLessEqual(plan.noise_strength, 9)
        self.assertGreaterEqual(abs(plan.audio_pitch - 1.0), 0.03)
        self.assertGreaterEqual(plan.overlay_opacity, 0.18)

        # 2) Micro-cortes respeitam o recuo de 0.10s ao redor da fala
        self.assertGreaterEqual(len(plan.cuts_removed), 1)
        for cs, ce in plan.cuts_removed:
            inside_padded = any((s + 0.099) <= cs and ce <= (e - 0.099) for s, e in silences)
            self.assertTrue(inside_padded, f"Corte {(cs, ce)} violou recuo 0.10s de {silences}")

        # 3) Flip global condicional: todos os segmentos espelhados quando não há texto sensível
        self.assertTrue(plan.global_flipped)
        self.assertEqual(plan.flip_windows, [])
        self.assertTrue(all(seg.flipped for seg in plan.segments))

        # 4) Quando há texto sensível na tela, o flip global é pulado automaticamente
        cfg_txt = anti_copy.AntiCopyConfig(enabled=True, seed=42, has_sensitive_text=True)
        plan_txt = anti_copy.build_anti_copy_plan(10.0, has_audio=True, silences=silences, cfg=cfg_txt, rng=random.Random(42))
        self.assertFalse(plan_txt.global_flipped)
        self.assertTrue(all(not seg.flipped for seg in plan_txt.segments))

    def test_plan_legacy_flip_windows_when_explicitly_requested(self) -> None:
        cfg = anti_copy.AntiCopyConfig(enabled=True, flip_mode="windows", random_unmirror_flips=True, seed=42)
        plan = anti_copy.build_anti_copy_plan(
            10.0,
            has_audio=True,
            silences=[(1.4, 2.1), (4.5, 5.2)],
            cfg=cfg,
            rng=random.Random(42),
        )
        self.assertGreaterEqual(len(plan.flip_windows), 1)
        states = [seg.flipped for seg in plan.segments]
        self.assertIn(True, states)
        self.assertIn(False, states)

    def test_plan_fallback_micro_cuts_without_silences(self) -> None:
        cfg = anti_copy.AntiCopyConfig(enabled=True, seed=7)
        plan = anti_copy.build_anti_copy_plan(8.0, has_audio=False, silences=[], cfg=cfg, rng=random.Random(7))
        self.assertGreaterEqual(len(plan.cuts_removed), 1)
        self.assertEqual(plan.audio_pitch, 1.0)
        self.assertTrue(all(seg.flipped for seg in plan.segments))

    def test_overlay_png_and_ffmpeg_cmd_generation(self) -> None:
        cfg = anti_copy.AntiCopyConfig(
            enabled=True,
            overlay_text="@roberta",
            overlay_opacity=0.18,
            clean_metadata=True,
            seed=11,
        )
        plan = anti_copy.build_anti_copy_plan(9.0, has_audio=True, silences=[(2.0, 2.8)], cfg=cfg, rng=random.Random(11))

        with tempfile.TemporaryDirectory() as tmp:
            ov = anti_copy.build_overlay_png(
                Path(tmp) / "marca.png",
                360,
                640,
                text=cfg.overlay_text,
                opacity=plan.overlay_opacity,
                seed=plan.overlay_seed,
            )
            raw = ov.read_bytes()
            self.assertTrue(raw.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertGreater(len(raw), 500)

            cmd = anti_copy.build_anti_copy_ffmpeg_cmd(
                "in.mp4",
                "out.mp4",
                plan,
                width=1080,
                height=1920,
                fps=30.0,
                overlay_png=ov,
                cfg=cfg,
                ffmpeg_bin="ffmpeg",
                encode_args=["-c:v", "libx264"],
            )
            fc = cmd[cmd.index("-filter_complex") + 1]
            self.assertIn("split=", fc)
            self.assertIn("asplit=", fc)
            self.assertIn("hflip", fc)
            self.assertIn("crop=", fc)
            self.assertIn("hue=h=", fc)
            self.assertIn("eq=brightness=", fc)
            self.assertIn("noise=alls=", fc)
            self.assertIn("afade=t=in", fc)
            self.assertIn("afade=t=out", fc)
            self.assertIn("asetrate=", fc)
            self.assertIn("atempo=", fc)
            self.assertIn("concat=n=", fc)
            self.assertIn("overlay=0:0:shortest=1:format=auto", fc)
            self.assertIn("-map_metadata", cmd)
            self.assertIn("-map_chapters", cmd)
            self.assertIn("+bitexact", cmd)

    def test_single_pass_filter_injection_in_video_tools(self) -> None:
        cfg = anti_copy.AntiCopyConfig(enabled=True, seed=5)
        plan = anti_copy.build_anti_copy_plan(8.0, has_audio=True, silences=[(2.0, 2.7)], cfg=cfg, rng=random.Random(5))
        cmd_swap = video_tools.build_swap_video_cmd(
            "ref.mp4",
            "mod.mp4",
            "out.mp4",
            width=720,
            height=1280,
            fps=30.0,
            ref_duration=8.0,
            model_duration=4.0,
            cut=3.0,
            replace_part="first",
            ffmpeg_bin="ffmpeg",
            encode_args=["-c:v", "libx264"],
            anti_copy_plan=plan,
            anti_copy_overlay_png="ov.png",
            anti_copy_cfg=cfg,
        )
        fc_swap = cmd_swap[cmd_swap.index("-filter_complex") + 1]
        self.assertIn("[v_pre]split=", fc_swap)
        self.assertIn("[a_pre]asplit=", fc_swap)
        self.assertIn("asetrate=", fc_swap)
        self.assertIn("noise=alls=", fc_swap)
        self.assertIn("+bitexact", cmd_swap)

        cmd_ext = video_tools.build_extract_scene_cmd(
            "ref.mp4",
            start=2.5,
            end=7.5,
            out_path="scene2.mp4",
            ffmpeg_bin="ffmpeg",
            encode_args=["-c:v", "libx264"],
            width=720,
            height=1280,
            fps=30.0,
            anti_copy_plan=plan,
            anti_copy_overlay_png="ov.png",
            anti_copy_cfg=cfg,
        )
        fc_ext = cmd_ext[cmd_ext.index("-filter_complex") + 1]
        self.assertIn("noise=alls=", fc_ext)
        self.assertIn("asetrate=", fc_ext)
        self.assertIn("-t", cmd_ext)

    def test_kpi_gate_retries_up_to_3_attempts_with_widened_bounds(self) -> None:
        fake_core = _make_fake_core(real_probe=False)
        eval_calls: list[int] = []

        def _fake_eval(orig, proc, cfg, *, ffmpeg_bin, ffprobe_bin, attempt):
            eval_calls.append(attempt)
            passed = attempt >= 3
            return anti_copy_metrics.AntiCopyMetrics(
                phash_distances=[10 + attempt * 3] * 5,
                phash_mean=float(10 + attempt * 3),
                phash_min=10 + attempt * 3,
                phash_median=float(10 + attempt * 3),
                audio_spectral_corr=0.90 - attempt * 0.10,
                video_passed=passed,
                audio_passed=passed,
                passed=passed,
                attempt=attempt,
            )

        with tempfile.TemporaryDirectory() as tmp:
            vid = Path(tmp) / "reel.mp4"
            vid.write_bytes(b"X" * 2048)

            def _fake_popen(cmd, **kwargs):
                Path(cmd[-1]).write_bytes(b"Y" * 2048)
                proc = mock.Mock()
                proc.poll.return_value = 0
                proc.returncode = 0
                proc.stderr = mock.Mock(read=lambda: "")
                return proc

            with mock.patch.dict(sys.modules, {"core": fake_core}), \
                 mock.patch.object(anti_copy, "detect_silences", return_value=[(2.0, 2.7)]), \
                 mock.patch.object(anti_copy, "_evaluate_gate_if_possible", side_effect=_fake_eval), \
                 mock.patch("subprocess.Popen", side_effect=_fake_popen):
                _, plan = anti_copy.apply_anti_copy(vid, cfg=anti_copy.AntiCopyConfig(enabled=True, seed=17, max_gate_attempts=3))

        self.assertEqual(eval_calls, [1, 2, 3])
        self.assertEqual(plan.attempt, 3)
        self.assertIsNotNone(plan.metrics)
        self.assertTrue(plan.metrics.passed)
        self.assertGreaterEqual(abs(plan.hue_deg), 9.0)

    def test_apply_anti_copy_atomic_inplace_and_clean_metadata(self) -> None:
        fake_core = _make_fake_core(real_probe=False)

        with tempfile.TemporaryDirectory() as tmp:
            vid = Path(tmp) / "reel.mp4"
            vid.write_bytes(b"OLD_VIDEO")

            def _fake_popen(cmd, **kwargs):
                out_arg = Path(cmd[-1])
                out_arg.write_bytes(b"NEW_UNIQUIFIED_VIDEO")
                proc = mock.Mock()
                proc.poll.return_value = 0
                proc.returncode = 0
                proc.stderr = mock.Mock(read=lambda: "")
                return proc

            with mock.patch.dict(sys.modules, {"core": fake_core}), \
                 mock.patch.object(anti_copy, "detect_silences", return_value=[(2.0, 2.7)]), \
                 mock.patch.object(anti_copy, "_evaluate_gate_if_possible", return_value=None), \
                 mock.patch("subprocess.Popen", side_effect=_fake_popen), \
                 mock.patch.object(fake_core, "exiftool_clean") as m_clean:
                out_p, plan = anti_copy.apply_anti_copy(vid, cfg=anti_copy.AntiCopyConfig(enabled=True, seed=99))
                self.assertEqual(out_p, vid)
                self.assertEqual(vid.read_bytes(), b"NEW_UNIQUIFIED_VIDEO")
                self.assertGreaterEqual(len(plan.segments), 2)
                self.assertEqual(m_clean.call_count, 1)

            self.assertEqual(list(Path(tmp).glob("*.anticopy_*")), [])

    def test_config_roundtrip_backcompat(self) -> None:
        # Config vazia e config legada com opacity=0.11 / random_unmirror_flips=True
        c = anti_copy.AntiCopyConfig.from_dict({})
        self.assertFalse(c.enabled)
        self.assertTrue(c.hsl_shift)
        self.assertTrue(c.mirror_base)
        self.assertEqual(c.flip_mode, "conditional_global")
        self.assertFalse(c.random_unmirror_flips)
        self.assertTrue(c.audio_pitch_shift)
        self.assertTrue(c.crop_zoom)
        self.assertTrue(c.temporal_noise)
        self.assertGreaterEqual(c.overlay_opacity, 0.18)
        self.assertTrue(c.enable_kpi_gate)

        c_legacy = anti_copy.AntiCopyConfig.from_dict({"enabled": True, "overlay_opacity": 0.11, "random_unmirror_flips": True})
        self.assertEqual(c_legacy.flip_mode, "conditional_global")
        self.assertGreaterEqual(c_legacy.overlay_opacity, 0.18)

        c2 = anti_copy.AntiCopyConfig.from_dict(c.to_dict())
        self.assertEqual(c2.to_dict(), c.to_dict())

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg/ffprobe indisponível no ambiente")
    def test_real_ffmpeg_smoke_and_kpi_gate(self) -> None:
        """Teste de fumaça real com ffmpeg: detecta argv/filtergraph quebrado e valida KPIs reais."""
        fake_core = _make_fake_core(real_probe=True)

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "synthetic_in.mp4"
            out = Path(tmp) / "synthetic_out.mp4"
            swap_out = Path(tmp) / "swap_single_pass.mp4"

            # Gera vídeo sintético 4s com textura espacial assimétrica + áudio harmônico rico
            gen_cmd = [
                "ffmpeg", "-y", "-v", "error",
                "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=30:duration=4.0",
                "-f", "lavfi", "-i", "aevalsrc=0.4*sin(2*PI*440*t)+0.25*sin(2*PI*660*t)+0.15*sin(2*PI*880*t*t):s=44100:d=4.0",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k",
                str(src),
            ]
            res_gen = subprocess.run(gen_cmd, capture_output=True, text=True)
            self.assertEqual(res_gen.returncode, 0, res_gen.stderr)

            with mock.patch.dict(sys.modules, {"core": fake_core}):
                cfg = anti_copy.AntiCopyConfig(enabled=True, seed=2026, enable_kpi_gate=True)
                out_p, plan = anti_copy.apply_anti_copy(src, out, cfg=cfg)

            self.assertTrue(out_p.exists())
            self.assertIsNotNone(plan.metrics)
            self.assertTrue(plan.metrics.passed, f"KPI gate falhou: {plan.metrics.summary()}")
            self.assertGreaterEqual(plan.metrics.phash_mean, 14.0)
            self.assertIsNotNone(plan.metrics.audio_spectral_corr)
            self.assertLess(plan.metrics.audio_spectral_corr, 0.85)

            # Verifica que o argv de encode único no video_tools.build_swap_video_cmd executa limpo no ffmpeg real
            ov = anti_copy.build_overlay_png(Path(tmp) / "ov_swap.png", 360, 640, opacity=0.18, seed=7)
            swap_plan = anti_copy.build_anti_copy_plan(4.0, has_audio=True, silences=[], cfg=cfg, rng=random.Random(7))
            cmd_swap = video_tools.build_swap_video_cmd(
                src,
                src,
                swap_out,
                width=360,
                height=640,
                fps=30.0,
                ref_duration=4.0,
                model_duration=4.0,
                cut=1.8,
                replace_part="first",
                ffmpeg_bin="ffmpeg",
                encode_args=["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"],
                anti_copy_plan=swap_plan,
                anti_copy_overlay_png=ov,
                anti_copy_cfg=cfg,
            )
            res_swap = subprocess.run(cmd_swap, capture_output=True, text=True)
            self.assertEqual(res_swap.returncode, 0, f"Single-pass swap falhou: {res_swap.stderr}")
            self.assertTrue(swap_out.exists() and swap_out.stat().st_size > 1000)

    def test_preview_engine_disabled_passthrough(self) -> None:
        import numpy as np

        engine = anti_copy.AntiCopyPreviewEngine()
        frame = np.full((120, 80, 3), 120, dtype=np.uint8)
        out_off = engine.apply_preview_frame(frame, anti_copy.AntiCopyConfig(enabled=False))
        out_none = engine.apply_preview_frame(frame, None)
        self.assertIs(out_off, frame)
        self.assertIs(out_none, frame)

    def test_preview_engine_conditional_flip_respects_sensitive_text(self) -> None:
        import numpy as np

        engine = anti_copy.AntiCopyPreviewEngine()
        # Lado esquerdo claro (220), lado direito escuro (30)
        frame = np.zeros((160, 120, 3), dtype=np.uint8)
        frame[:, :60, :] = 220
        frame[:, 60:, :] = 30

        cfg = anti_copy.AntiCopyConfig(
            enabled=True,
            mirror_base=True,
            hsl_shift=False,
            crop_zoom=False,
            temporal_noise=False,
            light_overlay=False,
            seed=42,
        )
        out_flipped = engine.apply_preview_frame(frame, cfg, has_sensitive_text=False)
        self.assertGreater(float(out_flipped[:, 60:].mean()), float(out_flipped[:, :60].mean()))

        out_safe = engine.apply_preview_frame(frame, cfg, has_sensitive_text=True)
        self.assertGreater(float(out_safe[:, :60].mean()), float(out_safe[:, 60:].mean()))

    def test_preview_engine_live_effects_temporal_noise_and_overlay(self) -> None:
        import numpy as np

        engine = anti_copy.AntiCopyPreviewEngine()
        # Gradiente colorido realista para exercitar crop, HSL, ruído temporal e overlay
        yy, xx = np.mgrid[0:180, 0:120]
        frame = np.stack([(xx * 2) % 255, (yy * 1) % 255, ((xx + yy) % 255)], axis=-1).astype(np.uint8)

        cfg = anti_copy.AntiCopyConfig(
            enabled=True,
            mirror_base=False,
            hsl_shift=True,
            crop_zoom=True,
            temporal_noise=True,
            light_overlay=True,
            overlay_text="@preview",
            overlay_opacity=0.20,
            seed=77,
        )
        f0 = engine.apply_preview_frame(frame, cfg, current_t=0.5, frame_idx=0)
        f1 = engine.apply_preview_frame(frame, cfg, current_t=0.54, frame_idx=1)
        self.assertEqual(f0.shape, frame.shape)
        self.assertFalse(np.array_equal(f0, frame))
        # Ruído temporal muda entre frames consecutivos
        self.assertFalse(np.array_equal(f0, f1))

        # Alterar opacidade/texto em tempo real altera o frame imediatamente
        cfg_hi = anti_copy.AntiCopyConfig.from_dict(cfg.to_dict())
        cfg_hi.overlay_opacity = 0.34
        cfg_hi.overlay_text = "@marca_nova"
        f_hi = engine.apply_preview_frame(frame, cfg_hi, current_t=0.5, frame_idx=0)
        self.assertFalse(np.array_equal(f0, f_hi))

        # Cache populado em RAM
        self.assertGreaterEqual(len(engine._plan_cache), 1)
        self.assertGreaterEqual(len(engine._overlay_cache), 2)
        self.assertGreaterEqual(len(engine._noise_cache), 1)

    def test_preview_engine_next_time_skipping_cuts(self) -> None:
        plan = anti_copy.AntiCopyPlan(duration=5.0, has_audio=True, cuts_removed=[(1.20, 1.45), (3.10, 3.30)])
        self.assertAlmostEqual(anti_copy.AntiCopyPreviewEngine.next_time_skipping_cuts(plan, 0.50), 0.50)
        self.assertAlmostEqual(anti_copy.AntiCopyPreviewEngine.next_time_skipping_cuts(plan, 1.25), 1.45)
        self.assertAlmostEqual(anti_copy.AntiCopyPreviewEngine.next_time_skipping_cuts(plan, 3.10), 3.30)
        self.assertAlmostEqual(anti_copy.AntiCopyPreviewEngine.next_time_skipping_cuts(plan, 3.30), 3.30)


if __name__ == "__main__":
    unittest.main()
