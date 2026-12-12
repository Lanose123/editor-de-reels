# -*- mode: python ; coding: utf-8 -*-
"""Spec PyInstaller (modo pasta) para o Editor de Reels."""

from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

ROOT = Path(SPECPATH).resolve().parent

datas = []
binaries = []
hiddenimports = [
    "core",
    "emojis",
    "ocr",
    "projeto",
    "ui_common",
]

# Dados de frequência de palavras (wordfreq/data)
try:
    datas += collect_data_files("wordfreq")
    hiddenimports += collect_submodules("wordfreq")
except Exception:
    pass

# OCR nativo do Windows (winrt-*)
try:
    datas += collect_data_files("winrt")
    binaries += collect_dynamic_libs("winrt")
    hiddenimports += collect_submodules("winrt")
except Exception:
    pass

a = Analysis(
    [str(ROOT / "app.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "pytest"],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="EditorReels",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="EditorReels",
)
