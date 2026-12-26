"""Testes unitários das Fases 2.2 (Barramento IPC, Shutdown Ordenado, .reelsproj info.batch) e 2.3 (Catálogo de Modelos e Pré-flight)."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import types
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

try:
    import ui_common  # noqa: F401
except ModuleNotFoundError:
    _cfg_box: dict = {}
    _uic = types.ModuleType("ui_common")
    _uic.load_config = lambda: dict(_cfg_box)
    _uic.save_config = lambda cfg: (_cfg_box.clear(), _cfg_box.update(cfg))
    sys.modules["ui_common"] = _uic

_INJECTED_CORE_STUB = False
try:
    import core as _real_core  # noqa: F401
except ModuleNotFoundError:
    import dataclasses

    _core = types.ModuleType("core")

    @dataclasses.dataclass
    class _TextSettings:
        mode: str = "copy"
        text: str = ""
        phrase: str = ""
        ocr_text: str = ""
        rewrite: bool = False
        boxes: list = dataclasses.field(default_factory=list)
        layouts: list = dataclasses.field(default_factory=list)
        font_size: int = 56
        color: tuple = (255, 255, 255)
        key_color: tuple | None = None

    @dataclasses.dataclass
    class _Job:
        reel: str = ""
        photo: str = ""
        cut: float = 2.0
        fit: str = "cover"
        pos_y: float = 0.5
        kenburns: bool = False
        text: _TextSettings = dataclasses.field(default_factory=_TextSettings)

    _core.TextSettings = _TextSettings
    _core.Job = _Job
    sys.modules["core"] = _core
    _INJECTED_CORE_STUB = True

import app_bus
import gemini_helper
import model_catalog
import profiles
import projeto

if _INJECTED_CORE_STUB:
    sys.modules.pop("core", None)


class TestPhase22IPCAndProjectSchema(unittest.TestCase):
    def test_canonical_events_media_refs_and_atomic_store_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vid = root / "edicoes" / "reel_001.mp4"
            vid.parent.mkdir(parents=True, exist_ok=True)
            vid.write_bytes(b"MP4")

            store_file = root / "edicoes" / "ipc_state.json"
            store = app_bus.IPCStore(store_path=store_file, root_dir=root)
            bus = app_bus.AppBus(store=store)

            seen: list[str] = []
            bus.subscribe("*", lambda ev: seen.append(ev.name))

            bus.emit_profile_changed("roberta", source="app")
            ev_m = bus.emit_media_attached([vid, vid], kind="video", source="criar_lote", target_tools=["postador"])
            bus.emit_queue_updated("postador", 1, source="postador")
            bus.emit_task_progress("batch_export", 0.5, status="Exportando", tool="criar_lote", source="criar_lote")
            bus.request_cancel("batch_export", source="app")

            self.assertEqual(
                seen,
                [
                    app_bus.EVENT_PERFIL_ALTERADO,
                    app_bus.EVENT_MIDIA_ANEXADA,
                    app_bus.EVENT_FILA_ATUALIZADA,
                    app_bus.EVENT_PROGRESSO_TAREFA,
                    app_bus.EVENT_CANCELAMENTO_SOLICITADO,
                ],
            )
            # Deduplicação por caminho relativo canônico
            self.assertEqual(len(store.list_media(kind="video")), 1)
            ref = ev_m.payload["refs"][0]
            self.assertEqual(ref.rel_path, "edicoes/reel_001.mp4")
            self.assertEqual(ref.resolve(root), vid.resolve())

            # Reload a partir do JSON salvo atomicamente
            store2 = app_bus.IPCStore(store_path=store_file, root_dir=root)
            store2.load()
            self.assertEqual(store2.active_profile_id, "roberta")
            self.assertEqual(len(store2.list_media(kind="video")), 1)

    def test_ordered_shutdown_protocol_is_strict_and_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = app_bus.IPCStore(store_path=Path(tmp) / "ipc.json", root_dir=tmp)
            bus = app_bus.AppBus(store=store)
            order: list[str] = []

            # Registra fora de ordem de propósito
            bus.register_shutdown_hook(app_bus.SHUTDOWN_PHASE_PERSIST, "persist", lambda: order.append("persist"))
            bus.register_shutdown_hook(app_bus.SHUTDOWN_PHASE_DRIVERS, "drivers", lambda: order.append("drivers"))
            bus.register_shutdown_hook(app_bus.SHUTDOWN_PHASE_TIMERS, "timers", lambda: order.append("timers"))
            bus.register_shutdown_hook(app_bus.SHUTDOWN_PHASE_VIEWS, "views", lambda: order.append("views"))
            bus.register_shutdown_hook(app_bus.SHUTDOWN_PHASE_CANCEL, "cancel", lambda: order.append("cancel"))

            executed = bus.run_ordered_shutdown(source="test")
            self.assertEqual(order, ["timers", "cancel", "drivers", "views", "persist"])
            self.assertEqual(executed, ["timers", "cancel", "drivers", "views", "persist"])
            # Segunda chamada deve ser no-op idempotente
            self.assertEqual(bus.run_ordered_shutdown(source="test"), [])

    def test_reelsproj_info_batch_schema_normalization_and_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            proj_file = base / "campanha.reelsproj"
            raw_batch = {
                "profile_id": "roberta",
                "audios": [str(base / "audio1.mp3")],
                "images": [str(base / "foto1.jpg")],
                "captions": ["Gancho limpo"],
                "pair_mode": "invalido_legado",
                "items": [
                    {
                        "audio": str(base / "audio1.mp3"),
                        "image": str(base / "foto1.jpg"),
                        "caption": "Gancho limpo",
                        "duration_mode": "fixed",
                        "fixed_duration": 0.1,  # clamp >= 0.5
                        "fit": "estranho",
                        "kenburns": True,
                        "text_blocks": [{"text": "Oi", "color": [255, 255, 0]}],
                    }
                ],
            }
            projeto.salvar(proj_file, jobs=[], info={"batch": raw_batch, "active_tab": 1})
            raw_json = json.loads(proj_file.read_text(encoding="utf-8"))
            self.assertEqual(projeto.validate_project_data(raw_json), [])
            self.assertEqual(raw_json["info"]["batch"]["schema_version"], projeto.BATCH_SCHEMA_VERSION)
            self.assertEqual(raw_json["info"]["batch"]["pair_mode"], "ordem")
            self.assertEqual(raw_json["info"]["batch"]["items"][0]["audio"], "audio1.mp3")
            self.assertEqual(raw_json["info"]["batch"]["items"][0]["fixed_duration"], 0.5)
            self.assertEqual(raw_json["info"]["batch"]["items"][0]["fit"], "cover")

            jobs, _, info = projeto.carregar(proj_file)
            self.assertEqual(jobs, [])
            self.assertEqual(info["batch"]["schema_version"], projeto.BATCH_SCHEMA_VERSION)


class TestPhase23ModelCatalogAndPreflight(unittest.TestCase):
    def test_catalog_purposes_metadata_and_fallback_chain(self) -> None:
        copy_models = model_catalog.list_models(purpose=model_catalog.PURPOSE_COPY_REWRITE)
        vision_models = model_catalog.list_models(purpose=model_catalog.PURPOSE_VISION_OCR)
        flow_models = model_catalog.list_models(purpose=model_catalog.PURPOSE_IMAGE_FLOW)

        self.assertGreaterEqual(len(copy_models), 4)
        self.assertGreaterEqual(len(vision_models), 2)
        self.assertGreaterEqual(len(flow_models), 2)

        for spec in copy_models + vision_models + flow_models:
            self.assertTrue(spec.id and spec.label and spec.provider)
            self.assertGreater(spec.timeout_s, 0)
            self.assertIn(spec.status, ("active", "fallback", "experimental", "deprecated"))

        chain = model_catalog.build_fallback_chain("gemini-3.8-flash", purpose=model_catalog.PURPOSE_COPY_REWRITE)
        ids = [s.id for s in chain]
        self.assertEqual(ids[0], "gemini-3.8-flash")
        self.assertEqual(ids[1], "gemini-3.6-flash")
        self.assertEqual(len(ids), len(set(ids)))

    def test_profile_task_model_persistence_and_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            prof = profiles.create_profile("Roberta Teste", base_dir=base)
            prof.ai_config.fast_model = "gemini-3.1-flash-lite"
            prof.ai_config.strong_model = "gemini-3.8-flash"
            prof.ai_config.flow_model = "Nano Banana 2.1"
            profiles.save_profile(prof, base_dir=base)

            reloaded = profiles.load_profile(prof.id, base_dir=base)
            self.assertEqual(gemini_helper.resolve_model_for_task(model_catalog.TASK_BATCH_FAST, reloaded), "gemini-3.1-flash-lite")
            self.assertEqual(gemini_helper.resolve_model_for_task(model_catalog.TASK_HOOK_STRONG, reloaded), "gemini-3.8-flash")
            self.assertEqual(gemini_helper.resolve_model_for_task(model_catalog.TASK_IMAGE_FLOW, reloaded), "Nano Banana 2.1")

    def test_fallback_execution_records_effective_model_and_notifies_badge(self) -> None:
        seen_execs: list[model_catalog.ModelExecutionResult] = []
        gemini_helper.subscribe_execution(seen_execs.append)
        try:
            call_urls: list[str] = []

            class _FakeResp:
                status = 200

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def read(self):
                    return json.dumps({
                        "candidates": [{"content": {"parts": [{"text": "OK_FALLBACK"}]}}]
                    }).encode("utf-8")

            def _fake_urlopen(req, timeout=30):
                call_urls.append(req.full_url)
                if "gemini-3.8-flash" in req.full_url:
                    raise urllib.error.HTTPError(
                        req.full_url, 503, "Service Unavailable", {}, io.BytesIO(b"overloaded")
                    )
                return _FakeResp()

            with mock.patch("urllib.request.urlopen", side_effect=_fake_urlopen), \
                 mock.patch("time.sleep", return_value=None):
                reply = gemini_helper._call_gemini(
                    "teste",
                    api_key="AIzaSyFakeKeyForUnitTest12345",
                    model_id="gemini-3.8-flash",
                    task=model_catalog.TASK_HOOK_STRONG,
                )

            self.assertEqual(reply, "OK_FALLBACK")
            last = gemini_helper.get_last_execution()
            self.assertIsNotNone(last)
            self.assertEqual(last.requested_model, "gemini-3.8-flash")
            self.assertEqual(last.effective_model, "gemini-3.6-flash")
            self.assertTrue(last.used_fallback)
            self.assertIn("Fallback", last.badge_text())
            self.assertTrue(any(e.used_fallback for e in seen_execs))
        finally:
            gemini_helper.unsubscribe_execution(seen_execs.append)

    def test_preflight_check_validates_key_endpoint_and_fallback(self) -> None:
        pf_empty = gemini_helper.preflight_check(api_key="", model_id="gemini-3.6-flash")
        self.assertFalse(pf_empty.ok)
        self.assertIn("ausente", pf_empty.message.lower())

        pf_bad = gemini_helper.preflight_check(api_key="curta", model_id="gemini-3.6-flash")
        self.assertFalse(pf_bad.ok)

        class _OkResp:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, n=-1):
                return b'{"name": "models/gemini-3.6-flash"}'

        def _fake_get(req, timeout=10):
            if "gemini-3.8-flash" in req.full_url:
                raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b"not found"))
            return _OkResp()

        with mock.patch("urllib.request.urlopen", side_effect=_fake_get):
            pf_fb = gemini_helper.preflight_check(
                api_key="AIzaSyFakeKeyForUnitTest12345",
                model_id="gemini-3.8-flash",
            )
        self.assertTrue(pf_fb.ok)
        self.assertEqual(pf_fb.fallback_available, "gemini-3.6-flash")


if __name__ == "__main__":
    unittest.main()
