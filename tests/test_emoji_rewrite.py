"""Testes unitários de detecção de emojis (simples/compostos/ZWJ/tons de pele) e reescrita exclusiva sobre texto."""
from __future__ import annotations

import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

try:
    import ui_common  # noqa: F401
except ModuleNotFoundError:
    _uic = types.ModuleType("ui_common")
    _uic.load_config = lambda: {}
    _uic.save_config = lambda cfg: None
    sys.modules["ui_common"] = _uic

import emojis
import gemini_helper
import profiles


class TestEmojiAndTextOnlyRewrite(unittest.TestCase):
    def test_extract_simple_compound_zwj_keycap_and_flags(self) -> None:
        sample = "Oi 🔥 👌🏻 ❤️‍🔥 😮‍💨 👩‍❤️‍👩 🏃🏻‍♀️ 1️⃣ 🇧🇷 ‼️ ⬆️ fim"
        clusters = emojis.extract_emoji_clusters(sample)
        self.assertEqual(
            clusters,
            ["🔥", "👌🏻", "❤️‍🔥", "😮‍💨", "👩‍❤️‍👩", "🏃🏻‍♀️", "1️⃣", "🇧🇷", "‼️", "⬆️"],
        )

        segs = emojis.split_text_and_emojis("Olha 👌🏻 aqui 🇧🇷!")
        self.assertEqual(
            segs,
            [("Olha ", False), ("👌🏻", True), (" aqui ", False), ("🇧🇷", True), ("!", False)],
        )

    def test_describe_emojis_for_ai_detects_restricted_and_compound(self) -> None:
        desc = emojis.describe_emojis_for_ai("Comente 👌🏻 ou 🐍 e veja ❤️‍🔥 na bio 🔗")
        by_em = {d["emoji"]: d for d in desc}
        self.assertTrue(by_em["👌🏻"]["restricted"])
        self.assertTrue(by_em["🐍"]["restricted"])
        self.assertFalse(by_em["❤️‍🔥"]["restricted"])
        self.assertFalse(by_em["🔗"]["restricted"])
        self.assertIn("link", by_em["🔗"]["meaning"])

    def test_rewrite_caption_uses_only_provided_text_and_cleans_output(self) -> None:
        prof = profiles.ModelProfile(id="m1", name="Lauren")
        prof.ai_config.extra_instructions = "Sempre colocar 🔗 antes de link na bio"

        captured_prompts: list[str] = []

        def fake_gemini(prompt: str, api_key=None) -> str:
            captured_prompts.append(prompt)
            return "Ela tem cara de santa 👌🏻 mas o p4l_ segredo tá no 🔗 link na bio ❤️‍🔥"

        with mock.patch.object(gemini_helper, "_call_gemini", side_effect=fake_gemini):
            out = gemini_helper.rewrite_caption("Olha isso 👌🏻 com tam@nh 🐍", prof)

        self.assertEqual(len(captured_prompts), 1)
        self.assertIn("EXCLUSIVAMENTE sobre o TEXTO/GANCHO fornecido", captured_prompts[0])
        self.assertIn("👌🏻", captured_prompts[0])
        self.assertIn("🐍", captured_prompts[0])
        # Saída limpa: sem emoji restrito 👌🏻 e sem leetspeak p4l_, preservando ❤️‍🔥 e 🔗
        self.assertNotIn("👌🏻", out)
        self.assertNotIn("p4l_", out)
        self.assertIn("❤️‍🔥", out)
        self.assertIn("🔗", out)

    def test_rewrite_reelsproj_hooks_ignores_missing_media_and_preserves_layout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            src = base / "proj.reelsproj"
            dst = base / "proj_out.reelsproj"
            payload = {
                "formato": "editor-de-reels/projeto",
                "versao": 1,
                "reels": [
                    {
                        "reel": "nao_existe/video_inexistente.mp4",
                        "photo": "nao_existe/foto_inexistente.jpg",
                        "cut": 4.2,
                        "kenburns": False,
                        "text": {
                            "boxes": [[10, 20, 300, 400]],
                            "layouts": [{"cx": 155.0, "top": 20.0, "size": 52}],
                            "font_size": 52,
                            "color": [255, 255, 255],
                            "rewrite": False,
                            "phrase": "Comente o tam@nh da su4 🐍 ou 👌🏻",
                        },
                    }
                ],
            }
            src.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

            res = gemini_helper.rewrite_reelsproj_hooks(src, dst_path=dst, use_ai=False)
            self.assertEqual(res["total"], 1)
            self.assertEqual(res["kenburns_enabled"], 1)
            self.assertEqual(res["rewritten"], 1)
            self.assertFalse(dst.with_suffix(dst.suffix + ".tmp").exists())

            out = json.loads(dst.read_text(encoding="utf-8"))
            r0 = out["reels"][0]
            self.assertTrue(r0["kenburns"])
            self.assertTrue(r0["text"]["rewrite"])
            self.assertEqual(r0["text"]["boxes"], [[10, 20, 300, 400]])
            self.assertEqual(r0["text"]["layouts"], [{"cx": 155.0, "top": 20.0, "size": 52}])
            self.assertEqual(r0["text"]["font_size"], 52)
            self.assertEqual(r0["text"]["color"], [255, 255, 255])
            self.assertEqual(r0["reel"], "nao_existe/video_inexistente.mp4")
            self.assertEqual(r0["photo"], "nao_existe/foto_inexistente.jpg")
            self.assertNotIn("tam@nh", r0["text"]["phrase"])
            self.assertNotIn("🐍", r0["text"]["phrase"])
            self.assertNotIn("👌🏻", r0["text"]["phrase"])

    def test_paragraphs_preserved_across_sanitize_and_wrap(self) -> None:
        from PIL import ImageFont
        import projeto
        from core import text_render

        sample = "“Você liga se ele for mais novo?”\n\nLigo, cadê o numero?"
        self.assertEqual(projeto.sanitize_hook_phrase(sample), sample)
        self.assertEqual(gemini_helper._sanitize_clean_hook(sample), sample)

        lines, _w, _fits = text_render.wrap_text_max_lines(
            sample,
            ImageFont.load_default(),
            16,
            max_width=800,
            max_lines=3,
        )
        self.assertEqual(lines, ["“Você liga se ele for mais novo?”", "", "Ligo, cadê o numero?"])


if __name__ == "__main__":
    unittest.main()
