"""Aba 🎬 Criar em lote: layout fiel ao mockup aprovado (Mídia em Abas | Palco 9:16 | Inspetor em Abas)."""
from __future__ import annotations

from dataclasses import asdict, replace
from pathlib import Path
import time

from PySide6.QtCore import QRectF, QSize, Qt, QThreadPool, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSplitter,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import anti_copy
import anti_copy_ui
import batch_create
import core
import gemini_helper
import ig_skills
import photo_editor
import profiles
import ui_common


class DragPreviewLabel(QLabel):
    """Canvas 9:16 interativo: mapeia coordenadas exatamente no pixmap exibido e abraça cada bloco de texto."""

    def __init__(self, on_transform, on_select, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._on_transform = on_transform
        self._on_select = on_select
        self.selected_kind: str = "text"   # "text" | "photo"
        self.selected_block: int = 0
        self.blocks_provider = lambda: []
        self._mode: str | None = None
        self._last_pos = None
        self._raw_pix: QPixmap | None = None
        self.setMouseTracking(True)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(180, 320)

    def set_frame_pixmap(self, pix: QPixmap) -> None:
        self._raw_pix = pix
        self.update()

    def _pixmap_rect(self) -> QRectF:
        if self._raw_pix is None or self._raw_pix.isNull():
            return QRectF(0, 0, self.width(), self.height())
        w, h = float(self.width()), float(self.height())
        pw, ph = float(self._raw_pix.width()), float(self._raw_pix.height())
        scale = min(w / max(1.0, pw), h / max(1.0, ph))
        dw, dh = pw * scale, ph * scale
        return QRectF((w - dw) / 2.0, (h - dh) / 2.0, dw, dh)

    def _block_rect_px(self, blk: batch_create.TextBlock) -> QRectF:
        pr = self._pixmap_rect()
        x0, y0, x1, y1 = blk.rect
        return QRectF(
            pr.x() + x0 * pr.width(),
            pr.y() + y0 * pr.height(),
            max(24.0, (x1 - x0) * pr.width()),
            max(20.0, (y1 - y0) * pr.height()),
        )

    def _near_corner(self, pos, rect: QRectF) -> bool:
        for pt in (rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight()):
            if (pos - pt).manhattanLength() <= 16:
                return True
        return False

    def mousePressEvent(self, ev) -> None:
        if ev.button() != Qt.MouseButton.LeftButton:
            return
        pos = ev.position()
        self._last_pos = pos
        blocks = self.blocks_provider()

        if self.selected_kind == "text" and 0 <= self.selected_block < len(blocks):
            r = self._block_rect_px(blocks[self.selected_block])
            if self._near_corner(pos, r):
                self._mode = "resize"
                return

        for idx in range(len(blocks) - 1, -1, -1):
            if self._block_rect_px(blocks[idx]).contains(pos):
                self.selected_kind = "text"
                self.selected_block = idx
                self._mode = "move"
                self._on_select("text", idx)
                self.update()
                return

        pr = self._pixmap_rect()
        if self.selected_kind == "photo" and self._near_corner(pos, pr):
            self._mode = "resize"
        else:
            self.selected_kind = "photo"
            self._mode = "move"
            self._on_select("photo", -1)
        self.update()

    def mouseMoveEvent(self, ev) -> None:
        if self._last_pos is not None and (ev.buttons() & Qt.MouseButton.LeftButton):
            cur = ev.position()
            pr = self._pixmap_rect()
            dx = (cur.x() - self._last_pos.x()) / max(1.0, pr.width())
            dy = (cur.y() - self._last_pos.y()) / max(1.0, pr.height())
            self._last_pos = cur
            self._on_transform(self.selected_kind, self.selected_block, self._mode or "move", dx, dy)

    def mouseReleaseEvent(self, ev) -> None:
        self._last_pos = None
        self._mode = None

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        if self._raw_pix is None or self._raw_pix.isNull():
            p.setPen(QColor("#8E94A5"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Monte a fila para visualizar")
            return

        pr = self._pixmap_rect()
        from PySide6.QtGui import QPainterPath
        path = QPainterPath()
        path.addRoundedRect(pr, 12, 12)
        p.save()
        p.setClipPath(path)
        p.drawPixmap(pr.toRect(), self._raw_pix)
        p.restore()

        p.setPen(QPen(QColor("#2A2F3D"), 1))
        p.drawRoundedRect(pr, 12, 12)

        blocks = self.blocks_provider()
        if self.selected_kind == "text":
            if not (0 <= self.selected_block < len(blocks)):
                return
            rect = self._block_rect_px(blocks[self.selected_block])
        else:
            rect = pr.adjusted(4, 4, -4, -4)

        p.setPen(QPen(QColor("#3B82F6"), 2, Qt.PenStyle.DashLine))
        p.drawRoundedRect(rect, 4, 4)
        p.setBrush(QColor("#FFFFFF"))
        p.setPen(QPen(QColor("#3B82F6"), 2))
        for pt in (rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight()):
            p.drawEllipse(pt, 5, 5)


class BatchCreatePage(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.profile: profiles.ModelProfile | None = None
        self.audios: list[str] = batch_create.list_builtin_audios() or batch_create.list_reels_audio_sources()
        self.images: list[str] = []
        self.captions: list[str] = []
        self.items: list[batch_create.BatchItem] = []
        self.current_idx: int = -1
        self.pool = QThreadPool.globalInstance()
        self._thumb_cache: dict[tuple[str, int, int], QIcon] = {}
        self._active_workers: list[ui_common.Worker] = []
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(16)
        self._preview_timer.timeout.connect(self._render_preview_now)

        self._playing: bool = False
        self._play_elapsed: float = 0.0
        self._play_total: float = 5.0
        self._play_last_mono: float = 0.0
        self._play_frame_idx: int = 0
        self._play_audio_src: str = ""
        self._play_scrubbing: bool = False
        self._was_playing_before_scrub: bool = False
        self._audio_dur_cache: dict[str, float] = {}
        self._play_timer = QTimer(self)
        self._play_timer.setInterval(40)
        self._play_timer.timeout.connect(self._on_player_tick)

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

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ---- Top bar principal do Lote ----
        hdr_bar = QFrame()
        hdr_bar.setFixedHeight(44)
        hdr_bar.setStyleSheet("QFrame { background: #161922; border-bottom: 1px solid #2A2F3D; }")
        hb = QHBoxLayout(hdr_bar)
        hb.setContentsMargins(16, 6, 16, 6)
        hb.setSpacing(10)
        self.top_title_lbl = QLabel("Campanha Reels — Lote")
        self.top_title_lbl.setStyleSheet("font-size: 11pt; font-weight: 700; color: #F1F3F9;")
        self.top_pct_lbl = QLabel("0%")
        self.top_pct_lbl.setStyleSheet(
            "background: #0B0D12; border: 1px solid #2A2F3D; border-radius: 6px; "
            "color: #93C5FD; font-size: 8.8pt; font-weight: 700; padding: 3px 9px;"
        )
        hb.addWidget(self.top_title_lbl)
        hb.addStretch(1)
        hb.addWidget(self.top_pct_lbl)
        outer.addWidget(hdr_bar)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setHandleWidth(1)
        split.setChildrenCollapsible(False)
        outer.addWidget(split, 1)

        # ==========================================================
        # COLUNA ESQUERDA: Painel de Mídia (#161922)
        # ==========================================================
        left = QFrame()
        left.setMinimumWidth(205)
        left.setStyleSheet("QFrame { background: #161922; border: none; }")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(10, 10, 10, 10)
        ll.setSpacing(8)

        media_tabs = QTabWidget()
        media_tabs.setObjectName("underline")

        # Tab Imagens (grade 2 colunas)
        tab_img = QWidget()
        ti_l = QVBoxLayout(tab_img)
        ti_l.setContentsMargins(0, 8, 0, 0)
        ti_l.setSpacing(8)
        b_gem_top = QPushButton("✨  Criar legendas com Gemini AI")
        b_gem_top.setObjectName("gemini")
        b_gem_top.clicked.connect(self._generate_captions_gemini)
        ti_l.addWidget(b_gem_top)

        self.img_list = QListWidget()
        self.img_list.setViewMode(QListView.ViewMode.IconMode)
        self.img_list.setResizeMode(QListView.ResizeMode.Adjust)
        self.img_list.setMovement(QListView.Movement.Static)
        self.img_list.setIconSize(QSize(96, 128))
        self.img_list.setGridSize(QSize(112, 152))
        self.img_list.setSpacing(6)
        self.img_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.img_list.itemDoubleClicked.connect(self._assign_image_from_grid)
        self.img_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        ib = QHBoxLayout()
        b_add_i = QPushButton("+ Imagens")
        b_add_i.clicked.connect(self._add_images)
        b_clr_i = QPushButton("Limpar")
        b_clr_i.clicked.connect(self._clear_images)
        ib.addWidget(b_add_i)
        ib.addWidget(b_clr_i)
        ti_l.addWidget(self.img_list, 1)
        ti_l.addLayout(ib)
        media_tabs.addTab(tab_img, "Imagens")

        # Tab Áudios
        tab_aud = QWidget()
        ta_l = QVBoxLayout(tab_aud)
        ta_l.setContentsMargins(0, 8, 0, 0)
        ta_l.setSpacing(8)
        self.aud_list = QListWidget()
        ab = QHBoxLayout()
        b_add_a = QPushButton("+ Áudios")
        b_add_a.clicked.connect(self._add_audios)
        b_reels_a = QPushButton("📂 De Reels")
        b_reels_a.setToolTip("Carregar áudios de reels-a-serem-utilizados / reels-a-serem-usados")
        b_reels_a.clicked.connect(self._load_audios_from_reels_dir)
        b_clr_a = QPushButton("Limpar")
        b_clr_a.clicked.connect(self._clear_audios)
        ab.addWidget(b_add_a)
        ab.addWidget(b_reels_a)
        ab.addWidget(b_clr_a)
        b_cat_a = QPushButton("🎵 Catálogo (Rotação anti-repetição)")
        b_cat_a.setToolTip("Indexa assets/audios + reels-a-serem-usados e seleciona faixas fora de cooldown (7 dias)")
        b_cat_a.clicked.connect(self._load_rotated_audios_from_catalog)
        ta_l.addWidget(self.aud_list, 1)
        ta_l.addLayout(ab)
        ta_l.addWidget(b_cat_a)
        media_tabs.addTab(tab_aud, "Áudios")

        # Tab Legendas
        tab_cap = QWidget()
        tc_l = QVBoxLayout(tab_cap)
        tc_l.setContentsMargins(0, 8, 0, 0)
        tc_l.setSpacing(8)
        b_gem_c = QPushButton("✨  Criar com Gemini AI")
        b_gem_c.setObjectName("gemini")
        b_gem_c.clicked.connect(self._generate_captions_gemini)
        self.cap_list = QListWidget()
        cb1 = QHBoxLayout()
        b_imp_c = QPushButton("Importar")
        b_imp_c.setToolTip("Importar legendas de .txt, .csv, .json ou .reelsproj")
        b_imp_c.clicked.connect(self._import_captions)
        b_exp_c = QPushButton("Exportar")
        b_exp_c.setToolTip("Exportar legendas para .txt, .csv ou .json (com sanitização)")
        b_exp_c.clicked.connect(self._export_captions)
        b_clr_c = QPushButton("Limpar")
        b_clr_c.clicked.connect(self._clear_captions)
        cb1.addWidget(b_imp_c)
        cb1.addWidget(b_exp_c)
        cb1.addWidget(b_clr_c)
        b_proj_c = QPushButton("📥 Aplicar legendas em .reelsproj")
        b_proj_c.setToolTip("Importar legendas em lote para um .reelsproj preservando boxes, layouts e mídias")
        b_proj_c.clicked.connect(self._apply_captions_to_reelsproj)
        self.btn_ocr_videos = QPushButton("🔍 Extrair textos de vídeos (OCR)")
        self.btn_ocr_videos.setToolTip(
            "Seleciona vídeos de referência, lê o texto original via OCR e adiciona como legendas editáveis (nunca recorta pixels)."
        )
        self.btn_ocr_videos.clicked.connect(self._extract_captions_from_videos_ocr)
        tc_l.addWidget(b_gem_c)
        tc_l.addWidget(self.btn_ocr_videos)
        tc_l.addWidget(self.cap_list, 1)
        tc_l.addLayout(cb1)
        tc_l.addWidget(b_proj_c)
        media_tabs.addTab(tab_cap, "Legendas")

        ll.addWidget(media_tabs, 3)

        # Pareamento
        pair_row = QHBoxLayout()
        pair_row.setSpacing(6)
        self.pair_mode = QComboBox()
        self.pair_mode.addItem("Em ordem", "ordem")
        self.pair_mode.addItem("Aleatório", "aleatorio")
        self.pair_mode.addItem("Todas combinações", "combinacoes")
        b_build = QPushButton("Montar fila")
        b_build.clicked.connect(self._rebuild_queue)
        b_ai_match = QPushButton("🧠 Combinar")
        b_ai_match.clicked.connect(self._ai_match_batch)
        pair_row.addWidget(self.pair_mode, 1)
        pair_row.addWidget(b_build)
        pair_row.addWidget(b_ai_match)
        ll.addLayout(pair_row)

        # Fila de Lote (com controle granular individual + edição inline)
        q_hdr = QLabel("Fila de Lote")
        q_hdr.setObjectName("section")
        ll.addWidget(q_hdr)
        self.queue_list = QListWidget()
        self.queue_list.setIconSize(QSize(34, 46))
        self.queue_list.setToolTip("Duplo clique em um item para editar a legenda rapidamente")
        self.queue_list.currentRowChanged.connect(self._select_item)
        self.queue_list.itemDoubleClicked.connect(lambda _it: self._edit_queue_caption_inline())
        ll.addWidget(self.queue_list, 2)

        q_btns = QHBoxLayout()
        q_btns.setSpacing(4)
        b_qup = QPushButton("▲")
        b_qup.setToolTip("Subir item selecionado na fila")
        b_qup.clicked.connect(lambda: self._move_queue_item(-1))
        b_qdn = QPushButton("▼")
        b_qdn.setToolTip("Descer item selecionado na fila")
        b_qdn.clicked.connect(lambda: self._move_queue_item(1))
        b_qedit = QPushButton("✏ Legenda")
        b_qedit.setToolTip("Editar legenda diretamente no item selecionado")
        b_qedit.clicked.connect(self._edit_queue_caption_inline)
        b_qdel = QPushButton("Remover")
        b_qdel.setToolTip("Remover apenas este item da fila")
        b_qdel.clicked.connect(self._remove_queue_item)
        q_btns.addWidget(b_qup)
        q_btns.addWidget(b_qdn)
        q_btns.addWidget(b_qedit, 1)
        q_btns.addWidget(b_qdel)
        ll.addLayout(q_btns)
        split.addWidget(left)

        # ==========================================================
        # CENTRO: Palco Escuro (#0B0D12) + Pill Toolbar + Canvas 9:16
        # ==========================================================
        center = QFrame()
        center.setStyleSheet("QFrame { background: #0B0D12; border: none; }")
        cl_mid = QVBoxLayout(center)
        cl_mid.setContentsMargins(20, 14, 20, 14)
        cl_mid.setSpacing(12)

        # Barra flutuante estilo pill do mockup
        top_bar = QHBoxLayout()
        top_bar.addStretch(1)

        pill_frame = QFrame()
        pill_frame.setStyleSheet(
            "QFrame { background: #161922; border: 1px solid #2A2F3D; border-radius: 10px; }"
            "QPushButton { background: transparent; border: none; padding: 5px 10px; color: #E2E8F0; font-weight: 600; font-size: 8.8pt; }"
            "QPushButton:hover { background: #232836; border-radius: 7px; }"
        )
        pl_in = QHBoxLayout(pill_frame)
        pl_in.setContentsMargins(4, 3, 4, 3)
        pl_in.setSpacing(2)
        b_center = QPushButton("Centralizar")
        b_center.clicked.connect(self._center_selected)
        self.btn_sel_img = QPushButton("🖼 Imagem")
        self.btn_sel_img.setCheckable(True)
        self.btn_sel_img.setToolTip("Selecionar o campo de imagem para mover, redimensionar ou ajustar HSL")
        self.btn_sel_img.clicked.connect(self._select_photo_field)
        b_add_txt = QPushButton("+ Texto")
        b_add_txt.setToolTip("Adicionar e selecionar um bloco de texto")
        b_add_txt.clicked.connect(self._add_text_block)
        pl_in.addWidget(b_center)
        pl_in.addWidget(self.btn_sel_img)
        pl_in.addWidget(b_add_txt)
        top_bar.addWidget(pill_frame)

        top_bar.addSpacing(6)

        self.hook_lbl = QLabel("Hook —")
        self.hook_lbl.setStyleSheet(
            "background: #14261E; border: 1px solid #1E4D38; border-radius: 10px; "
            "color: #34D399; font-weight: 700; font-size: 8.8pt; padding: 5px 10px;"
        )
        top_bar.addWidget(self.hook_lbl)

        top_bar.addSpacing(6)

        self.risk_lbl = QLabel("Risco —")
        self.risk_lbl.setStyleSheet(
            "background: #14261E; border: 1px solid #1E4D38; border-radius: 10px; "
            "color: #34D399; font-weight: 700; font-size: 8.8pt; padding: 5px 10px;"
        )
        top_bar.addWidget(self.risk_lbl)
        top_bar.addStretch(1)
        cl_mid.addLayout(top_bar)

        # Canvas central
        self.preview_lbl = DragPreviewLabel(self._on_preview_transform, self._on_preview_select)
        self.preview_lbl.blocks_provider = self._current_blocks
        cl_mid.addWidget(self.preview_lbl, 1)

        # Barra de player inferior em tempo real (play/pause, scrub, tempo, AC LIVE, 9:16) + status discreto
        foot = QFrame()
        foot.setStyleSheet("QFrame { background: #161922; border: 1px solid #2A2F3D; border-radius: 10px; }")
        fv = QVBoxLayout(foot)
        fv.setContentsMargins(10, 6, 12, 5)
        fv.setSpacing(4)

        fl = QHBoxLayout()
        fl.setSpacing(8)

        self.btn_play = QPushButton("▶")
        self.btn_play.setFixedSize(28, 28)
        self.btn_play.setToolTip("Reproduzir / Pausar prévia em tempo real (Ken Burns + áudio + Anti-Cópia ao vivo)")
        self.btn_play.setStyleSheet("padding: 0; border-radius: 14px; font-weight: 700;")
        self.btn_play.clicked.connect(self._toggle_play)

        self.player_slider = QSlider(Qt.Orientation.Horizontal)
        self.player_slider.setRange(0, 1000)
        self.player_slider.sliderPressed.connect(self._on_player_slider_pressed)
        self.player_slider.sliderMoved.connect(self._on_player_slider_moved)
        self.player_slider.sliderReleased.connect(self._on_player_slider_released)

        self.player_time_lbl = QLabel("00:00.0 / 00:05.0")
        self.player_time_lbl.setStyleSheet("color: #E2E8F0; font-family: monospace; font-size: 8.6pt; font-weight: 600;")

        self.ac_live_badge = QLabel("🛡 AC OFF")
        ui_common.update_ac_live_badge(self.ac_live_badge, anti_copy_ui.get_store().get().enabled)
        anti_copy_ui.get_store().changed.connect(self._on_anticopy_changed)

        ratio_lbl = QLabel("9:16")
        ratio_lbl.setStyleSheet(
            "background: #0B0D12; border: 1px solid #2A2F3D; border-radius: 5px; "
            "color: #93C5FD; font-size: 8.2pt; font-weight: 700; padding: 2px 7px;"
        )

        fl.addWidget(self.btn_play)
        fl.addWidget(self.player_slider, 1)
        fl.addWidget(self.player_time_lbl)
        fl.addWidget(self.ac_live_badge)
        fl.addWidget(ratio_lbl)
        fv.addLayout(fl)

        self.fold_lbl = QLabel("Selecione um item na fila")
        self.fold_lbl.setStyleSheet("color: #8E94A5; font-size: 8.3pt;")
        self.fold_lbl.setWordWrap(False)
        fv.addWidget(self.fold_lbl)

        cl_mid.addWidget(foot)
        split.addWidget(center)

        # ==========================================================
        # DIREITA: Inspetor (#161922) com Abas Segmented Pill
        # ==========================================================
        right = QFrame()
        right.setMinimumWidth(235)
        right.setStyleSheet("QFrame { background: #161922; border: none; }")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(12, 10, 12, 12)
        rl.setSpacing(10)

        self.insp_tabs = QTabWidget()
        self.insp_tabs.setObjectName("segmented")
        self.insp_tabs.tabBar().setExpanding(True)
        insp_tabs = self.insp_tabs

        # Tab Texto (rolável para telas compactas)
        t_scroll = QScrollArea()
        t_scroll.setWidgetResizable(True)
        t_scroll.setFrameShape(QFrame.Shape.NoFrame)
        t_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        t_tab = QWidget()
        tl = QVBoxLayout(t_tab)
        tl.setContentsMargins(0, 12, 4, 0)
        tl.setSpacing(10)
        tl.addWidget(QLabel("Texto do bloco selecionado"))
        self.txt_edit = QTextEdit()
        self.txt_edit.setMinimumHeight(64)
        self.txt_edit.setMaximumHeight(96)
        self.txt_edit.textChanged.connect(self._on_text_edited)
        tl.addWidget(self.txt_edit)
        b_rew = QPushButton("✨  Melhorar com Gemini")
        b_rew.setObjectName("gemini")
        b_rew.clicked.connect(self._rewrite_current_caption)
        tl.addWidget(b_rew)
        self.sl_font = ui_common.SliderRow("Tamanho", 50, 200, 100, fmt="{:.0f}%")
        self.sl_font.s.valueChanged.connect(self._on_text_edited)
        tl.addWidget(self.sl_font)
        row_tb = QHBoxLayout()
        b_emoji = QPushButton("😀 Emojis")
        b_emoji.clicked.connect(self._open_emoji_picker)
        b_color = QPushButton("Cor")
        b_color.clicked.connect(self._pick_text_color)
        b_del_blk = QPushButton("Remover")
        b_del_blk.clicked.connect(self._remove_text_block)
        row_tb.addWidget(b_emoji)
        row_tb.addWidget(b_color)
        row_tb.addWidget(b_del_blk)
        tl.addLayout(row_tb)
        tl.addStretch(1)
        t_scroll.setWidget(t_tab)
        insp_tabs.addTab(t_scroll, "Texto")

        # Tab Foto HSL (rolável com todos os controles de photo_editor.py)
        p_scroll = QScrollArea()
        p_scroll.setWidgetResizable(True)
        p_scroll.setFrameShape(QFrame.Shape.NoFrame)
        p_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        p_tab = QWidget()
        pl = QVBoxLayout(p_tab)
        pl.setContentsMargins(0, 10, 4, 0)
        pl.setSpacing(10)
        self.sl_scale = ui_common.SliderRow("Escala", 20, 250, 100, fmt="{:.0f}%")
        self.sl_rot = ui_common.SliderRow("Rotação", -180, 180, 0, fmt="{:.0f}°")
        self.sl_off_x = ui_common.SliderRow("Posição X", -100, 100, 0, fmt="{:+.0f}%")
        self.sl_off_y = ui_common.SliderRow("Posição Y", -100, 100, 0, fmt="{:+.0f}%")
        self.sl_hue = ui_common.SliderRow("Matiz", -180, 180, 0, fmt="{:.0f}°")
        self.sl_sat = ui_common.SliderRow("Saturação", 0, 200, 100, fmt="{:.0f}%")
        self.sl_lig = ui_common.SliderRow("Luminosidade", -100, 100, 0, fmt="{:+.0f}%")
        self.sl_bri = ui_common.SliderRow("Brilho", -100, 100, 0, fmt="{:+.0f}%")
        self.sl_con = ui_common.SliderRow("Contraste", 50, 200, 100, fmt="{:.0f}%")
        for s in (
            self.sl_scale, self.sl_rot, self.sl_off_x, self.sl_off_y,
            self.sl_hue, self.sl_sat, self.sl_lig, self.sl_bri, self.sl_con,
        ):
            s.s.valueChanged.connect(self._on_photo_edited)
            pl.addWidget(s)
        flip_row = QHBoxLayout()
        self.cb_flip_h = QCheckBox("Espelhar H")
        self.cb_flip_v = QCheckBox("Espelhar V")
        self.cb_flip_h.toggled.connect(self._on_photo_edited)
        self.cb_flip_v.toggled.connect(self._on_photo_edited)
        flip_row.addWidget(self.cb_flip_h)
        flip_row.addWidget(self.cb_flip_v)
        pl.addLayout(flip_row)
        b_rst_p = QPushButton("Resetar ajustes da foto")
        b_rst_p.clicked.connect(self._reset_photo_adj)
        pl.addWidget(b_rst_p)
        pl.addStretch(1)
        p_scroll.setWidget(p_tab)
        insp_tabs.addTab(p_scroll, "Foto HSL")

        # Tab Exportar (rolável para telas compactas)
        e_scroll = QScrollArea()
        e_scroll.setWidgetResizable(True)
        e_scroll.setFrameShape(QFrame.Shape.NoFrame)
        e_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        e_tab = QWidget()
        el = QVBoxLayout(e_tab)
        el.setContentsMargins(0, 12, 4, 0)
        el.setSpacing(10)
        el.addWidget(QLabel("Duração deste vídeo"))
        self.dur_mode = QComboBox()
        self.dur_mode.addItem("Igual ao áudio", "audio")
        self.dur_mode.addItem("Duração fixa (s)", "fixed")
        self.dur_mode.currentIndexChanged.connect(self._on_export_opts_edited)
        self.dur_spin = QDoubleSpinBox()
        self.dur_spin.setRange(0.5, 180.0)
        self.dur_spin.setValue(5.0)
        self.dur_spin.setSuffix(" s")
        self.dur_spin.valueChanged.connect(self._on_export_opts_edited)
        self.kenburns_cb = QCheckBox("Zoom suave (Ken Burns)")
        self.kenburns_cb.toggled.connect(self._on_export_opts_edited)
        self.clean_cb = QCheckBox("Limpar metadados")
        self.clean_cb.setChecked(True)
        self.clean_cb.toggled.connect(self._update_preview)
        b_apply_all = QPushButton("Aplicar estilo/ajustes a todos")
        b_apply_all.clicked.connect(self._apply_to_all)
        el.addWidget(self.dur_mode)
        el.addWidget(self.dur_spin)
        el.addWidget(self.kenburns_cb)
        el.addWidget(self.clean_cb)
        el.addSpacing(6)
        el.addWidget(b_apply_all)
        el.addStretch(1)
        e_scroll.setWidget(e_tab)
        insp_tabs.addTab(e_scroll, "Exportar")

        rl.addWidget(insp_tabs, 1)

        self.anti_copy_ctrl = anti_copy_ui.AntiCopyControl()
        self.prog = QProgressBar()
        self.prog.setTextVisible(False)
        exp_row = QHBoxLayout()
        exp_row.setSpacing(6)
        self.btn_export = QPushButton("⬆  Exportar Lote")
        self.btn_export.setObjectName("primary")
        self.btn_export.setMinimumHeight(40)
        self.btn_export.clicked.connect(self._export_all)
        self.btn_cancel_export = QPushButton("■ Cancelar")
        self.btn_cancel_export.setMinimumHeight(40)
        self.btn_cancel_export.setEnabled(False)
        self.btn_cancel_export.setToolTip("Cancela a exportação em lote em andamento")
        self.btn_cancel_export.clicked.connect(self._cancel_export)
        exp_row.addWidget(self.btn_export, 2)
        exp_row.addWidget(self.btn_cancel_export, 1)
        rl.addWidget(self.anti_copy_ctrl)
        rl.addWidget(self.prog)
        rl.addLayout(exp_row)

        split.addWidget(right)
        split.setSizes([235, 450, 265])

        for lw in (self.aud_list, self.cap_list, self.queue_list):
            lw.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            lw.setWordWrap(True)
        self._refresh_lists()

    def _current_blocks(self) -> list[batch_create.TextBlock]:
        if 0 <= self.current_idx < len(self.items):
            return self.items[self.current_idx].ensure_blocks()
        return []

    def set_profile(self, prof: profiles.ModelProfile | None) -> None:
        self.profile = prof
        if prof:
            for p in prof.photos:
                if p not in self.images:
                    self.images.append(p)
            for a in prof.audios:
                if a not in self.audios:
                    self.audios.append(a)
        self._refresh_lists()

    def _thumb_icon_cached(self, path: str, w: int, h: int) -> QIcon | None:
        if not path:
            return None
        key = (path, w, h)
        hit = self._thumb_cache.get(key)
        if hit is not None:
            return hit
        try:
            bgr = batch_create._load_photo_cached(path)
            if bgr is None:
                return None
            icon = ui_common.thumb_icon(bgr, w, h)
            self._thumb_cache[key] = icon
            return icon
        except Exception:
            return None

    def _run_async(self, fn, on_done, on_error=None) -> None:
        ui_common.run_async_worker(
            self.pool,
            self._active_workers,
            fn,
            on_done=on_done,
            on_error=on_error or (lambda err: QMessageBox.warning(self, "Erro", err)),
        )

    def _refresh_lists(self) -> None:
        self.aud_list.clear()
        for a in self.audios:
            self.aud_list.addItem(Path(a).name)
        self.img_list.clear()
        for i in self.images:
            it = QListWidgetItem(Path(i).name[:16])
            ic = self._thumb_icon_cached(i, 112, 148)
            if ic is not None:
                it.setIcon(ic)
            self.img_list.addItem(it)
        self.cap_list.clear()
        for c in self.captions:
            self.cap_list.addItem(c)

    def _add_audios(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Selecionar áudios ou vídeos",
            "",
            "Áudios/Vídeos (*.mp3 *.wav *.m4a *.aac *.ogg *.flac *.mp4 *.mov *.m4v)",
        )
        if files:
            self.audios.extend([f for f in files if f not in self.audios])
            self._refresh_lists()

    def _load_audios_from_reels_dir(self) -> None:
        found = batch_create.list_reels_audio_sources()
        if not found:
            QMessageBox.information(
                self,
                "Sem áudios encontrados",
                "Nenhum áudio ou vídeo encontrado em reels-a-serem-utilizados / reels-a-serem-usados.",
            )
            return
        added = 0
        for f in found:
            if f not in self.audios:
                self.audios.append(f)
                added += 1
        linked = batch_create.link_reels_audios(self.items, audios=self.audios, only_missing=True) if self.items else 0
        self._refresh_lists()
        if linked:
            self._refresh_queue()
        self.fold_lbl.setText(f"✓ {added} áudios carregados de Reels ({linked} vinculados na fila).")

    def _load_rotated_audios_from_catalog(self) -> None:
        scope = self.profile.id if self.profile is not None else "default"
        extra = list(self.profile.audios) if self.profile is not None else []
        target_n = max(len(self.items), len(self.images), 12)
        rotated = batch_create.select_rotated_audios(target_n, scope=scope, cooldown_hours=168.0, extra_files=extra)
        if not rotated:
            QMessageBox.information(
                self,
                "Catálogo vazio",
                "Nenhuma faixa encontrada em assets/audios, reels-a-serem-usados ou no perfil ativo.",
            )
            return
        self.audios = list(rotated)
        for idx, it in enumerate(self.items):
            it.audio = rotated[idx % len(rotated)]
        self._refresh_lists()
        if self.items:
            self._refresh_queue()
        self.fold_lbl.setText(
            f"🎵 Catálogo: {len(rotated)} faixa(s) rotacionada(s) fora de cooldown (7d) para '{scope}'."
        )

    def _clear_audios(self) -> None:
        self.audios.clear()
        self._refresh_lists()

    def _add_images(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Selecionar imagens", "", "Imagens (*.jpg *.jpeg *.png *.webp *.bmp)")
        if files:
            self.images.extend([f for f in files if f not in self.images])
            self._refresh_lists()

    def _clear_images(self) -> None:
        self.images.clear()
        self._refresh_lists()

    def _import_captions(self) -> None:
        f, _ = QFileDialog.getOpenFileName(
            self,
            "Importar legendas",
            "",
            "Legendas (*.txt *.csv *.json *.reelsproj)",
        )
        if f:
            caps = batch_create.load_captions_file(f, sanitize=True)
            self.captions.extend(caps)
            self._refresh_lists()
            self.fold_lbl.setText(f"✓ {len(caps)} legendas importadas de {Path(f).name}.")

    def _extract_captions_from_videos_ocr(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Selecionar vídeos para extrair texto via OCR",
            str(batch_create.RAIZ / "reels-a-serem-utilizados"),
            "Vídeos (*.mp4 *.mov *.m4v *.webm *.mkv)",
        )
        if not files:
            return
        import video_tools

        self.btn_ocr_videos.setEnabled(False)
        self.btn_ocr_videos.setText("⏳ Extraindo OCR…")
        self.fold_lbl.setText(f"Lendo texto via OCR de {len(files)} vídeo(s)…")

        def _work() -> list[str]:
            extracted: list[str] = []
            for fpath in files:
                try:
                    res = video_tools.detect_video_text(fpath, sample_time=0.6)
                    txt = str(res.get("text", "") or "").strip()
                    if txt:
                        extracted.append(txt)
                except Exception:
                    continue
            return extracted

        def _done(found: list[str]) -> None:
            self.btn_ocr_videos.setEnabled(True)
            self.btn_ocr_videos.setText("🔍 Extrair textos de vídeos (OCR)")
            if found:
                self.captions.extend(found)
                self._refresh_lists()
                self.fold_lbl.setText(f"✓ {len(found)} texto(s) extraído(s) via OCR prontos para edição/reescrita.")
            else:
                self.fold_lbl.setText("Nenhum texto detectado nos vídeos selecionados.")

        def _err(err: str) -> None:
            self.btn_ocr_videos.setEnabled(True)
            self.btn_ocr_videos.setText("🔍 Extrair textos de vídeos (OCR)")
            QMessageBox.warning(self, "Erro no OCR", err)

        self._run_async(_work, _done, _err)

    def _export_captions(self) -> None:
        caps = list(self.captions)
        if not caps and self.items:
            caps = [
                "\n".join(b.text for b in it.ensure_blocks() if b.text.strip()) or it.caption
                for it in self.items
            ]
        caps = [c for c in caps if c and c.strip()]
        if not caps:
            QMessageBox.information(self, "Sem legendas", "Não há legendas na lista nem na fila para exportar.")
            return
        f, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar legendas em lote",
            str(batch_create.RAIZ / "edicoes" / "legendas_lote.csv"),
            "CSV (*.csv);;Texto (*.txt);;JSON (*.json)",
        )
        if f:
            out = batch_create.export_captions_file(f, caps, sanitize=True)
            self.fold_lbl.setText(f"✓ {len(caps)} legendas exportadas para {out.name}.")

    def _apply_captions_to_reelsproj(self) -> None:
        cap_file, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar arquivo de legendas",
            str(batch_create.RAIZ / "edicoes"),
            "Legendas (*.txt *.csv *.json *.reelsproj)",
        )
        if not cap_file:
            return
        proj_file, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar .reelsproj de destino",
            str(batch_create.RAIZ / "edicoes"),
            "Projeto (*.reelsproj)",
        )
        if not proj_file:
            return
        try:
            res = batch_create.import_captions_into_reelsproj(cap_file, proj_file, sanitize=True)
            self.fold_lbl.setText(
                f"✓ .reelsproj atualizado: {res['frases_atualizadas']} frases, "
                f"{res['kenburns_ativados']} Ken Burns ativados."
            )
        except Exception as exc:
            QMessageBox.warning(self, "Erro ao aplicar legendas", str(exc))

    def _clear_captions(self) -> None:
        self.captions.clear()
        self._refresh_lists()

    def _generate_captions_gemini(self) -> None:
        if not self.profile:
            QMessageBox.warning(self, "Perfil", "Selecione um perfil de modelo primeiro.")
            return
        prof = self.profile
        self.fold_lbl.setText("⏳ Gerando legendas com Gemini…")

        def _done(caps: list[str]) -> None:
            self.captions.extend(caps)
            self._refresh_lists()
            self.fold_lbl.setText(f"✓ {len(caps)} legendas geradas pelo Gemini.")

        self._run_async(
            lambda: gemini_helper.generate_captions(prof, count=10),
            _done,
            lambda err: (self.fold_lbl.setText("Erro no Gemini."), QMessageBox.warning(self, "Gemini", err)),
        )

    def _ai_match_batch(self) -> None:
        if not self.profile or not self.images:
            QMessageBox.warning(self, "Dados insuficientes", "Tenha um perfil e ao menos uma imagem.")
            return
        prof = self.profile
        imgs, auds, caps = list(self.images), list(self.audios), list(self.captions)
        self.fold_lbl.setText("⏳ Combinando lote com Gemini…")

        def _done(res: dict) -> None:
            combos = res.get("combos") or []
            if combos:
                def _safe_idx(val, size: int) -> int:
                    if val is None or size <= 0:
                        return 0
                    try:
                        return int(val) % size
                    except (TypeError, ValueError):
                        return 0

                self.items = []
                for c in combos:
                    if not isinstance(c, dict):
                        continue
                    ii = _safe_idx(c.get("image_idx"), len(imgs))
                    ai = _safe_idx(c.get("audio_idx"), len(auds))
                    ci = _safe_idx(c.get("caption_idx"), len(caps))
                    cap = caps[ci] if caps else ""
                    aud = auds[ai] if auds else ""
                    self.items.append(batch_create.BatchItem(audio=aud, image=imgs[ii], caption=cap))
                self._refresh_queue()
            dicas = "\n• ".join(res.get("dicas") or [])
            if dicas:
                QMessageBox.information(self, "Dicas de Performance (Gemini)", f"• {dicas}")

        self._run_async(
            lambda: gemini_helper.recommend_batch_matches(prof, imgs, auds, caps),
            _done,
            lambda err: (self.fold_lbl.setText("Erro no Gemini."), QMessageBox.warning(self, "Gemini", err)),
        )

    def _rebuild_queue(self) -> None:
        self.items = batch_create.pair_batch_items(
            self.audios, self.images, self.captions, mode=self.pair_mode.currentData()
        )
        self._refresh_queue()

    def _assign_image_from_grid(self, item: QListWidgetItem) -> None:
        row = self.img_list.row(item)
        if 0 <= row < len(self.images) and 0 <= self.current_idx < len(self.items):
            self.items[self.current_idx].image = self.images[row]
            self._refresh_queue()
            self.queue_list.setCurrentRow(self.current_idx)
            self._update_preview()

    def _refresh_queue(self) -> None:
        cur = self.queue_list.currentRow()
        self.queue_list.clear()
        for idx, it in enumerate(self.items, 1):
            an = Path(it.audio).name if it.audio else "sem áudio"
            st = getattr(it, "status", "Pronto") or "Pronto"
            li = QListWidgetItem(f"{idx}. {it.caption[:22] or Path(it.image).name} [{st}]\n{an}")
            ic = self._thumb_icon_cached(it.image, 34, 46)
            if ic is not None:
                li.setIcon(ic)
            self.queue_list.addItem(li)
        if 0 <= cur < len(self.items):
            self.queue_list.setCurrentRow(cur)
        elif self.items:
            self.queue_list.setCurrentRow(0)

    def _move_queue_item(self, delta: int) -> None:
        row = self.queue_list.currentRow()
        nxt = row + delta
        if not (0 <= row < len(self.items) and 0 <= nxt < len(self.items)):
            return
        self.items[row], self.items[nxt] = self.items[nxt], self.items[row]
        self.current_idx = nxt
        self._refresh_queue()
        self.queue_list.setCurrentRow(nxt)

    def _remove_queue_item(self) -> None:
        row = self.queue_list.currentRow()
        if not (0 <= row < len(self.items)):
            return
        self._stop_audio_preview(reset=True)
        self.items.pop(row)
        if not self.items:
            self.current_idx = -1
            self.preview_lbl.set_frame_pixmap(QPixmap())
            self.preview_lbl.setText("Fila vazia")
            self._refresh_queue()
            return
        new_row = min(row, len(self.items) - 1)
        self.current_idx = new_row
        self._refresh_queue()
        self.queue_list.setCurrentRow(new_row)
        self._select_item(new_row)

    def _edit_queue_caption_inline(self) -> None:
        row = self.queue_list.currentRow()
        if not (0 <= row < len(self.items)):
            return
        it = self.items[row]
        blocks = it.ensure_blocks()
        cur_txt = blocks[0].text if blocks else it.caption
        new_txt, ok = QInputDialog.getMultiLineText(
            self,
            f"Editar legenda — Item {row + 1}",
            "Legenda exibida no vídeo:",
            cur_txt,
        )
        if not ok:
            return
        cleaned = new_txt.strip()
        it.caption = cleaned
        if blocks:
            blocks[0].text = cleaned
        elif cleaned:
            it.text_blocks = [batch_create.TextBlock(text=cleaned)]
        self._refresh_queue()
        self.queue_list.setCurrentRow(row)
        self._sync_inspector()
        self._update_preview()

    def _select_item(self, row: int) -> None:
        self._stop_audio_preview(reset=True)
        self.current_idx = row
        if not (0 <= row < len(self.items)):
            return
        it = self.items[row]
        blocks = it.ensure_blocks()
        self.preview_lbl.selected_kind = "text" if blocks else "photo"
        self.preview_lbl.selected_block = 0
        self._sync_inspector()
        self._update_preview()

    def _sync_inspector(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        blocks = it.ensure_blocks()
        blk = blocks[self.preview_lbl.selected_block] if 0 <= self.preview_lbl.selected_block < len(blocks) else None
        ctrls = (
            self.txt_edit, self.dur_mode, self.dur_spin, self.kenburns_cb,
            self.sl_font.s, self.sl_scale.s, self.sl_rot.s, self.sl_off_x.s, self.sl_off_y.s,
            self.sl_hue.s, self.sl_sat.s, self.sl_lig.s, self.sl_bri.s, self.sl_con.s,
            self.cb_flip_h, self.cb_flip_v,
        )
        for w in ctrls:
            w.blockSignals(True)
        self.txt_edit.setPlainText(blk.text if blk else "")
        self.sl_font.setValue(int(round((blk.font_scale if blk else 1.0) * 100)))
        self.dur_mode.setCurrentIndex(0 if it.duration_mode == "audio" else 1)
        self.dur_spin.setValue(it.fixed_duration)
        self.kenburns_cb.setChecked(it.kenburns)
        self.sl_scale.setValue(int(round(it.photo_adj.scale * 100)))
        self.sl_rot.setValue(int(round(it.photo_adj.rotation)))
        self.sl_off_x.setValue(int(round(it.photo_adj.offset_x * 100)))
        self.sl_off_y.setValue(int(round(it.photo_adj.offset_y * 100)))
        self.sl_hue.setValue(int(round(it.photo_adj.hue)))
        self.sl_sat.setValue(int(round(it.photo_adj.saturation * 100)))
        self.sl_lig.setValue(int(round(it.photo_adj.lightness)))
        self.sl_bri.setValue(int(round(it.photo_adj.brightness)))
        self.sl_con.setValue(int(round(it.photo_adj.contrast * 100)))
        self.cb_flip_h.setChecked(it.photo_adj.flip_h)
        self.cb_flip_v.setChecked(it.photo_adj.flip_v)
        for w in ctrls:
            w.blockSignals(False)

    def _on_text_edited(self) -> None:
        blocks = self._current_blocks()
        if not (0 <= self.preview_lbl.selected_block < len(blocks)):
            return
        blk = blocks[self.preview_lbl.selected_block]
        blk.text = self.txt_edit.toPlainText()
        blk.font_scale = self.sl_font.s.value() / 100.0
        self._update_preview()

    def _on_photo_edited(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        it.photo_adj.scale = self.sl_scale.s.value() / 100.0
        it.photo_adj.rotation = float(self.sl_rot.s.value())
        it.photo_adj.offset_x = self.sl_off_x.s.value() / 100.0
        it.photo_adj.offset_y = self.sl_off_y.s.value() / 100.0
        it.photo_adj.hue = float(self.sl_hue.s.value())
        it.photo_adj.saturation = self.sl_sat.s.value() / 100.0
        it.photo_adj.lightness = float(self.sl_lig.s.value())
        it.photo_adj.brightness = float(self.sl_bri.s.value())
        it.photo_adj.contrast = self.sl_con.s.value() / 100.0
        it.photo_adj.flip_h = self.cb_flip_h.isChecked()
        it.photo_adj.flip_v = self.cb_flip_v.isChecked()
        self._update_preview()

    def _on_export_opts_edited(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        it.duration_mode = self.dur_mode.currentData()
        it.fixed_duration = self.dur_spin.value()
        it.kenburns = self.kenburns_cb.isChecked()
        self._update_preview()

    def _select_photo_field(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            self.btn_sel_img.setChecked(False)
            return
        self.preview_lbl.selected_kind = "photo"
        self.btn_sel_img.setChecked(True)
        self.insp_tabs.setCurrentIndex(1)
        self.preview_lbl.update()
        self._sync_inspector()
        self.fold_lbl.setText("Campo selecionado: Imagem (arraste no canvas ou ajuste ao lado)")

    def _add_text_block(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        blocks = it.ensure_blocks()
        blocks.append(batch_create.TextBlock(text="Novo texto", offset_x=0.0, offset_y=0.18))
        self.preview_lbl.selected_kind = "text"
        self.preview_lbl.selected_block = len(blocks) - 1
        self.btn_sel_img.setChecked(False)
        self.insp_tabs.setCurrentIndex(0)
        self._sync_inspector()
        self._update_preview()

    def _remove_text_block(self) -> None:
        blocks = self._current_blocks()
        if 0 <= self.preview_lbl.selected_block < len(blocks):
            blocks.pop(self.preview_lbl.selected_block)
            self.preview_lbl.selected_block = max(0, len(blocks) - 1)
            self._sync_inspector()
            self._update_preview()

    def _pick_text_color(self) -> None:
        blocks = self._current_blocks()
        if not (0 <= self.preview_lbl.selected_block < len(blocks)):
            return
        blk = blocks[self.preview_lbl.selected_block]
        col = QColorDialog.getColor(QColor(*blk.color), self, "Cor do texto")
        if col.isValid():
            blk.color = (col.red(), col.green(), col.blue())
            self._update_preview()

    def _on_preview_select(self, kind: str, idx: int) -> None:
        self.btn_sel_img.setChecked(kind == "photo")
        if kind == "photo":
            self.insp_tabs.setCurrentIndex(1)
        else:
            self.insp_tabs.setCurrentIndex(0)
        self._sync_inspector()

    def _on_preview_transform(self, kind: str, blk_idx: int, mode: str, dx: float, dy: float) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        if kind == "photo":
            if mode == "resize":
                it.photo_adj.scale = max(0.2, min(2.5, it.photo_adj.scale + (dx + dy) * 1.5))
            else:
                it.photo_adj.offset_x = max(-1.0, min(1.0, it.photo_adj.offset_x + dx))
                it.photo_adj.offset_y = max(-1.0, min(1.0, it.photo_adj.offset_y + dy))
        else:
            blocks = it.ensure_blocks()
            if 0 <= blk_idx < len(blocks):
                blk = blocks[blk_idx]
                if mode == "resize":
                    blk.font_scale = max(0.5, min(2.0, blk.font_scale + (dx + dy) * 1.5))
                else:
                    blk.offset_x = max(-0.45, min(0.45, blk.offset_x + dx))
                    blk.offset_y = max(-0.45, min(0.45, blk.offset_y + dy))
        self._sync_inspector()
        self._update_preview()

    def _center_selected(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        if self.preview_lbl.selected_kind == "photo":
            it.photo_adj.offset_x = 0.0
            it.photo_adj.offset_y = 0.0
        else:
            blocks = it.ensure_blocks()
            if 0 <= self.preview_lbl.selected_block < len(blocks):
                blocks[self.preview_lbl.selected_block].offset_x = 0.0
        self._update_preview()

    def _apply_to_all(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        src = self.items[self.current_idx]
        for it in self.items:
            if it is src:
                continue
            it.duration_mode = src.duration_mode
            it.fixed_duration = src.fixed_duration
            it.kenburns = src.kenburns
            it.photo_adj = replace(src.photo_adj)
            if src.text_blocks:
                for idx, blk in enumerate(it.ensure_blocks()):
                    if idx < len(src.text_blocks):
                        blk.font_scale = src.text_blocks[idx].font_scale
                        blk.offset_x = src.text_blocks[idx].offset_x
                        blk.offset_y = src.text_blocks[idx].offset_y
                        blk.color = src.text_blocks[idx].color
        QMessageBox.information(self, "Aplicado", f"Ajustes aplicados a todos os {len(self.items)} vídeos da fila.")

    def _reset_photo_adj(self) -> None:
        if 0 <= self.current_idx < len(self.items):
            self.items[self.current_idx].photo_adj = photo_editor.PhotoAdjustments()
            self._sync_inspector()
            self._update_preview()

    def _rewrite_current_caption(self) -> None:
        if not self.profile or not (0 <= self.current_idx < len(self.items)):
            return
        prof = self.profile
        txt = self.txt_edit.toPlainText()
        self.fold_lbl.setText("⏳ Melhorando legenda com Gemini…")
        self._run_async(
            lambda: gemini_helper.rewrite_caption(txt, prof),
            lambda nova: self.txt_edit.setPlainText(nova),
            lambda err: (self.fold_lbl.setText("Erro no Gemini."), QMessageBox.warning(self, "Gemini", err)),
        )

    def _update_preview(self) -> None:
        if not self._preview_timer.isActive():
            self._preview_timer.start()

    def _on_anticopy_changed(self, cfg=None) -> None:
        if cfg is None:
            cfg = anti_copy_ui.get_store().get()
        ui_common.update_ac_live_badge(self.ac_live_badge, bool(getattr(cfg, "enabled", False)))
        self._play_frame_idx += 1
        self._render_live_frame()

    def _resolve_item_duration(self, it: batch_create.BatchItem) -> tuple[float, bool, str]:
        resolved = batch_create.resolve_audio_source(it.audio) if it.audio else ""
        has_aud = bool(resolved and Path(resolved).exists())
        if it.duration_mode == "fixed" or not has_aud:
            return max(0.5, float(it.fixed_duration or 5.0)), has_aud, resolved
        if resolved not in self._audio_dur_cache:
            dur = 5.0
            try:
                info = core.probe(resolved)
                if info and float(info.duration or 0.0) > 0.2:
                    dur = max(0.5, min(120.0, float(info.duration)))
            except Exception:
                dur = 5.0
            self._audio_dur_cache[resolved] = dur
        return self._audio_dur_cache[resolved], has_aud, resolved

    def _sync_batch_audio(self, resolved: str, t: float, *, play_now: bool) -> None:
        if self._media_player is None or not resolved or not Path(resolved).exists():
            return
        try:
            if resolved != self._play_audio_src:
                from PySide6.QtCore import QUrl

                self._play_audio_src = resolved
                self._media_player.setSource(QUrl.fromLocalFile(resolved))
            self._media_player.setPosition(max(0, int(round(t * 1000.0))))
            if play_now:
                self._media_player.play()
        except Exception as exc:
            self.fold_lbl.setText(f"Aviso: falha ao tocar áudio ({exc})")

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

    def _stop_audio_preview(self, *, reset: bool = False) -> None:
        self._playing = False
        self.btn_play.setText("▶")
        self._play_timer.stop()
        if self._media_player is not None:
            try:
                self._media_player.stop()
            except Exception:
                pass
        if reset:
            self._play_elapsed = 0.0
            self._play_frame_idx = 0
            self._update_player_time_label()

    def _toggle_play(self) -> None:
        if self._playing:
            self.pause_playback()
            return
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        dur, has_aud, resolved = self._resolve_item_duration(it)
        self._play_total = dur
        if self._play_elapsed >= self._play_total - 0.04:
            self._play_elapsed = 0.0
        self._playing = True
        self._play_last_mono = time.monotonic()
        self.btn_play.setText("⏸")
        if has_aud:
            self._sync_batch_audio(resolved, self._play_elapsed, play_now=True)
            self.fold_lbl.setText(f"🔊 Tocando: {Path(resolved).name}")
        else:
            self.fold_lbl.setText("Item sem áudio vinculado — reproduzindo prévia visual ao vivo.")
        self._play_timer.start()

    def _on_player_slider_pressed(self) -> None:
        self._play_scrubbing = True
        self._was_playing_before_scrub = self._playing
        if self._playing:
            self._play_timer.stop()
            if self._media_player is not None:
                try:
                    self._media_player.pause()
                except Exception:
                    pass

    def _on_player_slider_moved(self, val: int) -> None:
        self._play_elapsed = (val / 1000.0) * max(0.5, self._play_total)
        self._play_frame_idx += 1
        self._update_player_time_label(update_slider=False)
        self._render_live_frame()

    def _on_player_slider_released(self) -> None:
        self._play_scrubbing = False
        self._play_elapsed = (self.player_slider.value() / 1000.0) * max(0.5, self._play_total)
        self._update_player_time_label(update_slider=False)
        self._render_live_frame()
        if self._was_playing_before_scrub and 0 <= self.current_idx < len(self.items):
            it = self.items[self.current_idx]
            _, has_aud, resolved = self._resolve_item_duration(it)
            self._play_last_mono = time.monotonic()
            if has_aud:
                self._sync_batch_audio(resolved, self._play_elapsed, play_now=True)
            self._play_timer.start()

    def _on_player_tick(self) -> None:
        if not self._playing or self._play_scrubbing or not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        now = time.monotonic()
        dt = now - self._play_last_mono
        self._play_last_mono = now
        if dt <= 0.0 or dt > 0.25:
            dt = 0.04

        nxt = self._play_elapsed + dt
        ac_cfg = self.anti_copy_ctrl.get_config()
        if ac_cfg.enabled:
            plan = anti_copy.get_preview_engine().get_preview_plan(
                ac_cfg,
                duration=self._play_total,
                has_audio=bool(it.audio),
                has_sensitive_text=bool(it.ensure_blocks()),
            )
            skipped = anti_copy.get_preview_engine().next_time_skipping_cuts(plan, nxt)
            if skipped > nxt + 0.005:
                nxt = skipped
                _, has_aud, resolved = self._resolve_item_duration(it)
                if has_aud:
                    self._sync_batch_audio(resolved, nxt, play_now=True)

        if nxt >= self._play_total:
            nxt = 0.0
            _, has_aud, resolved = self._resolve_item_duration(it)
            if has_aud:
                self._sync_batch_audio(resolved, 0.0, play_now=True)

        self._play_elapsed = nxt
        self._play_frame_idx += 1
        self._update_player_time_label()
        self._render_live_frame()

    def _update_player_time_label(self, *, update_slider: bool = True) -> None:
        self.player_time_lbl.setText(
            f"{ui_common.format_media_time(self._play_elapsed)} / {ui_common.format_media_time(self._play_total)}"
        )
        if update_slider and not self._play_scrubbing and hasattr(self, "player_slider"):
            frac = max(0.0, min(1.0, self._play_elapsed / max(0.5, self._play_total)))
            self.player_slider.blockSignals(True)
            self.player_slider.setValue(int(round(frac * 1000)))
            self.player_slider.blockSignals(False)

    def _render_live_frame(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        ac_cfg = self.anti_copy_ctrl.get_config()
        bgr = batch_create.preview_batch_item(
            it,
            width=540,
            height=960,
            current_t=self._play_elapsed,
            duration=self._play_total,
            anti_copy_cfg=ac_cfg if ac_cfg.enabled else None,
            frame_idx=self._play_frame_idx,
        )
        qimg = ui_common.to_qimage(bgr)
        self.preview_lbl.set_frame_pixmap(QPixmap.fromImage(qimg))

    def _render_preview_now(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        dur_val, has_aud, _ = self._resolve_item_duration(it)
        self._play_total = dur_val
        if self._play_elapsed > self._play_total:
            self._play_elapsed = 0.0
        self._render_live_frame()
        self._update_player_time_label()

        full_txt = " ".join(b.text for b in it.ensure_blocks())
        sc, h_tips = ig_skills.score_hook(full_txt)
        self.hook_lbl.setText(f"Hook {sc}")
        self.hook_lbl.setToolTip("\n• ".join(h_tips) if h_tips else "Ótimo gancho!")

        r_score, r_level, r_reasons = ig_skills.score_risk(
            full_txt,
            has_audio=has_aud,
            duration=dur_val,
            clean_metadata=self.clean_cb.isChecked(),
        )
        self.risk_lbl.setText(f"Risco {r_level} {r_score}")
        self.risk_lbl.setToolTip("• " + "\n• ".join(r_reasons))
        if r_score >= 60:
            r_style = "background: #2C1519; border: 1px solid #7F1D1D; border-radius: 10px; color: #F87171; font-weight: 700; font-size: 8.8pt; padding: 5px 10px;"
        elif r_score >= 30:
            r_style = "background: #2A2210; border: 1px solid #785A14; border-radius: 10px; color: #F2B33D; font-weight: 700; font-size: 8.8pt; padding: 5px 10px;"
        else:
            r_style = "background: #14261E; border: 1px solid #1E4D38; border-radius: 10px; color: #34D399; font-weight: 700; font-size: 8.8pt; padding: 5px 10px;"
        self.risk_lbl.setStyleSheet(r_style)

        vis, rest = ig_skills.feed_fold_preview(full_txt)
        if not self._playing:
            self.fold_lbl.setText(f"Feed: {vis[:60]}" + ("…" if len(vis) > 60 or rest else ""))
        if self.profile:
            self.top_title_lbl.setText(f"Campanha Reels — {self.profile.name}")
        if self.items:
            pct = int(round(((self.current_idx + 1) / len(self.items)) * 100))
            self.top_pct_lbl.setText(f"{self.current_idx + 1}/{len(self.items)} ({pct}%)")

    def shutdown(self) -> None:
        self._stop_audio_preview(reset=False)
        if self._preview_timer.isActive():
            self._preview_timer.stop()
        try:
            anti_copy_ui.get_store().changed.disconnect(self._on_anticopy_changed)
        except Exception:
            pass
        if self._media_player is not None:
            try:
                self._media_player.setSource("")
            except Exception:
                pass

    def _open_emoji_picker(self) -> None:
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QGridLayout, QMenu, QWidgetAction
        import emojis as _emojis

        menu = QMenu(self)
        box = QWidget()
        grid = QGridLayout(box)
        grid.setSpacing(4)
        grid.setContentsMargins(8, 8, 8, 8)
        quick = ["🔗", "🔥", "🙈", "🤭", "😈", "👀", "👄", "🥺", "🖤", "❤️‍🔥", "🗣️", "🐸", "🐍", "💦", "🍑", "👇", "😏", "🥵", "🤫", "🤣"]
        all_e = quick + [e for e in _emojis.all_emojis() if e not in quick][:40]
        for idx, em in enumerate(all_e):
            b = QPushButton(em)
            b.setFixedSize(34, 34)
            b.setStyleSheet("QPushButton { font-size: 14pt; padding: 0; }")
            b.clicked.connect(lambda _=False, ch=em: (self.txt_edit.insertPlainText(ch), menu.close()))
            grid.addWidget(b, idx // 10, idx % 10)
        act = QWidgetAction(menu)
        act.setDefaultWidget(box)
        menu.addAction(act)
        menu.exec(QCursor.pos())

    def _cancel_export(self) -> None:
        self._cancelled = True
        self.btn_cancel_export.setEnabled(False)
        self.fold_lbl.setText("⏳ Cancelando exportação…")
        try:
            import app_bus

            app_bus.get_bus().request_cancel("batch_export", source="criar_lote")
        except Exception:
            pass

    def _export_all(self) -> None:
        if not self.items:
            QMessageBox.warning(self, "Fila vazia", "Monte a fila antes de exportar.")
            return
        self.pause_playback()
        out_dir = QFileDialog.getExistingDirectory(self, "Pasta de saída")
        if not out_dir:
            return
        items_snapshot = list(self.items)
        # Pré-aquece cache de emojis coloridos via Qt6 na thread principal antes de rodar o Worker
        all_text = " ".join(b.text for it in items_snapshot for b in it.ensure_blocks())
        core.prewarm_emojis(all_text)
        total = len(items_snapshot)
        clean = self.clean_cb.isChecked()
        ac_cfg = self.anti_copy_ctrl.get_config()
        self.btn_export.setEnabled(False)
        self.btn_cancel_export.setEnabled(True)
        self.prog.setMaximum(total)
        self.prog.setValue(0)
        self.fold_lbl.setText(f"⏳ Exportando 0/{total}…")

        for it in items_snapshot:
            it.status = "Processando..."
        self._refresh_queue()

        self._cancelled = False
        exported_paths: list[str] = []
        w: ui_common.Worker | None = None

        def run_all() -> int:
            done_n = 0
            for idx, it in enumerate(items_snapshot, 1):
                if self._cancelled:
                    it.status = "Cancelado"
                    continue
                dst = Path(out_dir) / f"reel_lote_{idx:03d}.mp4"
                try:
                    batch_create.render_batch_item(
                        it,
                        dst,
                        clean=clean,
                        anti_copy_cfg=ac_cfg if ac_cfg.enabled else None,
                        cancel_cb=lambda: self._cancelled,
                    )
                except core.Cancelled:
                    self._cancelled = True
                    it.status = "Cancelado"
                    continue
                it.status = "Pronto"
                exported_paths.append(str(dst))
                done_n = idx
                if w is not None:
                    w.signals.progress.emit(float(idx))
            return done_n

        w = ui_common.Worker(run_all)
        self._active_workers.append(w)

        def _cleanup() -> None:
            if w in self._active_workers:
                self._active_workers.remove(w)
            self.btn_export.setEnabled(True)
            self.btn_cancel_export.setEnabled(False)

        def _prog(val: float) -> None:
            done = int(val)
            self.prog.setValue(done)
            pct = int(round((done / max(1, total)) * 100))
            self.top_pct_lbl.setText(f"{done}/{total} ({pct}%)")
            self.fold_lbl.setText(f"⏳ Exportando {done}/{total}…")
            self._refresh_queue()
            import app_bus

            app_bus.get_bus().emit_task_progress("batch_export", done / max(1, total), status="Exportando", tool="criar_lote", source="criar_lote")

        def _done(n: int) -> None:
            _cleanup()
            self.prog.setValue(n)
            self.top_pct_lbl.setText(f"{n}/{total} ({int(round((n / max(1, total)) * 100))}%)")
            self._refresh_queue()
            if exported_paths:
                try:
                    import audio_catalog

                    cat = audio_catalog.get_catalog()
                    scope = self.profile.id if self.profile is not None else "default"
                    btag = Path(out_dir).name
                    for it in items_snapshot[:n]:
                        if it.audio:
                            res_a = batch_create.resolve_audio_source(it.audio)
                            if res_a:
                                cat.mark_used(res_a, scope=scope, batch_tag=btag, save_after=False)
                    cat.save()
                except Exception:
                    pass
                import app_bus

                app_bus.get_bus().emit_media_attached(
                    exported_paths,
                    kind="video",
                    source="criar_lote",
                    target_tools=["postador"],
                    profile_id=self.profile.id if self.profile else "",
                )
            if self._cancelled:
                self.fold_lbl.setText(f"Cancelado: {n}/{total} vídeo(s) exportado(s) em {out_dir}")
            else:
                self.fold_lbl.setText(f"✓ {n} vídeos exportados em {out_dir}")
                QMessageBox.information(self, "Concluído", f"{n} vídeos gerados em:\n{out_dir}")

        def _fail(err: str) -> None:
            _cleanup()
            self.fold_lbl.setText("Erro ao exportar.")
            QMessageBox.warning(self, "Erro na exportação", err)

        w.signals.progress.connect(_prog)
        w.signals.done.connect(_done)
        w.signals.failed.connect(_fail)
        self.pool.start(w)

    def export_state(self, base: Path) -> dict:
        """Serializa áudios, imagens, legendas e fila completa do Criar em Lote com caminhos relativos."""
        import projeto as _proj

        serialized_items = []
        for it in self.items:
            blocks = [
                {
                    "text": b.text,
                    "offset_x": float(b.offset_x),
                    "offset_y": float(b.offset_y),
                    "font_scale": float(b.font_scale),
                    "color": list(b.color),
                }
                for b in it.ensure_blocks()
            ]
            serialized_items.append({
                "audio": _proj._rel(it.audio, base),
                "image": _proj._rel(it.image, base),
                "caption": it.caption,
                "duration_mode": it.duration_mode,
                "fixed_duration": float(it.fixed_duration),
                "fit": it.fit,
                "kenburns": bool(it.kenburns),
                "photo_adj": asdict(it.photo_adj),
                "text_blocks": blocks,
            })
        return {
            "profile_id": self.profile.id if self.profile else "",
            "audios": [_proj._rel(a, base) for a in self.audios],
            "images": [_proj._rel(i, base) for i in self.images],
            "captions": list(self.captions),
            "pair_mode": self.pair_mode.currentData(),
            "items": serialized_items,
        }

    def import_state(self, state: dict, base: Path) -> None:
        """Restaura áudios, imagens, legendas e fila completa do Criar em Lote."""
        import projeto as _proj

        if not isinstance(state, dict):
            return
        self.audios = [_proj._abs(a, base) for a in state.get("audios", []) if a]
        self.images = [_proj._abs(i, base) for i in state.get("images", []) if i]
        self.captions = [str(c) for c in state.get("captions", [])]
        pm = state.get("pair_mode")
        if pm:
            idx = self.pair_mode.findData(pm)
            if idx >= 0:
                self.pair_mode.setCurrentIndex(idx)

        loaded_items: list[batch_create.BatchItem] = []
        adj_fields = set(photo_editor.PhotoAdjustments.__dataclass_fields__.keys())
        for raw in state.get("items", []):
            if not isinstance(raw, dict):
                continue
            adj_raw = {k: v for k, v in (raw.get("photo_adj") or {}).items() if k in adj_fields}
            adj = photo_editor.PhotoAdjustments(**adj_raw)
            blocks = []
            for b in raw.get("text_blocks", []):
                if not isinstance(b, dict):
                    continue
                col = b.get("color", [255, 255, 255])
                blocks.append(batch_create.TextBlock(
                    text=str(b.get("text", "")),
                    offset_x=float(b.get("offset_x", 0.0)),
                    offset_y=float(b.get("offset_y", -0.08)),
                    font_scale=float(b.get("font_scale", 1.0)),
                    color=(int(col[0]), int(col[1]), int(col[2])) if len(col) >= 3 else (255, 255, 255),
                ))
            loaded_items.append(batch_create.BatchItem(
                audio=_proj._abs(raw.get("audio", ""), base),
                image=_proj._abs(raw.get("image", ""), base),
                caption=str(raw.get("caption", "")),
                duration_mode=str(raw.get("duration_mode", "audio")),
                fixed_duration=float(raw.get("fixed_duration", 5.0)),
                fit=str(raw.get("fit", "cover")),
                kenburns=bool(raw.get("kenburns", False)),
                photo_adj=adj,
                text_blocks=blocks,
            ))
        self.items = loaded_items
        self._refresh_lists()
        self._refresh_queue()
