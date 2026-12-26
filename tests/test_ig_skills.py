"""Testes unitários de copy, risk score e regressão anti-leetspeak (P0-01)."""
from __future__ import annotations

import sys
import types
import unittest
from unittest.mock import patch

try:
    import ui_common  # noqa: F401
except ModuleNotFoundError:
    _uic = types.ModuleType("ui_common")
    _uic.load_config = lambda: {}
    _uic.save_config = lambda cfg: None
    sys.modules["ui_common"] = _uic

import gemini_helper
import ig_skills


class TestIgSkillsAndCopySafety(unittest.TestCase):
    def test_explicit_cta_reason_has_no_leetspeak(self) -> None:
        score, level, reasons = ig_skills.score_risk("Corre no link na bio agora")
        joined = " ".join(reasons).lower()
        self.assertGreaterEqual(score, 20)
        self.assertIn(level, ("Baixo", "Médio", "Alto"))
        self.assertNotIn("l1nk", joined)
        self.assertNotIn("b1o", joined)
        self.assertNotIn("b10", joined)

    def test_leetspeak_is_penalized_by_score_risk(self) -> None:
        score, _, reasons = ig_skills.score_risk("Veja no l1nk da b1o 😈")
        joined = " ".join(reasons).lower()
        self.assertGreaterEqual(score, 40)
        self.assertIn("leetspeak", joined)

    def test_clean_hook_has_zero_risk(self) -> None:
        score, level, reasons = ig_skills.score_risk(
            "Quando ele acha que eu sou quietinha... a resposta tá na bio 👇",
            has_audio=True,
            duration=6.0,
            clean_metadata=True,
        )
        self.assertEqual(score, 0)
        self.assertEqual(level, "Baixo")
        self.assertTrue(reasons)

    def test_gemini_optimize_queue_prompt_and_sanitization_no_leetspeak(self) -> None:
        captured: dict[str, str] = {}

        def _fake_call(prompt: str, *args, **kwargs) -> str:
            captured["prompt"] = prompt
            return (
                '{"items": [{"idx": 0, "caption": "Olha o l1nk na b1o", '
                '"first_comment": "Corre na b10"}], "dicas": ["Use gancho curto"]}'
            )

        with patch.object(gemini_helper, "_call_gemini", side_effect=_fake_call):
            res = gemini_helper.optimize_poster_queue(
                None,
                [{"video_path": "reel_01.mp4", "caption": "teste", "first_comment": ""}],
            )

        self.assertNotIn("l1nk na b1o", captured["prompt"].lower())
        self.assertEqual(len(res["items"]), 1)
        self.assertEqual(res["items"][0]["caption"], "Olha o link na bio")
        self.assertEqual(res["items"][0]["first_comment"], "Corre na bio")


if __name__ == "__main__":
    unittest.main()
