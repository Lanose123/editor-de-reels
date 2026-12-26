"""Testes das Fases 2.4 e 3 (Flow/Lote/Postador Playwright, UI/UX consistente e AudioCatalog)."""
from __future__ import annotations

import ast
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import audio_catalog
import ig_poster_browser
import poster_queue

RAIZ = Path(__file__).resolve().parent.parent


class TestPhase24And3(unittest.TestCase):
    def test_poster_ui_retired_qtwebengine_and_uses_multi_account_api(self) -> None:
        src = (RAIZ / "poster_ui.py").read_text(encoding="utf-8")
        self.assertNotIn("_post_via_qtwebengine", src)
        self.assertNotIn("QWebEngineView", src)
        self.assertNotIn("QWebEngineProfile", src)
        self.assertIn("claim_next_for_account", src)
        self.assertIn("release_claim", src)
        self.assertIn("get_last_post_time", src)
        self.assertIn("distribute_pending", src)

    def test_phase24_and_31_ui_contracts_present(self) -> None:
        prof_src = (RAIZ / "profile_dialog.py").read_text(encoding="utf-8")
        self.assertIn("identity_prompt_edit", prof_src)

        flow_src = (RAIZ / "flow_ui.py").read_text(encoding="utf-8")
        self.assertIn("cb_include_3x4", flow_src)
        self.assertIn("cb_prefer_2k", flow_src)
        self.assertIn("identity_anchor=identity_anchor", flow_src)
        self.assertIn("failures_json_path=failures_path", flow_src)
        self.assertIn("prompts_kit.txt", flow_src)

        batch_src = (RAIZ / "batch_ui.py").read_text(encoding="utf-8")
        for sym in ("btn_cancel_export", "sl_off_x", "sl_off_y", "_move_queue_item", "_remove_queue_item", "_edit_queue_caption_inline", "_load_rotated_audios_from_catalog"):
            self.assertIn(sym, batch_src)

        app_src = (RAIZ / "app.py").read_text(encoding="utf-8")
        self.assertIn("sb_profile_combo", app_src)

        # Zero sintaxe quebrada em todos os módulos UI alterados
        for fn in ("profile_dialog.py", "flow_ui.py", "batch_ui.py", "poster_ui.py", "app.py", "ui_common.py", "ig_poster_browser.py", "audio_catalog.py"):
            ast.parse((RAIZ / fn).read_text(encoding="utf-8"), filename=fn)

    def test_poster_queue_add_videos_kwargs_and_autodistribute(self) -> None:
        q = poster_queue.PostQueue()
        a1 = q.add_account("@conta1", label="Conta 1")
        a2 = q.add_account("@conta2", label="Conta 2")
        added = q.add_videos(["v1.mp4", "v2.mp4"], caption="Legenda limpa", first_comment="Comenta aí")
        self.assertEqual(len(added), 2)
        self.assertEqual(added[0].caption, "Legenda limpa")
        self.assertEqual(added[0].first_comment, "Comenta aí")
        self.assertEqual({it.assigned_account_id for it in added}, {a1.account_id, a2.account_id})
        self.assertTrue(hasattr(ig_poster_browser.PlaywrightInstagramDriver, "get_last_post_time"))

    def test_audio_catalog_scan_dedupe_rotation_and_cooldown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            aud_dir = root / "assets" / "audios"
            reels_dir = root / "reels-a-serem-usados"
            aud_dir.mkdir(parents=True)
            reels_dir.mkdir(parents=True)

            f1 = aud_dir / "track_a.mp3"
            f2 = aud_dir / "track_b.mp3"
            f3 = reels_dir / "reel_c.mp4"
            f_dup = reels_dir / "track_a_copy.mp3"
            f1.write_bytes(b"AUDIO_A_" * 1000)
            f2.write_bytes(b"AUDIO_B_" * 1000)
            f3.write_bytes(b"VIDEO_C_" * 1000)
            f_dup.write_bytes(b"AUDIO_A_" * 1000)  # mesmo hash que f1

            cat_path = root / "edicoes" / "audio_catalog.json"
            cat = audio_catalog.AudioCatalog(cat_path, root_dir=root)
            found = cat.scan_sources(probe_durations=False, save_after=True)
            # 4 arquivos mas apenas 3 hashes distintos
            self.assertEqual(len(found), 3)
            self.assertTrue(cat_path.exists())

            now = datetime(2026, 12, 26, 12, 0, 0)
            # Marca f1 como usado hoje no perfil "roberta"
            cat.mark_used(f1, scope="roberta", batch_tag="lote01", now=now)

            # Dentro do cooldown de 7 dias (168h), seleção de 2 faixas para "roberta" evita f1
            picked = cat.select_tracks(2, scope="roberta", cooldown_hours=168.0, now=now + timedelta(hours=24))
            picked_ids = {t.track_id for t in picked}
            t1 = cat.get_by_path(f1)
            self.assertIsNotNone(t1)
            self.assertNotIn(t1.track_id, picked_ids)
            self.assertEqual(len(picked), 2)

            # Para outra modelo ("lauren"), f1 NÃO está em cooldown
            self.assertFalse(cat.is_in_cooldown(t1, scope="lauren", cooldown_hours=168.0, now=now + timedelta(hours=24)))

            # Após 8 dias, f1 sai do cooldown para "roberta"
            self.assertFalse(cat.is_in_cooldown(t1, scope="roberta", cooldown_hours=168.0, now=now + timedelta(days=8)))

            # Persistência atômica recarrega corretamente
            cat2 = audio_catalog.AudioCatalog(cat_path, root_dir=root)
            self.assertEqual(len(cat2.tracks), 3)
            self.assertEqual(cat2.tracks[t1.track_id].use_count, 1)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg indisponível")
    def test_audio_norm_filter_executes_cleanly_in_real_ffmpeg(self) -> None:
        af = audio_catalog.build_audio_norm_filter(2.5, fade_in_s=0.03, fade_out_s=0.25)
        self.assertIn("loudnorm=", af)
        self.assertIn("afade=t=in", af)
        self.assertIn("afade=t=out", af)
        with tempfile.TemporaryDirectory() as tmp:
            out_wav = Path(tmp) / "norm.wav"
            cmd = [
                "ffmpeg", "-y", "-v", "error",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=3.0",
                "-af", af,
                str(out_wav),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertTrue(out_wav.exists() and out_wav.stat().st_size > 1000)


if __name__ == "__main__":
    unittest.main()
