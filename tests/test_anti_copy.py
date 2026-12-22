"""Testes unitários do motor Anti-Cópia (anti_copy.py)."""
from __future__ import annotations

import dataclasses
import random
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import anti_copy


def _make_fake_core() -> types.ModuleType:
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

    c.FFMPEG = "ffmpeg"
    c.Cancelled = Cancelled
    c.VideoInfo = VideoInfo
    c.encode_args = lambda clean=True: ["-c:v", "libx264", "-movflags", "+faststart", "-map_metadata", "-1"]
    c.probe = lambda path: VideoInfo(width=1080, height=1920, fps=30.0, duration=10.0, has_audio=True)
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

    def test_plan_hsl_mirror_flips_and_silence_micro_cuts(self) -> None:
        cfg = anti_copy.AntiCopyConfig(enabled=True, seed=42)
        silences = [(1.4, 2.0), (4.5, 5.1), (7.2, 7.8)]
        plan = anti_copy.build_anti_copy_plan(
            10.0,
            has_audio=True,
            silences=silences,
            cfg=cfg,
            rng=random.Random(42),
        )

        # 1) HSL alterado de forma não-neutra
        self.assertGreaterEqual(abs(plan.hue_deg), 2.0)
        self.assertGreaterEqual(abs(plan.saturation - 1.0), 0.03)
        self.assertGreaterEqual(abs(plan.brightness), 0.01)

        # 2) Micro-cortes realizados dentro dos silêncios detectados
        self.assertGreaterEqual(len(plan.cuts_removed), 1)
        for cs, ce in plan.cuts_removed:
            inside_any = any(s <= cs and ce <= e for s, e in silences)
            self.assertTrue(inside_any, f"Corte {(cs, ce)} fora dos silêncios {silences}")

        # 3) Espelhamento base + retorno à posição original + espelhamento novamente
        self.assertGreaterEqual(len(plan.flip_windows), 1)
        states = [seg.flipped for seg in plan.segments]
        self.assertIn(True, states)
        self.assertIn(False, states)
        # Verifica padrão True -> False -> True (espelhado -> original -> espelhado novamente)
        compressed = []
        for st in states:
            if not compressed or compressed[-1] != st:
                compressed.append(st)
        self.assertGreaterEqual(len(compressed), 3)
        self.assertTrue(compressed[0])
        self.assertFalse(compressed[1])
        self.assertTrue(compressed[2])

        # Segmentos ordenados e sem sobreposição
        for a, b in zip(plan.segments, plan.segments[1:]):
            self.assertLess(a.start, a.end)
            self.assertLessEqual(a.end, b.start + 0.001)

    def test_plan_fallback_micro_cuts_without_silences(self) -> None:
        cfg = anti_copy.AntiCopyConfig(enabled=True, seed=7)
        plan = anti_copy.build_anti_copy_plan(8.0, has_audio=False, silences=[], cfg=cfg, rng=random.Random(7))
        self.assertGreaterEqual(len(plan.cuts_removed), 1)
        self.assertGreaterEqual(len(plan.flip_windows), 1)

    def test_overlay_png_and_ffmpeg_cmd_generation(self) -> None:
        cfg = anti_copy.AntiCopyConfig(
            enabled=True,
            overlay_text="@roberta",
            overlay_opacity=0.11,
            clean_metadata=True,
            seed=11,
        )
        plan = anti_copy.build_anti_copy_plan(9.0, has_audio=True, silences=[(2.0, 2.6)], cfg=cfg, rng=random.Random(11))

        with tempfile.TemporaryDirectory() as tmp:
            ov = anti_copy.build_overlay_png(Path(tmp) / "marca.png", 360, 640, text=cfg.overlay_text, opacity=cfg.overlay_opacity, seed=plan.overlay_seed)
            raw = ov.read_bytes()
            self.assertTrue(raw.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertGreater(len(raw), 100)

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
            self.assertIn("hflip", fc)
            self.assertIn("hue=h=", fc)
            self.assertIn("eq=brightness=", fc)
            self.assertIn("trim=start=", fc)
            self.assertIn("atrim=start=", fc)
            self.assertIn("concat=n=", fc)
            self.assertIn("overlay=0:0:shortest=1:format=auto", fc)
            self.assertIn("-map_metadata", cmd)
            self.assertIn("-map_chapters", cmd)
            self.assertIn("+bitexact", cmd)

    def test_apply_anti_copy_atomic_inplace_and_clean_metadata(self) -> None:
        fake_core = _make_fake_core()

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
                 mock.patch.object(anti_copy, "detect_silences", return_value=[(2.0, 2.6)]), \
                 mock.patch("subprocess.Popen", side_effect=_fake_popen), \
                 mock.patch.object(fake_core, "exiftool_clean") as m_clean:
                out_p, plan = anti_copy.apply_anti_copy(vid, cfg=anti_copy.AntiCopyConfig(enabled=True, seed=99))
                self.assertEqual(out_p, vid)
                self.assertEqual(vid.read_bytes(), b"NEW_UNIQUIFIED_VIDEO")
                self.assertGreaterEqual(len(plan.segments), 3)
                self.assertEqual(m_clean.call_count, 1)

            # Nenhum arquivo temporário deve restar na pasta
            self.assertEqual(list(Path(tmp).glob("*.anticopy_tmp*")), [])

    def test_config_roundtrip_backcompat(self) -> None:
        c = anti_copy.AntiCopyConfig.from_dict({})
        self.assertFalse(c.enabled)
        self.assertTrue(c.hsl_shift)
        self.assertTrue(c.mirror_base)
        self.assertTrue(c.random_unmirror_flips)
        self.assertTrue(c.micro_cuts_silences)
        self.assertTrue(c.light_overlay)
        self.assertTrue(c.clean_metadata)
        c2 = anti_copy.AntiCopyConfig.from_dict(c.to_dict())
        self.assertEqual(c2.to_dict(), c.to_dict())


if __name__ == "__main__":
    unittest.main()
