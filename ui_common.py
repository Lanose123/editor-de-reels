"""Componentes, tema e utilitários compartilhados pelas telas do Editor de Reels."""
from __future__ import annotations

import json
import os
import traceback
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np
from PySide6.QtCore import QObject, QRunnable, Qt, Signal
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSlider, QVBoxLayout, QWidget

import core

APP_NAME = "Editor de Reels"
PROJECT_DIR = Path(__file__).resolve().parent
CONFIG_PATH = Path(os.environ.get("APPDATA", str(Path.home()))) / "EditorReels" / "config.json"

DEFAULTS: dict[str, Any] = {
    "output": str(PROJECT_DIR / "Reels Editados"),
    "pairing": "ordem",
    "clean": True,
    "watermark": {
        "enabled": False,
        "text": "",
        "opacity": 45,
        "size": 28,
        "pos_y": 0.85,
    },
}

BG = "#1C1D20"
SURF = "#25262A"
SURF2 = "#303136"
BORDER = "#3D3F45"
VIEWER = "#141517"
TEXT = "#ECECEE"
MUTED = "#9A9CA4"
FAINT = "#6E7078"
ACCENT = "#3D6BFF"
ACCENT_HOVER = "#5B82FF"
ACCENT_PRESSED = "#2F57D6"
YELLOW = "#F2B33D"
LIME = "#3FBF7F"
RED = "#EF5B5B"
PINK = "#FF5DA2"

STYLESHEET = f"""
* {{
    font-family: 'Segoe UI Variable Text', 'Segoe UI', sans-serif;
    font-size: 10pt;
    color: {TEXT};
}}
QMainWindow, QWidget#central, QWidget#page {{
    background: {BG};
}}
QFrame#sidebar {{
    background: {SURF};
    border-right: 1px solid {BORDER};
}}
QFrame#panel, QFrame#card {{
    background: {SURF};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QFrame#viewer {{
    background: {VIEWER};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QLabel {{
    background: transparent;
}}
QLabel#h1 {{
    font-family: 'Segoe UI Variable Display', 'Segoe UI', sans-serif;
    font-size: 15pt;
    font-weight: 700;
}}
QLabel#brand {{
    font-family: 'Segoe UI Variable Display', 'Segoe UI', sans-serif;
    font-size: 13pt;
    font-weight: 700;
}}
QLabel#section {{
    font-size: 9.5pt;
    font-weight: 700;
    color: {TEXT};
}}
QLabel#muted {{
    color: {MUTED};
}}
QLabel#cap {{
    font-size: 9pt;
    color: {MUTED};
}}
QListWidget {{
    background: {VIEWER};
    border: 1px solid {BORDER};
    outline: none;
    border-radius: 10px;
    padding: 6px;
}}
QListWidget::item {{
    padding: 6px 8px;
    border-radius: 6px;
    margin: 2px 0;
}}
QListWidget::item:selected {{
    background: {ACCENT};
    color: #FFFFFF;
}}
QListWidget::item:hover:!selected {{
    background: {SURF2};
}}
QPushButton {{
    background: {SURF2};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 7px 13px;
    font-weight: 600;
}}
QPushButton:hover {{
    background: #3A3C42;
}}
QPushButton:disabled {{
    color: {FAINT};
    background: #2A2B2F;
    border-color: #34353A;
}}
QPushButton:checked {{
    background: {ACCENT};
    border-color: {ACCENT};
    color: #FFFFFF;
}}
QPushButton#primary {{
    background: {ACCENT};
    border-color: {ACCENT};
    color: #FFFFFF;
}}
QPushButton#primary:hover {{
    background: {ACCENT_HOVER};
}}
QPushButton#primary:pressed {{
    background: {ACCENT_PRESSED};
}}
QPushButton#nav {{
    text-align: left;
    padding: 9px 12px;
    background: transparent;
    border: none;
    border-radius: 8px;
}}
QPushButton#nav:checked {{
    background: {ACCENT};
    color: #FFFFFF;
}}
QLineEdit, QTextEdit, QComboBox, QDoubleSpinBox {{
    background: {VIEWER};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 5px 8px;
}}
QScrollArea, QScrollArea > QWidget > QWidget {{
    background: transparent;
    border: none;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px 0;
}}
QScrollBar::handle:vertical {{
    background: {BORDER};
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {FAINT};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
    height: 0px;
}}
QSplitter::handle {{
    background: transparent;
}}
QSplitter::handle:hover {{
    background: {BORDER};
    border-radius: 2px;
}}
QProgressBar {{
    background: {VIEWER};
    border: 1px solid {BORDER};
    border-radius: 6px;
    text-align: center;
    height: 16px;
}}
QProgressBar::chunk {{
    background: {ACCENT};
    border-radius: 5px;
}}
"""


def load_config() -> dict[str, Any]:
    cfg = json.loads(json.dumps(DEFAULTS))
    try:
        if CONFIG_PATH.exists():
            loaded = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                wm = loaded.get("watermark")
                cfg.update({k: v for k, v in loaded.items() if k != "watermark"})
                if isinstance(wm, dict):
                    cfg["watermark"].update(wm)
    except Exception:
        pass
    return cfg


def save_config(cfg: dict[str, Any]) -> None:
    try:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def to_qimage(bgr: np.ndarray) -> QImage:
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    h, w, ch = rgb.shape
    return QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()


def thumb_icon(bgr: np.ndarray, w: int = 44, h: int = 62) -> QIcon:
    fitted = core.fit_photo(bgr, w, h, mode="cover")
    return QIcon(QPixmap.fromImage(to_qimage(fitted)))


class Signals(QObject):
    done = Signal(object)
    failed = Signal(str)
    progress = Signal(float)


class Worker(QRunnable):
    def __init__(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = Signals()

    def run(self) -> None:
        try:
            res = self.fn(*self.args, **self.kwargs)
            self.signals.done.emit(res)
        except Exception as exc:
            traceback.print_exc()
            self.signals.failed.emit(str(exc))


def card(title: str) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("card")
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(12, 10, 12, 12)
    lay.setSpacing(8)
    lbl = QLabel(title)
    lbl.setObjectName("section")
    lay.addWidget(lbl)
    return frame, lay


class SliderRow(QWidget):
    """Rótulo + valor ao vivo + slider com escala configurável."""

    def __init__(
        self,
        label: str,
        minimum: float,
        maximum: float,
        value: float,
        step: float = 1.0,
        fmt: str = "{:.0f}",
        tooltip: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.step = step
        self.fmt = fmt

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)

        top = QHBoxLayout()
        lbl = QLabel(label)
        lbl.setObjectName("cap")
        self.val = QLabel()
        self.val.setObjectName("cap")
        top.addWidget(lbl)
        top.addStretch()
        top.addWidget(self.val)
        lay.addLayout(top)

        self.s = QSlider(Qt.Orientation.Horizontal)
        self.s.setRange(int(round(minimum / step)), int(round(maximum / step)))
        self.s.setValue(int(round(value / step)))
        self.s.valueChanged.connect(self._upd)
        if tooltip:
            self.setToolTip(tooltip)
        lay.addWidget(self.s)
        self._upd()

    def _upd(self) -> None:
        self.val.setText(self.fmt.format(self.value()))

    def value(self) -> float:
        return round(self.s.value() * self.step, 4)

    def setValue(self, v: float) -> None:
        self.s.setValue(int(round(v / self.step)))
        self._upd()
