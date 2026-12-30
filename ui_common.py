"""Componentes, tema e utilitários compartilhados pelas telas do Editor de Reels."""
from __future__ import annotations

import json
import os
import threading
import time
import traceback
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np
from PySide6.QtCore import QObject, QRunnable, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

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


class VideoFrameReader:
    """Leitor persistente de frames OpenCV para reprodução fluida em tempo real (~25 FPS).

    Evita reabrir o arquivo ou invocar FFmpeg a cada frame: usa avanço sequencial
    (`grab`/`retrieve`) quando o tempo avança normalmente e só faz `CAP_PROP_POS_MSEC`
    quando o usuário arrasta a barra (scrub), salta de posição ou reinicia o loop.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path: str = ""
        self._cap: cv2.VideoCapture | None = None
        self._fps: float = 30.0
        self._duration: float = 0.0
        self._last_t: float = -1.0
        self._last_frame: np.ndarray | None = None

    def open(self, path: str) -> bool:
        p = str(path or "")
        if not p:
            self.close()
            return False
        if p == self._path and self._cap is not None and self._cap.isOpened():
            return True
        self._release_unlocked()
        if not Path(p).exists():
            return False
        cap = cv2.VideoCapture(p)
        if not cap.isOpened():
            cap.release()
            return False
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if not (5.0 <= fps <= 120.0):
            fps = 30.0
        n_frames = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0)
        dur = (n_frames / fps) if n_frames > 0 else 0.0
        self._cap = cap
        self._path = p
        self._fps = fps
        self._duration = max(0.0, dur)
        self._last_t = -1.0
        self._last_frame = None
        return True

    def _release_unlocked(self) -> None:
        if self._cap is not None:
            try:
                self._cap.release()
            except Exception:
                pass
        self._cap = None
        self._path = ""
        self._last_t = -1.0
        self._last_frame = None

    def duration(self, path: str | None = None) -> float:
        with self._lock:
            if path and path != self._path:
                self.open(path)
            return float(self._duration)

    def read_at(self, path: str, t: float) -> np.ndarray | None:
        with self._lock:
            if not self.open(path) or self._cap is None:
                return core.read_frame(path, t)

            target = max(0.0, float(t))
            if self._duration > 0.1:
                target = min(target, max(0.0, self._duration - 0.02))

            if self._last_frame is not None and abs(target - self._last_t) < 0.012:
                return self._last_frame

            frame_step = 1.0 / max(15.0, self._fps)
            dt = target - self._last_t if self._last_t >= 0.0 else -1.0
            ok = False
            frame = None

            if 0.0 < dt <= max(0.18, frame_step * 5.0):
                steps = max(1, int(round(dt * self._fps)))
                for _ in range(steps - 1):
                    if not self._cap.grab():
                        break
                ok, frame = self._cap.read()
            else:
                self._cap.set(cv2.CAP_PROP_POS_MSEC, target * 1000.0)
                ok, frame = self._cap.read()

            if ok and frame is not None:
                self._last_t = target
                self._last_frame = frame
                return frame

            if self._last_frame is not None and self._duration > 0.0 and target >= self._duration - 0.15:
                return self._last_frame

        return core.read_frame(path, t)

    def close(self) -> None:
        with self._lock:
            self._release_unlocked()


def update_ac_live_badge(badge: QLabel, enabled: bool) -> None:
    """Atualiza o estilo visual do indicador '🛡 AC LIVE' conforme estado do Anti-Cópia."""
    if enabled:
        badge.setText("🛡 AC LIVE")
        badge.setToolTip("Prévia ao vivo com alterações do Anti-Cópia aplicadas em tempo real.")
        badge.setStyleSheet(
            "background: #14261E; border: 1px solid #1E6B47; border-radius: 6px; "
            "color: #34D399; font-size: 8.2pt; font-weight: 700; padding: 2px 8px;"
        )
    else:
        badge.setText("🛡 AC OFF")
        badge.setToolTip("Anti-Cópia desativado na prévia. Ative para ver os efeitos em tempo real.")
        badge.setStyleSheet(
            "background: #0B0D12; border: 1px solid #2A2F3D; border-radius: 6px; "
            "color: #64748B; font-size: 8.2pt; font-weight: 600; padding: 2px 8px;"
        )


def format_media_time(seconds: float) -> str:
    sec = max(0.0, float(seconds or 0.0))
    m, s = divmod(sec, 60.0)
    return f"{int(m):02d}:{s:04.1f}"


class RealtimePlayerBar(QFrame):
    """Barra compacta de player em tempo real (~25 FPS) com Play/Pause real, scrub, áudio e badge AC LIVE."""

    timeChanged = Signal(float)
    playStateChanged = Signal(bool)

    def __init__(self, parent: QWidget | None = None, *, fps: int = 25, show_ratio: bool = False) -> None:
        super().__init__(parent)
        self.setStyleSheet("QFrame { background: #161922; border: 1px solid #2A2F3D; border-radius: 10px; }")
        self._start_t: float = 0.0
        self._end_t: float = 5.0
        self._current_t: float = 0.0
        self._playing: bool = False
        self._was_playing_before_scrub: bool = False
        self._dragging: bool = False
        self._last_tick_mono: float = 0.0
        self._frame_index: int = 0
        self._time_mapper: Callable[[float], float] | None = None

        self._audio_path: str = ""
        self._audio_offset_s: float = 0.0
        self._audio_enabled: bool = True
        self._media_player = None
        self._audio_output = None
        try:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

            self._audio_output = QAudioOutput(self)
            self._audio_output.setVolume(1.0)
            self._media_player = QMediaPlayer(self)
            self._media_player.setAudioOutput(self._audio_output)
        except Exception:
            self._media_player = None
            self._audio_output = None

        self._timer = QTimer(self)
        self._timer.setInterval(max(20, int(round(1000.0 / max(10, int(fps))))))
        self._timer.timeout.connect(self._on_tick)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 12, 6)
        lay.setSpacing(8)
        self._lay = lay

        self.btn_play = QPushButton("▶")
        self.btn_play.setFixedSize(28, 28)
        self.btn_play.setToolTip("Reproduzir / Pausar prévia em tempo real")
        self.btn_play.setStyleSheet("padding: 0; border-radius: 14px; font-weight: 700;")
        self.btn_play.clicked.connect(self.toggle_play)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)
        self.slider.sliderPressed.connect(self._on_slider_pressed)
        self.slider.sliderMoved.connect(self._on_slider_moved)
        self.slider.sliderReleased.connect(self._on_slider_released)

        self.time_lbl = QLabel("00:00.0 / 00:05.0")
        self.time_lbl.setStyleSheet("color: #E2E8F0; font-family: monospace; font-size: 8.6pt; font-weight: 600;")

        self.ac_badge = QLabel("🛡 AC OFF")
        update_ac_live_badge(self.ac_badge, False)

        lay.addWidget(self.btn_play)
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.time_lbl)
        lay.addWidget(self.ac_badge)

        if show_ratio:
            ratio_lbl = QLabel("9:16")
            ratio_lbl.setStyleSheet(
                "background: #0B0D12; border: 1px solid #2A2F3D; border-radius: 5px; "
                "color: #93C5FD; font-size: 8.2pt; font-weight: 700; padding: 2px 7px;"
            )
            lay.addWidget(ratio_lbl)

        try:
            import anti_copy_ui

            store = anti_copy_ui.get_store()
            update_ac_live_badge(self.ac_badge, store.get().enabled)
            store.changed.connect(self._on_ac_store_changed)
        except Exception:
            pass

    def _on_ac_store_changed(self, cfg=None) -> None:
        if cfg is None:
            import anti_copy_ui
            cfg = anti_copy_ui.get_store().get()
        update_ac_live_badge(self.ac_badge, bool(getattr(cfg, "enabled", False)))

    def add_right_widget(self, widget: QWidget) -> None:
        self._lay.addWidget(widget)

    @property
    def is_playing(self) -> bool:
        return self._playing

    @property
    def current_time(self) -> float:
        return self._current_t

    @property
    def frame_index(self) -> int:
        return self._frame_index

    def set_time_mapper(self, mapper: Callable[[float], float] | None) -> None:
        self._time_mapper = mapper

    def set_range(self, start_t: float, end_t: float, *, reset_to_start: bool = False) -> None:
        st = max(0.0, float(start_t))
        en = max(st + 0.1, float(end_t))
        self._start_t = st
        self._end_t = en
        if reset_to_start or self._current_t < st or self._current_t > en:
            self._current_t = st
        self._sync_ui()

    def set_audio_source(self, path: str | None, *, offset_s: float = 0.0, enabled: bool = True) -> None:
        new_p = str(path or "")
        self._audio_offset_s = float(offset_s)
        self._audio_enabled = bool(enabled)
        if self._media_player is None:
            self._audio_path = new_p
            return
        if not self._audio_enabled or not new_p or not Path(new_p).exists():
            self._audio_path = ""
            try:
                self._media_player.stop()
            except Exception:
                pass
            return
        if new_p != self._audio_path:
            self._audio_path = new_p
            try:
                from PySide6.QtCore import QUrl

                self._media_player.setSource(QUrl.fromLocalFile(new_p))
            except Exception:
                self._audio_path = ""

    def _sync_audio_pos(self, t: float, *, play_now: bool) -> None:
        if self._media_player is None or not self._audio_enabled or not self._audio_path:
            return
        try:
            pos_ms = max(0, int(round((t + self._audio_offset_s) * 1000.0)))
            self._media_player.setPosition(pos_ms)
            if play_now:
                self._media_player.play()
        except Exception:
            pass

    def seek(self, t: float, *, emit: bool = True) -> None:
        self._current_t = max(self._start_t, min(self._end_t, float(t)))
        self._frame_index += 1
        self._sync_ui()
        if self._playing:
            self._sync_audio_pos(self._current_t, play_now=True)
        if emit:
            self.timeChanged.emit(self._current_t)

    def play(self) -> None:
        if self._playing:
            return
        if self._current_t >= self._end_t - 0.04:
            self._current_t = self._start_t
        self._playing = True
        self._last_tick_mono = time.monotonic()
        self.btn_play.setText("⏸")
        self._sync_audio_pos(self._current_t, play_now=True)
        self._timer.start()
        self.playStateChanged.emit(True)

    def pause(self) -> None:
        if not self._playing:
            return
        self._playing = False
        self._timer.stop()
        self.btn_play.setText("▶")
        if self._media_player is not None:
            try:
                self._media_player.pause()
            except Exception:
                pass
        self.playStateChanged.emit(False)

    def stop(self, *, reset: bool = True) -> None:
        was = self._playing
        self._playing = False
        self._timer.stop()
        self.btn_play.setText("▶")
        if self._media_player is not None:
            try:
                self._media_player.stop()
            except Exception:
                pass
        if reset:
            self._current_t = self._start_t
            self._sync_ui()
        if was:
            self.playStateChanged.emit(False)

    def toggle_play(self) -> None:
        if self._playing:
            self.pause()
        else:
            self.play()

    def _on_slider_pressed(self) -> None:
        self._dragging = True
        self._was_playing_before_scrub = self._playing
        if self._playing:
            self._timer.stop()
            if self._media_player is not None:
                try:
                    self._media_player.pause()
                except Exception:
                    pass

    def _on_slider_moved(self, val: int) -> None:
        span = max(0.01, self._end_t - self._start_t)
        self._current_t = self._start_t + (val / 1000.0) * span
        self._frame_index += 1
        self._sync_labels()
        self.timeChanged.emit(self._current_t)

    def _on_slider_released(self) -> None:
        self._dragging = False
        span = max(0.01, self._end_t - self._start_t)
        self._current_t = self._start_t + (self.slider.value() / 1000.0) * span
        self._sync_labels()
        self.timeChanged.emit(self._current_t)
        if self._was_playing_before_scrub:
            self._last_tick_mono = time.monotonic()
            self._sync_audio_pos(self._current_t, play_now=True)
            self._timer.start()

    def _on_tick(self) -> None:
        if not self._playing or self._dragging:
            return
        now = time.monotonic()
        dt = now - self._last_tick_mono
        self._last_tick_mono = now
        if dt <= 0.0 or dt > 0.25:
            dt = self._timer.interval() / 1000.0

        nxt = self._current_t + dt
        if self._time_mapper is not None:
            try:
                mapped = float(self._time_mapper(nxt))
                if mapped > nxt + 0.005:
                    nxt = mapped
                    self._sync_audio_pos(nxt, play_now=True)
            except Exception:
                pass

        if nxt >= self._end_t:
            nxt = self._start_t
            self._sync_audio_pos(nxt, play_now=True)

        self._current_t = nxt
        self._frame_index += 1
        self._sync_ui()
        self.timeChanged.emit(self._current_t)

    def _sync_labels(self) -> None:
        rel = max(0.0, self._current_t - self._start_t)
        total = max(0.1, self._end_t - self._start_t)
        self.time_lbl.setText(f"{format_media_time(rel)} / {format_media_time(total)}")

    def _sync_ui(self) -> None:
        self._sync_labels()
        if not self._dragging:
            span = max(0.01, self._end_t - self._start_t)
            frac = max(0.0, min(1.0, (self._current_t - self._start_t) / span))
            self.slider.blockSignals(True)
            self.slider.setValue(int(round(frac * 1000)))
            self.slider.blockSignals(False)

    def shutdown(self) -> None:
        self.stop(reset=False)
        try:
            import anti_copy_ui

            anti_copy_ui.get_store().changed.disconnect(self._on_ac_store_changed)
        except Exception:
            pass
        if self._media_player is not None:
            try:
                self._media_player.setSource("")
            except Exception:
                pass


def color_button_style(rgb: tuple[int, int, int]) -> str:
    """Estilo CSS para botão seletor de cor com contraste automático de texto."""
    r, g, b = int(rgb[0]), int(rgb[1]), int(rgb[2])
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    fg = "#000" if lum > 150 else "#fff"
    return f"background: rgb({r},{g},{b}); color: {fg}; border: 1px solid {BORDER}; font-weight: 700;"


def set_status_badge(lbl: QLabel, text: str, kind: str = "neutral") -> None:
    """Atualiza texto e estilo semântico (`ok`, `warn`, `bad`, `neutral`) de um badge Qt."""
    lbl.setText(text)
    lbl.setObjectName(f"badge_{kind}")
    st = lbl.style()
    if st is not None:
        st.unpolish(lbl)
        st.polish(lbl)


def append_timestamped_log(view, msg: str) -> None:
    """Adiciona linha com timestamp `[HH:MM:SS]` a um QPlainTextEdit de log."""
    from datetime import datetime

    ts = datetime.now().strftime("%H:%M:%S")
    view.appendPlainText(f"[{ts}] {msg}")


def run_async_worker(
    pool,
    active_workers: list,
    fn: Callable,
    *,
    on_done: Callable | None = None,
    on_error: Callable[[str], None] | None = None,
    on_progress: Callable[[float], None] | None = None,
) -> Worker:
    """Dispara um `Worker` no `QThreadPool` mantendo referência viva até concluir (evita GC prematuro)."""
    w = Worker(fn)
    active_workers.append(w)

    def _cleanup() -> None:
        if w in active_workers:
            active_workers.remove(w)

    def _ok(res) -> None:
        _cleanup()
        if on_done is not None:
            on_done(res)

    def _fail(err: str) -> None:
        _cleanup()
        if on_error is not None:
            on_error(err)

    if on_progress is not None:
        w.signals.progress.connect(on_progress)
    w.signals.done.connect(_ok)
    w.signals.failed.connect(_fail)
    pool.start(w)
    return w



