"""Testes unitários do módulo Postador em Massa (poster_queue + ig_poster_browser)."""
from __future__ import annotations

import json
import random
import tempfile
import unittest
from pathlib import Path

import ig_poster_browser
import poster_queue


class _FakeDriver:
    def __init__(self, fail_times: int = 0, challenge: bool = False) -> None:
        self.fail_times = fail_times
        self.challenge = challenge
        self.calls: list[tuple[str, str, str]] = []

    def upload_reel(self, video_path: str, caption: str, first_comment: str = "", status_cb=None) -> None:
        if self.challenge:
            raise ig_poster_browser.ChallengeDetected("Checkpoint detectado.")
        if self.fail_times > 0:
            self.fail_times -= 1
            raise RuntimeError("Timeout transitório de UI")
        self.calls.append((video_path, caption, first_comment))


class TestPosterModule(unittest.TestCase):
    def test_queue_crud_and_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            q_path = Path(tmp) / "queue.json"
            q = poster_queue.PostQueue()
            q.add_videos(["/tmp/v1.mp4", "/tmp/v2.mp4"], default_caption="oi")
            self.assertEqual(len(q.items), 2)
            q.move_down(0)
            self.assertTrue(q.items[0].video_path.endswith("v2.mp4"))
            q.duplicate(0)
            self.assertEqual(len(q.items), 3)
            q.items[0].status = "running"
            q.save(q_path)

            loaded = poster_queue.PostQueue.load(q_path)
            self.assertEqual(len(loaded.items), 3)
            # running salvo no disco volta para queued ao reabrir
            self.assertEqual(loaded.items[0].status, "queued")

    def test_import_from_reelsproj(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            out_dir = base / "Reels Editados"
            out_dir.mkdir()
            (out_dir / "reel_lote_001.mp4").write_bytes(b"mp4")
            proj = base / "proj.reelsproj"
            proj.write_text(json.dumps({
                "formato": "editor-de-reels/projeto",
                "versao": 1,
                "info": {"batch": {"items": [{"text_blocks": [{"text": "Frase teste 🔥"}]}]}},
                "reels": [],
            }), encoding="utf-8")

            q = poster_queue.PostQueue()
            added = q.import_from_reelsproj(proj)
            self.assertEqual(len(added), 1)
            self.assertEqual(added[0].caption, "Frase teste 🔥")
            self.assertTrue(added[0].video_path.endswith("reel_lote_001.mp4"))

    def test_scheduler_interval_and_jitter(self) -> None:
        cfg = poster_queue.SchedulerConfig(min_interval_minutes=60, max_interval_minutes=90, jitter_seconds=120)
        q = poster_queue.PostQueue(items=[poster_queue.QueueItem(video_path="a.mp4")], config=cfg)
        rng = random.Random(42)
        nxt, delay = q.schedule_next_item(rng=rng)
        self.assertIsNotNone(nxt)
        self.assertTrue(60 * 60 - 120 <= delay <= 90 * 60 + 120)
        self.assertTrue(bool(nxt.scheduled_for))

    def test_detect_challenge_and_retries(self) -> None:
        self.assertIsNotNone(ig_poster_browser.detect_challenge("https://www.instagram.com/challenge/123/"))
        self.assertIsNotNone(ig_poster_browser.detect_challenge("https://www.instagram.com/", "Action Blocked"))
        self.assertIsNone(ig_poster_browser.detect_challenge("https://www.instagram.com/", "Feed normal"))

        with tempfile.TemporaryDirectory() as tmp:
            vid = Path(tmp) / "ok.mp4"
            vid.write_bytes(b"mp4")
            item = poster_queue.QueueItem(video_path=str(vid), caption="legenda", first_comment="link na bio")
            cfg = poster_queue.SchedulerConfig(max_retries=2)

            # Retry com sucesso na 2ª tentativa (fail_times=1)
            drv = _FakeDriver(fail_times=1)
            ig_poster_browser.publish_with_retries(drv, item, cfg)
            self.assertEqual(len(drv.calls), 1)
            self.assertEqual(item.retries, 1)

            # ChallengeDetected não faz retry, propaga imediatamente
            drv_ch = _FakeDriver(challenge=True)
            with self.assertRaises(ig_poster_browser.ChallengeDetected):
                ig_poster_browser.publish_with_retries(drv_ch, item, cfg)

    def test_apply_comment_and_overdue(self) -> None:
        from datetime import datetime, timedelta

        cfg = poster_queue.SchedulerConfig(min_interval_minutes=60, max_interval_minutes=90)
        q = poster_queue.PostQueue(
            items=[
                poster_queue.QueueItem(video_path="a.mp4", status="posted", posted_at=(datetime.now() - timedelta(minutes=100)).isoformat(timespec="seconds")),
                poster_queue.QueueItem(video_path="b.mp4", status="queued"),
            ],
            config=cfg,
        )
        n = q.apply_comment_to_all("O link tá na bio 🔗")
        self.assertEqual(n, 2)
        self.assertEqual(q.items[1].first_comment, "O link tá na bio 🔗")
        overdue, mins = q.is_overdue_for_post()
        self.assertTrue(overdue)
        self.assertGreaterEqual(mins, 90)

        q2 = poster_queue.PostQueue(
            items=[poster_queue.QueueItem(video_path="c.mp4", status="queued")],
            config=cfg,
            last_posted_at=(datetime.now() - timedelta(minutes=40)).isoformat(timespec="seconds"),
        )
        overdue2, mins2 = q2.is_overdue_for_post()
        self.assertFalse(overdue2)
        self.assertGreaterEqual(mins2, 39)
        _, delay2 = q2.schedule_next_item(rng=random.Random(1))
        self.assertLessEqual(delay2, 55 * 60)

    def test_multi_account_distribution_and_migration(self) -> None:
        import profiles

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            prof = profiles.create_profile("Modelo Teste", base_dir=base)
            legacy = base / prof.id / "ig_browser"
            legacy.mkdir(parents=True)
            (legacy / "cookies.txt").write_text("sessao_ok", encoding="utf-8")

            migrated = profiles.migrate_legacy_ig_browser(prof, account_id="principal", base_dir=base)
            self.assertTrue((migrated / "cookies.txt").exists())
            self.assertFalse(legacy.exists())

            q = poster_queue.PostQueue()
            a1 = q.add_account("@conta1", label="Conta 1")
            a2 = q.add_account("@conta2", label="Conta 2")
            q.add_videos(["/tmp/1.mp4", "/tmp/2.mp4", "/tmp/3.mp4", "/tmp/4.mp4"])
            q.distribute_pending()

            c1 = sum(1 for it in q.items if it.assigned_account_id == a1.account_id)
            c2 = sum(1 for it in q.items if it.assigned_account_id == a2.account_id)
            self.assertEqual((c1, c2), (2, 2))

            # Claim atômico sem duplicidade
            claimed = q.claim_next_for_account(a1.account_id)
            self.assertIsNotNone(claimed)
            self.assertEqual(claimed.status, "running")
            self.assertTrue(bool(claimed.claim_token))

            # Checkpoint na conta 1 redistribui apenas os queued dela para conta 2, sem tocar no running
            q.set_account_status(a1.account_id, "checkpoint", redistribute=True)
            self.assertEqual(claimed.status, "running")
            self.assertEqual(claimed.assigned_account_id, a1.account_id)
            queued_on_a2 = [it for it in q.items if it.status == "queued" and it.assigned_account_id == a2.account_id]
            self.assertEqual(len(queued_on_a2), 3)

            q.release_claim(claimed.id, claimed.claim_token, "posted")
            self.assertEqual(claimed.status, "posted")

            q_file = base / "poster_queue.json"
            q.save(q_file)
            loaded = poster_queue.PostQueue.load(q_file)
            self.assertEqual(len(loaded.accounts), 2)
            self.assertEqual(loaded.items[0].status, "posted")


if __name__ == "__main__":
    unittest.main()
