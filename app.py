"""Editor de Reels em massa — interface gráfica (PySide6)."""
from __future__ import annotations

import copy
import os
import sys
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QEvent, QFileSystemWatcher, QPoint, QPointF, QRect, QRectF, QSize, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QImage, QKeySequence, QPainter, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QTextEdit,
    QToolButton,
    QWidgetAction,
    QGridLayout,
    QVBoxLayout,
    QWidget,
)

import ai_config_ui
import anti_copy
import anti_copy_ui
import batch_ui
import core
import emojis
import flow_ui
import poster_ui
import profile_dialog
import projeto
import scene_splitter_ui
import swap_video_ui
import ui_common
from ui_common import (
    ACCENT,
    APP_NAME,
    BORDER,
    DEFAULTS,
    FAINT,
    LIME,
    MUTED,
    PINK,
    RED,
    STYLESHEET,
    SURF,
    SURF2,
    TEXT,
    YELLOW,
    SliderRow,
    Worker,
    card,
    load_config,
    save_config,
    thumb_icon,
    to_qimage,
)

PAIRING = [
    ("ordem", "Na ordem (1 foto por Reels)"),
    ("aleatoria", "Aleatória"),
    ("todas", "Todas as combinações"),
]


def emoji_button(editor: QTextEdit, parent: QWidget) -> QPushButton:
    """Botão "😀 Emojis": abre um painel com emojis por categoria; clique insere no texto."""
    btn = QPushButton("😀 Emojis")
    btn.setToolTip("Escolher um emoji para colocar no texto (onde está o cursor)")
    menu = QMenu(btn)
    tabs = QTabWidget()
    emoji_font = QFont("Segoe UI Emoji")
    emoji_font.setPointSize(15)
    for name, txt in emojis.CATEGORIES:
        page = QWidget()
        grid = QGridLayout(page)
        grid.setSpacing(2)
        grid.setContentsMargins(4, 4, 4, 4)
        for i, e in enumerate(txt.split()):
            b = QToolButton()
            b.setText(e)
            b.setFont(emoji_font)
            b.setAutoRaise(True)
            b.setFixedSize(36, 36)
            b.clicked.connect(lambda _=False, e=e: (editor.insertPlainText(e), editor.setFocus(), menu.close()))
            grid.addWidget(b, i // 10, i % 10)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        scroll.setMinimumSize(400, 230)
        tabs.addTab(scroll, name)
    act = QWidgetAction(menu)
    act.setDefaultWidget(tabs)
    menu.addAction(act)
    btn.setMenu(menu)
    return btn


def _read_phrase_into(ts: core.TextSettings, frame: np.ndarray, force: bool = False) -> None:
    """Lê a frase (OCR) das caixas e guarda layout; não apaga o que o usuário já editou."""
    try:
        text, layouts = core.read_phrase(frame, ts)
    except Exception:
        text, layouts = "", []
    ts.layouts = layouts
    edited = ts.phrase.strip() and ts.phrase != ts.ocr_text
    ts.ocr_text = text
    if force or not edited:
        ts.phrase = text


class FrameView(QFrame):
    """Mostra um quadro do vídeo. No original permite marcar áreas da frase e usar conta-gotas."""

    boxesChanged = Signal()
    colorPicked = Signal(tuple)
    hintsChanged = Signal()

    def __init__(self, title: str, editable: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("viewer")
        self.title = title
        self.editable = editable
        self.img: QImage | None = None
        self.frame: np.ndarray | None = None
        self.boxes: list[tuple] = []  # (x0, y0, x1, y1) frase • (x0, y0, x1, y1, 1) correção
        self.hints: list[tuple[int, int, int, int]] = []  # trechos sugeridos para [corrigir]
        self.whole_mode = False
        self.fix_mode = False
        self.picking = False
        self.drag_start: QPoint | None = None
        self.drag_now: QPoint | None = None
        self.setMinimumSize(140, 220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)

    def set_frame(self, frame: np.ndarray | None) -> None:
        self.frame = frame
        self.img = to_qimage(frame) if frame is not None else None
        self.update()

    def _rect(self) -> QRectF:
        if self.img is None or self.img.isNull():
            return QRectF()
        avail_w = max(1, self.width() - 16)
        avail_h = max(1, self.height() - 34)
        scale = min(avail_w / self.img.width(), avail_h / self.img.height())
        w = self.img.width() * scale
        h = self.img.height() * scale
        x = (self.width() - w) / 2.0
        y = 26.0 + (avail_h - h) / 2.0
        return QRectF(x, y, w, h)

    def _to_video(self, pt: QPoint) -> tuple[int, int]:
        r = self._rect()
        if r.isEmpty() or self.img is None:
            return (0, 0)
        rx = min(1.0, max(0.0, (pt.x() - r.x()) / r.width()))
        ry = min(1.0, max(0.0, (pt.y() - r.y()) / r.height()))
        return (int(round(rx * self.img.width())), int(round(ry * self.img.height())))

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        f = p.font()
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(YELLOW if self.picking else MUTED))
        header = "Clique numa letra da frase pra pegar a cor" if self.picking else self.title
        p.drawText(QRect(10, 4, self.width() - 20, 20), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, header)

        if self.img is None or self.img.isNull():
            f.setBold(False)
            p.setFont(f)
            p.setPen(QColor(FAINT))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Adicione Reels para começar")
            return

        r = self._rect()
        p.drawImage(r, self.img)

        sx = r.width() / max(1, self.img.width())
        sy = r.height() / max(1, self.img.height())
        small = p.font()
        small.setPointSizeF(max(7.0, small.pointSizeF() - 1.5))
        if self.editable and self.boxes:
            for b in self.boxes:
                x0, y0, x1, y1 = b[:4]
                fix = core.is_fix_box(b)
                box_r = QRectF(r.x() + x0 * sx, r.y() + y0 * sy, (x1 - x0) * sx, (y1 - y0) * sy)
                col = QColor(ACCENT if fix else (PINK if self.whole_mode else YELLOW))
                fill = QColor(col)
                fill.setAlpha(42)
                p.setPen(QPen(col, 2, Qt.PenStyle.SolidLine if fix else Qt.PenStyle.DashLine))
                p.setBrush(fill)
                p.drawRoundedRect(box_r, 4, 4)
                if fix:
                    p.setFont(small)
                    p.drawText(QPointF(box_r.x() + 2, box_r.y() - 3), "imagem")
                    p.setFont(f)
        if self.editable and self.hints:
            p.setFont(small)
            for x0, y0, x1, y1 in self.hints:
                box_r = QRectF(r.x() + x0 * sx, r.y() + y0 * sy, (x1 - x0) * sx, (y1 - y0) * sy)
                col = QColor(RED)
                p.setPen(QPen(col, 2, Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(box_r, 4, 4)
                label = "[corrigir]"
                tw = p.fontMetrics().horizontalAdvance(label) + 8
                th = p.fontMetrics().height() + 2
                chip = QRectF(box_r.center().x() - tw / 2, box_r.y() - th - 2, tw, th)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(col)
                p.drawRoundedRect(chip, 4, 4)
                p.setPen(QColor("#ffffff"))
                p.drawText(chip, Qt.AlignmentFlag.AlignCenter, label)
            p.setFont(f)
        if self.editable and self.fix_mode:
            p.setPen(QColor(ACCENT))
            p.drawText(QRect(10, self.height() - 22, self.width() - 20, 18), Qt.AlignmentFlag.AlignHCenter,
                       "Arraste em volta da imagem")

        if self.drag_start is not None and self.drag_now is not None:
            sel = QRectF(self.drag_start, self.drag_now).normalized().intersected(r)
            p.setPen(QPen(QColor(ACCENT), 2, Qt.PenStyle.SolidLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(sel)

    def _hit(self, pt: QPoint) -> int:
        vx, vy = self._to_video(pt)
        for i in range(len(self.boxes) - 1, -1, -1):
            x0, y0, x1, y1 = self.boxes[i][:4]
            if x0 <= vx <= x1 and y0 <= vy <= y1:
                return i
        return -1

    def _hit_hint(self, pt: QPoint) -> int:
        r = self._rect()
        if r.isEmpty() or self.img is None:
            return -1
        vx, vy = self._to_video(pt)
        # inclui a etiqueta [corrigir] logo acima da caixa
        lab_h = int(24 * self.img.height() / max(1.0, r.height()))
        for i in range(len(self.hints) - 1, -1, -1):
            x0, y0, x1, y1 = self.hints[i]
            if x0 <= vx <= x1 and y0 - lab_h <= vy <= y1:
                return i
        return -1

    def accept_hint(self, idx: int) -> None:
        x0, y0, x1, y1 = self.hints.pop(idx)
        self.boxes.append((x0, y0, x1, y1, 1))
        self.hintsChanged.emit()
        self.boxesChanged.emit()
        self.update()

    def mousePressEvent(self, event) -> None:
        if not self.editable or self.img is None:
            return
        pt = event.position().toPoint()
        if self.picking and event.button() == Qt.MouseButton.LeftButton:
            if self._rect().contains(pt) and self.frame is not None:
                vx, vy = self._to_video(pt)
                vx = min(self.frame.shape[1] - 1, max(0, vx))
                vy = min(self.frame.shape[0] - 1, max(0, vy))
                b, g, r = (int(v) for v in self.frame[vy, vx])
                self.picking = False
                self.setCursor(Qt.CursorShape.ArrowCursor)
                self.colorPicked.emit((r, g, b))
                self.update()
            return

        if event.button() == Qt.MouseButton.RightButton:
            h = self._hit_hint(pt)
            if h != -1:  # botão direito no aviso = ignorar
                self.hints.pop(h)
                self.hintsChanged.emit()
                self.update()
                return
            idx = self._hit(pt)
            if idx != -1:
                self.boxes.pop(idx)
                self.boxesChanged.emit()
                self.update()
            return

        if event.button() == Qt.MouseButton.LeftButton:
            h = self._hit_hint(pt)
            if h != -1:  # clique no [corrigir] = copiar aquela área inteira
                self.accept_hint(h)
                return

        if event.button() == Qt.MouseButton.LeftButton and self._rect().contains(pt):
            self.drag_start = pt
            self.drag_now = pt

    def mouseMoveEvent(self, event) -> None:
        pt = event.position().toPoint()
        if self.drag_start is not None:
            self.drag_now = pt
            self.update()
            return
        if not self.editable:
            return
        if self.picking:
            self.setCursor(Qt.CursorShape.CrossCursor)
        elif self._hit_hint(pt) != -1 or self._hit(pt) != -1:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.setCursor(Qt.CursorShape.CrossCursor if self._rect().contains(pt) else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event) -> None:
        if self.drag_start is None or event.button() != Qt.MouseButton.LeftButton:
            return
        p0 = self._to_video(self.drag_start)
        p1 = self._to_video(event.position().toPoint())
        self.drag_start = None
        self.drag_now = None
        x0, x1 = min(p0[0], p1[0]), max(p0[0], p1[0])
        y0, y1 = min(p0[1], p1[1]), max(p0[1], p1[1])
        if abs(x1 - x0) >= 10 and abs(y1 - y0) >= 10:
            if self.fix_mode:
                # caixas de frase dentro da imagem saem: o texto da imagem fica na imagem
                new_img = (x0, y0, x1, y1, 1)
                self.boxes = [b for b in self.boxes if core.is_fix_box(b) or not core.inside_image(b, [new_img])]
                self.boxes.append(new_img)
            else:
                self.boxes.append((x0, y0, x1, y1))
            self.hints = [
                hb for hb in self.hints
                if not (self.fix_mode and x0 <= hb[0] and y0 <= hb[1] and x1 >= hb[2] and y1 >= hb[3])
            ]
            self.boxesChanged.emit()
        self.update()


class ResultView(FrameView):
    """Prévia do resultado com arrastar para mover e redimensionar textos e imagens."""

    dragStarted = Signal(str, int)
    itemTransformed = Signal(str, int, str, tuple, tuple, bool)  # kind, idx, mode, orig_rect, new_rect, final
    addTextRequested = Signal(int, int)
    removeTextRequested = Signal(int)
    resetImageRequested = Signal(int)

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(title, editable=False, parent=parent)
        self.overlays: list[dict] = []  # {"kind": "text"|"write"|"image", "index": int, "rect": (x0,y0,x1,y1)}
        self._hover_idx: int = -1
        self._drag_idx: int = -1
        self._drag_mode: str = ""  # "move" | "resize"
        self._drag_start_v: tuple[int, int] = (0, 0)
        self._drag_orig_rect: tuple[int, int, int, int] = (0, 0, 0, 0)
        self._drag_cur_rect: tuple[int, int, int, int] = (0, 0, 0, 0)
        self._last_live_emit: float = 0.0

    def set_overlays(self, overlays: list[dict]) -> None:
        self.overlays = overlays
        if self._hover_idx >= len(self.overlays):
            self._hover_idx = -1
        self.update()

    def _to_widget_rect(self, vrect: tuple[int, int, int, int]) -> QRectF:
        r = self._rect()
        if r.isEmpty() or self.img is None:
            return QRectF()
        sx = r.width() / max(1, self.img.width())
        sy = r.height() / max(1, self.img.height())
        x0, y0, x1, y1 = vrect
        return QRectF(r.x() + x0 * sx, r.y() + y0 * sy, (x1 - x0) * sx, (y1 - y0) * sy)

    def _handle_rect(self, wrect: QRectF) -> QRectF:
        hs = 12.0
        return QRectF(wrect.right() - hs / 2.0, wrect.bottom() - hs / 2.0, hs, hs)

    def _hit_overlay(self, pt: QPoint) -> tuple[int, str]:
        p = QPointF(pt)
        for i in range(len(self.overlays) - 1, -1, -1):
            wr = self._to_widget_rect(self.overlays[i]["rect"])
            hr = self._handle_rect(wr).adjusted(-4, -4, 4, 4)
            if hr.contains(p):
                return i, "resize"
            if wr.contains(p):
                return i, "move"
        return -1, ""

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self.img is None or self.img.isNull():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        active = self._drag_idx if self._drag_idx >= 0 else self._hover_idx
        if 0 <= active < len(self.overlays):
            ov = self.overlays[active]
            vrect = self._drag_cur_rect if self._drag_idx >= 0 else ov["rect"]
            wr = self._to_widget_rect(vrect)
            col = QColor(ACCENT if ov["kind"] == "image" else YELLOW)
            fill = QColor(col)
            fill.setAlpha(28 if self._drag_idx >= 0 else 16)
            p.setPen(QPen(col, 2, Qt.PenStyle.SolidLine if self._drag_idx >= 0 else Qt.PenStyle.DashLine))
            p.setBrush(fill)
            p.drawRoundedRect(wr, 4, 4)
            # Alça de redimensionamento no canto inferior direito
            hr = self._handle_rect(wr)
            p.setPen(QPen(QColor("#FFFFFF"), 1.5))
            p.setBrush(col)
            p.drawRoundedRect(hr, 2, 2)

    def mousePressEvent(self, event) -> None:
        if self.img is None or self.img.isNull():
            return
        pt = event.position().toPoint()
        if event.button() == Qt.MouseButton.RightButton and self._rect().contains(pt):
            idx, _ = self._hit_overlay(pt)
            vx, vy = self._to_video(pt)
            menu = QMenu(self)
            menu.addAction("➕ Adicionar texto aqui", lambda: self.addTextRequested.emit(vx, vy))
            if idx >= 0:
                ov = self.overlays[idx]
                if ov["kind"] == "text":
                    menu.addAction("Remover este bloco de texto", lambda i=ov["index"]: self.removeTextRequested.emit(i))
                elif ov["kind"] == "image":
                    menu.addAction("Resetar posição/tamanho da imagem", lambda i=ov["index"]: self.resetImageRequested.emit(i))
            menu.exec(self.mapToGlobal(pt))
            return

        if event.button() == Qt.MouseButton.LeftButton:
            idx, mode = self._hit_overlay(pt)
            if idx >= 0:
                self._drag_idx = idx
                self._drag_mode = mode
                self._drag_start_v = self._to_video(pt)
                self._drag_orig_rect = tuple(self.overlays[idx]["rect"])
                self._drag_cur_rect = self._drag_orig_rect
                self._last_live_emit = 0.0
                ov = self.overlays[idx]
                self.dragStarted.emit(ov["kind"], ov["index"])
                self.update()

    def _compute_drag_rect(self, pt: QPoint) -> tuple[int, int, int, int]:
        vx, vy = self._to_video(pt)
        sx, sy = self._drag_start_v
        x0, y0, x1, y1 = self._drag_orig_rect
        W, H = self.img.width(), self.img.height()
        if self._drag_mode == "move":
            dx = vx - sx
            dy = vy - sy
            nw, nh = x1 - x0, y1 - y0
            nx0 = max(0, min(W - nw, x0 + dx))
            ny0 = max(0, min(H - nh, y0 + dy))
            return (int(nx0), int(ny0), int(nx0 + nw), int(ny0 + nh))
        # resize mantendo proporção a partir do canto superior esquerdo (ou centro)
        ow = max(12, x1 - x0)
        oh = max(12, y1 - y0)
        scale_x = (vx - x0) / float(ow)
        scale_y = (vy - y0) / float(oh)
        sc = max(0.35, min(3.0, max(scale_x, scale_y)))
        nw = max(16, int(round(ow * sc)))
        nh = max(16, int(round(oh * sc)))
        cx = (x0 + x1) / 2.0
        cy = (y0 + y1) / 2.0
        if self.overlays[self._drag_idx]["kind"] == "image":
            nx0, ny0 = x0, y0
        else:
            nx0 = int(round(cx - nw / 2.0))
            ny0 = int(round(cy - nh / 2.0))
        nx0 = max(0, min(W - 16, nx0))
        ny0 = max(0, min(H - 16, ny0))
        return (nx0, ny0, min(W, nx0 + nw), min(H, ny0 + nh))

    def mouseMoveEvent(self, event) -> None:
        if self.img is None or self.img.isNull():
            return
        pt = event.position().toPoint()
        if self._drag_idx >= 0:
            self._drag_cur_rect = self._compute_drag_rect(pt)
            now = time.monotonic()
            if now - self._last_live_emit >= 0.08:
                self._last_live_emit = now
                ov = self.overlays[self._drag_idx]
                self.itemTransformed.emit(
                    ov["kind"], ov["index"], self._drag_mode, self._drag_orig_rect, self._drag_cur_rect, False
                )
            self.update()
            return
        idx, mode = self._hit_overlay(pt)
        if idx != self._hover_idx:
            self._hover_idx = idx
            self.update()
        if mode == "resize":
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif mode == "move":
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event) -> None:
        if self._drag_idx < 0 or event.button() != Qt.MouseButton.LeftButton:
            return
        pt = event.position().toPoint()
        new_rect = self._compute_drag_rect(pt)
        ov = self.overlays[self._drag_idx]
        orig = self._drag_orig_rect
        mode = self._drag_mode
        self._drag_idx = -1
        self._drag_mode = ""
        if new_rect != orig:
            self.itemTransformed.emit(ov["kind"], ov["index"], mode, orig, new_rect, True)
        self.update()


_PROJECT_CORE_KEYS = {"reel", "photo", "cut", "fit", "pos_y", "kenburns", "text"}


class ReelItem:
    def __init__(self, path: str) -> None:
        self.job = core.Job(reel=path)
        self.manual_photo = False
        self.status = "analisando…"
        self.ready = False
        self.revisado = False
        self.notas = ""
        self.extra: dict = {}
        self.hints: list[tuple[int, int, int, int]] = []
        self.thumb: QIcon = QIcon()


def color_button_style(rgb: tuple[int, int, int]) -> str:
    r, g, b = rgb
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    fg = "#000" if lum > 150 else "#fff"
    return f"background: rgb({r},{g},{b}); color: {fg}; border: 1px solid {BORDER}; font-weight: 700;"


class Main(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.cfg = load_config()
        self.pool = QThreadPool.globalInstance()
        self.items: list[ReelItem] = []
        self.photos: list[str] = []
        self.cur: ReelItem | None = None
        self.photo_cache: dict[str, np.ndarray] = {}
        self.preview_id = 0
        self.preview_busy = False
        self.preview_again = False
        self.exporting = False
        self.cancel_flag = False
        self.loading_ui = False
        self._workers: set[Worker] = set()
        self.project_path: Path | None = None
        self.project_info: dict = {}
        self.project_dirty = False
        self._project_load_id = 0
        self._project_sig: tuple[int, int] | None = None
        self._ignore_watch_until = 0.0
        self._watcher = QFileSystemWatcher(self)
        self._watcher.fileChanged.connect(self._on_watched_change)
        self._watcher.directoryChanged.connect(self._on_watched_change)
        self._reload_timer = QTimer(self)
        self._reload_timer.setSingleShot(True)
        self._reload_timer.setInterval(500)
        self._reload_timer.timeout.connect(self._reload_watched_project)

        self._video_reader = ui_common.VideoFrameReader()
        self._playing = False
        self._was_playing_before_scrub = False
        self._play_t = 0.0
        self._play_last_mono = 0.0
        self._play_frame_idx = 0
        self._play_audio_path = ""
        self._play_timer = QTimer(self)
        self._play_timer.setInterval(40)
        self._play_timer.timeout.connect(self._on_play_tick)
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

        self.setWindowTitle(APP_NAME)
        self.setAcceptDrops(True)
        self._build_menubar()
        self.setMinimumSize(860, 560)
        screen = QApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            self.resize(min(1380, int(avail.width() * 0.92)), min(860, int(avail.height() * 0.90)))
        else:
            self.resize(1280, 780)

        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_sidebar())

        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)

        page = QWidget()
        page.setObjectName("page")
        page_lay = QVBoxLayout(page)
        page_lay.setContentsMargins(18, 16, 18, 14)
        page_lay.setSpacing(12)
        self.stack.addWidget(page)

        # Header
        hdr = QHBoxLayout()
        title_col = QVBoxLayout()
        h1 = QLabel("Trocar foto dos Reels")
        h1.setObjectName("h1")
        sub = QLabel("troca a foto do começo • mantém frase, música e vídeo • sai sem metadados")
        sub.setObjectName("muted")
        title_col.addWidget(h1)
        title_col.addWidget(sub)
        hdr.addLayout(title_col)
        hdr.addStretch()

        pair_lbl = QLabel("Distribuir fotos:")
        pair_lbl.setObjectName("muted")
        self.pairing = QComboBox()
        for key, label in PAIRING:
            self.pairing.addItem(label, key)
        idx = max(0, self.pairing.findData(self.cfg.get("pairing", "ordem")))
        self.pairing.setCurrentIndex(idx)
        self.pairing.currentIndexChanged.connect(self.on_pairing)
        hdr.addWidget(pair_lbl)
        hdr.addWidget(self.pairing)
        page_lay.addLayout(hdr)

        # Main 3-column responsive splitter
        body = QSplitter(Qt.Orientation.Horizontal)
        body.setChildrenCollapsible(False)
        body.setHandleWidth(8)
        page_lay.addWidget(body, 1)

        # Left column: Reels + Photos lists
        left_col = QVBoxLayout()
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(8)
        left_wrap = QWidget()
        left_wrap.setMinimumWidth(200)
        left_wrap.setMaximumWidth(360)
        left_wrap.setLayout(left_col)
        body.addWidget(left_wrap)

        rl = QLabel("Reels originais")
        rl.setObjectName("section")
        left_col.addWidget(rl)
        r_hdr = QHBoxLayout()
        r_hdr.setSpacing(6)
        btn_add_r = QPushButton("+ Adicionar")
        btn_add_r.clicked.connect(self.add_reels_dialog)
        btn_clr_r = QPushButton("Limpar")
        btn_clr_r.clicked.connect(self.clear_reels)
        btn_del_r = QPushButton("Remover")
        btn_del_r.setToolTip("Remove os Reels selecionados (Ctrl/Shift+clique pra vários, tecla Delete ou botão direito)")
        btn_del_r.clicked.connect(self.remove_current_reel)
        r_hdr.addWidget(btn_add_r, 1)
        r_hdr.addWidget(btn_del_r)
        r_hdr.addWidget(btn_clr_r)
        left_col.addLayout(r_hdr)

        self.reel_filter = QComboBox()
        self.reel_filter.addItem("Todos", "todos")
        self.reel_filter.addItem("Não revisados", "nao_revisados")
        self.reel_filter.addItem("Revisados", "revisados")
        self.reel_filter.addItem("Sem frase", "sem_frase")
        self.reel_filter.currentIndexChanged.connect(self.apply_reel_filter)
        left_col.addWidget(self.reel_filter)

        self.reel_list = QListWidget()
        self.reel_list.setIconSize(QSize(38, 52))
        self.reel_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.reel_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.reel_list.currentRowChanged.connect(self.on_select_reel)
        self.reel_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.reel_list.customContextMenuRequested.connect(self._reel_menu)
        self.reel_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.reel_list.installEventFilter(self)
        left_col.addWidget(self.reel_list, 1)

        pl = QLabel("Fotos novas da modelo")
        pl.setObjectName("section")
        left_col.addWidget(pl)
        p_hdr = QHBoxLayout()
        p_hdr.setSpacing(6)
        btn_add_p = QPushButton("+ Adicionar")
        btn_add_p.clicked.connect(self.add_photos_dialog)
        btn_clr_p = QPushButton("Limpar")
        btn_clr_p.clicked.connect(self.clear_photos)
        btn_del_p = QPushButton("Remover")
        btn_del_p.setToolTip("Remove as fotos selecionadas (Ctrl/Shift+clique pra várias, tecla Delete ou botão direito)")
        btn_del_p.clicked.connect(self.remove_current_photo)
        p_hdr.addWidget(btn_add_p, 1)
        p_hdr.addWidget(btn_del_p)
        p_hdr.addWidget(btn_clr_p)
        left_col.addLayout(p_hdr)

        self.photo_list = QListWidget()
        self.photo_list.setIconSize(QSize(38, 52))
        self.photo_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.photo_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.photo_list.setToolTip("Duplo clique: usar esta foto no Reels selecionado")
        self.photo_list.itemDoubleClicked.connect(self.use_photo_on_current)
        self.photo_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.photo_list.customContextMenuRequested.connect(self._photo_menu)
        self.photo_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.photo_list.installEventFilter(self)
        left_col.addWidget(self.photo_list, 1)

        tip = QLabel("Dica: arraste vídeos e fotos direto pra janela.\nDuplo clique numa foto = usar no Reels atual.")
        tip.setObjectName("cap")
        tip.setWordWrap(True)
        left_col.addWidget(tip)

        # Center column: Previews + timeline + export
        center_wrap = QWidget()
        center_wrap.setMinimumWidth(280)
        center_col = QVBoxLayout(center_wrap)
        center_col.setContentsMargins(0, 0, 0, 0)
        center_col.setSpacing(10)
        body.addWidget(center_wrap)

        viewers = QHBoxLayout()
        viewers.setSpacing(10)
        self.view_orig = FrameView("Original: arraste pra marcar a frase", editable=True)
        self.view_orig.boxesChanged.connect(self.on_boxes_changed)
        self.view_orig.colorPicked.connect(self.on_color_picked)
        self.view_res = ResultView("Resultado: arraste texto/imagem")
        self.view_res.dragStarted.connect(self._on_res_drag_start)
        self.view_res.itemTransformed.connect(self._on_res_transform)
        self.view_res.addTextRequested.connect(self.add_new_text_block)
        self.view_res.removeTextRequested.connect(self.remove_text_block)
        self.view_res.resetImageRequested.connect(self.reset_fix_image)
        viewers.addWidget(self.view_orig, 1)
        viewers.addWidget(self.view_res, 1)
        center_col.addLayout(viewers, 1)

        # Timeline card
        tl_card, tl_lay = card("Linha do tempo")
        t_row = QHBoxLayout()
        t_row.setSpacing(8)
        self.btn_play = QPushButton("▶")
        self.btn_play.setFixedSize(28, 28)
        self.btn_play.setToolTip("Reproduzir / Pausar vídeo em tempo real com edições e Anti-Cópia ao vivo")
        self.btn_play.setStyleSheet("padding: 0; border-radius: 14px; font-weight: 700;")
        self.btn_play.clicked.connect(self.toggle_play)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)
        self.slider.valueChanged.connect(self.on_time)
        self.slider.sliderPressed.connect(self._on_slider_pressed)
        self.slider.sliderReleased.connect(self._on_slider_released)
        self.time_lbl = QLabel("0,00 s")
        self.time_lbl.setObjectName("cap")
        self.time_lbl.setFixedWidth(56)
        self.ac_live_badge = QLabel("🛡 AC OFF")
        ui_common.update_ac_live_badge(self.ac_live_badge, False)
        t_row.addWidget(self.btn_play)
        t_row.addWidget(self.slider, 1)
        t_row.addWidget(self.time_lbl)
        t_row.addWidget(self.ac_live_badge)
        tl_lay.addLayout(t_row)

        cut_row = QHBoxLayout()
        cut_lbl = QLabel("A foto vai até:")
        cut_lbl.setObjectName("cap")
        self.cut_spin = QDoubleSpinBox()
        self.cut_spin.setDecimals(2)
        self.cut_spin.setRange(0.01, 600.0)
        self.cut_spin.setSingleStep(0.05)
        self.cut_spin.setSuffix(" s")
        self.cut_spin.setToolTip("Duração da foto inicial (mínimo 0,01 s = 1 frame para capa do Instagram)")
        self.cut_spin.valueChanged.connect(self.on_cut_changed)

        btn_cut_here = QPushButton("Marcar fim da foto aqui")
        btn_cut_here.clicked.connect(self.cut_here)
        btn_redetect = QPushButton("Detectar sozinho")
        btn_redetect.clicked.connect(self.redetect_cut)
        btn_jump_photo = QPushButton("Ver parte da foto")
        btn_jump_photo.clicked.connect(lambda: self.seek(max(0.0, (self.cur.job.cut * 0.4) if self.cur else 0.0)))
        btn_jump_vid = QPushButton("Ver vídeo do final")
        btn_jump_vid.clicked.connect(lambda: self.seek((self.cur.job.cut + 0.35) if self.cur else 0.0))
        btn_apply_cut_all = QPushButton("Aplicar duração a todos")
        btn_apply_cut_all.setToolTip("Copia a duração atual da foto para todos os outros vídeos da lista")
        btn_apply_cut_all.clicked.connect(self.apply_cut_all)

        cut_row.addWidget(cut_lbl)
        cut_row.addWidget(self.cut_spin)
        cut_row.addWidget(btn_cut_here)
        cut_row.addWidget(btn_redetect)
        cut_row.addStretch()
        tl_lay.addLayout(cut_row)

        jump_row = QHBoxLayout()
        jump_row.addWidget(btn_jump_photo)
        jump_row.addWidget(btn_jump_vid)
        jump_row.addWidget(btn_apply_cut_all)
        jump_row.addStretch()
        tl_lay.addLayout(jump_row)
        center_col.addWidget(tl_card)

        # Right column: Settings scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(260)
        scroll.setMaximumWidth(440)
        scroll.viewport().setStyleSheet("background: transparent;")
        body.addWidget(scroll)
        body.setStretchFactor(0, 1)
        body.setStretchFactor(1, 3)
        body.setStretchFactor(2, 1)
        body.setSizes([235, 495, 310])

        self.settings_box = QWidget()
        self.settings_box.setEnabled(False)
        s_lay = QVBoxLayout(self.settings_box)
        s_lay.setContentsMargins(0, 0, 4, 0)
        s_lay.setSpacing(10)
        scroll.setWidget(self.settings_box)

        # Photo panel
        p_card, p_lay = card("Foto nova")
        p_preview_row = QHBoxLayout()
        self.photo_thumb = QLabel("—")
        self.photo_thumb.setFixedSize(56, 76)
        self.photo_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo_thumb.setStyleSheet(f"background:{BORDER}; border-radius:8px;")
        self.photo_name = QLabel("Nenhuma foto nova")
        self.photo_name.setObjectName("cap")
        self.photo_name.setWordWrap(True)
        p_preview_row.addWidget(self.photo_thumb)
        p_preview_row.addWidget(self.photo_name, 1)
        p_lay.addLayout(p_preview_row)

        p_btns = QHBoxLayout()
        p_btns.setSpacing(6)
        btn_pick_p = QPushButton("Escolher foto…")
        btn_pick_p.clicked.connect(self.pick_photo_file)
        btn_reset_p = QPushButton("Distribuição auto")
        btn_reset_p.setToolTip("Voltar pra distribuição automática")
        btn_reset_p.clicked.connect(self.reset_photo)
        p_btns.addWidget(btn_pick_p, 1)
        p_btns.addWidget(btn_reset_p, 1)
        p_lay.addLayout(p_btns)

        self.fit_combo = QComboBox()
        self.fit_combo.addItem("Preencher a tela (corta as bordas)", "cover")
        self.fit_combo.addItem("Foto inteira com fundo desfocado", "blur")
        self.fit_combo.currentIndexChanged.connect(self.on_setting)
        p_lay.addWidget(self.fit_combo)

        self.posy = SliderRow("Posição da foto (cima ↔ baixo)", 0.0, 1.0, 0.5, step=0.02, fmt="{:.0%}")
        self.posy.s.valueChanged.connect(self.on_setting)
        p_lay.addWidget(self.posy)

        self.kenburns = QCheckBox("Zoom suave na foto (efeito de movimento)")
        self.kenburns.toggled.connect(self.on_setting)
        p_lay.addWidget(self.kenburns)
        s_lay.addWidget(p_card)

        # Text panel
        t_card, t_lay = card("Frase na tela")
        mode_grp = QButtonGroup(self)
        self.rb_copy = QRadioButton("Identificar e reescrever frase do vídeo")
        self.rb_write = QRadioButton("Escrever frase nova")
        self.rb_none = QRadioButton("Sem frase (só a foto)")
        for rb in (self.rb_copy, self.rb_write, self.rb_none):
            mode_grp.addButton(rb)
            rb.toggled.connect(self.on_setting)
            t_lay.addWidget(rb)

        self.copy_box = QWidget()
        cb_lay = QVBoxLayout(self.copy_box)
        cb_lay.setContentsMargins(0, 4, 0, 0)
        cb_lay.setSpacing(6)
        box_btns = QHBoxLayout()
        btn_auto_b = QPushButton("🔍 Identificar texto")
        btn_auto_b.setToolTip("Detecta a área do texto original via OCR e reescreve na tela de forma editável.")
        btn_auto_b.clicked.connect(self.auto_boxes)
        btn_add_txt = QPushButton("+ Texto")
        btn_add_txt.setToolTip("Adiciona um novo bloco de texto editável que você pode arrastar no Resultado")
        btn_add_txt.clicked.connect(lambda: self.add_new_text_block())
        btn_clr_b = QPushButton("Limpar caixas")
        btn_clr_b.clicked.connect(self.clear_boxes)
        box_btns.addWidget(btn_auto_b)
        box_btns.addWidget(btn_add_txt)
        box_btns.addWidget(btn_clr_b)
        cb_lay.addLayout(box_btns)

        self.img_btn = QPushButton("Marcar imagem")
        self.img_btn.setCheckable(True)
        self.img_btn.setToolTip(
            "Para Reels com print, foto ou figura por cima: ligue e arraste em volta dela no quadro Original.\n"
            "Essa área é copiada inteira do original; o texto dentro dela não entra na frase.\n"
            "Botão direito numa caixa apaga a caixa."
        )
        self.img_btn.toggled.connect(self._toggle_fix_mode)
        cb_lay.addWidget(self.img_btn)

        phrase_lbl = QLabel("Texto identificado — edite livremente:")
        phrase_lbl.setObjectName("muted")
        cb_lay.addWidget(phrase_lbl)
        self.phrase_edit = QTextEdit()
        self.phrase_edit.setAcceptRichText(False)
        self.phrase_edit.setFixedHeight(84)
        self.phrase_edit.setPlaceholderText(
            "O texto lido do vídeo aparece aqui e é reescrito na tela (nunca recortado). "
            "Edite livremente. Linha vazia separa blocos em lugares diferentes."
        )
        self.phrase_edit.textChanged.connect(self.on_setting)
        cb_lay.addWidget(self.phrase_edit)

        phrase_row = QHBoxLayout()
        self.btn_ai_rewrite = QPushButton("✨ Reescrever IA")
        self.btn_ai_rewrite.setToolTip("Reescreve o texto identificado com IA (sem leetspeak), mantendo gancho e emojis.")
        self.btn_ai_rewrite.clicked.connect(self.ai_rewrite_phrase)
        btn_reread = QPushButton("Ler OCR")
        btn_reread.setToolTip("Relê o texto nas caixas marcadas do vídeo original.")
        btn_reread.clicked.connect(self.reread_phrase)
        phrase_row.addWidget(self.btn_ai_rewrite, 1)
        phrase_row.addWidget(emoji_button(self.phrase_edit, self))
        phrase_row.addWidget(btn_reread)
        cb_lay.addLayout(phrase_row)

        scale_row = QHBoxLayout()
        self.phrase_scale = SliderRow(
            "Tamanho do texto no resultado",
            0.50,
            1.50,
            1.00,
            step=0.02,
            fmt="{:.0%}",
            tooltip="Reduz ou aumenta o tamanho do texto reescrito no resultado (100% = tamanho detectado).",
        )
        self.phrase_scale.s.valueChanged.connect(self.on_setting)
        self.btn_scale_reset = QPushButton("100%")
        self.btn_scale_reset.setToolTip("Voltar ao tamanho detectado")
        self.btn_scale_reset.setFixedWidth(56)
        self.btn_scale_reset.clicked.connect(lambda: self.phrase_scale.setValue(1.0))
        scale_row.addWidget(self.phrase_scale, 1)
        scale_row.addWidget(self.btn_scale_reset)
        cb_lay.addLayout(scale_row)

        color_row = QHBoxLayout()
        self.key_btn = QPushButton("Cor do texto")
        self.key_btn.clicked.connect(self.pick_key_color)
        btn_dropper = QPushButton("Conta-gotas")
        btn_dropper.setToolTip("Puxa a cor de qualquer pixel do vídeo original para o texto reescrito.")
        btn_dropper.clicked.connect(self.start_dropper)
        color_row.addWidget(self.key_btn, 1)
        color_row.addWidget(btn_dropper)
        cb_lay.addLayout(color_row)

        style_row = QHBoxLayout()
        style_row.addWidget(QLabel("Estilo do texto:"))
        self.copy_style_combo = QComboBox()
        self.copy_style_combo.addItem("Contorno preto", "outline")
        self.copy_style_combo.addItem("Sombra", "shadow")
        self.copy_style_combo.addItem("Fundo em pílula", "box")
        self.copy_style_combo.currentIndexChanged.connect(self.on_setting)
        style_row.addWidget(self.copy_style_combo, 1)
        cb_lay.addLayout(style_row)
        t_lay.addWidget(self.copy_box)

        self.write_box = QWidget()
        wb_lay = QVBoxLayout(self.write_box)
        wb_lay.setContentsMargins(0, 4, 0, 0)
        wb_lay.setSpacing(6)
        self.text_edit = QTextEdit()
        self.text_edit.setFixedHeight(72)
        self.text_edit.setPlaceholderText("Digite a frase aqui…")
        self.text_edit.textChanged.connect(self.on_setting)
        wb_lay.addWidget(self.text_edit)
        em_row = QHBoxLayout()
        em_row.addStretch(1)
        em_row.addWidget(emoji_button(self.text_edit, self))
        wb_lay.addLayout(em_row)

        self.font_size = SliderRow("Tamanho da letra", 20, 110, 54, step=2)
        self.font_size.s.valueChanged.connect(self.on_setting)
        wb_lay.addWidget(self.font_size)

        self.text_y = SliderRow("Altura da frase (cima ↔ baixo)", 0.05, 0.90, 0.25, step=0.02, fmt="{:.0%}")
        self.text_y.s.valueChanged.connect(self.on_setting)
        wb_lay.addWidget(self.text_y)

        style_row = QHBoxLayout()
        self.style_combo = QComboBox()
        self.style_combo.addItem("Contorno preto", "outline")
        self.style_combo.addItem("Sombra", "shadow")
        self.style_combo.addItem("Tarja escura", "box")
        self.style_combo.currentIndexChanged.connect(self.on_setting)
        self.text_color_btn = QPushButton("Cor")
        self.text_color_btn.clicked.connect(self.pick_text_color)
        style_row.addWidget(self.style_combo, 1)
        style_row.addWidget(self.text_color_btn)
        wb_lay.addLayout(style_row)
        t_lay.addWidget(self.write_box)

        btn_apply_all = QPushButton("Aplicar a todos os Reels")
        btn_apply_all.clicked.connect(self.apply_all)
        t_lay.addWidget(btn_apply_all)

        rev_row = QHBoxLayout()
        self.revisado_cb = QCheckBox("Revisado (✓)")
        self.revisado_cb.setToolTip("Marca este Reels como revisado (Ctrl+Enter marca e avança)")
        self.revisado_cb.toggled.connect(self.on_revisado_toggled)
        rev_row.addWidget(self.revisado_cb)
        rev_row.addStretch()
        t_lay.addLayout(rev_row)

        self.notes_edit = QLineEdit()
        self.notes_edit.setPlaceholderText("Notas da revisão (opcional)…")
        self.notes_edit.textChanged.connect(self.on_notes_changed)
        t_lay.addWidget(self.notes_edit)
        s_lay.addWidget(t_card)

        s_lay.addWidget(self._build_watermark_panel())
        s_lay.addStretch()

        # Bottom export bar
        bot = QHBoxLayout()
        self.status = QLabel("Pronto")
        self.status.setObjectName("muted")
        self.review_lbl = QLabel("")
        self.review_lbl.setObjectName("cap")
        self.pbar = QProgressBar()
        self.pbar.setFixedWidth(220)
        self.pbar.setVisible(False)
        self.cancel_btn = QPushButton("Cancelar")
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(lambda: setattr(self, "cancel_flag", True))
        self.anti_copy_ctrl = anti_copy_ui.AntiCopyControl(compact=True)
        ui_common.update_ac_live_badge(self.ac_live_badge, self.anti_copy_ctrl.get_config().enabled)
        anti_copy_ui.get_store().changed.connect(self._on_anticopy_changed)
        self.export_btn = QPushButton("Gerar todos os vídeos")
        self.export_btn.setObjectName("primary")
        self.export_btn.clicked.connect(self.export_all)
        bot.addWidget(self.status, 1)
        bot.addWidget(self.review_lbl)
        bot.addWidget(self.pbar)
        bot.addWidget(self.cancel_btn)
        bot.addWidget(self.anti_copy_ctrl)
        bot.addWidget(self.export_btn)
        page_lay.addLayout(bot)

        self._setup_shortcuts()
        self._sync_mode_boxes()

        self.batch_page = batch_ui.BatchCreatePage()
        self.profile_page = profile_dialog.ProfilePage()
        self.ai_config_page = ai_config_ui.AIConfigPage()
        self.poster_page = poster_ui.PosterPage()
        self.swap_video_page = swap_video_ui.SwapVideoPage()
        self.scene_splitter_page = scene_splitter_ui.SceneSplitterPage()
        self.flow_page = flow_ui.FlowAutomationPage()
        self.stack.addWidget(self.batch_page)           # 1
        self.stack.addWidget(self.profile_page)         # 2
        self.stack.addWidget(self.ai_config_page)       # 3
        self.stack.addWidget(self.poster_page)          # 4
        self.stack.addWidget(self.swap_video_page)      # 5
        self.stack.addWidget(self.scene_splitter_page)  # 6
        self.stack.addWidget(self.flow_page)            # 7
        self.stack.currentChanged.connect(self._on_page_changed)

        self.profile_page.profile_updated.connect(self.set_active_profile)
        self.ai_config_page.config_saved.connect(self.set_active_profile)
        self.flow_page.profile_updated.connect(self.set_active_profile)

        import app_bus

        self.bus = app_bus.get_bus()
        self.bus_bridge = app_bus.create_qt_bridge(self.bus, self)
        self.bus_bridge.midia_anexada.connect(self._on_ipc_media_attached)
        self._register_shutdown_hooks()

    def _on_page_changed(self, idx: int) -> None:
        if idx != 0:
            self.pause_playback()
        for page_idx, attr in ((1, "batch_page"), (5, "swap_video_page"), (6, "scene_splitter_page")):
            if idx != page_idx:
                pg = getattr(self, attr, None)
                if pg is not None and hasattr(pg, "pause_playback"):
                    pg.pause_playback()

    def _on_anticopy_changed(self, cfg=None) -> None:
        if cfg is None:
            cfg = anti_copy_ui.get_store().get()
        ui_common.update_ac_live_badge(self.ac_live_badge, bool(getattr(cfg, "enabled", False)))
        if self.cur is not None and self.cur.ready:
            self._play_frame_idx += 1
            if not self._playing:
                self.schedule_preview()

    def _register_shutdown_hooks(self) -> None:
        import app_bus

        def _stop_timers() -> None:
            self.stop_playback(reset=False)
            if self._reload_timer.isActive():
                self._reload_timer.stop()
            for attr in ("batch_page", "swap_video_page", "scene_splitter_page"):
                pg = getattr(self, attr, None)
                if pg is not None and hasattr(pg, "pause_playback"):
                    pg.pause_playback()
            if hasattr(self, "poster_page"):
                self.poster_page.stop_timers()
            if hasattr(self, "flow_page") and getattr(self.flow_page, "_tick_timer", None) is not None:
                self.flow_page._tick_timer.stop()

        def _cancel_all() -> None:
            self.cancel_flag = True
            for attr in ("batch_page", "swap_video_page", "scene_splitter_page", "flow_page", "poster_page"):
                pg = getattr(self, attr, None)
                if pg is not None and hasattr(pg, "_cancelled"):
                    pg._cancelled = True

        def _close_drivers() -> None:
            self._video_reader.close()
            if self._media_player is not None:
                try:
                    self._media_player.stop()
                    self._media_player.setSource("")
                except Exception:
                    pass
            try:
                anti_copy_ui.get_store().changed.disconnect(self._on_anticopy_changed)
            except Exception:
                pass
            for attr in ("batch_page", "swap_video_page", "scene_splitter_page", "flow_page", "poster_page"):
                pg = getattr(self, attr, None)
                if pg is not None and hasattr(pg, "shutdown"):
                    pg.shutdown()

        def _release_views() -> None:
            if getattr(self, "bus_bridge", None) is not None:
                self.bus_bridge.close()
            if getattr(self, "_log_dlg", None) is not None:
                self._log_dlg.close()

        def _persist_state() -> None:
            save_config(self.cfg)

        self.bus.register_shutdown_hook(app_bus.SHUTDOWN_PHASE_TIMERS, "timers", _stop_timers)
        self.bus.register_shutdown_hook(app_bus.SHUTDOWN_PHASE_CANCEL, "cancel_workers", _cancel_all)
        self.bus.register_shutdown_hook(app_bus.SHUTDOWN_PHASE_DRIVERS, "playwright_and_webengine", _close_drivers)
        self.bus.register_shutdown_hook(app_bus.SHUTDOWN_PHASE_VIEWS, "views_and_bridge", _release_views)
        self.bus.register_shutdown_hook(app_bus.SHUTDOWN_PHASE_PERSIST, "persist_config", _persist_state)

    def _on_ipc_media_attached(self, ev) -> None:
        paths = ev.payload.get("paths") or []
        kind = ev.payload.get("kind", "")
        targets = ev.payload.get("target_tools") or []
        if kind == "video" and paths and "postador" in targets and hasattr(self, "poster_page"):
            added = self.poster_page.enqueue_media_paths(paths)
            if added:
                self.status.setText(f"IPC: {added} vídeo(s) de '{ev.source}' sincronizados com o Postador.")

    def set_active_profile(self, prof) -> None:
        self.batch_page.set_profile(prof)
        self.profile_page.set_profile(prof)
        self.ai_config_page.set_profile(prof)
        self.poster_page.set_profile(prof)
        self.swap_video_page.set_profile(prof)
        self.scene_splitter_page.set_profile(prof)
        self.flow_page.set_profile(prof)
        if hasattr(self, "bus"):
            self.bus.emit_profile_changed(prof.id if prof is not None else "", profile=prof, source="app")
        if hasattr(self, "sb_profile_lbl"):
            if prof is not None:
                name_short = prof.name if len(prof.name) <= 22 else (prof.name[:21] + "…")
                self.sb_profile_lbl.setText(f"👤 {name_short}")
                tip = f"{prof.name} — {prof.niche_style}" if prof.niche_style else prof.name
                self.sb_profile_lbl.setToolTip(tip)
            else:
                self.sb_profile_lbl.setText("👤 Sem perfil ativo")
                self.sb_profile_lbl.setToolTip("Nenhum perfil de modelo selecionado")
        if hasattr(self, "sb_profile_combo"):
            self._refresh_sidebar_profiles(active_id=prof.id if prof is not None else "")

    def _refresh_sidebar_profiles(self, active_id: str = "") -> None:
        import profiles as _profiles

        self.sb_profile_combo.blockSignals(True)
        self.sb_profile_combo.clear()
        self.sb_profile_combo.addItem("Sem perfil ativo", "")
        profs = _profiles.list_profiles()
        for p in profs:
            self.sb_profile_combo.addItem(p.name, p.id)
            row_idx = self.sb_profile_combo.count() - 1
            tip = f"{p.name} ({p.niche_style})" if p.niche_style else p.name
            self.sb_profile_combo.setItemData(row_idx, tip, Qt.ItemDataRole.ToolTipRole)
        self.sb_profile_combo.addItem("+ Gerenciar / Criar perfil…", "__manage__")
        idx = self.sb_profile_combo.findData(active_id)
        self.sb_profile_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.sb_profile_combo.blockSignals(False)

    def _on_sidebar_profile_changed(self, _index: int) -> None:
        import profiles as _profiles

        pid = self.sb_profile_combo.currentData()
        if pid == "__manage__":
            dlg = profile_dialog.ProfileDialog(self)
            if dlg.exec() == profile_dialog.QDialog.DialogCode.Accepted and dlg.selected_profile:
                self.set_active_profile(dlg.selected_profile)
            else:
                cur_id = self.profile_page.profile.id if self.profile_page.profile else ""
                self._refresh_sidebar_profiles(active_id=cur_id)
            return
        if not pid:
            self.set_active_profile(None)
            return
        try:
            prof = _profiles.load_profile(str(pid))
            self.set_active_profile(prof)
        except Exception as exc:
            self.status.setText(f"Erro ao trocar perfil: {exc}")

    def _build_sidebar(self) -> QFrame:
        sb = QFrame()
        sb.setObjectName("sidebar")
        sb.setFixedWidth(196)
        sb_outer = QVBoxLayout(sb)
        sb_outer.setContentsMargins(0, 0, 0, 0)
        sb_outer.setSpacing(0)

        sb_scroll = QScrollArea()
        sb_scroll.setWidgetResizable(True)
        sb_scroll.setFrameShape(QFrame.Shape.NoFrame)
        sb_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sb_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        sb_scroll.viewport().setStyleSheet("background: transparent;")

        sb_inner = QWidget()
        sb_inner.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(sb_inner)
        lay.setContentsMargins(12, 14, 12, 12)
        lay.setSpacing(7)

        brand_row = QHBoxLayout()
        logo = QLabel("▶")
        logo.setFixedSize(36, 36)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet(f"background: {ACCENT}; border-radius: 10px; color: white; font-size: 17pt; font-weight: 700;")
        brand_txt = QVBoxLayout()
        brand_txt.setSpacing(0)
        b1 = QLabel("Editor")
        b1.setObjectName("brand")
        b2 = QLabel("de Reels")
        b2.setObjectName("muted")
        brand_txt.addWidget(b1)
        brand_txt.addWidget(b2)
        brand_row.addWidget(logo)
        brand_row.addLayout(brand_txt)
        brand_row.addStretch()
        lay.addLayout(brand_row)

        self.sb_profile_lbl = QLabel("👤 Sem perfil ativo")
        self.sb_profile_lbl.setStyleSheet(
            "background: #0B0D12; border: 1px solid #2A2F3D; border-radius: 8px; "
            "color: #93C5FD; font-size: 8.5pt; font-weight: 600; padding: 6px 8px;"
        )
        self.sb_profile_lbl.setWordWrap(False)
        self.sb_profile_lbl.setMinimumHeight(28)
        lay.addWidget(self.sb_profile_lbl)

        self.sb_profile_combo = QComboBox()
        self.sb_profile_combo.setToolTip("Trocar rapidamente o perfil ativo de modelo em todas as abas")
        self.sb_profile_combo.currentIndexChanged.connect(self._on_sidebar_profile_changed)
        self._refresh_sidebar_profiles()
        lay.addWidget(self.sb_profile_combo)
        lay.addSpacing(4)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        nav_items = [
            ("  🖼   Trocar foto", 0),
            ("  🎞   Trocar vídeo", 5),
            ("  🎬   Criar em massa", 1),
            ("  ✂   Separador de cena", 6),
            ("  ⚡   Automação Flow", 7),
            ("  👤   Perfil da Modelo", 2),
            ("  ⚙   Config AI", 3),
            ("  📤   Postador", 4),
        ]
        for label, idx in nav_items:
            b = QPushButton(label)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setChecked(idx == 0)
            b.clicked.connect(lambda _=False, i=idx: self.stack.setCurrentIndex(i))
            self._nav_group.addButton(b, idx)
            lay.addWidget(b)

        lay.addStretch()

        out_lbl = QLabel("Pasta de saída")
        out_lbl.setObjectName("section")
        self.out_btn = QPushButton()
        self.out_btn.clicked.connect(self.choose_output)
        self._update_out_btn()
        btn_open_out = QPushButton("Abrir pasta")
        btn_open_out.clicked.connect(self.open_output)
        lay.addWidget(out_lbl)
        lay.addWidget(self.out_btn)
        lay.addWidget(btn_open_out)

        lay.addSpacing(6)
        clean_lbl = QLabel("Privacidade")
        clean_lbl.setObjectName("section")
        self.clean_cb = QCheckBox("Limpar metadados")
        self.clean_cb.setChecked(bool(self.cfg.get("clean", True)))
        self.clean_cb.setToolTip("Apaga data, programa e outras informações escondidas dos vídeos prontos (ffmpeg + exiftool).")
        self.clean_cb.toggled.connect(self._on_clean_toggled)
        self.clean_hint = QLabel("Remove EXIF, GPS e tags de software dos vídeos exportados.")
        self.clean_hint.setObjectName("muted")
        self.clean_hint.setStyleSheet("font-size: 9pt;")
        self.clean_hint.setWordWrap(True)
        lay.addWidget(clean_lbl)
        lay.addWidget(self.clean_cb)
        lay.addWidget(self.clean_hint)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background: {BORDER};")
        lay.addWidget(sep)

        self.btn_logs = QPushButton("📋 Logs do sistema")
        self.btn_logs.setToolTip("Abrir painel de logs em tempo real e arquivo rotativo (logs/editor_de_reels.log)")
        self.btn_logs.clicked.connect(self.open_log_viewer)
        lay.addWidget(self.btn_logs)

        credit = QLabel("Editor de Reels — Reconstrução Limpa")
        credit.setObjectName("muted")
        credit.setStyleSheet("font-size: 8.5pt;")
        credit.setWordWrap(True)
        lay.addWidget(credit)

        sb_scroll.setWidget(sb_inner)
        sb_outer.addWidget(sb_scroll)
        return sb

    def open_log_viewer(self) -> None:
        dlg = getattr(self, "_log_dlg", None)
        if dlg is None:
            dlg = ui_common.LogViewerDialog(self)
            self._log_dlg = dlg
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _build_menubar(self) -> None:
        mb = self.menuBar()
        mb.setStyleSheet(
            f"QMenuBar {{ background: {SURF}; border-bottom: 1px solid {BORDER}; padding: 2px 6px; }}"
            f"QMenuBar::item {{ padding: 4px 10px; border-radius: 4px; }}"
            f"QMenuBar::item:selected {{ background: {SURF2}; }}"
            f"QMenu {{ background: {SURF}; border: 1px solid {BORDER}; padding: 4px; }}"
            f"QMenu::item {{ padding: 6px 24px 6px 12px; border-radius: 4px; }}"
            f"QMenu::item:selected {{ background: {ACCENT}; color: #FFFFFF; }}"
        )
        m_arq = mb.addMenu("Arquivo")

        act_open = QAction("Importar projeto…", self)
        act_open.setShortcut(QKeySequence("Ctrl+O"))
        act_open.triggered.connect(self.import_project_dialog)
        m_arq.addAction(act_open)

        act_save = QAction("Exportar projeto…", self)
        act_save.setShortcut(QKeySequence("Ctrl+S"))
        act_save.triggered.connect(self.export_project)
        m_arq.addAction(act_save)

        act_save_as = QAction("Exportar projeto como…", self)
        act_save_as.setShortcut(QKeySequence("Ctrl+Shift+S"))
        act_save_as.triggered.connect(self.export_project_as)
        m_arq.addAction(act_save_as)

    def _update_window_title(self) -> None:
        if self.project_path is not None:
            mark = " *" if self.project_dirty else ""
            self.setWindowTitle(f"{APP_NAME} — {self.project_path.name}{mark}")
        else:
            self.setWindowTitle(APP_NAME)

    def _mark_dirty(self) -> None:
        if self.loading_ui:
            return
        if not self.project_dirty:
            self.project_dirty = True
            self._update_window_title()

    @staticmethod
    def _file_sig(path: Path) -> tuple[int, int] | None:
        try:
            st = path.stat()
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return None

    def _watch_project(self, path: Path | None) -> None:
        files = self._watcher.files()
        if files:
            self._watcher.removePaths(files)
        dirs = self._watcher.directories()
        if dirs:
            self._watcher.removePaths(dirs)
        if path is not None:
            if path.parent.exists():
                self._watcher.addPath(str(path.parent))
            if path.exists():
                self._watcher.addPath(str(path))
            self._project_sig = self._file_sig(path)
        else:
            self._project_sig = None

    def _on_watched_change(self, _changed_path: str) -> None:
        if self.project_path is None or time.monotonic() < self._ignore_watch_until:
            return
        self._reload_timer.start()

    def _reload_watched_project(self) -> None:
        if self.project_path is None or time.monotonic() < self._ignore_watch_until:
            return
        path = self.project_path
        if not path.exists():
            return
        # Re-adiciona ao watcher caso o Git tenha trocado o arquivo inteiro
        if str(path) not in self._watcher.files():
            self._watcher.addPath(str(path))
        new_sig = self._file_sig(path)
        if new_sig == self._project_sig:
            return
        self._project_sig = new_sig
        if self.project_dirty:
            ans = QMessageBox.question(
                self,
                APP_NAME,
                f"O arquivo '{path.name}' foi alterado no disco, mas você tem edições não salvas.\n\n"
                "Deseja recarregar o projeto e descartar suas alterações?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                return
        self.import_project(path, from_reload=True)

    def import_project_dialog(self) -> None:
        start_dir = str(self.project_path.parent) if self.project_path else str(Path.cwd())
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Importar projeto",
            start_dir,
            f"Projeto do Editor de Reels (*{projeto.EXTENSAO})",
        )
        if path:
            self.import_project(path)

    def import_project(self, path: str | Path, from_reload: bool = False) -> bool:
        if self.exporting:
            return False
        proj_path = Path(path).resolve()
        try:
            jobs, raw, info = projeto.carregar(proj_path)
        except Exception as exc:
            QMessageBox.warning(self, APP_NAME, f"Não foi possível abrir o projeto:\n{exc}")
            return False

        prev_name = Path(self.cur.job.reel).name if self.cur is not None else None
        self._project_load_id += 1
        load_id = self._project_load_id

        # Limpa listas mantendo cache de fotos já carregadas que continuam sendo usadas
        used_photos: list[str] = []
        seen_photos: set[str] = set()
        for j in jobs:
            if j.photo and j.photo not in seen_photos:
                seen_photos.add(j.photo)
                used_photos.append(j.photo)
        self.photo_cache = {k: v for k, v in self.photo_cache.items() if k in seen_photos}

        self.loading_ui = True
        try:
            self.items.clear()
            self.reel_list.clear()
            self.photos.clear()
            self.photo_list.clear()
            self.cur = None
            self.view_orig.set_frame(None)
            self.view_res.set_frame(None)
            self.view_orig.boxes = []
            self.view_orig.hints = []

            for p in used_photos:
                self.photos.append(p)
                li = QListWidgetItem(Path(p).stem)
                li.setToolTip(p)
                try:
                    bgr = self.photo_cache.get(p)
                    if bgr is None:
                        bgr = core.load_photo(p)
                        self.photo_cache[p] = bgr
                    li.setIcon(thumb_icon(bgr))
                except Exception:
                    li.setText(f"(erro) {Path(p).name}")
                self.photo_list.addItem(li)

            for job, r in zip(jobs, raw):
                it = ReelItem(job.reel)
                it.job = job
                it.manual_photo = True
                it.ready = True
                it.revisado = bool(r.get("revisado", False))
                it.notas = str(r.get("notas", "") or "")
                it.extra = {k: v for k, v in r.items() if k not in _PROJECT_CORE_KEYS}
                it.status = "pronto" if (job.text.mode != "copy" or job.text.boxes) else "marque a frase"
                self.items.append(it)
                li = QListWidgetItem(self._reel_text(it))
                if it.notas:
                    li.setToolTip(it.notas)
                self.reel_list.addItem(li)
                self.refresh_reel_row(it)
                self.start(
                    self._load_project_thumb,
                    it,
                    on_done=lambda res, item=it, lid=load_id: self._on_project_thumb(item, res, lid),
                )
        finally:
            self.loading_ui = False

        self.project_path = proj_path
        self.project_info = dict(info) if isinstance(info, dict) else {}
        self.project_dirty = False
        self._update_window_title()
        self._watch_project(proj_path)
        self.apply_reel_filter()

        sel_row = 0
        if prev_name is not None:
            for idx, it in enumerate(self.items):
                if Path(it.job.reel).name == prev_name:
                    sel_row = idx
                    break
        if self.items:
            self.reel_list.setCurrentRow(sel_row)
            self.on_select_reel(sel_row)
        else:
            self.settings_box.setEnabled(False)

        if isinstance(info.get("batch"), dict):
            batch_state = info["batch"]
            pid = batch_state.get("profile_id")
            if pid:
                try:
                    import profiles as _profiles
                    self.set_active_profile(_profiles.load_profile(pid))
                except Exception:
                    pass
            self.batch_page.import_state(batch_state, proj_path.parent)
            if (not self.items and self.batch_page.items) or info.get("active_tab") == 1:
                self.stack.setCurrentIndex(1)
                btn = self._nav_group.button(1)
                if btn:
                    btn.setChecked(True)

        self.update_summary()
        batch_n = len(self.batch_page.items)
        if from_reload:
            self.status.setText("Projeto atualizado (git pull)")
        else:
            self.status.setText(f"Projeto carregado: {proj_path.name} ({len(self.items)} Reels, {batch_n} no lote)")
        return True

    @staticmethod
    def _load_project_thumb(item: ReelItem) -> tuple[core.VideoInfo | None, QIcon | None]:
        info = item.job.info
        if info is None:
            try:
                info = core.probe(item.job.reel)
            except Exception:
                info = None
        icon = None
        try:
            frame = core.read_frame(item.job.reel, max(0.05, item.job.cut * 0.5))
            if frame is not None:
                icon = thumb_icon(frame)
        except Exception:
            icon = None
        return info, icon

    def _on_project_thumb(self, item: ReelItem, result, load_id: int) -> None:
        if load_id != self._project_load_id or item not in self.items:
            return
        info, icon = result
        if info is not None and item.job.info is None:
            item.job.info = info
        if icon is not None:
            item.thumb = icon
        self.refresh_reel_row(item)

    def _save_project_to(self, path: Path) -> bool:
        if not path.suffix:
            path = path.with_suffix(projeto.EXTENSAO)
        jobs = [it.job for it in self.items]
        extras = []
        for it in self.items:
            ex = dict(it.extra)
            if it.revisado:
                ex["revisado"] = True
            else:
                ex.pop("revisado", None)
            if it.notas.strip():
                ex["notas"] = it.notas.strip()
            else:
                ex.pop("notas", None)
            extras.append(ex)
        save_info = dict(self.project_info or {})
        save_info["active_tab"] = self.stack.currentIndex()
        save_info["batch"] = self.batch_page.export_state(path.parent)
        try:
            self._ignore_watch_until = time.monotonic() + 1.5
            projeto.salvar(path, jobs, extras=extras, info=save_info)
        except Exception as exc:
            QMessageBox.warning(self, APP_NAME, f"Não foi possível salvar o projeto:\n{exc}")
            return False
        self.project_info = save_info
        self.project_path = path.resolve()
        self.project_dirty = False
        self._update_window_title()
        self._watch_project(self.project_path)
        batch_n = len(self.batch_page.items)
        self.status.setText(f"Projeto salvo em {self.project_path.name} ({len(jobs)} Reels, {batch_n} no lote)")
        self.batch_page.fold_lbl.setText(f"✓ Projeto salvo em {self.project_path.name} ({batch_n} itens no lote)")
        return True

    def export_project(self) -> None:
        if self.project_path is not None:
            self._save_project_to(self.project_path)
        else:
            self.export_project_as()

    def export_project_as(self) -> None:
        suggested = str(self.project_path) if self.project_path else str(Path.cwd() / f"projeto{projeto.EXTENSAO}")
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar projeto",
            suggested,
            f"Projeto do Editor de Reels (*{projeto.EXTENSAO})",
        )
        if path:
            self._save_project_to(Path(path))

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        paths: list[str] = []
        for url in event.mimeData().urls():
            p = Path(url.toLocalFile())
            if p.is_dir():
                for child in sorted(p.iterdir()):
                    if child.is_file():
                        paths.append(str(child))
            elif p.is_file():
                paths.append(str(p))
        self.add_paths(paths)

    def add_paths(self, paths: list[str]) -> None:
        projs = [p for p in paths if Path(p).suffix.lower() == projeto.EXTENSAO]
        if projs:
            self.import_project(projs[0])
            return
        videos = [p for p in paths if Path(p).suffix.lower() in core.VIDEO_EXT]
        images = [p for p in paths if Path(p).suffix.lower() in core.IMAGE_EXT]
        if videos:
            self.add_reels(videos)
        if images:
            self.add_photos(images)

    def add_reels_dialog(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "Escolher Reels", str(Path.home() / "Downloads"),
            "Vídeos (*.mp4 *.mov *.m4v *.webm *.mkv *.avi)",
        )
        if files:
            self.add_reels(files)

    def add_photos_dialog(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "Escolher fotos novas", str(Path.home() / "Downloads"),
            "Imagens (*.jpg *.jpeg *.png *.webp *.bmp)",
        )
        if files:
            self.add_photos(files)

    def add_reels(self, paths: list[str]) -> None:
        first_new = len(self.items)
        for p in paths:
            it = ReelItem(p)
            self.items.append(it)
            li = QListWidgetItem(self._reel_text(it))
            self.reel_list.addItem(li)
            self.start(self.analyze, it, on_done=lambda res, item=it: self.on_analyzed(item, res))
        self.assign_photos()
        if self.reel_list.currentRow() < 0 and self.items:
            self.reel_list.setCurrentRow(first_new)

    def start(self, fn, *args, on_done=None, on_failed=None, on_progress=None) -> Worker:
        w = Worker(fn, *args)
        self._workers.add(w)
        w.signals.done.connect(lambda res: (self._workers.discard(w), on_done and on_done(res)))
        w.signals.failed.connect(lambda err: (self._workers.discard(w), (on_failed or self.on_worker_failed)(err)))
        if on_progress:
            w.signals.progress.connect(on_progress)
        self.pool.start(w)
        return w

    def on_worker_failed(self, err: str) -> None:
        self.status.setText(f"Erro: {err}")

    @staticmethod
    def analyze(item: ReelItem) -> tuple[ReelItem, bool]:
        try:
            return Main._analyze(item), True
        except Exception:
            item.status = "erro: não abriu"
            return item, False

    @staticmethod
    def _analyze(item: ReelItem) -> ReelItem:
        info = core.probe(item.job.reel)
        item.job.info = info
        item.job.cut = core.detect_cut(item.job.reel, info)
        frame = core.read_frame(item.job.reel, max(0.1, item.job.cut * 0.75))
        if frame is not None:
            item.job.text.boxes = core.auto_text_boxes(frame)
            _read_phrase_into(item.job.text, frame)
            item.job.text.boxes = core.drop_wordless_boxes(item.job.text.boxes, item.job.text.layouts)
            item.thumb = thumb_icon(frame)
        return item

    def on_analyzed(self, item: ReelItem, result) -> None:
        _, ok = result
        item.ready = ok
        if ok:
            item.status = self._box_status(item)
        self.refresh_reel_row(item)
        self.update_summary()
        if self.cur is item:
            self.load_current()

    def add_photos(self, paths: list[str]) -> None:
        for p in paths:
            self.photos.append(p)
            li = QListWidgetItem(Path(p).stem)
            li.setToolTip(p)
            try:
                bgr = core.load_photo(p)
                self.photo_cache[p] = bgr
                li.setIcon(thumb_icon(bgr))
            except Exception:
                li.setText(f"(erro) {Path(p).name}")
            self.photo_list.addItem(li)
        self.assign_photos()
        if self.cur is not None:
            self.load_current()

    def clear_reels(self) -> None:
        if self.exporting:
            return
        self.stop_playback(reset=False)
        self._video_reader.close()
        self.items.clear()
        self.reel_list.clear()
        self.cur = None
        self.view_orig.set_frame(None)
        self.view_res.set_frame(None)
        self.view_orig.boxes = []
        self.settings_box.setEnabled(False)
        self.update_summary()

    def _reel_menu(self, pos) -> None:
        li = self.reel_list.itemAt(pos)
        if li is None:
            return
        if not li.isSelected():
            self.reel_list.setCurrentItem(li)
        menu = QMenu(self)
        n = len(self.reel_list.selectedItems())
        menu.addAction("Remover este Reels" if n <= 1 else f"Remover {n} Reels", self.remove_current_reel)
        menu.exec(self.reel_list.viewport().mapToGlobal(pos))

    def _photo_menu(self, pos) -> None:
        li = self.photo_list.itemAt(pos)
        if li is None:
            return
        if not li.isSelected():
            self.photo_list.setCurrentItem(li)
        menu = QMenu(self)
        menu.addAction("Usar no Reels selecionado", lambda: self.use_photo_on_current(li))
        n = len(self.photo_list.selectedItems())
        menu.addAction("Remover esta foto" if n <= 1 else f"Remover {n} fotos", self.remove_current_photo)
        menu.exec(self.photo_list.viewport().mapToGlobal(pos))

    @staticmethod
    def _picked_rows(lw: QListWidget) -> list[int]:
        rows = sorted({lw.row(li) for li in lw.selectedItems()})
        if not rows and lw.currentRow() >= 0:
            rows = [lw.currentRow()]
        return rows

    def eventFilter(self, obj, ev) -> bool:
        if ev.type() == QEvent.Type.KeyPress and ev.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            if obj is self.reel_list:
                self.remove_current_reel()
                return True
            if obj is self.photo_list:
                self.remove_current_photo()
                return True
        return super().eventFilter(obj, ev)

    def remove_current_reel(self) -> None:
        """Remove os Reels selecionados da lista (os arquivos não são apagados)."""
        if self.exporting:
            return
        rows = [r for r in self._picked_rows(self.reel_list) if 0 <= r < len(self.items)]
        if not rows:
            self.status.setText("Clique num Reels da lista pra remover.")
            return
        self.reel_list.blockSignals(True)
        for row in reversed(rows):
            self.items.pop(row)
            self.reel_list.takeItem(row)
        self.reel_list.blockSignals(False)
        if not self.items:
            self.clear_reels()
            return
        new_row = min(rows[0], len(self.items) - 1)
        self.reel_list.clearSelection()
        self.reel_list.setCurrentRow(new_row)
        self.on_select_reel(new_row)
        self.assign_photos()
        self.update_summary()

    def remove_current_photo(self) -> None:
        """Remove as fotos selecionadas da lista (os arquivos não são apagados)."""
        if self.exporting:
            return
        rows = [r for r in self._picked_rows(self.photo_list) if 0 <= r < len(self.photos)]
        if not rows:
            self.status.setText("Clique numa foto da lista pra remover.")
            return
        gone = set()
        for row in reversed(rows):
            gone.add(self.photos.pop(row))
            self.photo_list.takeItem(row)
        for p in gone:
            if p not in self.photos:
                self.photo_cache.pop(p, None)
        for it in self.items:
            if it.job.photo in gone:
                it.manual_photo = False
                it.job.photo = ""
        self.photo_list.clearSelection()
        if self.photos:
            self.photo_list.setCurrentRow(min(rows[0], len(self.photos) - 1))
        self.assign_photos()
        if self.cur is not None:
            self.load_current()
        self.update_summary()

    def clear_photos(self) -> None:
        if self.exporting:
            return
        self.photos.clear()
        self.photo_list.clear()
        for it in self.items:
            it.manual_photo = False
            it.job.photo = ""
        self.assign_photos()
        if self.cur is not None:
            self.load_current()

    def assign_photos(self) -> None:
        mode = self.pairing.currentData() or "ordem"
        auto_items = [it for it in self.items if not it.manual_photo]
        if not self.photos:
            for it in auto_items:
                it.job.photo = ""
        elif mode == "todas":
            for it in auto_items:
                it.job.photo = self.photos[0]
        else:
            pairs = core.pair_photos(auto_items, self.photos, mode=mode)
            for it, p in pairs:
                it.job.photo = p
        for it in self.items:
            self.refresh_reel_row(it)
        self.update_summary()

    def _setup_shortcuts(self) -> None:
        for seq, fn in (
            ("Ctrl+Right", lambda: self.step_reel(1)),
            ("Ctrl+Left", lambda: self.step_reel(-1)),
            ("Ctrl+Return", self.mark_reviewed_and_next),
            ("Ctrl+Enter", self.mark_reviewed_and_next),
            ("Ctrl+R", self.reread_phrase),
        ):
            sc = QShortcut(QKeySequence(seq), self)
            sc.setContext(Qt.ShortcutContext.WindowShortcut)
            sc.activated.connect(fn)

    def _matches_filter(self, item: ReelItem) -> bool:
        flt = self.reel_filter.currentData() or "todos"
        if flt == "todos":
            return True
        if flt == "nao_revisados":
            return not item.revisado
        if flt == "revisados":
            return item.revisado
        if flt == "sem_frase":
            t = item.job.text
            if t.mode == "none":
                return True
            if t.mode == "write":
                return not t.text.strip()
            return not t.boxes and not t.phrase.strip()
        return True

    def apply_reel_filter(self) -> None:
        cur_row = self.reel_list.currentRow()
        first_visible = -1
        for i, it in enumerate(self.items):
            li = self.reel_list.item(i)
            if li is None:
                continue
            hide = not self._matches_filter(it)
            li.setHidden(hide)
            if not hide and first_visible < 0:
                first_visible = i
        if 0 <= cur_row < len(self.items):
            cur_li = self.reel_list.item(cur_row)
            if cur_li is not None and cur_li.isHidden() and first_visible >= 0:
                self.reel_list.setCurrentRow(first_visible)

    def _visible_rows(self) -> list[int]:
        return [
            i for i in range(len(self.items))
            if self.reel_list.item(i) is not None and not self.reel_list.item(i).isHidden()
        ]

    def step_reel(self, delta: int) -> None:
        visible = self._visible_rows()
        if not visible:
            return
        cur_row = self.reel_list.currentRow()
        if cur_row in visible:
            pos = visible.index(cur_row) + delta
            if 0 <= pos < len(visible):
                self.reel_list.setCurrentRow(visible[pos])
        else:
            if delta > 0:
                nxt = next((r for r in visible if r > cur_row), visible[0])
            else:
                nxt = next((r for r in reversed(visible) if r < cur_row), visible[-1])
            self.reel_list.setCurrentRow(nxt)

    def mark_reviewed_and_next(self) -> None:
        if self.cur is None:
            return
        cur_row = self.reel_list.currentRow()
        visible = self._visible_rows()
        next_row = next((r for r in visible if r > cur_row), None)
        self.cur.revisado = True
        self.revisado_cb.blockSignals(True)
        self.revisado_cb.setChecked(True)
        self.revisado_cb.blockSignals(False)
        self._mark_dirty()
        self.refresh_reel_row(self.cur)
        self.update_review_counter()
        cur_li = self.reel_list.item(cur_row)
        if cur_li is not None:
            cur_li.setHidden(not self._matches_filter(self.cur))
        if next_row is not None:
            self.reel_list.setCurrentRow(next_row)

    def on_revisado_toggled(self, checked: bool) -> None:
        if self.cur is None or self.loading_ui:
            return
        self.cur.revisado = bool(checked)
        self._mark_dirty()
        self.refresh_reel_row(self.cur)
        self.update_review_counter()
        cur_row = self.reel_list.currentRow()
        cur_li = self.reel_list.item(cur_row)
        if cur_li is not None:
            cur_li.setHidden(not self._matches_filter(self.cur))

    def on_notes_changed(self, text: str) -> None:
        if self.cur is None or self.loading_ui:
            return
        self.cur.notas = text
        self._mark_dirty()
        self.refresh_reel_row(self.cur)

    def update_review_counter(self) -> None:
        total = len(self.items)
        if total == 0:
            self.review_lbl.setText("")
            return
        rev = sum(1 for it in self.items if it.revisado)
        self.review_lbl.setText(f"{rev} de {total} revisados")

    def update_summary(self) -> None:
        self.update_review_counter()
        if self.exporting:
            return
        tasks = self.build_tasks()
        n = len(tasks)
        if n > 0:
            self.export_btn.setText(f"Gerar {n} vídeo{'s' if n != 1 else ''}")
        else:
            self.export_btn.setText("Gerar todos os vídeos")

        mode = self.pairing.currentData() or "ordem"
        p_count = len(self.photos)
        r_count = len(self.items)
        if r_count == 0 or p_count == 0:
            self.status.setText("Pronto")
            return
        if p_count == 1:
            desc = "a mesma foto em todos"
        elif mode == "todas":
            desc = f"cada Reels com as {p_count} fotos"
        elif mode == "ordem":
            desc = f"{p_count} fotos distribuídas na ordem"
        else:
            desc = f"{p_count} fotos distribuídas por sorteio"
        self.status.setText(f"{r_count} Reels • {desc} → {n} vídeos")

    def on_pairing(self) -> None:
        self.cfg["pairing"] = self.pairing.currentData() or "ordem"
        save_config(self.cfg)
        self.assign_photos()
        if self.cur is not None:
            self.load_current()

    def _reel_text(self, item: ReelItem) -> str:
        name = Path(item.job.reel).stem
        prefix = "✓ " if item.revisado else ""
        parts = [f"{prefix}{name}"]
        if item.ready and item.job.info:
            parts.append(f"foto até {item.job.cut:.2f}s • {item.job.info.duration:.0f}s total")
        elif item.ready:
            parts.append(f"foto até {item.job.cut:.2f}s")
        else:
            parts.append(item.status)
        mode = self.pairing.currentData() or "ordem"
        if mode == "todas" and not item.manual_photo and self.photos:
            parts.append(f"→ {len(self.photos)} fotos")
        elif item.job.photo:
            tag = " (fixa)" if item.manual_photo else ""
            parts.append(f"→ {Path(item.job.photo).stem}{tag}")
        else:
            parts.append("→ sem foto nova")
        return "\n".join(parts)

    def refresh_reel_row(self, item: ReelItem) -> None:
        if item not in self.items:
            return
        idx = self.items.index(item)
        li = self.reel_list.item(idx)
        if li is None:
            return
        li.setText(self._reel_text(item))
        li.setToolTip(item.notas)
        if not item.thumb.isNull():
            li.setIcon(item.thumb)
        if item.status.startswith("erro"):
            li.setForeground(QColor(RED))
        elif item.ready and (item.job.text.boxes or item.job.text.mode != "copy"):
            li.setForeground(QColor(LIME if item.job.photo else TEXT))
        else:
            li.setForeground(QColor(YELLOW))

    def choose_output(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Pasta onde salvar os vídeos prontos", self.cfg["output"])
        if folder:
            self.cfg["output"] = folder
            save_config(self.cfg)
            self._update_out_btn()

    def _update_out_btn(self) -> None:
        p = Path(self.cfg["output"])
        self.out_btn.setText(f"📁  {p.name or str(p)}")
        self.out_btn.setToolTip(str(p))

    def open_output(self) -> None:
        p = Path(self.cfg["output"])
        p.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(p))

    def on_select_reel(self, row: int) -> None:
        self.stop_playback(reset=False)
        self.cur = self.items[row] if 0 <= row < len(self.items) else None
        self.load_current()

    def load_current(self) -> None:
        item = self.cur
        if item is None:
            self.settings_box.setEnabled(False)
            self.view_orig.set_frame(None)
            self.view_res.set_frame(None)
            return

        self.settings_box.setEnabled(item.ready)
        self.loading_ui = True
        try:
            j = item.job
            self.cut_spin.setValue(j.cut)
            self.fit_combo.setCurrentIndex(max(0, self.fit_combo.findData(j.fit)))
            self.posy.setValue(j.pos_y)
            self.kenburns.setChecked(j.kenburns)

            t = j.text
            self.rb_copy.setChecked(t.mode == "copy")
            self.rb_write.setChecked(t.mode == "write")
            self.rb_none.setChecked(t.mode == "none")

            self.view_orig.boxes = list(t.boxes)
            self._show_phrase(t)
            t.rewrite = True
            self.phrase_scale.setValue(getattr(t, "font_scale", 1.0))
            self.view_orig.whole_mode = False
            self.key_btn.setStyleSheet(color_button_style(t.color or t.key_color))
            self.copy_style_combo.setCurrentIndex(max(0, self.copy_style_combo.findData(t.style or "outline")))

            if self.text_edit.toPlainText() != t.text:
                self.text_edit.setPlainText(t.text)
            self.font_size.setValue(t.font_size)
            self.text_y.setValue(t.pos_y)
            self.style_combo.setCurrentIndex(max(0, self.style_combo.findData(t.style)))
            self.text_color_btn.setStyleSheet(color_button_style(t.color))
            self.revisado_cb.setChecked(item.revisado)
            if self.notes_edit.text() != item.notas:
                self.notes_edit.setText(item.notas)
            self._sync_mode_boxes()
            self._update_photo_panel()
        finally:
            self.loading_ui = False

        if item.ready and item.job.info is None:
            try:
                item.job.info = core.probe(item.job.reel)
                self.refresh_reel_row(item)
            except Exception:
                pass
        if item.ready:
            max_t = max(0.0, (item.job.info.duration if item.job.info else 2.0) - 0.01)
            self.seek(max(0.0, min(item.job.cut * 0.4, max_t)))

    def _update_photo_panel(self) -> None:
        item = self.cur
        if item is None or not item.job.photo:
            self.photo_thumb.clear()
            self.photo_thumb.setText("—")
            self.photo_name.setText("Nenhuma foto nova ainda — adicione fotos à esquerda.")
            return
        try:
            bgr = self.photo_cache.get(item.job.photo) or core.load_photo(item.job.photo)
            self.photo_cache[item.job.photo] = bgr
            thumb = core.fit_photo(bgr, 56, 76, mode="cover")
            self.photo_thumb.setPixmap(QPixmap.fromImage(to_qimage(thumb)))
        except Exception:
            self.photo_thumb.clear()
        mode = self.pairing.currentData() or "ordem"
        extra = f"\n(prévia — vai gerar com as {len(self.photos)} fotos)" if mode == "todas" and not item.manual_photo and len(self.photos) > 1 else ""
        fixed = " • fixa" if item.manual_photo else ""
        self.photo_name.setText(f"{Path(item.job.photo).name}{fixed}{extra}")

    def _sync_mode_boxes(self) -> None:
        self.copy_box.setVisible(self.rb_copy.isChecked())
        self.write_box.setVisible(self.rb_write.isChecked())
        self.phrase_scale.setEnabled(True)
        self.btn_scale_reset.setEnabled(True)

    def _sync_play_audio(self, t: float, *, play_now: bool) -> None:
        if self._media_player is None or self.cur is None or not self.cur.ready:
            return
        reel_p = str(self.cur.job.reel or "")
        if not reel_p or not Path(reel_p).exists():
            return
        try:
            if reel_p != self._play_audio_path:
                from PySide6.QtCore import QUrl

                self._play_audio_path = reel_p
                self._media_player.setSource(QUrl.fromLocalFile(reel_p))
            self._media_player.setPosition(max(0, int(round(t * 1000.0))))
            if play_now:
                self._media_player.play()
        except Exception:
            pass

    def toggle_play(self) -> None:
        if self._playing:
            self.pause_playback()
            return
        if self.cur is None or not self.cur.ready or not self.cur.job.info:
            return
        dur = max(0.1, float(self.cur.job.info.duration))
        cur_t = self._current_time()
        if cur_t >= dur - 0.05:
            cur_t = 0.0
        self._play_t = cur_t
        self._playing = True
        self._play_last_mono = time.monotonic()
        self.btn_play.setText("⏸")
        self._sync_play_audio(cur_t, play_now=True)
        self._play_timer.start()

    def pause_playback(self) -> None:
        if not self._playing:
            return
        self._playing = False
        self._play_timer.stop()
        self.btn_play.setText("▶")
        if self._media_player is not None:
            try:
                self._media_player.pause()
            except Exception:
                pass
        self.schedule_preview()

    def stop_playback(self, *, reset: bool = False) -> None:
        self._playing = False
        self._play_timer.stop()
        if hasattr(self, "btn_play"):
            self.btn_play.setText("▶")
        if self._media_player is not None:
            try:
                self._media_player.stop()
            except Exception:
                pass
        if reset:
            self._play_t = 0.0

    def _on_slider_pressed(self) -> None:
        self._was_playing_before_scrub = self._playing
        if self._playing:
            self._play_timer.stop()
            if self._media_player is not None:
                try:
                    self._media_player.pause()
                except Exception:
                    pass

    def _on_slider_released(self) -> None:
        self._play_t = self._current_time()
        if self._was_playing_before_scrub and self.cur is not None and self.cur.ready:
            self._play_last_mono = time.monotonic()
            self._sync_play_audio(self._play_t, play_now=True)
            self._play_timer.start()

    def _on_play_tick(self) -> None:
        if not self._playing or self.cur is None or not self.cur.ready or not self.cur.job.info:
            self.pause_playback()
            return
        dur = max(0.1, float(self.cur.job.info.duration))
        now = time.monotonic()
        dt = now - self._play_last_mono
        self._play_last_mono = now
        if dt <= 0.0 or dt > 0.25:
            dt = 0.04

        nxt = self._play_t + dt
        ac_cfg = self.anti_copy_ctrl.get_config()
        if ac_cfg.enabled:
            job = self.cur.job
            has_sensitive = bool(ac_cfg.has_sensitive_text) or (
                job.text.mode != "none" and bool((job.text.text or "").strip() or job.text.boxes)
            )
            plan = anti_copy.get_preview_engine().get_preview_plan(
                ac_cfg,
                duration=dur,
                has_audio=bool(job.info.has_audio),
                has_sensitive_text=has_sensitive,
            )
            skipped = anti_copy.get_preview_engine().next_time_skipping_cuts(plan, nxt)
            if skipped > nxt + 0.005:
                nxt = skipped
                self._sync_play_audio(nxt, play_now=True)

        if nxt >= dur:
            nxt = 0.0
            self._sync_play_audio(0.0, play_now=True)

        self._play_t = nxt
        self._play_frame_idx += 1
        self.slider.blockSignals(True)
        self.slider.setValue(int(round(1000 * min(1.0, max(0.0, nxt / dur)))))
        self.slider.blockSignals(False)
        self.time_lbl.setText(f"{nxt:.2f} s".replace(".", ","))
        self.schedule_preview(live_tick=True)

    def seek(self, t: float) -> None:
        if self.cur is None or not self.cur.job.info:
            return
        dur = max(0.1, self.cur.job.info.duration)
        clamped = max(0.0, min(dur, float(t)))
        self._play_t = clamped
        self.slider.blockSignals(True)
        self.slider.setValue(int(round(1000 * (clamped / dur))))
        self.slider.blockSignals(False)
        if self._playing:
            self._sync_play_audio(clamped, play_now=True)
        self.on_time()

    def _current_time(self) -> float:
        if self.cur is None or not self.cur.job.info:
            return 0.0
        if self._playing:
            return self._play_t
        return (self.slider.value() / 1000.0) * self.cur.job.info.duration

    def on_time(self) -> None:
        t = (self.slider.value() / 1000.0) * self.cur.job.info.duration if (self.cur and self.cur.job.info) else 0.0
        self._play_t = t
        self._play_frame_idx += 1
        self.time_lbl.setText(f"{t:.2f} s".replace(".", ","))
        self.schedule_preview()

    def on_cut_changed(self, val: float) -> None:
        if self.cur is None or self.loading_ui:
            return
        self.cur.job.cut = max(0.01, round(val, 2))
        self._mark_dirty()
        self.refresh_reel_row(self.cur)
        self.schedule_preview()

    def cut_here(self) -> None:
        if self.cur is None:
            return
        self.cut_spin.setValue(max(0.01, round(self._current_time(), 2)))

    def redetect_cut(self) -> None:
        if self.cur is None:
            return
        cut = core.detect_cut(self.cur.job.reel, self.cur.job.info)
        self.cut_spin.setValue(max(0.01, cut))
        self.seek(max(0.0, cut * 0.4))

    def apply_cut_all(self) -> None:
        if not self.items:
            return
        cut_val = max(0.01, round(self.cut_spin.value(), 2))
        count = 0
        for it in self.items:
            dur = it.job.info.duration if (it.job.info and it.job.info.duration) else 0.0
            target_cut = min(cut_val, round(dur, 2)) if dur > 0 else cut_val
            it.job.cut = max(0.01, round(target_cut, 2))
            self.refresh_reel_row(it)
            count += 1
        self._mark_dirty()
        self.schedule_preview()
        self.status.setText(
            f"Duração da foto ({cut_val:.2f} s) aplicada a {count} vídeo{'s' if count != 1 else ''}."
        )

    def on_setting(self) -> None:
        self._sync_mode_boxes()
        if self.cur is None or self.loading_ui:
            return
        j = self.cur.job
        j.fit = self.fit_combo.currentData() or "cover"
        j.pos_y = self.posy.value()
        j.kenburns = self.kenburns.isChecked()

        t = j.text
        t.mode = "copy" if self.rb_copy.isChecked() else ("write" if self.rb_write.isChecked() else "none")
        t.rewrite = True
        t.boxed = False
        t.font_scale = round(self.phrase_scale.value(), 2)
        t.phrase = self.phrase_edit.toPlainText()
        t.text = self.text_edit.toPlainText()
        t.font_size = int(self.font_size.value())
        t.pos_y = self.text_y.value()
        if t.mode == "copy":
            t.style = self.copy_style_combo.currentData() or "outline"
        else:
            t.style = self.style_combo.currentData() or "outline"
        t.outline = "off" if t.style == "shadow" else "on"
        t.boxes = list(self.view_orig.boxes)
        self._mark_dirty()
        self.view_orig.update()
        self.schedule_preview()

    def on_boxes_changed(self) -> None:
        if self.cur is None:
            return
        before_boxes = list(self.cur.job.text.boxes)
        self.cur.job.text.boxes = list(self.view_orig.boxes)
        self.cur.hints = list(self.view_orig.hints)
        self.cur.status = self._box_status(self.cur)
        if before_boxes != self.cur.job.text.boxes and self.cur.job.text.mode == "copy":
            self._reread_quiet()
        self._mark_dirty()
        self.refresh_reel_row(self.cur)
        self.schedule_preview()

    def auto_boxes(self) -> None:
        if self.cur is None:
            return
        t = min(self._current_time(), self.cur.job.cut)
        frame = core.read_frame(self.cur.job.reel, t)
        if frame is None:
            return
        boxes = core.auto_text_boxes(frame)
        if not boxes:
            self.status.setText("Não achei a frase sozinho — arraste em volta dela no quadro Original.")
        imgs = [b for b in self.cur.job.text.boxes if core.is_fix_box(b)]
        boxes = [b for b in boxes if not core.inside_image(b, imgs)] + imgs  # mantém imagens marcadas
        self.cur.job.text.boxes = boxes
        _read_phrase_into(self.cur.job.text, frame)
        self.cur.job.text.boxes = boxes = core.drop_wordless_boxes(boxes, self.cur.job.text.layouts)
        self._show_phrase(self.cur.job.text)
        self.view_orig.boxes = list(boxes)
        self.view_orig.update()
        self.on_boxes_changed()

    @staticmethod
    def _box_status(item: ReelItem) -> str:
        if not item.job.text.boxes and not item.job.text.phrase.strip():
            return "marque a frase"
        return "pronto"

    def _toggle_fix_mode(self, on: bool) -> None:
        self.view_orig.fix_mode = on
        self.view_orig.update()

    def _show_phrase(self, t: core.TextSettings) -> None:
        if self.phrase_edit.toPlainText() != t.phrase:
            self.phrase_edit.blockSignals(True)
            self.phrase_edit.setPlainText(t.phrase)
            self.phrase_edit.blockSignals(False)

    def _reread_quiet(self) -> None:
        """Relê a frase nas caixas atuais sem sobrescrever edições manuais do usuário."""
        if self.cur is None:
            return
        t_pos = min(self._current_time(), self.cur.job.cut * 0.75) if self.cur.job.cut else self._current_time()
        frame = core.read_frame(self.cur.job.reel, t_pos)
        if frame is not None:
            _read_phrase_into(self.cur.job.text, frame)
            self._show_phrase(self.cur.job.text)

    def reread_phrase(self) -> None:
        if self.cur is None:
            return
        t = min(self._current_time(), self.cur.job.cut * 0.75) if self.cur.job.cut else self._current_time()
        frame = core.read_frame(self.cur.job.reel, t)
        if frame is None:
            return
        _read_phrase_into(self.cur.job.text, frame, force=True)
        self._show_phrase(self.cur.job.text)
        self._mark_dirty()
        if not self.cur.job.text.phrase.strip():
            self.status.setText("Não consegui ler a frase — digite ela na caixa de texto.")
        self.schedule_preview()

    def ai_rewrite_phrase(self) -> None:
        if self.cur is None:
            return
        txt = self.phrase_edit.toPlainText().strip()
        if not txt:
            self.reread_phrase()
            txt = self.phrase_edit.toPlainText().strip()
        if not txt:
            self.status.setText("Nenhum texto identificado para reescrever com IA.")
            return
        import gemini_helper

        target_item = self.cur
        prof = getattr(self, "active_profile", None)
        self.btn_ai_rewrite.setEnabled(False)
        self.btn_ai_rewrite.setText("⏳ Reescrevendo…")

        def _work() -> str:
            return gemini_helper.rewrite_caption(txt, prof)

        def _done(new_txt: str) -> None:
            self.btn_ai_rewrite.setEnabled(True)
            self.btn_ai_rewrite.setText("✨ Reescrever IA")
            if new_txt and new_txt.strip():
                target_item.job.text.phrase = new_txt.strip()
                target_item.job.text.rewrite = True
                if self.cur is target_item:
                    self._show_phrase(target_item.job.text)
                    self.schedule_preview()
                self._mark_dirty()
                self.status.setText("Frase reescrita com IA — edite livremente se quiser.")

        def _err(err: str) -> None:
            self.btn_ai_rewrite.setEnabled(True)
            self.btn_ai_rewrite.setText("✨ Reescrever IA")
            self.status.setText(f"Erro na reescrita IA: {err}")

        if not hasattr(self, "_async_workers_list"):
            self._async_workers_list: list = []
        ui_common.run_async_worker(
            self.pool,
            self._async_workers_list,
            _work,
            on_done=_done,
            on_error=_err,
        )

    def clear_boxes(self) -> None:
        if self.cur is None:
            return
        self.cur.job.text.boxes.clear()
        self.cur.hints.clear()
        self.view_orig.boxes.clear()
        self.view_orig.hints.clear()
        self.view_orig.update()
        self.on_boxes_changed()

    def start_dropper(self) -> None:
        if self.cur is None:
            return
        if self._current_time() > self.cur.job.cut:
            self.seek(max(0.0, self.cur.job.cut * 0.4))
        self.view_orig.picking = True
        self.view_orig.setCursor(Qt.CursorShape.CrossCursor)
        self.view_orig.update()

    def on_color_picked(self, rgb: tuple[int, int, int]) -> None:
        if self.cur is None:
            return
        ts = self.cur.job.text
        ts.key_color = rgb
        ts.color = rgb
        for lay in ts.layouts or []:
            if isinstance(lay, dict):
                lay["color"] = list(rgb)
        self.key_btn.setStyleSheet(color_button_style(rgb))
        self._mark_dirty()
        self.schedule_preview()

    def pick_key_color(self) -> None:
        if self.cur is None:
            return
        cur_col = self.cur.job.text.color or self.cur.job.text.key_color
        c = QColorDialog.getColor(QColor(*cur_col), self, "Cor do texto")
        if c.isValid():
            self.on_color_picked((c.red(), c.green(), c.blue()))

    def pick_text_color(self) -> None:
        if self.cur is None:
            return
        c = QColorDialog.getColor(QColor(*self.cur.job.text.color), self, "Cor da frase")
        if c.isValid():
            rgb = (c.red(), c.green(), c.blue())
            self.cur.job.text.color = rgb
            self.text_color_btn.setStyleSheet(color_button_style(rgb))
            self._mark_dirty()
            self.schedule_preview()

    def use_photo_on_current(self, _item=None) -> None:
        if self.cur is None or not self.photos:
            return
        row = self.photo_list.currentRow()
        if 0 <= row < len(self.photos):
            self.cur.job.photo = self.photos[row]
            self.cur.manual_photo = True
            self._mark_dirty()
            self.refresh_reel_row(self.cur)
            self._update_photo_panel()
            self.schedule_preview()

    def pick_photo_file(self) -> None:
        if self.cur is None:
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Foto para este Reels", str(Path.home() / "Downloads"),
            "Imagens (*.jpg *.jpeg *.png *.webp *.bmp)",
        )
        if path:
            if path not in self.photos:
                self.add_photos([path])
            self.cur.job.photo = path
            self.cur.manual_photo = True
            self._mark_dirty()
            self.refresh_reel_row(self.cur)
            self._update_photo_panel()
            self.schedule_preview()

    def reset_photo(self) -> None:
        if self.cur is None:
            return
        self.cur.manual_photo = False
        self._mark_dirty()
        self.assign_photos()
        self._update_photo_panel()
        self.schedule_preview()

    def apply_all(self) -> None:
        if self.cur is None:
            return
        src = self.cur.job
        count = 0
        for it in self.items:
            if it is self.cur or not it.ready:
                continue
            it.job.fit = src.fit
            it.job.pos_y = src.pos_y
            it.job.kenburns = src.kenburns
            own = it.job.text  # cada Reels mantém a própria frase e as próprias caixas
            new_t = copy.deepcopy(src.text)
            new_t.boxes, new_t.phrase, new_t.ocr_text, new_t.layouts = own.boxes, own.phrase, own.ocr_text, own.layouts
            it.job.text = new_t
            count += 1
        self.status.setText(f"Ajustes copiados para {count} Reels.")

    def _build_watermark_panel(self) -> QFrame:
        w_card, w_lay = card("Marca d'água em todos os vídeos")
        wm_cfg = self.cfg.get("watermark", DEFAULTS["watermark"])

        self.wm_on = QCheckBox("Colocar marca d'água")
        self.wm_on.setChecked(bool(wm_cfg.get("enabled", False)))
        w_lay.addWidget(self.wm_on)

        self.wm_fields = QWidget()
        f_lay = QVBoxLayout(self.wm_fields)
        f_lay.setContentsMargins(0, 2, 0, 0)
        f_lay.setSpacing(6)

        self.wm_text = QLineEdit(str(wm_cfg.get("text", "")))
        self.wm_text.setPlaceholderText("ex.: @seuperfil  ou  seulink.com")
        f_lay.addWidget(self.wm_text)

        self.wm_opacity = SliderRow("Transparência (mais fraca ↔ mais forte)", 10, 100, float(wm_cfg.get("opacity", 45)), step=5, fmt="{:.0f}%")
        self.wm_size = SliderRow("Tamanho", 14, 72, float(wm_cfg.get("size", 28)), step=2)
        self.wm_y = SliderRow("Altura (em cima ↔ embaixo)", 0.05, 0.95, float(wm_cfg.get("pos_y", 0.85)), step=0.02, fmt="{:.0%}")
        f_lay.addWidget(self.wm_opacity)
        f_lay.addWidget(self.wm_size)
        f_lay.addWidget(self.wm_y)
        w_lay.addWidget(self.wm_fields)

        self.wm_fields.setVisible(self.wm_on.isChecked())
        self.wm_on.toggled.connect(self.on_watermark)
        self.wm_text.textChanged.connect(self.on_watermark)
        self.wm_opacity.s.valueChanged.connect(self.on_watermark)
        self.wm_size.s.valueChanged.connect(self.on_watermark)
        self.wm_y.s.valueChanged.connect(self.on_watermark)
        return w_card

    def watermark(self) -> core.Watermark:
        return core.Watermark(
            enabled=self.wm_on.isChecked(),
            text=self.wm_text.text(),
            opacity=int(self.wm_opacity.value()),
            size=int(self.wm_size.value()),
            pos_y=self.wm_y.value(),
        )

    def on_watermark(self) -> None:
        self.wm_fields.setVisible(self.wm_on.isChecked())
        wm = self.watermark()
        self.cfg["watermark"] = {
            "enabled": wm.enabled,
            "text": wm.text,
            "opacity": wm.opacity,
            "size": wm.size,
            "pos_y": wm.pos_y,
        }
        save_config(self.cfg)
        self.schedule_preview()

    def refresh_result_overlays(self) -> None:
        item = self.cur
        if item is None or not item.ready or self.view_res.img is None or self.view_res.img.isNull():
            self.view_res.set_overlays([])
            return
        w = self.view_res.img.width()
        h = self.view_res.img.height()
        ts = item.job.text
        overlays: list[dict] = []
        if ts.mode == "copy":
            for b_idx, box in enumerate(ts.boxes):
                if core.is_fix_box(box):
                    overlays.append({"kind": "image", "index": b_idx, "rect": core.fix_box_dst(box)})
            if core.uses_rewrite(ts):
                for t_idx, rect in enumerate(core.rewrite_block_rects(w, h, ts)):
                    overlays.append({"kind": "text", "index": t_idx, "rect": rect})
        elif ts.mode == "write" and ts.text.strip():
            lines = [ln for ln in ts.text.strip().splitlines() if ln.strip()]
            n_lines = max(1, len(lines))
            line_h = int(round(ts.font_size * 1.25))
            box_h = max(36, n_lines * line_h + 24)
            y0 = max(0, int(round(h * ts.pos_y - 12)))
            y1 = min(h, y0 + box_h)
            x0 = int(w * 0.08)
            x1 = int(w * 0.92)
            overlays.append({"kind": "write", "index": 0, "rect": (x0, y0, x1, y1)})
        self.view_res.set_overlays(overlays)

    def add_new_text_block(self, vx: int | None = None, vy: int | None = None) -> None:
        if self.cur is None or not self.cur.ready:
            return
        j = self.cur.job
        ts = j.text
        w = j.info.width if j.info else (self.view_res.img.width() if self.view_res.img else 720)
        h = j.info.height if j.info else (self.view_res.img.height() if self.view_res.img else 1280)
        if ts.mode != "copy":
            ts.mode = "copy"
            self.loading_ui = True
            self.rb_copy.setChecked(True)
            self.loading_ui = False
            self._sync_mode_boxes()
        ts.rewrite = True

        blocks = [b for b in ts.phrase.strip("\n").split("\n\n") if b.strip()]
        while len(ts.layouts) < len(blocks):
            ts.layouts.append({
                "cx": w / 2.0,
                "top": h * 0.35 + len(ts.layouts) * 90.0,
                "cap": 38.0,
                "pitch": 52.0,
                "size": 52,
                "outline": True,
                "color": list(ts.key_color),
            })

        cx = float(vx) if vx is not None else w / 2.0
        top = float(vy) - 22.0 if vy is not None else h * 0.48
        top = max(20.0, min(float(h) - 80.0, top))
        ref_lay = ts.layouts[-1] if ts.layouts else None
        size = int(ref_lay.get("size", 52)) if ref_lay else 52
        cap = float(ref_lay.get("cap", size * 0.72)) if ref_lay else size * 0.72
        pitch = float(ref_lay.get("pitch", cap * 1.35)) if ref_lay else cap * 1.35
        ts.layouts.append({
            "cx": cx,
            "top": top,
            "cap": cap,
            "pitch": pitch,
            "size": size,
            "outline": bool(ref_lay.get("outline", True)) if ref_lay else True,
            "color": list(ref_lay.get("color", ts.key_color)) if ref_lay else list(ts.key_color),
        })
        blocks.append("Novo texto")
        ts.phrase = "\n\n".join(blocks)
        self._show_phrase(ts)
        self._mark_dirty()
        self.status.setText("Texto adicionado — edite na caixa e arraste no Resultado para mover ou redimensionar.")
        self.refresh_result_overlays()
        self.schedule_preview()
        self.phrase_edit.setFocus()

    def remove_text_block(self, idx: int) -> None:
        if self.cur is None:
            return
        ts = self.cur.job.text
        blocks = [b for b in ts.phrase.strip("\n").split("\n\n") if b.strip()]
        if 0 <= idx < len(blocks):
            blocks.pop(idx)
            if idx < len(ts.layouts):
                ts.layouts.pop(idx)
            ts.phrase = "\n\n".join(blocks)
            self._show_phrase(ts)
            self._mark_dirty()
            self.refresh_result_overlays()
            self.schedule_preview()

    def reset_fix_image(self, box_idx: int) -> None:
        if self.cur is None:
            return
        boxes = self.cur.job.text.boxes
        if 0 <= box_idx < len(boxes) and core.is_fix_box(boxes[box_idx]):
            b = boxes[box_idx]
            boxes[box_idx] = (int(b[0]), int(b[1]), int(b[2]), int(b[3]), 1)
            self._mark_dirty()
            self.refresh_result_overlays()
            self.schedule_preview()

    def _on_res_drag_start(self, kind: str, idx: int) -> None:
        if self.cur is None:
            self._drag_snapshot = None
            return
        ts = self.cur.job.text
        if kind == "text" and 0 <= idx < len(ts.layouts):
            self._drag_snapshot = copy.deepcopy(ts.layouts[idx])
        elif kind == "image" and 0 <= idx < len(ts.boxes):
            self._drag_snapshot = tuple(ts.boxes[idx])
        elif kind == "write":
            self._drag_snapshot = (ts.pos_y, ts.font_size)
        else:
            self._drag_snapshot = None

    def _on_res_transform(self, kind: str, idx: int, mode: str, orig_rect: tuple, new_rect: tuple, final: bool) -> None:
        if self.cur is None or getattr(self, "_drag_snapshot", None) is None:
            return
        ts = self.cur.job.text
        h = self.view_res.img.height() if self.view_res.img is not None else 1280
        if kind == "text" and 0 <= idx < len(ts.layouts):
            snap = self._drag_snapshot
            lay = copy.deepcopy(snap)
            if mode == "move":
                dx = new_rect[0] - orig_rect[0]
                dy = new_rect[1] - orig_rect[1]
                lay["cx"] = float(snap["cx"]) + dx
                lay["top"] = float(snap["top"]) + dy
                lay.pop("box", None)
            else:
                oh = max(12.0, float(orig_rect[3] - orig_rect[1]))
                nh = max(12.0, float(new_rect[3] - new_rect[1]))
                sc = max(0.35, min(3.0, nh / oh))
                base_size = float(snap.get("size") or core._fit_font_size(float(snap["cap"])))
                lay["size"] = max(10, int(round(base_size * sc)))
                lay["cap"] = max(8.0, float(snap["cap"]) * sc)
                lay["pitch"] = max(10.0, float(snap["pitch"]) * sc)
                lay["cx"] = (new_rect[0] + new_rect[2]) / 2.0
                lay["top"] = float(snap["top"]) + (orig_rect[3] - orig_rect[1] - (new_rect[3] - new_rect[1])) / 2.0
                lay.pop("box", None)
            ts.layouts[idx] = lay
        elif kind == "image" and 0 <= idx < len(ts.boxes):
            snap = self._drag_snapshot
            sx0, sy0, sx1, sy1 = int(snap[0]), int(snap[1]), int(snap[2]), int(snap[3])
            dx0, dy0, dx1, dy1 = (int(v) for v in new_rect)
            ts.boxes[idx] = (sx0, sy0, sx1, sy1, 1, dx0, dy0, dx1, dy1)
        elif kind == "write":
            orig_py, orig_fs = self._drag_snapshot
            self.loading_ui = True
            try:
                if mode == "move":
                    dy = new_rect[1] - orig_rect[1]
                    ts.pos_y = round(max(0.05, min(0.90, orig_py + dy / max(1.0, float(h)))), 3)
                    self.text_y.setValue(ts.pos_y)
                else:
                    oh = max(12.0, float(orig_rect[3] - orig_rect[1]))
                    nh = max(12.0, float(new_rect[3] - new_rect[1]))
                    ts.font_size = max(20, min(110, int(round(orig_fs * (nh / oh)))))
                    self.font_size.setValue(ts.font_size)
            finally:
                self.loading_ui = False

        if final:
            self._drag_snapshot = None
            self._mark_dirty()
        self.refresh_result_overlays()
        self.schedule_preview()

    def schedule_preview(self, *, live_tick: bool = False) -> None:
        if self.cur is None or not self.cur.ready:
            return
        if self.preview_busy:
            if not live_tick:
                self.preview_again = True
            return
        self.preview_busy = True
        self.preview_again = False
        self.preview_id += 1
        pid = self.preview_id
        job_snap = copy.deepcopy(self.cur.job)
        t = self._current_time()
        wm = self.watermark()
        ac_cfg = self.anti_copy_ctrl.get_config()
        fidx = self._play_frame_idx

        def task():
            orig_frame = self._video_reader.read_at(job_snap.reel, t)
            orig, res = core.preview(
                job_snap,
                t,
                wm=wm,
                photo_cache=self.photo_cache,
                orig_frame=orig_frame,
                anti_copy_cfg=ac_cfg if ac_cfg.enabled else None,
                frame_idx=fidx,
            )
            return pid, orig, res

        self.start(task, on_done=self.on_preview, on_failed=lambda _e: self._end_preview())

    def _end_preview(self) -> None:
        self.preview_busy = False
        if self.preview_again:
            self.schedule_preview()

    def on_preview(self, payload) -> None:
        pid, orig, res = payload
        if pid == self.preview_id:
            self.view_orig.set_frame(orig)
            self.view_res.set_frame(res)
            self.refresh_result_overlays()
        self._end_preview()

    def build_tasks(self) -> list[tuple[core.Job, str]]:
        mode = self.pairing.currentData() or "ordem"
        tasks: list[tuple[core.Job, str]] = []
        for it in self.items:
            if not it.ready:
                continue
            if mode == "todas" and not it.manual_photo:
                for p in self.photos:
                    tasks.append((it.job, p))
            elif it.job.photo:
                tasks.append((it.job, it.job.photo))
        return tasks

    def _on_clean_toggled(self, checked: bool) -> None:
        self.cfg["clean"] = bool(checked)
        save_config(self.cfg)

    def export_all(self) -> None:
        if self.exporting:
            return
        self.pause_playback()
        tasks = self.build_tasks()
        if not tasks:
            QMessageBox.information(self, APP_NAME, "Adicione pelo menos 1 Reels e 1 foto nova antes de gerar.")
            return

        out_dir = Path(self.cfg["output"])
        out_dir.mkdir(parents=True, exist_ok=True)
        self.exporting = True
        self.cancel_flag = False
        self.export_btn.setEnabled(False)
        self.cancel_btn.setVisible(True)
        self.pbar.setVisible(True)
        self.pbar.setValue(0)

        wm = self.watermark()
        clean = self.clean_cb.isChecked()
        ac_cfg = self.anti_copy_ctrl.get_config()
        total = len(tasks)

        def run():
            done_files: list[str] = []
            for idx, (job_orig, photo_path) in enumerate(tasks):
                if self.cancel_flag:
                    break
                job = copy.deepcopy(job_orig)
                job.photo = photo_path
                out_file = core.output_name(out_dir, job.reel, photo_path)

                def prog(p: float, i=idx):
                    overall = (i + p) / total
                    self._export_worker.signals.progress.emit(overall)

                core.render(
                    job,
                    out_file,
                    wm=wm,
                    clean=clean,
                    anti_copy_cfg=ac_cfg if ac_cfg.enabled else None,
                    progress_cb=prog,
                    cancel_cb=lambda: self.cancel_flag,
                )
                done_files.append(str(out_file))
            return done_files

        self._export_worker = self.start(
            run,
            on_done=self.on_export_done,
            on_failed=self.on_export_failed,
            on_progress=self.on_export_progress,
        )

    def on_export_failed(self, err: str) -> None:
        self.exporting = False
        self.export_btn.setEnabled(True)
        self.cancel_btn.setVisible(False)
        self.pbar.setVisible(False)
        self.status.setText(f"Erro na exportação: {err}")

    def on_export_progress(self, val: float) -> None:
        self.pbar.setValue(int(round(val * 100)))
        self.status.setText(f"Gerando vídeos… {int(round(val * 100))}%")

    def on_export_done(self, files: list[str]) -> None:
        self.exporting = False
        self.export_btn.setEnabled(True)
        self.cancel_btn.setVisible(False)
        self.pbar.setVisible(False)
        if self.cancel_flag:
            self.status.setText(f"Cancelado. {len(files)} vídeo(s) salvo(s).")
        else:
            self.status.setText(f"Concluído! {len(files)} vídeo(s) salvo(s) em {self.cfg['output']}")
        if files and hasattr(self, "bus"):
            self.bus.emit_media_attached(files, kind="video", source="trocar_foto", target_tools=["postador"])
        self.update_summary()

    def closeEvent(self, event) -> None:
        if hasattr(self, "bus"):
            self.bus.run_ordered_shutdown(source="app")
        else:
            self.cancel_flag = True
            if getattr(self, "_log_dlg", None) is not None:
                self._log_dlg.close()
            if hasattr(self, "flow_page"):
                self.flow_page.shutdown()
            if hasattr(self, "poster_page"):
                self.poster_page.shutdown()
            save_config(self.cfg)
        super().closeEvent(event)


def main() -> int:
    import app_logging

    log_path = app_logging.setup_logging()
    app_logging.get_logger("app").info("Iniciando Editor de Reels (log em %s)", log_path)
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLESHEET)
    win = Main()
    dlg = profile_dialog.ProfileDialog()
    if dlg.exec() == profile_dialog.QDialog.DialogCode.Accepted and dlg.selected_profile:
        win.set_active_profile(dlg.selected_profile)
    win.show()
    for arg in sys.argv[1:]:
        p = Path(arg)
        if p.suffix.lower() == projeto.EXTENSAO and p.is_file():
            QTimer.singleShot(0, lambda path=p: win.import_project(path))
            break
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
