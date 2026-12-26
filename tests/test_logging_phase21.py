"""Testes unitários e auditoria AST de logging estruturado da Fase 2.1."""
from __future__ import annotations

import ast
import logging
import tempfile
import unittest
from pathlib import Path

import app_logging

REPO = Path(__file__).resolve().parent.parent


def _is_silent_handler(h: ast.ExceptHandler) -> bool:
    if not h.body:
        return True
    if len(h.body) == 1:
        st = h.body[0]
        if isinstance(st, (ast.Pass, ast.Continue, ast.Break)):
            return True
        if isinstance(st, ast.Return) and (
            st.value is None or isinstance(st.value, (ast.Constant, ast.List, ast.Dict, ast.Tuple))
        ):
            return True
    return False


class TestStructuredLoggingPhase21(unittest.TestCase):
    def test_setup_logging_writes_rotating_file_and_ring_buffer(self) -> None:
        received: list[app_logging.LogEntry] = []

        def _on_log(entry: app_logging.LogEntry) -> None:
            received.append(entry)

        with tempfile.TemporaryDirectory() as tmp:
            log_path = app_logging.setup_logging(tmp, force_reconfigure=True)
            app_logging.subscribe(_on_log)
            try:
                lg = app_logging.get_logger("test.phase21")
                lg.warning("Falha simulada controlada para teste")
                lg.debug("Detalhe debug controlado")
            finally:
                app_logging.unsubscribe(_on_log)

            self.assertTrue(log_path.exists())
            file_txt = log_path.read_text(encoding="utf-8")
            self.assertIn("Falha simulada controlada para teste", file_txt)
            self.assertIn("[test.phase21]", file_txt)

            self.assertTrue(any(e.logger_name == "test.phase21" and e.levelno == logging.WARNING for e in received))
            recent_warn = app_logging.get_recent_logs(min_level=logging.WARNING, module_filter="test.phase21")
            self.assertTrue(any("Falha simulada controlada" in e.message for e in recent_warn))

            # Restaura handler padrão para não manter handle em TemporaryDirectory já removida
            app_logging.setup_logging(REPO / "logs", force_reconfigure=True)

    def test_zero_silent_excepts_in_phase21_target_modules(self) -> None:
        targets = [REPO / "flow_browser.py", REPO / "ig_poster_browser.py"]
        core_dir = REPO / "core"
        if core_dir.is_dir():
            targets.extend(sorted(core_dir.rglob("*.py")))
        elif (REPO / "core.py").is_file():
            targets.append(REPO / "core.py")

        for p in targets:
            rel = str(p.relative_to(REPO))
            tree = ast.parse(p.read_text(encoding="utf-8"), filename=rel)
            silent_lines = [
                node.lineno
                for node in ast.walk(tree)
                if isinstance(node, ast.ExceptHandler) and _is_silent_handler(node)
            ]
            self.assertEqual(
                silent_lines,
                [],
                f"{rel} ainda possui except silencioso(s) nas linhas {silent_lines}",
            )


if __name__ == "__main__":
    unittest.main()
