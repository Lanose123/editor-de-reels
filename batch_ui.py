"""Aba 🎬 Criar em lote: importação em massa, Gemini, edição 1 por 1 (HSL/Transformação/Texto/Duração)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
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
    """Prévia 9:16 interativa: clique para selecionar texto ou imagem, arraste para mover e use os cantos para redimensionar."""

    def __init__(self, on_transform, on_select, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._on_transform = on_transform
        self._on_select = on_select
        self.selected: str | None = "text"
        self._mode: str | None = None
        self._last_pos = None
        self.setMouseTracking(True)

    def _text_rect_px(self):
        from PySide6.QtCore import QRectF
        w, h = max(1, self.width()), max(1, self.height())
        rw, rh = w * 0.72, h * 0.18
        cx, cy = w * 0.5, h * 0.42
        return QRectF(cx - rw / 2, cy - rh / 2, rw, rh)

    def _photo_rect_px(self):
        from PySide6.QtCore import QRectF
        return QRectF(8, 8, max(1, self.width() - 16), max(1, self.height() - 16))

    def _near_corner(self, pos, rect) -> bool:
        for pt in (rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight()):
            if (pos - pt).manhattanLength() <= 16:
                return True
        return False

    def mousePressEvent(self, ev) -> None:
        if ev.button() != Qt.MouseButton.LeftButton:
            return
        pos = ev.position()
        self._last_pos = pos
        t_rect = self._text_rect_px()
        p_rect = self._photo_rect_px()
        if self.selected == "text" and self._near_corner(pos, t_rect):
            self._mode = "resize"
        elif t_rect.contains(pos):
            self.selected = "text"
            self._mode = "move"
            self._on_select("text")
        elif self.selected == "photo" and self._near_corner(pos, p_rect):
            self._mode = "resize"
        else:
            self.selected = "photo"
            self._mode = "move"
            self._on_select("photo")
        self.update()

    def mouseMoveEvent(self, ev) -> None:
        if self._last_pos is not None and (ev.buttons() & Qt.MouseButton.LeftButton) and self.selected:
            cur = ev.position()
            w, h = max(1, self.width()), max(1, self.height())
            dx = (cur.x() - self._last_pos.x()) / w
            dy = (cur.y() - self._last_pos.y()) / h
            self._last_pos = cur
            self._on_transform(self.selected, self._mode or "move", dx, dy)

    def mouseReleaseEvent(self, ev) -> None:
        self._last_pos = None
        self._mode = None

    def paintEvent(self, ev) -> None:
        super().paintEvent(ev)
        if not self.selected or self.pixmap() is None or self.pixmap().isNull():
            return
        from PySide6.QtGui import QColor, QPainter, QPen
        p = QPainter(self)
        rect = self._text_rect_px() if self.selected == "text" else self._photo_rect_px()
        pen = QPen(QColor("#3D6BFF"), 2, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.drawRect(rect)
        p.setBrush(QColor("#FFFFFF"))
        p.setPen(QPen(QColor("#3D6BFF"), 1.5))
        for pt in (rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight()):
            p.drawRect(pt.x() - 4, pt.y() - 4, 8, 8)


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
        self._cancel = False

        root = QHBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        split = QSplitter(Qt.Orientation.Horizontal)

        # ---- Coluna Esquerda: Importação e Fila 1 por 1 ----
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setSpacing(8)

        c_aud, al = ui_common.card("Áudios")
        self.aud_list = QListWidget()
        self.aud_list.setMaximumHeight(95)
        ab = QHBoxLayout()
        b_add_a = QPushButton("+ Áudios")
        b_add_a.clicked.connect(self._add_audios)
        b_clr_a = QPushButton("Limpar")
        b_clr_a.clicked.connect(self._clear_audios)
        ab.addWidget(b_add_a)
        ab.addWidget(b_clr_a)
        al.addWidget(self.aud_list)
        al.addLayout(ab)
        ll.addWidget(c_aud)

        c_img, il = ui_common.card("Imagens")
        self.img_list = QListWidget()
        self.img_list.setMaximumHeight(95)
        ib = QHBoxLayout()
        b_add_i = QPushButton("+ Imagens")
        b_add_i.clicked.connect(self._add_images)
        b_clr_i = QPushButton("Limpar")
        b_clr_i.clicked.connect(self._clear_images)
        ib.addWidget(b_add_i)
        ib.addWidget(b_clr_i)
        il.addWidget(self.img_list)
        il.addLayout(ib)
        ll.addWidget(c_img)

        c_cap, cl = ui_common.card("Legendas em Massa")
        self.cap_list = QListWidget()
        self.cap_list.setMaximumHeight(95)
        cb1 = QHBoxLayout()
        b_imp_c = QPushButton("Importar .txt/.csv")
        b_imp_c.clicked.connect(self._import_captions)
        b_gem_c = QPushButton("✨ Gerar (Gemini)")
        b_gem_c.setObjectName("primary")
        b_gem_c.clicked.connect(self._generate_captions_gemini)
        b_clr_c = QPushButton("Limpar")
        b_clr_c.clicked.connect(self._clear_captions)
        cb1.addWidget(b_imp_c)
        cb1.addWidget(b_gem_c)
        cb1.addWidget(b_clr_c)
        cl.addWidget(self.cap_list)
        cl.addLayout(cb1)
        ll.addWidget(c_cap)

        pair_row = QHBoxLayout()
        self.pair_mode = QComboBox()
        self.pair_mode.addItem("Em ordem", "ordem")
        self.pair_mode.addItem("Aleatório", "aleatorio")
        self.pair_mode.addItem("Todas combinações", "combinacoes")
        b_build = QPushButton("Montar fila")
        b_build.clicked.connect(self._rebuild_queue)
        b_ai_match = QPushButton("🧠 Combinar (Gemini)")
        b_ai_match.clicked.connect(self._ai_match_batch)
        pair_row.addWidget(self.pair_mode)
        pair_row.addWidget(b_build)
        pair_row.addWidget(b_ai_match)
        ll.addLayout(pair_row)

        c_q, ql = ui_common.card("Vídeos do Lote (clique para editar 1 por 1)")
        self.queue_list = QListWidget()
        self.queue_list.currentRowChanged.connect(self._select_item)
        ql.addWidget(self.queue_list, 1)
        ll.addWidget(c_q, 1)
        split.addWidget(left)

        # ---- Centro: Prévia 9:16 ----
        center = QWidget()
        cl_mid = QVBoxLayout(center)
        drag_row = QHBoxLayout()
        self.sel_lbl = QLabel("Selecionado: Texto (clique no preview para alternar)")
        self.sel_lbl.setStyleSheet("color: #9A9CA4; font-size: 11px;")
        b_center = QPushButton("Centralizar")
        b_center.clicked.connect(self._center_selected)
        drag_row.addWidget(self.sel_lbl, 1)
        drag_row.addWidget(b_center)
        cl_mid.addLayout(drag_row)

        self.preview_lbl = DragPreviewLabel(self._on_preview_transform, self._on_preview_select)
        self.preview_lbl.setText("Monte a fila para visualizar")
        self.preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_lbl.setMinimumSize(320, 568)
        self.preview_lbl.setStyleSheet("background: #141517; border: 1px solid #3D3F45; border-radius: 10px;")
        cl_mid.addWidget(self.preview_lbl, 1)
        self.hook_lbl = QLabel("Hook Score: —")
        self.fold_lbl = QLabel("")
        self.fold_lbl.setWordWrap(True)
        self.fold_lbl.setStyleSheet("color: #9A9CA4; font-size: 11px;")
        cl_mid.addWidget(self.hook_lbl)
        cl_mid.addWidget(self.fold_lbl)
        split.addWidget(center)

        # ---- Direita: Edição 1 por 1 (Duração, Foto HSL/Transform, Texto, Exportar) ----
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setSpacing(8)

        c_dur, dl = ui_common.card("Duração deste vídeo")
        self.dur_mode = QComboBox()
        self.dur_mode.addItem("Igual ao áudio", "audio")
        self.dur_mode.addItem("Duração fixa (s)", "fixed")
        self.dur_mode.currentIndexChanged.connect(self._on_item_edited)
        self.dur_spin = QDoubleSpinBox()
        self.dur_spin.setRange(0.5, 180.0)
        self.dur_spin.setValue(5.0)
        self.dur_spin.valueChanged.connect(self._on_item_edited)
        self.kenburns_cb = QCheckBox("Zoom suave (Ken Burns)")
        self.kenburns_cb.toggled.connect(self._on_item_edited)
        dl.addWidget(self.dur_mode)
        dl.addWidget(self.dur_spin)
        dl.addWidget(self.kenburns_cb)
        rl.addWidget(c_dur)

        c_txt, tl = ui_common.card("Editor de Texto (vídeo selecionado)")
        self.txt_edit = QTextEdit()
        self.txt_edit.setMaximumHeight(75)
        self.txt_edit.textChanged.connect(self._on_item_edited)
        b_rew = QPushButton("✨ Melhorar com Gemini")
        b_rew.clicked.connect(self._rewrite_current_caption)
        self.sl_font = ui_common.SliderRow("Tamanho (%)", 50, 150, 100)
        self.sl_font.s.valueChanged.connect(self._on_item_edited)
        tl.addWidget(self.txt_edit)
        tl.addWidget(b_rew)
        tl.addWidget(self.sl_font)
        rl.addWidget(c_txt)

        c_pho, pl = ui_common.card("Editor de Foto (Transformação + HSL)")
        self.sl_scale = ui_common.SliderRow("Escala (%)", 20, 250, 100)
        self.sl_rot = ui_common.SliderRow("Rotação (°)", -180, 180, 0)
        self.sl_hue = ui_common.SliderRow("Matiz (H)", -180, 180, 0)
        self.sl_sat = ui_common.SliderRow("Saturação (%)", 0, 200, 100)
        self.sl_lig = ui_common.SliderRow("Luminosidade", -100, 100, 0)
        self.sl_con = ui_common.SliderRow("Contraste (%)", 50, 200, 100)
        for s in (self.sl_scale, self.sl_rot, self.sl_hue, self.sl_sat, self.sl_lig, self.sl_con):
            s.s.valueChanged.connect(self._on_item_edited)
            pl.addWidget(s)
        b_rst_p = QPushButton("Resetar foto")
        b_rst_p.clicked.connect(self._reset_photo_adj)
        pl.addWidget(b_rst_p)
        rl.addWidget(c_pho)

        b_apply_all = QPushButton("Aplicar estilo/ajustes a todos")
        b_apply_all.clicked.connect(self._apply_to_all)
        rl.addWidget(b_apply_all)

        c_exp, el = ui_common.card("Exportação em Lote")
        self.clean_cb = QCheckBox("Limpar metadados")
        self.clean_cb.setChecked(True)
        self.prog = QProgressBar()
        self.btn_export = QPushButton("Gerar todos os vídeos")
        self.btn_export.setObjectName("primary")
        self.btn_export.clicked.connect(self._export_all)
        el.addWidget(self.clean_cb)
        el.addWidget(self.prog)
        el.addWidget(self.btn_export)
        rl.addWidget(c_exp)
        rl.addStretch(1)

        right_scroll.setWidget(right)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        right_scroll.setMinimumWidth(340)
        split.addWidget(right_scroll)
        split.setSizes([320, 420, 360])
        root.addWidget(split)

        for lw in (self.aud_list, self.img_list, self.cap_list, self.queue_list):
            lw.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            lw.setWordWrap(True)
            lw.setStyleSheet(
                "QListWidget { background: #141517; border: 1px solid #2E3036; border-radius: 6px; padding: 4px; }"
                "QListWidget::item { padding: 5px 8px; border-radius: 4px; color: #ECECEE; }"
                "QListWidget::item:selected { background: rgba(61, 107, 255, 0.25); border-left: 3px solid #3D6BFF; color: #FFFFFF; }"
            )
        self._refresh_lists()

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
        from PySide6.QtCore import QSize
        from PySide6.QtWidgets import QListWidgetItem
        self.img_list.setIconSize(QSize(36, 48))
        for i in self.images:
            it = QListWidgetItem(Path(i).name)
            try:
                bgr = core.load_photo(i)
                it.setIcon(ui_common.thumb_icon(bgr, 36, 48))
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
                    self.items.append(batch_create.BatchItem(
                        audio=aud, image=self.images[ii], caption=cap,
                        text=core.TextSettings(mode="write", phrase=cap),
                    ))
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
            im = Path(it.image).name if it.image else "sem imagem"
            self.queue_list.addItem(f"{idx}. {im} | {an} | {it.caption[:28]}")
        if self.items:
            self.queue_list.setCurrentRow(0)

    def _select_item(self, row: int) -> None:
        self.current_idx = row
        if not (0 <= row < len(self.items)):
            return
        it = self.items[row]
        for w in (self.txt_edit, self.dur_mode, self.dur_spin, self.kenburns_cb,
                  self.sl_font.s, self.sl_scale.s, self.sl_rot.s,
                  self.sl_hue.s, self.sl_sat.s, self.sl_lig.s, self.sl_con.s):
            w.blockSignals(True)
        self.txt_edit.setPlainText(it.caption)
        self.dur_mode.setCurrentIndex(0 if it.duration_mode == "audio" else 1)
        self.dur_spin.setValue(it.fixed_duration)
        self.kenburns_cb.setChecked(it.kenburns)
        self.sl_font.s.setValue(int(round(it.text.font_scale * 100)))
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
        self._update_preview()

    def _on_item_edited(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        it.caption = self.txt_edit.toPlainText()
        it.duration_mode = self.dur_mode.currentData()
        it.fixed_duration = self.dur_spin.value()
        it.kenburns = self.kenburns_cb.isChecked()
        it.text.font_scale = self.sl_font.s.value() / 100.0
        it.photo_adj.scale = self.sl_scale.s.value() / 100.0
        it.photo_adj.rotation = float(self.sl_rot.s.value())
        it.photo_adj.hue = float(self.sl_hue.s.value())
        it.photo_adj.saturation = self.sl_sat.s.value() / 100.0
        it.photo_adj.lightness = float(self.sl_lig.s.value())
        it.photo_adj.contrast = self.sl_con.s.value() / 100.0
        self._update_preview()

    def _on_preview_select(self, target: str) -> None:
        self.sel_lbl.setText(f"Selecionado: {'Texto' if target == 'text' else 'Foto'} (arraste para mover, cantos para tamanho)")

    def _on_preview_transform(self, target: str, mode: str, dx: float, dy: float) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        if mode == "resize":
            delta = (dx + dy) * 1.5
            if target == "photo":
                it.photo_adj.scale = max(0.2, min(2.5, it.photo_adj.scale + delta))
                self.sl_scale.s.blockSignals(True)
                self.sl_scale.s.setValue(int(round(it.photo_adj.scale * 100)))
                self.sl_scale.s.blockSignals(False)
            else:
                it.text.font_scale = max(0.5, min(2.0, it.text.font_scale + delta))
                self.sl_font.s.blockSignals(True)
                self.sl_font.s.setValue(int(round(it.text.font_scale * 100)))
                self.sl_font.s.blockSignals(False)
        else:
            if target == "photo":
                it.photo_adj.offset_x = max(-1.0, min(1.0, it.photo_adj.offset_x + dx))
                it.photo_adj.offset_y = max(-1.0, min(1.0, it.photo_adj.offset_y + dy))
            else:
                it.text_offset_x = max(-0.5, min(0.5, it.text_offset_x + dx))
                it.text_offset_y = max(-0.5, min(0.5, it.text_offset_y + dy))
        self._update_preview()

    def _center_selected(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        if self.preview_lbl.selected == "photo":
            it.photo_adj.offset_x = 0.0
            it.photo_adj.offset_y = 0.0
        else:
            it.text_offset_x = 0.0
            it.text_offset_y = 0.0
        self._update_preview()

    def _apply_to_all(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        src = self.items[self.current_idx]
        from dataclasses import replace
        for it in self.items:
            if it is src:
                continue
            it.duration_mode = src.duration_mode
            it.fixed_duration = src.fixed_duration
            it.kenburns = src.kenburns
            it.text.font_scale = src.text.font_scale
            it.text_offset_x = src.text_offset_x
            it.text_offset_y = src.text_offset_y
            it.photo_adj = replace(src.photo_adj)
        QMessageBox.information(self, "Aplicado", f"Ajustes aplicados a todos os {len(self.items)} vídeos da fila.")

    def _reset_photo_adj(self) -> None:
        if 0 <= self.current_idx < len(self.items):
            self.items[self.current_idx].photo_adj = photo_editor.PhotoAdjustments()
            self._select_item(self.current_idx)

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
        sc, tips = ig_skills.score_hook(it.caption)
        self.hook_lbl.setText(f"Hook Score: {sc}/100" + (f" — {tips[0]}" if tips else ""))
        vis, rest = ig_skills.feed_fold_preview(it.caption)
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
