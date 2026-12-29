"""Testes unitários da Etapa 1: ModelProfile (folha/3x4), flow_queue e video_tools."""
from __future__ import annotations

import dataclasses
import json
import random
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import flow_queue
import profiles
import video_tools


def _install_fake_core_if_needed() -> None:
    try:
        import core  # noqa: F401
        return
    except ModuleNotFoundError:
        pass

    c = types.ModuleType("core")

    class Cancelled(Exception):
        pass

    @dataclasses.dataclass
    class VideoInfo:
        width: int = 1080
        height: int = 1920
        fps: float = 30.0
        duration: float = 8.0
        has_audio: bool = True

    @dataclasses.dataclass
    class TextSettings:
        mode: str = "write"
        text: str = ""

    c.FFMPEG = "ffmpeg"
    c.Cancelled = Cancelled
    c.VideoInfo = VideoInfo
    c.TextSettings = TextSettings
    c.encode_args = lambda clean=True: ["-c:v", "libx264", "-movflags", "+faststart"]
    c.probe = lambda path: VideoInfo(width=1080, height=1920, fps=30.0, duration=8.0, has_audio=True)
    c.detect_cut = lambda path, info=None: 3.2
    c.exiftool_clean = lambda path: None
    c.render_text_layer = lambda w, h, ts: None
    sys.modules["core"] = c


class TestEtapa1VideoAndFlow(unittest.TestCase):
    def test_profile_identity_photos_and_backcompat(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            # Simula perfil.json legado sem sheet_photo / portrait_3x4
            legacy_dir = base / "modelo-antiga"
            legacy_dir.mkdir(parents=True)
            (legacy_dir / "perfil.json").write_text(
                json.dumps({"id": "modelo-antiga", "name": "Antiga"}),
                encoding="utf-8",
            )
            loaded = profiles.load_profile("modelo-antiga", base_dir=base)
            self.assertEqual(loaded.sheet_photo, "")
            self.assertEqual(loaded.portrait_3x4, "")
            self.assertEqual(loaded.get_flow_session_dir(base_dir=base), legacy_dir / "flow_browser")

            sheet_src = base / "folha_orig.png"
            p34_src = base / "3x4_orig.jpg"
            sheet_src.write_bytes(b"PNGDATA")
            p34_src.write_bytes(b"JPGDATA")

            saved_sheet = profiles.set_identity_photo(loaded, sheet_src, "sheet", base_dir=base)
            saved_3x4 = profiles.set_identity_photo(loaded, p34_src, "3x4", base_dir=base)
            self.assertTrue(Path(saved_sheet).exists())
            self.assertTrue(Path(saved_3x4).exists())

            reloaded = profiles.load_profile("modelo-antiga", base_dir=base)
            self.assertEqual(reloaded.sheet_photo, saved_sheet)
            self.assertEqual(reloaded.portrait_3x4, saved_3x4)

    def test_flow_queue_crud_claims_and_atomic_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            q_path = Path(tmp) / "flow_queue.json"
            q = flow_queue.FlowQueue()
            added = q.add_references(["/tmp/ref1.jpg", "/tmp/ref2.jpg", "/tmp/ref1.jpg"], dedupe=True)
            self.assertEqual(len(added), 2)

            q.apply_prompt_to_all("Prompt customizado de teste")
            self.assertEqual(q.items[0].prompt, "Prompt customizado de teste")

            claimed = q.claim_next()
            self.assertIsNotNone(claimed)
            self.assertEqual(claimed.status, "running")
            self.assertTrue(bool(claimed.claim_token))

            # Não remove item running
            self.assertFalse(q.remove(0))

            # Salva com 1 item running -> ao recarregar deve voltar para queued
            q.save(q_path)
            self.assertFalse(q_path.with_suffix(".json.tmp").exists())
            loaded = flow_queue.FlowQueue.load(q_path)
            self.assertEqual(len(loaded.items), 2)
            self.assertEqual(loaded.items[0].status, "queued")
            self.assertEqual(loaded.items[0].claim_token, "")

            # Release para done
            c2 = loaded.claim_next()
            self.assertIsNotNone(c2)
            ok = loaded.release_claim(c2.id, c2.claim_token, "done", output_paths=["/tmp/out1.png"])
            self.assertTrue(ok)
            self.assertEqual(c2.status, "done")
            self.assertEqual(c2.output_paths, ["/tmp/out1.png"])

            delay = loaded.compute_delay_seconds(rng=random.Random(7))
            self.assertTrue(loaded.config.delay_min_seconds <= delay <= loaded.config.delay_max_seconds)

    def test_video_tools_scene_split_and_swap_cmds(self) -> None:
        _install_fake_core_if_needed()

        cmd_ext = video_tools.build_extract_scene_cmd(
            "in.mp4",
            start=3.2,
            end=None,
            out_path="out_cena2.mp4",
            keep_audio=True,
            ffmpeg_bin="ffmpeg",
            encode_args=["-c:v", "libx264"],
        )
        self.assertIn("-ss", cmd_ext)
        self.assertIn("3.2000", cmd_ext)
        self.assertIn("0:a:0?", cmd_ext)
        self.assertNotIn("-filter_complex", cmd_ext)

        cmd_ext_txt = video_tools.build_extract_scene_cmd(
            "in.mp4",
            start=2.5,
            end=None,
            out_path="out_cena2_txt.mp4",
            keep_audio=True,
            width=1080,
            height=1920,
            fps=30.0,
            overlay_png="cap.png",
            remove_boxes=[(100, 300, 900, 440)],
            ffmpeg_bin="ffmpeg",
            encode_args=["-c:v", "libx264"],
        )
        fc_ext = cmd_ext_txt[cmd_ext_txt.index("-filter_complex") + 1]
        self.assertIn("delogo=x=98:y=298:w=804:h=144", fc_ext)
        self.assertIn("overlay=0:0:shortest=1:format=auto", fc_ext)

        cmd_swap_1 = video_tools.build_swap_video_cmd(
            "ref.mp4",
            "model.mp4",
            "out1.mp4",
            width=1080,
            height=1920,
            fps=30.0,
            ref_duration=8.0,
            model_duration=2.0,
            cut=3.5,
            replace_part="first",
            fit="cover",
            ffmpeg_bin="ffmpeg",
            encode_args=["-c:v", "libx264"],
        )
        self.assertIn("-stream_loop", cmd_swap_1)
        fc1 = cmd_swap_1[cmd_swap_1.index("-filter_complex") + 1]
        self.assertIn("[v_new][v_keep]concat=n=2:v=1:a=0[base]", fc1)

        cmd_swap_2 = video_tools.build_swap_video_cmd(
            "ref.mp4",
            "model.mp4",
            "out2.mp4",
            width=1080,
            height=1920,
            fps=30.0,
            ref_duration=8.0,
            model_duration=6.0,
            cut=3.0,
            replace_part="second",
            fit="contain",
            duration_mode="model_full",
            ffmpeg_bin="ffmpeg",
            encode_args=["-c:v", "libx264"],
        )
        self.assertNotIn("-stream_loop", cmd_swap_2)
        fc2 = cmd_swap_2[cmd_swap_2.index("-filter_complex") + 1]
        self.assertIn("[v_keep][v_new]concat=n=2:v=1:a=0[base]", fc2)
        self.assertIn("pad=1080:1920", fc2)
        self.assertNotIn("delogo=", fc2)

        # Delogo em cena mantida quando há caixas detectadas (com guardrail >35% e zero delogo quando vazio)
        self.assertEqual(video_tools.build_delogo_chain_for_boxes([], 1080, 1920), "")
        self.assertEqual(video_tools.build_delogo_chain_for_boxes([(0, 0, 1080, 1200)], 1080, 1920), "")
        cmd_swap_delogo = video_tools.build_swap_video_cmd(
            "ref.mp4",
            "model.mp4",
            "out_delogo.mp4",
            width=1080,
            height=1920,
            fps=30.0,
            ref_duration=8.0,
            model_duration=4.0,
            cut=3.0,
            replace_part="first",
            remove_boxes=[(120, 420, 960, 560)],
            ffmpeg_bin="ffmpeg",
            encode_args=["-c:v", "libx264"],
        )
        fc_delogo = cmd_swap_delogo[cmd_swap_delogo.index("-filter_complex") + 1]
        self.assertIn("delogo=x=118:y=418:w=844:h=144", fc_delogo)

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            v1 = base / "reel_ref.mp4"
            v2 = base / "modelo.mp4"
            v1.write_bytes(b"fake_mp4")
            v2.write_bytes(b"fake_mp4")

            import core

            fake_proc = mock.Mock(returncode=0, stderr="")
            fake_info = core.VideoInfo(width=1080, height=1920, fps=30.0, duration=8.0, has_audio=True)
            with (
                mock.patch("subprocess.run", return_value=fake_proc) as m_run,
                mock.patch.dict(
                    core.__dict__,
                    {
                        "probe": lambda path: fake_info,
                        "detect_cut": lambda path, info=None: 3.2,
                        "exiftool_clean": lambda path: None,
                        "encode_args": lambda clean=True: ["-c:v", "libx264", "-movflags", "+faststart"],
                        "render_text_layer": lambda w, h, ts: None,
                    },
                ),
            ):
                items = [video_tools.SceneSplitItem(video_path=str(v1))]
                res = video_tools.split_scenes_batch(items, base / "out_split", export_first=True)
                self.assertEqual(res["ok"], 1)
                self.assertEqual(res["failed"], 0)
                self.assertEqual(items[0].status, "Pronto")
                self.assertTrue(items[0].out_second_path.endswith("reel_ref_cena2.mp4"))
                self.assertTrue(items[0].out_first_path.endswith("reel_ref_cena1.mp4"))
                self.assertEqual(m_run.call_count, 2)

                swap_item = video_tools.SwapVideoItem(ref_reel=str(v1), model_video=str(v2), replace_part="second")
                out_swap = video_tools.render_swap_video(swap_item, base / "out_swap" / "final.mp4")
                self.assertEqual(out_swap.name, "final.mp4")
                self.assertEqual(swap_item.status, "Pronto")

    def test_flow_browser_blockers_ingredients_and_retries(self) -> None:
        import flow_browser

        msg_a, k_a = flow_browser.detect_flow_blocker("https://accounts.google.com/v3/signin")
        self.assertEqual(k_a, "auth")
        self.assertTrue(bool(msg_a))

        msg_c, k_c = flow_browser.detect_flow_blocker("https://labs.google/fx/tools/flow", "You are out of credits")
        self.assertEqual(k_c, "credits")
        self.assertTrue(bool(msg_c))

        msg_p, k_p = flow_browser.detect_flow_blocker("https://labs.google/fx/tools/flow", "This prompt violates our policies")
        self.assertEqual(k_p, "policy")
        self.assertTrue(bool(msg_p))

        msg_ok, k_ok = flow_browser.detect_flow_blocker("https://labs.google/fx/tools/flow", "Project ready")
        self.assertIsNone(msg_ok)
        self.assertEqual(k_ok, "")

        # Rodapé "A geração vai usar 0 créditos" (Nano Banana 3 / 1k / Baixo / x4) NÃO pode disparar blocker
        msg_zero, k_zero = flow_browser.detect_flow_blocker(
            "https://labs.google/fx/tools/flow",
            "Imagem Vídeo 9:16 Nano Banana 3 1k Baixo x4 A geração vai usar 0 créditos",
        )
        self.assertIsNone(msg_zero)
        self.assertEqual(k_zero, "")

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sheet = base / "folha.png"
            p34 = base / "3x4.jpg"
            ref = base / "ref1.jpg"
            for f in (sheet, p34, ref):
                f.write_bytes(b"IMG")

            ings = flow_browser.collect_ingredients(str(sheet), str(p34), str(ref))
            self.assertEqual(ings, [str(sheet), str(p34), str(ref)])

            with self.assertRaises(ValueError):
                flow_browser.collect_ingredients("", "", str(ref))

            class _FakeFlowDriver:
                def __init__(self, fail_times=0, exc_cls=None):
                    self.fail_times = fail_times
                    self.exc_cls = exc_cls
                    self.calls = 0
                    self.last_kwargs = {}

                def generate_item(self, ingredients, prompt, out_dir, **kwargs):
                    self.calls += 1
                    self.last_kwargs = dict(kwargs)
                    if self.exc_cls is not None:
                        raise self.exc_cls("blocked")
                    if self.fail_times > 0:
                        self.fail_times -= 1
                        raise RuntimeError("Timeout transitório")
                    return [str(Path(out_dir) / "gerado.png")]

            cfg = flow_queue.FlowConfig(max_retries=2)
            # Garante padrão fixo solicitado: Imagem | 9:16 | Nano Banana 3 | 1k | Baixo | x4
            self.assertEqual(cfg.mode, "image")
            self.assertEqual(cfg.aspect_ratio, "9:16")
            self.assertEqual(cfg.model_name, "Nano Banana 3")
            self.assertEqual(cfg.resolution, "1k")
            self.assertEqual(cfg.thinking_level, "Baixo")
            self.assertEqual(cfg.batch_count, 4)

            # Garante retrocompatibilidade ao carregar flow_queue.json legado sem os campos novos
            legacy_q = base / "legacy_flow_queue.json"
            legacy_q.write_text(
                json.dumps({"versao": 1, "config": {"mode": "image", "aspect_ratio": "9:16"}, "items": []}),
                encoding="utf-8",
            )
            loaded_legacy = flow_queue.FlowQueue.load(legacy_q)
            self.assertEqual(loaded_legacy.config.model_name, "Nano Banana 3")
            self.assertEqual(loaded_legacy.config.resolution, "1k")
            self.assertEqual(loaded_legacy.config.thinking_level, "Baixo")
            self.assertEqual(loaded_legacy.config.batch_count, 4)

            item = flow_queue.FlowJobItem(ref_image=str(ref), prompt="Teste")

            # Retry transitório recupera na 2ª tentativa e repassa todos os parâmetros do padrão Flow
            with mock.patch("time.sleep"):
                drv_ok = _FakeFlowDriver(fail_times=1)
                outs = flow_browser.generate_with_retries(
                    drv_ok, item, cfg, sheet_photo=str(sheet), portrait_3x4=str(p34), out_dir=base / "out"
                )
                self.assertEqual(drv_ok.calls, 2)
                self.assertEqual(len(outs), 1)
                self.assertEqual(drv_ok.last_kwargs["mode"], "image")
                self.assertEqual(drv_ok.last_kwargs["aspect_ratio"], "9:16")
                self.assertEqual(drv_ok.last_kwargs["model_name"], "Nano Banana 3")
                self.assertEqual(drv_ok.last_kwargs["resolution"], "1k")
                self.assertEqual(drv_ok.last_kwargs["thinking_level"], "Baixo")
                self.assertEqual(drv_ok.last_kwargs["batch_count"], 4)

                # Blocker de conta/créditos não faz retry
                drv_blk = _FakeFlowDriver(exc_cls=flow_browser.FlowBlockerDetected)
                with self.assertRaises(flow_browser.FlowBlockerDetected):
                    flow_browser.generate_with_retries(
                        drv_blk, item, cfg, sheet_photo=str(sheet), portrait_3x4=str(p34), out_dir=base / "out"
                    )
                self.assertEqual(drv_blk.calls, 1)

    def test_flow_sop_resilience_identity_policy_fallback_and_kit(self) -> None:
        import flow_browser

        # 1) Verificação de humano / CAPTCHA -> para imediatamente ("captcha")
        msg_cap, k_cap = flow_browser.detect_flow_blocker(
            "https://flow.google.com/", "Verificação de humano: marque não sou um robô"
        )
        self.assertEqual(k_cap, "captcha")
        self.assertTrue(bool(msg_cap))

        # 2) Atividade incomum -> tipo separado para cooldown sem rajada
        msg_un, k_un = flow_browser.detect_flow_blocker(
            "https://flow.google.com/", "Detectamos atividade incomum na sua conta"
        )
        self.assertEqual(k_un, "unusual_activity")
        self.assertTrue(bool(msg_un))

        # 3) Limite de modelo -> permite fallback para Nano Banana 2.1
        msg_lim, k_lim = flow_browser.detect_flow_blocker(
            "https://flow.google.com/", "Daily limit reached for this model"
        )
        self.assertEqual(k_lim, "model_limit")
        self.assertTrue(bool(msg_lim))

        # 4) Prompt com âncora de identidade (sem duplicar) + ajustes de política 2..5
        anchor = "honey-blonde long wavy hair, blue eyes, light freckles, no tattoos"
        built = flow_queue.build_identity_prompt(flow_queue.DEFAULT_FLOW_PROMPT, anchor)
        self.assertIn(anchor, built)
        self.assertEqual(flow_queue.build_identity_prompt(built, anchor), built)
        tweaked = flow_queue.apply_policy_tweak(built, 2)
        self.assertNotEqual(tweaked, built)
        self.assertIn("neckline", tweaked)

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sheet = base / "folha-1.png"
            p34 = base / "folha-2-3x4.png"
            ref = base / "cena.jpg"
            for f in (sheet, p34, ref):
                f.write_bytes(b"IMG")

            # Sem folha -> proibido gerar
            with self.assertRaises(ValueError):
                flow_browser.collect_ingredients("", str(p34), str(ref), include_3x4=True, require_sheet=True)

            # Com folha e include_3x4=False -> sobe apenas [Folha, Ref]
            ings_no34 = flow_browser.collect_ingredients(str(sheet), str(p34), str(ref), include_3x4=False)
            self.assertEqual(ings_no34, [str(sheet), str(ref)])

            # identity_prompt salvo e recarregado em ModelProfile
            prof = profiles.create_profile("Roberta", base_dir=base)
            prof.identity_prompt = anchor
            profiles.save_profile(prof, base_dir=base)
            reloaded = profiles.load_profile(prof.id, base_dir=base)
            self.assertEqual(reloaded.identity_prompt, anchor)

            # Fallback Nano Banana 3 -> Nano Banana 2.1 + gravação de prompts_kit.txt
            class _FallbackDriver:
                def __init__(self):
                    self.models_seen = []
                    self.prompts_seen = []

                def generate_item(self, ingredients, prompt, out_dir, **kwargs):
                    self.models_seen.append(kwargs.get("model_name"))
                    self.prompts_seen.append(prompt)
                    if kwargs.get("model_name") == "Nano Banana 3":
                        raise flow_browser.FlowModelLimitReached("Limite diário atingido")
                    out_f = Path(out_dir) / "flow_cena_1_2k.png"
                    out_f.parent.mkdir(parents=True, exist_ok=True)
                    out_f.write_bytes(b"PNG")
                    return [str(out_f)]

            cfg = flow_queue.FlowConfig()
            item = flow_queue.FlowJobItem(ref_image=str(ref), prompt=flow_queue.DEFAULT_FLOW_PROMPT)
            drv_fb = _FallbackDriver()
            outs = flow_browser.generate_with_retries(
                drv_fb,
                item,
                cfg,
                sheet_photo=str(sheet),
                portrait_3x4=str(p34),
                out_dir=base / "kit",
                identity_anchor=anchor,
                model_label="Roberta",
            )
            self.assertEqual(drv_fb.models_seen, ["Nano Banana 3", "Nano Banana 2.1"])
            self.assertIn(anchor, drv_fb.prompts_seen[0])
            self.assertEqual(len(outs), 1)
            kit_txt = (base / "kit" / "prompts_kit.txt").read_text(encoding="utf-8")
            self.assertIn("Nano Banana 2.1", kit_txt)
            self.assertIn("Roberta", kit_txt)

            # Recusa por política: tenta 5x ajustando 1 detalhe mínimo e grava FALHADO NO FLOW no JSON
            class _AlwaysRefusedDriver:
                def __init__(self):
                    self.prompts = []

                def generate_item(self, ingredients, prompt, out_dir, **kwargs):
                    self.prompts.append(prompt)
                    raise flow_browser.FlowGenerationRefused("policy violation")

            drv_pol = _AlwaysRefusedDriver()
            fail_json = prof.get_flow_failures_path(base_dir=base)
            with mock.patch("time.sleep"):
                with self.assertRaises(flow_browser.FlowGenerationRefused) as ctx:
                    flow_browser.generate_with_retries(
                        drv_pol,
                        item,
                        cfg,
                        sheet_photo=str(sheet),
                        portrait_3x4=str(p34),
                        out_dir=base / "kit",
                        identity_anchor=anchor,
                        model_label="Roberta",
                        failures_json_path=fail_json,
                    )
            self.assertIn("FALHADO NO FLOW", str(ctx.exception))
            self.assertEqual(len(drv_pol.prompts), 5)
            self.assertEqual(len(set(drv_pol.prompts)), 5)
            fail_data = json.loads(fail_json.read_text(encoding="utf-8"))
            self.assertEqual(fail_data["falhas"][0]["status"], "FALHADO NO FLOW")
            self.assertEqual(fail_data["falhas"][0]["attempts"], 5)

            # Atividade incomum -> recarrega página, aguarda cooldown (mocked) e recupera
            class _UnusualOnceDriver:
                def __init__(self):
                    self.calls = 0
                    self.reloaded = 0

                def reload_page(self):
                    self.reloaded += 1

                def generate_item(self, ingredients, prompt, out_dir, **kwargs):
                    self.calls += 1
                    if self.calls == 1:
                        raise flow_browser.FlowUnusualActivity("Atividade incomum")
                    return [str(base / "ok.png")]

            drv_un = _UnusualOnceDriver()
            with mock.patch("time.sleep"):
                outs_un = flow_browser.generate_with_retries(
                    drv_un,
                    item,
                    cfg,
                    sheet_photo=str(sheet),
                    portrait_3x4=str(p34),
                    out_dir=base / "kit",
                    write_prompt_kit=False,
                )
            self.assertEqual(drv_un.reloaded, 1)
            self.assertEqual(drv_un.calls, 2)
            self.assertEqual(len(outs_un), 1)


if __name__ == "__main__":
    unittest.main()
