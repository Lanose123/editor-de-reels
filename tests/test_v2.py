"""Testes dos novos módulos: profiles, photo_editor, ig_skills e batch_create."""
from __future__ import annotations

import unittest
from pathlib import Path
import tempfile

import numpy as np

import batch_create
import ig_skills
import photo_editor
import profiles


class TestV2Modules(unittest.TestCase):
    def test_profiles_crud(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            prof = profiles.create_profile("Bianca", "gótica, gamer", base_dir=base)
            self.assertEqual(prof.name, "Bianca")
            self.assertEqual(prof.niche_style, "gótica, gamer")
            loaded = profiles.load_profile(prof.id, base_dir=base)
            self.assertEqual(loaded.id, prof.id)
            self.assertEqual(len(profiles.list_profiles(base_dir=base)), 1)

    def test_photo_adjustments_shape(self) -> None:
        img = np.full((200, 150, 3), 120, dtype=np.uint8)
        adj = photo_editor.PhotoAdjustments(
            scale=1.2, rotation=15.0, hue=20.0, saturation=1.3, lightness=10.0, contrast=1.1
        )
        out = photo_editor.apply_photo_adjustments(img, adj, out_w=540, out_h=960)
        self.assertEqual(out.shape, (960, 540, 3))

    def test_ig_skills_humanize_and_score(self) -> None:
        raw = "Descubra como mudar\u200b isso — agora!"
        clean = ig_skills.humanize_text(raw)
        self.assertNotIn("\u200b", clean)
        self.assertNotIn("—", clean)
        score, _ = ig_skills.score_hook("Você já percebeu isso hoje?")
        self.assertGreaterEqual(score, 60)

    def test_batch_pair_and_captions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "caps.txt"
            p.write_text("Frase 1\nFrase 2\n", encoding="utf-8")
            caps = batch_create.load_captions_file(p)
            self.assertEqual(caps, ["Frase 1", "Frase 2"])
            items = batch_create.pair_batch_items(["a1.mp3"], ["i1.jpg", "i2.jpg"], caps, mode="combinacoes")
            self.assertEqual(len(items), 4)


if __name__ == "__main__":
    unittest.main()
