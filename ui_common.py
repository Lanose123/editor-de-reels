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
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QSlider, QVBoxLayout, QWidget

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

BG = "#0F1117"
SURF = "#161922"
SURF2 = "#1F2330"
BORDER = "#2A2F3D"
VIEWER = "#0B0D12"
TEXT = "#F1F3F9"
MUTED = "#8E94A5"
FAINT = "#5B6070"
ACCENT = "#3B82F6"
ACCENT_HOVER = "#60A5FA"
ACCENT_PRESSED = "#2563EB"
YELLOW = "#F2B33D"
LIME = "#34D399"
RED = "#F87171"
PINK = "#FF5DA2"

STYLESHEET = f"""
* {{
    font-family: 'Inter', 'Segoe UI Variable Text', 'Segoe UI', 'Cantarell', sans-serif;
    font-size: 9.5pt;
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
    border-radius: 12px;
}}
QLabel {{
    background: transparent;
}}
QLabel#h1 {{
    font-size: 14pt;
    font-weight: 700;
}}
QLabel#brand {{
    font-size: 12.5pt;
    font-weight: 700;
}}
QLabel#section {{
    font-size: 9pt;
    font-weight: 700;
    color: {TEXT};
}}
QLabel#muted {{
    color: {MUTED};
}}
QLabel#cap {{
    font-size: 8.8pt;
    color: {MUTED};
}}
QLabel#valpill {{
    background: {VIEWER};
    border: 1px solid {BORDER};
    border-radius: 5px;
    padding: 2px 7px;
    font-size: 8.5pt;
    color: {TEXT};
}}
QListWidget {{
    background: {VIEWER};
    border: 1px solid {BORDER};
    outline: none;
    border-radius: 8px;
    padding: 4px;
}}
QListWidget::item {{
    padding: 6px 8px;
    border-radius: 6px;
    margin: 2px 0;
}}
QListWidget::item:selected {{
    background: rgba(59, 130, 246, 0.22);
    border: 1px solid rgba(59, 130, 246, 0.55);
    color: #FFFFFF;
}}
QListWidget::item:hover:!selected {{
    background: {SURF2};
}}
QPushButton {{
    background: {SURF2};
    border: 1px solid {BORDER};
    border-radius: 7px;
    padding: 6px 9px;
    font-weight: 600;
}}
QPushButton:hover {{
    background: #272C3B;
    border-color: #3A4154;
}}
QPushButton:disabled {{
    color: {FAINT};
    background: #1A1D26;
    border-color: #242834;
}}
QPushButton:checked {{
    background: {ACCENT};
    border-color: {ACCENT};
    color: #FFFFFF;
}}
QPushButton#primary {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563EB, stop:1 #3B82F6);
    border: 1px solid #3B82F6;
    border-radius: 8px;
    color: #FFFFFF;
    font-weight: 700;
}}
QPushButton#primary:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #60A5FA);
}}
QPushButton#primary:pressed {{
    background: {ACCENT_PRESSED};
}}
QPushButton#gemini {{
    background: #1A1F2E;
    border: 1px solid #3B82F6;
    border-radius: 8px;
    padding: 8px 14px;
    color: #DCE8FF;
    font-weight: 600;
}}
QPushButton#gemini:hover {{
    background: #222940;
    border-color: #60A5FA;
}}
QPushButton#nav {{
    text-align: left;
    padding: 9px 11px;
    background: transparent;
    border: none;
    border-radius: 8px;
    color: {MUTED};
    font-weight: 600;
}}
QPushButton#nav:hover {{
    background: {SURF2};
    color: {TEXT};
}}
QPushButton#nav:checked {{
    background: rgba(59, 130, 246, 0.18);
    border: 1px solid rgba(59, 130, 246, 0.45);
    color: #93C5FD;
}}
QLineEdit, QTextEdit, QComboBox, QDoubleSpinBox {{
    background: {VIEWER};
    border: 1px solid {BORDER};
    border-radius: 7px;
    padding: 6px 9px;
}}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QDoubleSpinBox:focus {{
    border-color: {ACCENT};
}}
QSlider::groove:horizontal {{
    height: 4px;
    background: #262B38;
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {ACCENT};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: #FFFFFF;
    border: 2px solid {ACCENT};
    width: 12px;
    height: 12px;
    margin: -5px 0;
    border-radius: 7px;
}}
QSlider::handle:horizontal:hover {{
    background: #E0ECFF;
}}
QTabWidget::pane {{
    border: none;
    background: transparent;
}}
QTabWidget#underline QTabBar::tab {{
    background: transparent;
    color: {MUTED};
    padding: 8px 14px;
    border: none;
    border-bottom: 2px solid transparent;
    font-weight: 600;
}}
QTabWidget#underline QTabBar::tab:selected {{
    color: {TEXT};
    border-bottom: 2px solid {ACCENT};
}}
QTabWidget#underline QTabBar::tab:hover:!selected {{
    color: #CBD5E1;
}}
QTabWidget#segmented QTabBar {{
    background: {VIEWER};
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QTabWidget#segmented QTabBar::tab {{
    background: transparent;
    color: {MUTED};
    padding: 7px 16px;
    margin: 3px;
    border-radius: 6px;
    font-weight: 600;
}}
QTabWidget#segmented QTabBar::tab:selected {{
    background: {SURF2};
    color: {TEXT};
    border: 1px solid #3A4154;
}}
QScrollArea, QScrollArea > QWidget > QWidget {{
    background: transparent;
    border: none;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 7px;
    margin: 2px 0;
}}
QScrollBar::handle:vertical {{
    background: {BORDER};
    border-radius: 3px;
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
    background: {BORDER};
    width: 1px;
}}
QProgressBar {{
    background: {VIEWER};
    border: 1px solid {BORDER};
    border-radius: 5px;
    text-align: center;
    height: 10px;
    font-size: 8pt;
}}
QProgressBar::chunk {{
    background: {ACCENT};
    border-radius: 4px;
}}
QLabel#badge_ok {{
    background: rgba(63, 191, 127, 0.18);
    color: {LIME};
    border-radius: 9px;
    padding: 2px 10px;
    font-weight: 700;
    font-size: 8.5pt;
}}
QLabel#badge_warn {{
    background: rgba(242, 179, 61, 0.18);
    color: {YELLOW};
    border-radius: 9px;
    padding: 2px 10px;
    font-weight: 700;
    font-size: 8.5pt;
}}
QLabel#badge_bad {{
    background: rgba(239, 91, 91, 0.18);
    color: {RED};
    border-radius: 9px;
    padding: 2px 10px;
    font-weight: 700;
    font-size: 8.5pt;
}}
QLabel#badge_neutral {{
    background: {SURF2};
    color: {MUTED};
    border-radius: 9px;
    padding: 2px 10px;
    font-weight: 700;
    font-size: 8.5pt;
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


def badge(text: str, kind: str = "neutral") -> QLabel:
    """Selo arredondado colorido (ex.: 'Pronto', 'Processando...', '92/100').

    kind: "ok" (verde), "warn" (amarelo), "bad" (vermelho) ou "neutral" (cinza).
    """
    lbl = QLabel(text)
    lbl.setObjectName(f"badge_{kind}" if kind in ("ok", "warn", "bad") else "badge_neutral")
    return lbl


def score_badge_kind(score: int, good: int = 70, ok: int = 40) -> str:
    """Decide a cor do selo a partir de uma pontuação 0-100 (mais alto = melhor)."""
    if score >= good:
        return "ok"
    if score >= ok:
        return "warn"
    return "bad"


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
        self.val.setObjectName("valpill")
        self.val.setMinimumWidth(44)
        self.val.setAlignment(Qt.AlignmentFlag.AlignCenter)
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


class _LogBridge(QObject):
    entry_received = Signal(object)


class LogViewerDialog(QDialog):
    """Painel de logs estruturados em tempo real (arquivo rotativo + ring buffer `app_logging`)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        import logging
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        from PySide6.QtWidgets import QComboBox, QLineEdit, QPlainTextEdit, QPushButton

        super().__init__(parent)
        self._logging = logging
        self._open_url = lambda p: QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
        self.setWindowTitle("📋 Logs do Sistema (Editor de Reels)")
        self.resize(820, 480)
        self.setStyleSheet(
            "QDialog { background: #0B0E14; color: #E2E8F0; }"
            "QPlainTextEdit { background: #12161F; color: #CBD5E1; border: 1px solid #2A2F3D; "
            "border-radius: 6px; font-family: monospace; font-size: 9pt; }"
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Nível:"))
        self.cmb_level = QComboBox()
        self.cmb_level.addItem("DEBUG (tudo)", logging.DEBUG)
        self.cmb_level.addItem("INFO+", logging.INFO)
        self.cmb_level.addItem("WARNING+", logging.WARNING)
        self.cmb_level.addItem("ERROR+", logging.ERROR)
        self.cmb_level.setCurrentIndex(1)
        self.cmb_level.currentIndexChanged.connect(self._reload)
        bar.addWidget(self.cmb_level)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Filtrar por módulo ou mensagem (ex.: flow_browser, core, anti_copy)…")
        self.search_edit.textChanged.connect(self._reload)
        bar.addWidget(self.search_edit, 1)

        btn_open = QPushButton("📂 Abrir arquivo de log")
        btn_open.clicked.connect(self._open_log_file)
        bar.addWidget(btn_open)

        btn_clear = QPushButton("Limpar tela")
        btn_clear.clicked.connect(self._clear_view)
        bar.addWidget(btn_clear)
        lay.addLayout(bar)

        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setMaximumBlockCount(1500)
        lay.addWidget(self.view, 1)

        import app_logging

        self._app_logging = app_logging
        self.path_lbl = QLabel(f"Arquivo rotativo: {app_logging.get_log_file_path()}")
        self.path_lbl.setStyleSheet("color: #8E94A5; font-size: 8.5pt;")
        lay.addWidget(self.path_lbl)

        self._bridge = _LogBridge(self)
        self._bridge.entry_received.connect(self._on_entry)
        self._cb = lambda entry: self._bridge.entry_received.emit(entry)
        app_logging.subscribe(self._cb)
        self._reload()

    def _min_level(self) -> int:
        val = self.cmb_level.currentData()
        return int(val) if val is not None else self._logging.INFO

    def _matches(self, entry) -> bool:
        if entry.levelno < self._min_level():
            return False
        flt = self.search_edit.text().strip().lower()
        if flt and (flt not in entry.logger_name.lower() and flt not in entry.message.lower()):
            return False
        return True

    def _reload(self) -> None:
        entries = self._app_logging.get_recent_logs(
            limit=800,
            min_level=self._min_level(),
            module_filter=self.search_edit.text().strip(),
        )
        self.view.setPlainText("\n".join(e.formatted for e in entries))
        sb = self.view.verticalScrollBar()
        if sb is not None:
            sb.setValue(sb.maximum())

    def _on_entry(self, entry) -> None:
        if self._matches(entry):
            self.view.appendPlainText(entry.formatted)

    def _clear_view(self) -> None:
        self.view.clear()

    def _open_log_file(self) -> None:
        p = self._app_logging.get_log_file_path()
        self._open_url(p if p.exists() else p.parent)

    def closeEvent(self, event) -> None:
        self._app_logging.unsubscribe(self._cb)
        super().closeEvent(event)

