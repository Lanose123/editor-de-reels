#!/usr/bin/env python3
"""Verificação leve de CI local/GitHub Actions (Fase 5):
1. `py_compile` em todos os arquivos `.py` do repositório
2. Auditoria AST de slots Qt conectados (`connect(self.<metodo>)`)
3. Suíte unitária headless completa (incluindo fumaça `ffmpeg` real quando disponível)
"""
from __future__ import annotations

import ast
import py_compile
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EXCLUDE_DIRS = {".git", "__pycache__", ".venv", "venv", "perfis", "edicoes", "logs", "poster_sessions"}

HEADLESS_TESTS = [
    "tests/test_anti_copy.py",
    "tests/test_ipc_and_catalog.py",
    "tests/test_logging_phase21.py",
    "tests/test_ig_skills.py",
    "tests/test_emoji_rewrite.py",
    "tests/test_poster.py",
    "tests/test_video_and_flow.py",
    "tests/test_phase24_and_phase3.py",
    "tests/test_text_layer_and_phase5.py",
]


def iter_python_files() -> list[Path]:
    out: list[Path] = []
    for p in sorted(RAIZ.rglob("*.py")):
        if any(part in EXCLUDE_DIRS for part in p.relative_to(RAIZ).parts):
            continue
        out.append(p)
    return out


def check_py_compile(files: list[Path]) -> int:
    errors = 0
    for f in files:
        try:
            py_compile.compile(str(f), doraise=True)
        except py_compile.PyCompileError as exc:
            print(f"[FAIL py_compile] {f.relative_to(RAIZ)}: {exc}")
            errors += 1
    print(f"[OK py_compile] {len(files)} arquivo(s) compilado(s).")
    return errors


QT_INHERITED_SLOTS = {
    "accept",
    "reject",
    "done",
    "close",
    "hide",
    "show",
    "update",
    "repaint",
    "clear",
    "deleteLater",
    "quit",
    "setFocus",
    "raise_",
    "activateWindow",
    "reset",
    "selectAll",
}


def check_qt_slots(files: list[Path]) -> int:
    errors = 0
    for f in files:
        tree = ast.parse(f.read_text(encoding="utf-8"), filename=str(f))
        class_methods: dict[str, set[str]] = {}
        class_nodes: list[ast.ClassDef] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                class_nodes.append(node)
                class_methods[node.name] = {
                    n.name for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                }
        for node in class_nodes:
            methods = set(class_methods.get(node.name, ())) | QT_INHERITED_SLOTS
            for base in node.bases:
                if isinstance(base, ast.Name) and base.id in class_methods:
                    methods |= class_methods[base.id]
            assigned = {
                sub.attr
                for sub in ast.walk(node)
                if isinstance(sub, ast.Attribute)
                and isinstance(sub.value, ast.Name)
                and sub.value.id == "self"
                and isinstance(sub.ctx, ast.Store)
            }
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and sub.func.attr == "connect":
                    for arg in sub.args:
                        if isinstance(arg, ast.Attribute) and isinstance(arg.value, ast.Name) and arg.value.id == "self":
                            if arg.attr not in methods and arg.attr not in assigned:
                                print(f"[FAIL qt-slot] {f.relative_to(RAIZ)}:{arg.lineno} {node.name}.{arg.attr}")
                                errors += 1
    if errors == 0:
        print("[OK qt-slots] Todos os sinais/slots conectados existem nas classes.")
    return errors


def check_ui_common_attrs(files: list[Path]) -> int:
    ui_path = RAIZ / "ui_common.py"
    if not ui_path.exists():
        return 0
    ui_tree = ast.parse(ui_path.read_text(encoding="utf-8"), filename=str(ui_path))
    exported: set[str] = set()
    for node in ui_tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            exported.add(node.name)
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    exported.add(t.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            exported.add(node.target.id)
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                exported.add(alias.asname or alias.name)
    errors = 0
    for f in files:
        if f == ui_path:
            continue
        tree = ast.parse(f.read_text(encoding="utf-8"), filename=str(f))
        for sub in ast.walk(tree):
            if isinstance(sub, ast.Attribute) and isinstance(sub.value, ast.Name) and sub.value.id == "ui_common":
                if sub.attr not in exported:
                    print(f"[FAIL ui_common] {f.relative_to(RAIZ)}:{sub.lineno} ui_common.{sub.attr} não existe")
                    errors += 1
    if errors == 0:
        print("[OK ui_common] Todas as referências a ui_common.<attr> existem.")
    return errors


def run_unit_tests() -> int:
    cmd = [sys.executable, "-m", "unittest", *HEADLESS_TESTS, "-v"]
    res = subprocess.run(cmd, cwd=str(RAIZ))
    return int(res.returncode)


def main() -> int:
    files = iter_python_files()
    err = 0
    err += check_py_compile(files)
    err += check_qt_slots(files)
    err += check_ui_common_attrs(files)
    if err > 0:
        return 1
    return run_unit_tests()


if __name__ == "__main__":
    raise SystemExit(main())
