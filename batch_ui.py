"""Aba 🎬 Criar em lote: layout moderno (Mídia em Abas | Canvas 9:16 | Inspetor em Abas)."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, QThreadPool
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import batch_create
import core
import gemini_helper
import ig_skills
import photo_editor
import profiles
import ui_common


class DragPreviewLabel(QLabel):
    """Canvas 9:16 interativo: clique para selecionar bloco de texto ou foto, arraste para mover/redimensionar."""

    def __init__(self, on_transform, on_select, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._on_transform = on_transform
        self._on_select = on_select
        self.selected_kind: str = "text"   # "text" | "photo"
        self.selected_block: int = 0
        self.blocks_provider = lambda: []
        self._mode: str | None = None
        self._last_pos = None
        self.setMouseTracking(True)

    def _block_rect_px(self, blk: batch_create.TextBlock) -> QRectF:
        w, h = max(1, self.width()), max(1, self.height())
        rw = w * min(0.88, 0.56 * blk.font_scale)
        rh = h * min(0.35, 0.14 * blk.font_scale)
        cx = w * (0.5 + blk.offset_x)
        cy = h * (0.5 + blk.offset_y)
        return QRectF(cx - rw / 2, cy - rh / 2, rw, rh)

    def _photo_rect_px(self) -> QRectF:
        return QRectF(8, 8, max(1, self.width() - 16), max(1, self.height() - 16))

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

        p_rect = self._photo_rect_px()
        if self.selected_kind == "photo" and self._near_corner(pos, p_rect):
            self._mode = "resize"
        else:
            self.selected_kind = "photo"
            self._mode = "move"
            self._on_select("photo", -1)
        self.update()

    def mouseMoveEvent(self, ev) -> None:
        if self._last_pos is not None and (ev.buttons() & Qt.MouseButton.LeftButton):
            cur = ev.position()
            w, h = max(1, self.width()), max(1, self.height())
            dx = (cur.x() - self._last_pos.x()) / w
            dy = (cur.y() - self._last_pos.y()) / h
            self._last_pos = cur
            self._on_transform(self.selected_kind, self.selected_block, self._mode or "move", dx, dy)

    def mouseReleaseEvent(self, ev) -> None:
        self._last_pos = None
        self._mode = None

    def paintEvent(self, ev) -> None:
        super().paintEvent(ev)
        if self.pixmap() is None or self.pixmap().isNull():
            return
        blocks = self.blocks_provider()
        if self.selected_kind == "text":
            if not (0 <= self.selected_block < len(blocks)):
                return
            rect = self._block_rect_px(blocks[self.selected_block])
        else:
            rect = self._photo_rect_px()

        p = QPainter(self)
        p.setPen(QPen(QColor("#3D6BFF"), 2, Qt.PenStyle.DashLine))
        p.drawRect(rect)
        p.setBrush(QColor("#FFFFFF"))
        p.setPen(QPen(QColor("#3D6BFF"), 1.5))
        for pt in (rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight()):
            p.drawRect(int(pt.x() - 4), int(pt.y() - 4), 8, 8)


class BatchCreatePage(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.profile: profiles.ModelProfile | None = None
        self.audios: list[str] = batch_create.list_builtin_audios()
        self.images: list[str] = []
        self.captions: list[str] = []
        self.items: list[batch_create.BatchItem] = []
        self.current_idx: int = -1
        self.pool = QThreadPool.globalInstance()

        root = QHBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        split = QSplitter(Qt.Orientation.Horizontal)

        # ==========================================================
        # COLUNA ESQUERDA: Abas de Mídia (Imagens/Áudios/Legendas) + Fila
        # ==========================================================
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(8)

        media_tabs = QTabWidget()

        # Tab Imagens (grade 2 colunas com miniaturas)
        tab_img = QWidget()
        ti_l = QVBoxLayout(tab_img)
        self.img_list = QListWidget()
        self.img_list.setViewMode(QListView.ViewMode.IconMode)
        self.img_list.setResizeMode(QListView.ResizeMode.Adjust)
        self.img_list.setMovement(QListView.Movement.Static)
        self.img_list.setIconSize(QSize(104, 138))
        self.img_list.setGridSize(QSize(124, 168))
        self.img_list.setSpacing(6)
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
        self.aud_list = QListWidget()
        ab = QHBoxLayout()
        b_add_a = QPushButton("+ Áudios")
        b_add_a.clicked.connect(self._add_audios)
        b_clr_a = QPushButton("Limpar")
        b_clr_a.clicked.connect(self._clear_audios)
        ab.addWidget(b_add_a)
        ab.addWidget(b_clr_a)
        ta_l.addWidget(self.aud_list, 1)
        ta_l.addLayout(ab)
        media_tabs.addTab(tab_aud, "Áudios")

        # Tab Legendas
        tab_cap = QWidget()
        tc_l = QVBoxLayout(tab_cap)
        b_gem_c = QPushButton("✨ Criar com Gemini AI")
        b_gem_c.setObjectName("primary")
        b_gem_c.clicked.connect(self._generate_captions_gemini)
        self.cap_list = QListWidget()
        cb1 = QHBoxLayout()
        b_imp_c = QPushButton("Importar .txt/.csv")
        b_imp_c.clicked.connect(self._import_captions)
        b_clr_c = QPushButton("Limpar")
        b_clr_c.clicked.connect(self._clear_captions)
        cb1.addWidget(b_imp_c)
        cb1.addWidget(b_clr_c)
        tc_l.addWidget(b_gem_c)
        tc_l.addWidget(self.cap_list, 1)
        tc_l.addLayout(cb1)
        media_tabs.addTab(tab_cap, "Legendas")

        ll.addWidget(media_tabs, 3)

        # Controles de pareamento + Fila de Lote
        pair_row = QHBoxLayout()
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

        q_card, ql = ui_common.card("Fila de Lote (clique para editar 1 por 1)")
        self.queue_list = QListWidget()
        self.queue_list.setIconSize(QSize(34, 46))
        self.queue_list.currentRowChanged.connect(self._select_item)
        ql.addWidget(self.queue_list, 1)
        ll.addWidget(q_card, 2)
        split.addWidget(left)

        # ==========================================================
        # CENTRO: Barra Flutuante + Canvas 9:16
        # ==========================================================
        center = QWidget()
        cl_mid = QVBoxLayout(center)
        cl_mid.setSpacing(8)

        pill = QHBoxLayout()
        b_center = QPushButton("Centralizar")
        b_center.clicked.connect(self._center_selected)
        b_add_txt = QPushButton("+ Texto")
        b_add_txt.clicked.connect(self._add_text_block)
        self.hook_lbl = QLabel("Hook Score: —")
        self.hook_lbl.setStyleSheet("color: #3FBF7F; font-weight: 600; padding: 0 8px;")
        pill.addStretch(1)
        pill.addWidget(b_center)
        pill.addWidget(b_add_txt)
        pill.addWidget(self.hook_lbl)
        pill.addStretch(1)
        cl_mid.addLayout(pill)

        self.preview_lbl = DragPreviewLabel(self._on_preview_transform, self._on_preview_select)
        self.preview_lbl.blocks_provider = self._current_blocks
        self.preview_lbl.setText("Monte a fila para visualizar")
        self.preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_lbl.setMinimumSize(320, 568)
        self.preview_lbl.setStyleSheet("background: #141517; border: 1px solid #2E3036; border-radius: 12px;")
        cl_mid.addWidget(self.preview_lbl, 1)

        self.fold_lbl = QLabel("")
        self.fold_lbl.setWordWrap(True)
        self.fold_lbl.setStyleSheet("color: #9A9CA4; font-size: 11px;")
        cl_mid.addWidget(self.fold_lbl)
        split.addWidget(center)

        # ==========================================================
        # DIREITA: Inspetor em Abas (Texto | Foto HSL | Exportar)
        # ==========================================================
        right = QWidget()
        right.setMinimumWidth(330)
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(8)

        insp_tabs = QTabWidget()

        # Tab Texto
        t_tab = QWidget()
        tl = QVBoxLayout(t_tab)
        self.txt_edit = QTextEdit()
        self.txt_edit.setMaximumHeight(95)
        self.txt_edit.textChanged.connect(self._on_text_edited)
        b_rew = QPushButton("✨ Melhorar com Gemini")
        b_rew.clicked.connect(self._rewrite_current_caption)
        self.sl_font = ui_common.SliderRow("Tamanho (%)", 50, 200, 100)
        self.sl_font.s.valueChanged.connect(self._on_text_edited)
        row_tb = QHBoxLayout()
        b_color = QPushButton("Cor do texto")
        b_color.clicked.connect(self._pick_text_color)
        b_del_blk = QPushButton("Remover bloco")
        b_del_blk.clicked.connect(self._remove_text_block)
        row_tb.addWidget(b_color)
        row_tb.addWidget(b_del_blk)
        tl.addWidget(QLabel("Texto do bloco selecionado"))
        tl.addWidget(self.txt_edit)
        tl.addWidget(b_rew)
        tl.addWidget(self.sl_font)
        tl.addLayout(row_tb)
        tl.addStretch(1)
        insp_tabs.addTab(t_tab, "Texto")

        # Tab Foto HSL
        p_tab = QWidget()
        pl = QVBoxLayout(p_tab)
        self.sl_scale = ui_common.SliderRow("Escala (%)", 20, 250, 100)
        self.sl_rot = ui_common.SliderRow("Rotação (°)", -180, 180, 0)
        self.sl_hue = ui_common.SliderRow("Matiz (H)", -180, 180, 0)
        self.sl_sat = ui_common.SliderRow("Saturação (%)", 0, 200, 100)
        self.sl_lig = ui_common.SliderRow("Luminosidade", -100, 100, 0)
        self.sl_con = ui_common.SliderRow("Contraste (%)", 50, 200, 100)
        for s in (self.sl_scale, self.sl_rot, self.sl_hue, self.sl_sat, self.sl_lig, self.sl_con):
            s.s.valueChanged.connect(self._on_photo_edited)
            pl.addWidget(s)
        b_rst_p = QPushButton("Resetar foto")
        b_rst_p.clicked.connect(self._reset_photo_adj)
        pl.addWidget(b_rst_p)
        pl.addStretch(1)
        insp_tabs.addTab(p_tab, "Foto HSL")

        # Tab Exportar / Duração
        e_tab = QWidget()
        el = QVBoxLayout(e_tab)
        self.dur_mode = QComboBox()
        self.dur_mode.addItem("Igual ao áudio", "audio")
        self.dur_mode.addItem("Duração fixa (s)", "fixed")
        self.dur_mode.currentIndexChanged.connect(self._on_export_opts_edited)
        self.dur_spin = QDoubleSpinBox()
        self.dur_spin.setRange(0.5, 180.0)
        self.dur_spin.setValue(5.0)
        self.dur_spin.valueChanged.connect(self._on_export_opts_edited)
        self.kenburns_cb = QCheckBox("Zoom suave (Ken Burns)")
        self.kenburns_cb.toggled.connect(self._on_export_opts_edited)
        self.clean_cb = QCheckBox("Limpar metadados")
        self.clean_cb.setChecked(True)
        b_apply_all = QPushButton("Aplicar estilo/ajustes a todos")
        b_apply_all.clicked.connect(self._apply_to_all)
        el.addWidget(QLabel("Duração deste vídeo"))
        el.addWidget(self.dur_mode)
        el.addWidget(self.dur_spin)
        el.addWidget(self.kenburns_cb)
        el.addWidget(self.clean_cb)
        el.addWidget(b_apply_all)
        el.addStretch(1)
        insp_tabs.addTab(e_tab, "Exportar")

        rl.addWidget(insp_tabs, 1)

        self.prog = QProgressBar()
        self.btn_export = QPushButton("Exportar Lote")
        self.btn_export.setObjectName("primary")
        self.btn_export.setMinimumHeight(38)
        self.btn_export.clicked.connect(self._export_all)
        rl.addWidget(self.prog)
        rl.addWidget(self.btn_export)

        split.addWidget(right)
        split.setSizes([320, 440, 340])
        root.addWidget(split)

        for lw in (self.aud_list, self.cap_list, self.queue_list):
            lw.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            lw.setWordWrap(True)
            lw.setStyleSheet(
                "QListWidget { background: #141517; border: 1px solid #2E3036; border-radius: 6px; padding: 4px; }"
                "QListWidget::item { padding: 5px 8px; border-radius: 4px; color: #ECECEE; }"
                "QListWidget::item:selected { background: rgba(61, 107, 255, 0.25); border-left: 3px solid #3D6BFF; color: #FFFFFF; }"
            )
        self.img_list.setStyleSheet(
            "QListWidget { background: #141517; border: 1px solid #2E3036; border-radius: 6px; padding: 4px; }"
            "QListWidget::item { padding: 4px; border-radius: 6px; color: #ECECEE; }"
            "QListWidget::item:selected { background: rgba(61, 107, 255, 0.30); border: 1px solid #3D6BFF; }"
        )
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

    def _refresh_lists(self) -> None:
        self.aud_list.clear()
        for a in self.audios:
            self.aud_list.addItem(Path(a).name)
        self.img_list.clear()
        for i in self.images:
            it = QListWidgetItem(Path(i).name)
            try:
                it.setIcon(ui_common.thumb_icon(core.load_photo(i), 104, 138))
            except Exception:
                pass
            self.img_list.addItem(it)
        self.cap_list.clear()
        for c in self.captions:
            self.cap_list.addItem(c)

    def _add_audios(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Selecionar áudios", "", "Áudios (*.mp3 *.wav *.m4a *.aac *.ogg *.flac)")
        if files:
            self.audios.extend([f for f in files if f not in self.audios])
            self._refresh_lists()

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
        f, _ = QFileDialog.getOpenFileName(self, "Importar legendas", "", "Texto/CSV (*.txt *.csv)")
        if f:
            self.captions.extend(batch_create.load_captions_file(f))
            self._refresh_lists()

    def _clear_captions(self) -> None:
        self.captions.clear()
        self._refresh_lists()

    def _generate_captions_gemini(self) -> None:
        if not self.profile:
            QMessageBox.warning(self, "Perfil", "Selecione um perfil de modelo primeiro.")
            return
        try:
            caps = gemini_helper.generate_captions(self.profile, count=10)
            self.captions.extend(caps)
            self._refresh_lists()
        except Exception as e:
            QMessageBox.warning(self, "Gemini", str(e))

    def _ai_match_batch(self) -> None:
        if not self.profile or not self.images:
            QMessageBox.warning(self, "Dados insuficientes", "Tenha um perfil e ao menos uma imagem.")
            return
        try:
            res = gemini_helper.recommend_batch_matches(self.profile, self.images, self.audios, self.captions)
            combos = res.get("combos") or []
            if combos:
                self.items = []
                for c in combos:
                    ii = int(c.get("image_idx", 0)) % len(self.images)
                    ai = int(c.get("audio_idx", 0)) % max(1, len(self.audios))
                    ci = int(c.get("caption_idx", 0)) % max(1, len(self.captions))
                    cap = self.captions[ci] if self.captions else ""
                    aud = self.audios[ai] if self.audios else ""
                    self.items.append(batch_create.BatchItem(audio=aud, image=self.images[ii], caption=cap))
                self._refresh_queue()
            dicas = "\n• ".join(res.get("dicas") or [])
            if dicas:
                QMessageBox.information(self, "Dicas de Performance (Gemini)", f"• {dicas}")
        except Exception as e:
            QMessageBox.warning(self, "Gemini", str(e))

    def _rebuild_queue(self) -> None:
        self.items = batch_create.pair_batch_items(
            self.audios, self.images, self.captions, mode=self.pair_mode.currentData()
        )
        self._refresh_queue()

    def _refresh_queue(self) -> None:
        self.queue_list.clear()
        for idx, it in enumerate(self.items, 1):
            an = Path(it.audio).name if it.audio else "sem áudio"
            li = QListWidgetItem(f"{idx}. {it.caption[:24] or Path(it.image).name} ({an})")
            try:
                li.setIcon(ui_common.thumb_icon(core.load_photo(it.image), 34, 46))
            except Exception:
                pass
            self.queue_list.addItem(li)
        if self.items:
            self.queue_list.setCurrentRow(0)

    def _select_item(self, row: int) -> None:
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
        for w in (self.txt_edit, self.dur_mode, self.dur_spin, self.kenburns_cb,
                  self.sl_font.s, self.sl_scale.s, self.sl_rot.s,
                  self.sl_hue.s, self.sl_sat.s, self.sl_lig.s, self.sl_con.s):
            w.blockSignals(True)
        self.txt_edit.setPlainText(blk.text if blk else "")
        self.sl_font.s.setValue(int(round((blk.font_scale if blk else 1.0) * 100)))
        self.dur_mode.setCurrentIndex(0 if it.duration_mode == "audio" else 1)
        self.dur_spin.setValue(it.fixed_duration)
        self.kenburns_cb.setChecked(it.kenburns)
        self.sl_scale.s.setValue(int(round(it.photo_adj.scale * 100)))
        self.sl_rot.s.setValue(int(round(it.photo_adj.rotation)))
        self.sl_hue.s.setValue(int(round(it.photo_adj.hue)))
        self.sl_sat.s.setValue(int(round(it.photo_adj.saturation * 100)))
        self.sl_lig.s.setValue(int(round(it.photo_adj.lightness)))
        self.sl_con.s.setValue(int(round(it.photo_adj.contrast * 100)))
        for w in (self.txt_edit, self.dur_mode, self.dur_spin, self.kenburns_cb,
                  self.sl_font.s, self.sl_scale.s, self.sl_rot.s,
                  self.sl_hue.s, self.sl_sat.s, self.sl_lig.s, self.sl_con.s):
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
        it.photo_adj.hue = float(self.sl_hue.s.value())
        it.photo_adj.saturation = self.sl_sat.s.value() / 100.0
        it.photo_adj.lightness = float(self.sl_lig.s.value())
        it.photo_adj.contrast = self.sl_con.s.value() / 100.0
        self._update_preview()

    def _on_export_opts_edited(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        it.duration_mode = self.dur_mode.currentData()
        it.fixed_duration = self.dur_spin.value()
        it.kenburns = self.kenburns_cb.isChecked()

    def _add_text_block(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        blocks = it.ensure_blocks()
        blocks.append(batch_create.TextBlock(text="Novo texto", offset_x=0.0, offset_y=0.18))
        self.preview_lbl.selected_kind = "text"
        self.preview_lbl.selected_block = len(blocks) - 1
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
        try:
            nova = gemini_helper.rewrite_caption(self.txt_edit.toPlainText(), self.profile)
            self.txt_edit.setPlainText(nova)
        except Exception as e:
            QMessageBox.warning(self, "Gemini", str(e))

    def _update_preview(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        bgr = batch_create.preview_batch_item(it, width=540, height=960)
        qimg = ui_common.to_qimage(bgr)
        pix = QPixmap.fromImage(qimg).scaled(
            self.preview_lbl.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        self.preview_lbl.setPixmap(pix)
        full_txt = " ".join(b.text for b in it.ensure_blocks())
        sc, _ = ig_skills.score_hook(full_txt)
        self.hook_lbl.setText(f"Hook Score: {sc}/100")
        vis, rest = ig_skills.feed_fold_preview(full_txt)
        self.fold_lbl.setText(f"Feed (125 chars): {vis}" + (" [... mais]" if rest else ""))

    def _export_all(self) -> None:
        if not self.items:
            return
        out_dir = QFileDialog.getExistingDirectory(self, "Pasta de saída")
        if not out_dir:
            return
        self.btn_export.setEnabled(False)
        self.prog.setMaximum(len(self.items))
        self.prog.setValue(0)
        clean = self.clean_cb.isChecked()

        def run_all() -> int:
            for idx, it in enumerate(self.items, 1):
                dst = Path(out_dir) / f"reel_lote_{idx:03d}.mp4"
                batch_create.render_batch_item(it, dst, clean=clean)
            return len(self.items)

        w = ui_common.Worker(run_all)
        w.signals.done.connect(lambda n: (self.prog.setValue(n), self.btn_export.setEnabled(True),
                                         QMessageBox.information(self, "Concluído", f"{n} vídeos gerados!")))
        w.signals.failed.connect(lambda err: (self.btn_export.setEnabled(True), QMessageBox.warning(self, "Erro", err)))
        self.pool.start(w)
