"""Aba ✂ Separador de Cena: detecta o corte de vídeos de 2 tempos e exporta a 2ª cena em lote."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool, QTimer
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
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
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import anti_copy
import anti_copy_ui
import core
import profiles
import ui_common
import video_tools

RAIZ = Path(__file__).resolve().parent


class SceneSplitterPage(QWidget):
    """Interface dark slate para separar a 2ª cena de vídeos de 2 tempos em lote."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.profile: profiles.ModelProfile | None = None
        self.items: list[video_tools.SceneSplitItem] = []
        self.current_idx: int = -1
        self.pool = QThreadPool.globalInstance()
        self._active_workers: list[ui_common.Worker] = []
        self._cancelled: bool = False
        self._syncing_cut: bool = False
        self._video_reader = ui_common.VideoFrameReader()

        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(45)
        self._preview_timer.timeout.connect(self._render_frames_now)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ---- Top header bar ----
        hdr = QFrame()
        hdr.setFixedHeight(44)
        hdr.setStyleSheet("QFrame { background: #161922; border-bottom: 1px solid #2A2F3D; }")
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(14, 0, 14, 0)
        hl.setSpacing(10)
        t_lbl = QLabel("✂  Separador de Cena — Vídeos de 2 Tempos")
        t_lbl.setStyleSheet("font-size: 10.5pt; font-weight: 700; color: #F1F5F9;")
        self.summary_lbl = QLabel("0 vídeos carregados")
        self.summary_lbl.setStyleSheet("color: #8E94A5; font-size: 8.8pt;")
        hl.addWidget(t_lbl)
        hl.addStretch(1)
        hl.addWidget(self.summary_lbl)
        outer.addWidget(hdr)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setHandleWidth(1)
        split.setChildrenCollapsible(False)
        outer.addWidget(split, 1)

        # ==========================================================
        # COLUNA ESQUERDA: Lista de vídeos
        # ==========================================================
        left = QFrame()
        left.setMinimumWidth(200)
        left.setStyleSheet("QFrame { background: #161922; border: none; }")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(10, 10, 10, 10)
        ll.setSpacing(8)

        row_add = QHBoxLayout()
        b_add = QPushButton("+ Vídeos")
        b_add.clicked.connect(self._add_videos)
        b_dir = QPushButton("📂 Pasta")
        b_dir.clicked.connect(self._add_folder)
        b_clr = QPushButton("Limpar")
        b_clr.clicked.connect(self._clear_list)
        row_add.addWidget(b_add)
        row_add.addWidget(b_dir)
        row_add.addWidget(b_clr)
        ll.addLayout(row_add)

        self.btn_detect_all = QPushButton("🔍 Detectar cortes em lote")
        self.btn_detect_all.clicked.connect(self._detect_all_cuts)
        ll.addWidget(self.btn_detect_all)

        self.video_list = QListWidget()
        self.video_list.currentRowChanged.connect(self._select_item)
        ll.addWidget(self.video_list, 1)

        split.addWidget(left)

        # ==========================================================
        # CENTRO: Prévia antes/depois do corte + slider de ajuste fino
        # ==========================================================
        center = QFrame()
        center.setStyleSheet("QFrame { background: #0B0D12; border: none; }")
        cl = QVBoxLayout(center)
        cl.setContentsMargins(16, 14, 16, 14)
        cl.setSpacing(12)

        previews_row = QHBoxLayout()
        previews_row.setSpacing(12)

        self.lbl_before = self._make_preview_box("1ª Cena (antes do corte)")
        self.lbl_after = self._make_preview_box("2ª Cena — Resultado ao Vivo (exportado)")
        previews_row.addWidget(self.lbl_before[0], 1)
        previews_row.addWidget(self.lbl_after[0], 1)
        cl.addLayout(previews_row, 1)

        self.player_bar = ui_common.RealtimePlayerBar(fps=25)
        self.cb_play_second_only = QCheckBox("Só 2ª cena")
        self.cb_play_second_only.setChecked(True)
        self.cb_play_second_only.setToolTip("Reproduz em loop apenas a 2ª cena a partir do corte (exatamente o trecho exportado)")
        self.cb_play_second_only.toggled.connect(self._sync_player_range)
        self.player_bar.add_right_widget(self.cb_play_second_only)
        self.player_bar.timeChanged.connect(self._on_player_time_changed)
        self.player_bar.set_time_mapper(self._map_playback_time)
        cl.addWidget(self.player_bar)
        anti_copy_ui.get_store().changed.connect(self._on_anticopy_changed)

        # Barra de controle do ponto de corte
        cut_bar = QFrame()
        cut_bar.setStyleSheet("QFrame { background: #161922; border: 1px solid #2A2F3D; border-radius: 10px; }")
        cbl = QVBoxLayout(cut_bar)
        cbl.setContentsMargins(12, 10, 12, 10)
        cbl.setSpacing(8)

        top_cut = QHBoxLayout()
        top_cut.addWidget(QLabel("Ponto de corte (s):"))
        self.cut_spin = QDoubleSpinBox()
        self.cut_spin.setRange(0.0, 600.0)
        self.cut_spin.setSingleStep(0.05)
        self.cut_spin.setDecimals(2)
        self.cut_spin.setSuffix(" s")
        self.cut_spin.valueChanged.connect(self._on_cut_spin_changed)
        top_cut.addWidget(self.cut_spin)

        b_minus = QPushButton("-0.10s")
        b_minus.clicked.connect(lambda: self._nudge_cut(-0.10))
        b_plus = QPushButton("+0.10s")
        b_plus.clicked.connect(lambda: self._nudge_cut(0.10))
        b_redet = QPushButton("🔍 Redetectar")
        b_redet.clicked.connect(self._redetect_current)
        top_cut.addWidget(b_minus)
        top_cut.addWidget(b_plus)
        top_cut.addWidget(b_redet)
        top_cut.addStretch(1)
        self.dur_lbl = QLabel("Duração: —")
        self.dur_lbl.setStyleSheet("color: #93C5FD; font-weight: 600;")
        top_cut.addWidget(self.dur_lbl)
        cbl.addLayout(top_cut)

        self.cut_slider = QSlider(Qt.Orientation.Horizontal)
        self.cut_slider.setRange(0, 1000)
        self.cut_slider.valueChanged.connect(self._on_cut_slider_changed)
        cbl.addWidget(self.cut_slider)

        cl.addWidget(cut_bar)
        split.addWidget(center)

        # ==========================================================
        # DIREITA: Opções de separação, texto editável e exportação
        # ==========================================================
        self._caption_cache: tuple[tuple, object] | None = None
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setMinimumWidth(235)
        right_scroll.setStyleSheet("QScrollArea { background: #161922; border: none; }")
        right = QFrame()
        right.setStyleSheet("QFrame { background: #161922; border: none; }")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(12, 12, 12, 12)
        rl.setSpacing(8)

        sec = QLabel("Opções de Separação")
        sec.setStyleSheet("font-weight: 700; font-size: 9.8pt; color: #F1F5F9;")
        rl.addWidget(sec)

        self.cb_export_first = QCheckBox("Exportar também a 1ª cena (_cena1.mp4)")
        self.cb_export_first.setChecked(False)
        rl.addWidget(self.cb_export_first)

        self.cb_keep_audio = QCheckBox("Manter áudio original")
        self.cb_keep_audio.setChecked(True)
        self.cb_keep_audio.toggled.connect(self._sync_player_range)
        rl.addWidget(self.cb_keep_audio)

        self.cb_clean_meta = QCheckBox("Limpar metadados (EXIF/encoder)")
        self.cb_clean_meta.setChecked(True)
        rl.addWidget(self.cb_clean_meta)

        # ---- Bloco de Texto Identificado & Reescrito ----
        rl.addWidget(QLabel("Texto na tela (identificado e editável):"))
        txt_acts = QHBoxLayout()
        self.btn_detect_text = QPushButton("🔍 Identificar OCR")
        self.btn_detect_text.setToolTip("Lê o texto da cena atual via OCR para reescrever editável na tela (nunca recorta pixels).")
        self.btn_detect_text.clicked.connect(self._detect_current_text)
        self.btn_ai_rewrite = QPushButton("✨ Reescrever IA")
        self.btn_ai_rewrite.setToolTip("Reescreve o texto com IA (sem leetspeak), preservando gancho e emojis.")
        self.btn_ai_rewrite.clicked.connect(self._ai_rewrite_current_caption)
        txt_acts.addWidget(self.btn_detect_text, 1)
        txt_acts.addWidget(self.btn_ai_rewrite, 1)
        rl.addLayout(txt_acts)

        self.cap_edit = QTextEdit()
        self.cap_edit.setMaximumHeight(72)
        self.cap_edit.setPlaceholderText("Clique em 'Identificar OCR' ou digite o texto para reescrever na cena…")
        self.cap_edit.textChanged.connect(self._on_text_edited)
        rl.addWidget(self.cap_edit)

        self.cb_remove_orig_text = QCheckBox("Apagar texto original da cena (delogo)")
        self.cb_remove_orig_text.setChecked(True)
        self.cb_remove_orig_text.toggled.connect(self._on_text_edited)
        rl.addWidget(self.cb_remove_orig_text)

        txt_row1 = QHBoxLayout()
        txt_row1.addWidget(QLabel("Tam:"))
        self.cap_size_spin = QSpinBox()
        self.cap_size_spin.setRange(20, 110)
        self.cap_size_spin.setValue(54)
        self.cap_size_spin.setSuffix(" px")
        self.cap_size_spin.valueChanged.connect(self._on_text_edited)
        txt_row1.addWidget(self.cap_size_spin)
        txt_row1.addWidget(QLabel("Pos Y:"))
        self.cap_posy_spin = QDoubleSpinBox()
        self.cap_posy_spin.setRange(0.05, 0.92)
        self.cap_posy_spin.setSingleStep(0.03)
        self.cap_posy_spin.setDecimals(2)
        self.cap_posy_spin.setValue(0.25)
        self.cap_posy_spin.valueChanged.connect(self._on_text_edited)
        txt_row1.addWidget(self.cap_posy_spin)
        rl.addLayout(txt_row1)

        txt_row2 = QHBoxLayout()
        self.cap_style_combo = QComboBox()
        self.cap_style_combo.addItem("Contorno preto", "outline")
        self.cap_style_combo.addItem("Sombra", "shadow")
        self.cap_style_combo.addItem("Fundo em pílula", "box")
        self.cap_style_combo.currentIndexChanged.connect(self._on_text_edited)
        self.btn_cap_color = QPushButton("Cor")
        self.btn_cap_color.setFixedWidth(68)
        self.btn_cap_color.setStyleSheet(ui_common.color_button_style((255, 255, 255)))
        self.btn_cap_color.clicked.connect(self._pick_caption_color)
        txt_row2.addWidget(self.cap_style_combo, 1)
        txt_row2.addWidget(self.btn_cap_color)
        rl.addLayout(txt_row2)

        rl.addWidget(QLabel("Pasta de saída:"))
        out_row = QHBoxLayout()
        self.out_dir_edit = QLineEdit(str(RAIZ / "edicoes" / "cenas_separadas"))
        b_out = QPushButton("…")
        b_out.setFixedWidth(34)
        b_out.clicked.connect(self._pick_output_dir)
        out_row.addWidget(self.out_dir_edit, 1)
        out_row.addWidget(b_out)
        rl.addLayout(out_row)

        self.anti_copy_ctrl = anti_copy_ui.AntiCopyControl()
        rl.addWidget(self.anti_copy_ctrl)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        rl.addWidget(self.progress)

        self.btn_export = QPushButton("✂  Exportar 2ª cena (lote)")
        self.btn_export.setObjectName("primary")
        self.btn_export.setMinimumHeight(38)
        self.btn_export.clicked.connect(self._export_batch)
        rl.addWidget(self.btn_export)

        self.btn_cancel = QPushButton("Cancelar")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel_export)
        rl.addWidget(self.btn_cancel)

        rl.addWidget(QLabel("Log:"))
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMinimumHeight(88)
        self.log_view.setMaximumBlockCount(200)
        self.log_view.setStyleSheet("font-family: monospace; font-size: 8.3pt; background: #0B0D12;")
        rl.addWidget(self.log_view, 1)

        right_scroll.setWidget(right)
        split.addWidget(right_scroll)
        split.setSizes([230, 500, 270])

    @staticmethod
    def _make_preview_box(title: str) -> tuple[QFrame, QLabel]:
        box = QFrame()
        box.setStyleSheet("QFrame { background: #161922; border: 1px solid #2A2F3D; border-radius: 10px; }")
        bl = QVBoxLayout(box)
        bl.setContentsMargins(8, 8, 8, 8)
        bl.setSpacing(6)
        hdr = QLabel(title)
        hdr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hdr.setStyleSheet("color: #CBD5E1; font-weight: 600; font-size: 8.8pt; border: none;")
        img = QLabel("Selecione um vídeo")
        img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        img.setMinimumSize(140, 220)
        img.setStyleSheet("color: #64748B; background: #0B0D12; border-radius: 8px; border: none;")
        bl.addWidget(hdr)
        bl.addWidget(img, 1)
        return box, img

    def set_profile(self, prof: profiles.ModelProfile | None) -> None:
        self.profile = prof
        if prof is not None:
            self.out_dir_edit.setText(str(prof.folder / "cenas_separadas"))
        else:
            self.out_dir_edit.setText(str(RAIZ / "edicoes" / "cenas_separadas"))

    def _log(self, msg: str) -> None:
        ui_common.append_timestamped_log(self.log_view, msg)

    def _run_async(self, fn, on_done, on_error=None, on_progress=None) -> None:
        ui_common.run_async_worker(
            self.pool,
            self._active_workers,
            fn,
            on_done=on_done,
            on_error=on_error or (lambda err: self._log(f"Erro: {err}")),
            on_progress=on_progress,
        )

    def _add_videos(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "Selecionar vídeos de 2 tempos", "", "Vídeos (*.mp4 *.mov *.m4v *.webm *.mkv)"
        )
        if files:
            existing = {it.video_path for it in self.items}
            added = 0
            for f in files:
                if f not in existing:
                    self.items.append(video_tools.SceneSplitItem(video_path=f))
                    existing.add(f)
                    added += 1
            self._refresh_list()
            self._log(f"{added} vídeo(s) adicionados.")

    def _add_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Selecionar pasta com vídeos")
        if not folder:
            return
        files = video_tools.list_videos_in_dir(folder)
        existing = {it.video_path for it in self.items}
        added = 0
        for f in files:
            if f not in existing:
                self.items.append(video_tools.SceneSplitItem(video_path=f))
                existing.add(f)
                added += 1
        self._refresh_list()
        self._log(f"{added} vídeo(s) encontrados em {Path(folder).name}.")

    def _clear_list(self) -> None:
        self.player_bar.stop(reset=True)
        self._video_reader.close()
        self.items.clear()
        self.current_idx = -1
        self._refresh_list()
        self.lbl_before[1].setText("Selecione um vídeo")
        self.lbl_before[1].setPixmap(QPixmap())
        self.lbl_after[1].setText("Selecione um vídeo")
        self.lbl_after[1].setPixmap(QPixmap())

    def _refresh_list(self) -> None:
        cur = self.video_list.currentRow()
        self.video_list.blockSignals(True)
        self.video_list.clear()
        for idx, it in enumerate(self.items, 1):
            cut_txt = f"{it.cut:.2f}s" if it.cut > 0 else "auto"
            dur_txt = f"/{it.duration:.1f}s" if it.duration > 0 else ""
            li = QListWidgetItem(f"{idx}. {Path(it.video_path).name}\n   Corte: {cut_txt}{dur_txt}  •  {it.status}")
            self.video_list.addItem(li)
        self.video_list.blockSignals(False)
        self.summary_lbl.setText(f"{len(self.items)} vídeo(s) na fila")
        if 0 <= cur < len(self.items):
            self.video_list.setCurrentRow(cur)
        elif self.items:
            self.video_list.setCurrentRow(0)

    def _select_item(self, row: int) -> None:
        self.player_bar.stop(reset=True)
        self.current_idx = row
        if not (0 <= row < len(self.items)):
            return
        it = self.items[row]
        if it.duration <= 0 or it.cut <= 0:
            self._detect_single(row)
        else:
            self._sync_cut_controls(it)
            self._sync_player_range(reset=True)
            self._preview_timer.start()

    def _sync_player_range(self, _checked: bool = False, *, reset: bool = False) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        dur = max(0.5, float(it.duration or self._video_reader.duration(it.video_path) or 10.0))
        if self.cb_play_second_only.isChecked():
            st = max(0.0, min(float(it.cut), max(0.0, dur - 0.15)))
            self.player_bar.set_range(st, dur, reset_to_start=reset)
        else:
            self.player_bar.set_range(0.0, dur, reset_to_start=reset)
        self.player_bar.set_audio_source(
            it.video_path,
            offset_s=0.0,
            enabled=self.cb_keep_audio.isChecked(),
        )
        if not self.player_bar.is_playing:
            self._render_live_after(self.player_bar.current_time)

    def _map_playback_time(self, t: float) -> float:
        if not (0 <= self.current_idx < len(self.items)):
            return t
        ac_cfg = self.anti_copy_ctrl.get_config()
        if not ac_cfg.enabled:
            return t
        it = self.items[self.current_idx]
        dur = max(0.5, float(it.duration or 5.0))
        base = float(it.cut) if self.cb_play_second_only.isChecked() else 0.0
        rel_dur = max(0.5, dur - base)
        plan = anti_copy.get_preview_engine().get_preview_plan(
            ac_cfg,
            duration=rel_dur,
            has_audio=self.cb_keep_audio.isChecked(),
            has_sensitive_text=False,
        )
        rel_t = max(0.0, t - base)
        mapped_rel = anti_copy.get_preview_engine().next_time_skipping_cuts(plan, rel_t)
        return base + mapped_rel

    def _on_anticopy_changed(self, _cfg=None) -> None:
        if 0 <= self.current_idx < len(self.items):
            self._render_live_after(self.player_bar.current_time)

    def _on_player_time_changed(self, t: float) -> None:
        self._render_live_after(t)

    def pause_playback(self) -> None:
        self.player_bar.pause()

    def shutdown(self) -> None:
        self.player_bar.shutdown()
        if self._preview_timer.isActive():
            self._preview_timer.stop()
        self._video_reader.close()
        try:
            anti_copy_ui.get_store().changed.disconnect(self._on_anticopy_changed)
        except Exception:
            pass

    def _sync_cut_controls(self, it: video_tools.SceneSplitItem) -> None:
        self._syncing_cut = True
        try:
            dur = max(0.5, float(it.duration or 10.0))
            self.cut_spin.setRange(0.0, dur)
            self.cut_spin.setValue(max(0.0, min(it.cut, dur)))
            self.cut_slider.setRange(0, int(round(dur * 100)))
            self.cut_slider.setValue(int(round(max(0.0, min(it.cut, dur)) * 100)))
            self.dur_lbl.setText(f"Duração: {dur:.2f}s (2ª cena: {max(0.0, dur - it.cut):.2f}s)")
            self.cap_edit.setPlainText(it.caption)
            self.cb_remove_orig_text.setChecked(bool(it.remove_original_text))
            self.cap_size_spin.setValue(max(20, min(110, int(it.caption_font_size))))
            self.cap_posy_spin.setValue(max(0.05, min(0.92, float(it.caption_pos_y))))
            self.cap_style_combo.setCurrentIndex(max(0, self.cap_style_combo.findData(it.caption_style or "outline")))
            self.btn_cap_color.setStyleSheet(ui_common.color_button_style(tuple(it.caption_color)[:3]))
        finally:
            self._syncing_cut = False

    def _on_text_edited(self) -> None:
        if self._syncing_cut or not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        it.caption = self.cap_edit.toPlainText()
        it.remove_original_text = self.cb_remove_orig_text.isChecked()
        it.caption_font_size = int(self.cap_size_spin.value())
        it.caption_pos_y = float(self.cap_posy_spin.value())
        it.caption_style = self.cap_style_combo.currentData() or "outline"
        self._preview_timer.start()

    def _pick_caption_color(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        c = QColorDialog.getColor(QColor(*it.caption_color), self, "Cor do texto")
        if c.isValid():
            rgb = (c.red(), c.green(), c.blue())
            it.caption_color = rgb
            self.btn_cap_color.setStyleSheet(ui_common.color_button_style(rgb))
            self._preview_timer.start()

    def _detect_current_text(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        row = self.current_idx
        it = self.items[row]
        t_sample = max(0.0, float(self.player_bar.current_time))
        self.btn_detect_text.setEnabled(False)
        self.btn_detect_text.setText("⏳ Lendo OCR…")

        def _work():
            return video_tools.detect_video_text(it.video_path, sample_time=t_sample)

        def _done(res: dict) -> None:
            self.btn_detect_text.setEnabled(True)
            self.btn_detect_text.setText("🔍 Identificar OCR")
            txt = str(res.get("text", "") or "").strip()
            boxes = list(res.get("boxes", []) or [])
            it.detected_text_boxes = boxes
            it.ref_width = int(res.get("width", it.ref_width) or it.ref_width)
            it.ref_height = int(res.get("height", it.ref_height) or it.ref_height)
            if txt:
                it.caption = txt
                it.caption_pos_y = float(res.get("pos_y", it.caption_pos_y))
                it.caption_font_size = int(res.get("font_size", it.caption_font_size))
                col = res.get("color")
                if col and len(col) >= 3:
                    it.caption_color = (int(col[0]), int(col[1]), int(col[2]))
                self._log(f"OCR identificou texto ({len(boxes)} caixa(s)): {txt[:60]}")
            else:
                self._log("Nenhum texto encontrado no quadro atual — ajuste o player ou digite manualmente.")
            if self.current_idx == row:
                self._sync_cut_controls(it)
                self._preview_timer.start()

        def _err(err: str) -> None:
            self.btn_detect_text.setEnabled(True)
            self.btn_detect_text.setText("🔍 Identificar OCR")
            self._log(f"Falha no OCR: {err}")

        self._run_async(_work, _done, _err)

    def _ai_rewrite_current_caption(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        row = self.current_idx
        it = self.items[row]
        txt = (self.cap_edit.toPlainText() or "").strip()
        if not txt:
            self._log("Digite ou identifique um texto com OCR antes de reescrever com IA.")
            return
        import gemini_helper

        self.btn_ai_rewrite.setEnabled(False)
        self.btn_ai_rewrite.setText("⏳ Reescrevendo…")

        def _work() -> str:
            return gemini_helper.rewrite_caption(txt, self.profile)

        def _done(new_txt: str) -> None:
            self.btn_ai_rewrite.setEnabled(True)
            self.btn_ai_rewrite.setText("✨ Reescrever IA")
            if new_txt and new_txt.strip():
                it.caption = new_txt.strip()
                if self.current_idx == row:
                    self._sync_cut_controls(it)
                    self._preview_timer.start()
                self._log("Texto reescrito com IA (editável).")

        def _err(err: str) -> None:
            self.btn_ai_rewrite.setEnabled(True)
            self.btn_ai_rewrite.setText("✨ Reescrever IA")
            self._log(f"Erro na reescrita IA: {err}")

        self._run_async(_work, _done, _err)

    def _get_caption_layer(self, it: video_tools.SceneSplitItem, w: int, h: int):
        cap = (it.caption or "").strip()
        if not cap:
            return None
        scale_f = float(w) / max(360.0, float(it.ref_width or w))
        scaled_sz = max(16, int(round(int(it.caption_font_size) * scale_f)))
        col = tuple(it.caption_color)[:3]
        key = (w, h, cap, scaled_sz, round(float(it.caption_pos_y), 3), str(it.caption_style), col)
        if self._caption_cache is not None and self._caption_cache[0] == key:
            return self._caption_cache[1]
        ts = core.TextSettings(
            mode="write",
            text=cap,
            font_size=scaled_sz,
            pos_y=float(it.caption_pos_y),
            style=str(it.caption_style or "outline"),
            color=col,
        )
        layer = core.render_text_layer(w, h, ts)
        self._caption_cache = (key, layer)
        return layer

    @staticmethod
    def _blur_boxes_preview(bgr, boxes: list[tuple[int, int, int, int]], ref_w: int, ref_h: int):
        if bgr is None or not boxes:
            return bgr
        import cv2

        h, w = bgr.shape[:2]
        sx = float(w) / max(1.0, float(ref_w or w))
        sy = float(h) / max(1.0, float(ref_h or h))
        out = bgr.copy()
        for box in boxes:
            if len(box) < 4:
                continue
            x0 = max(0, int(round(box[0] * sx)) - 2)
            y0 = max(0, int(round(box[1] * sy)) - 2)
            x1 = min(w, int(round(box[2] * sx)) + 2)
            y1 = min(h, int(round(box[3] * sy)) + 2)
            if x1 - x0 < 6 or y1 - y0 < 6:
                continue
            roi = out[y0:y1, x0:x1]
            out[y0:y1, x0:x1] = cv2.GaussianBlur(roi, (21, 21), 0)
        return out

    def _detect_single(self, row: int) -> None:
        if not (0 <= row < len(self.items)):
            return
        it = self.items[row]
        vpath = it.video_path

        def _work():
            return video_tools.detect_scene_cut(vpath)

        def _done(res) -> None:
            cut, info = res
            it.cut = float(cut)
            it.duration = float(getattr(info, "duration", 0.0) or 0.0)
            self._refresh_list()
            if self.current_idx == row:
                self._sync_cut_controls(it)
                self._sync_player_range(reset=True)
                self._preview_timer.start()

        self._run_async(_work, _done, lambda err: self._log(f"Falha ao detectar corte de {Path(vpath).name}: {err}"))

    def _redetect_current(self) -> None:
        if 0 <= self.current_idx < len(self.items):
            self._detect_single(self.current_idx)

    def _detect_all_cuts(self) -> None:
        if not self.items:
            return
        self.btn_detect_all.setEnabled(False)
        items_snapshot = list(self.items)

        def _work():
            ok = 0
            for it in items_snapshot:
                try:
                    cut, info = video_tools.detect_scene_cut(it.video_path)
                    it.cut = float(cut)
                    it.duration = float(getattr(info, "duration", 0.0) or 0.0)
                    ok += 1
                except Exception as exc:
                    it.error = str(exc)
                    it.status = "Erro"
            return ok

        def _done(ok: int) -> None:
            self.btn_detect_all.setEnabled(True)
            self._refresh_list()
            if 0 <= self.current_idx < len(self.items):
                self._sync_cut_controls(self.items[self.current_idx])
                self._sync_player_range(reset=True)
                self._preview_timer.start()
            self._log(f"✓ Cortes detectados em {ok}/{len(items_snapshot)} vídeos.")

        def _fail(err: str) -> None:
            self.btn_detect_all.setEnabled(True)
            self._log(f"Erro na detecção em lote: {err}")

        self._run_async(_work, _done, _fail)

    def _on_cut_spin_changed(self, val: float) -> None:
        if self._syncing_cut or not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        it.cut = float(val)
        self._syncing_cut = True
        self.cut_slider.setValue(int(round(val * 100)))
        self.dur_lbl.setText(f"Duração: {it.duration:.2f}s (2ª cena: {max(0.0, it.duration - it.cut):.2f}s)")
        self._syncing_cut = False
        self._sync_player_range(reset=False)
        self._preview_timer.start()

    def _on_cut_slider_changed(self, val: int) -> None:
        if self._syncing_cut or not (0 <= self.current_idx < len(self.items)):
            return
        sec = val / 100.0
        it = self.items[self.current_idx]
        it.cut = sec
        self._syncing_cut = True
        self.cut_spin.setValue(sec)
        self.dur_lbl.setText(f"Duração: {it.duration:.2f}s (2ª cena: {max(0.0, it.duration - it.cut):.2f}s)")
        self._syncing_cut = False
        self._sync_player_range(reset=False)
        self._preview_timer.start()

    def _nudge_cut(self, delta: float) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        new_val = max(0.0, min(max(0.5, it.duration or 60.0), it.cut + delta))
        self.cut_spin.setValue(new_val)

    def _set_box_bgr(self, lbl: QLabel, bgr, empty_msg: str) -> None:
        if bgr is None:
            lbl.setPixmap(QPixmap())
            lbl.setText(empty_msg)
            return
        mode = (
            Qt.TransformationMode.FastTransformation
            if self.player_bar.is_playing
            else Qt.TransformationMode.SmoothTransformation
        )
        pix = QPixmap.fromImage(ui_common.to_qimage(bgr)).scaled(
            lbl.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            mode,
        )
        lbl.setPixmap(pix)

    def _render_live_after(self, t: float) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        bgr = self._video_reader.read_at(it.video_path, t)
        if bgr is not None:
            if it.remove_original_text and it.detected_text_boxes:
                bgr = self._blur_boxes_preview(bgr, it.detected_text_boxes, it.ref_width, it.ref_height)
            cap = (it.caption or "").strip()
            if cap:
                bh, bw = bgr.shape[:2]
                layer = self._get_caption_layer(it, bw, bh)
                if layer is not None:
                    bgr = core.apply_layer(bgr, layer)
            ac_cfg = self.anti_copy_ctrl.get_config()
            if ac_cfg.enabled:
                dur = max(0.5, float(it.duration or 5.0))
                base = float(it.cut) if self.cb_play_second_only.isChecked() else 0.0
                rel_dur = max(0.5, dur - base)
                bgr = anti_copy.get_preview_engine().apply_preview_frame(
                    bgr,
                    ac_cfg,
                    duration=rel_dur,
                    current_t=max(0.0, float(t) - base),
                    frame_idx=self.player_bar.frame_index,
                    has_sensitive_text=bool(cap),
                )
        self._set_box_bgr(self.lbl_after[1], bgr, f"Frame indisponível ({t:.2f}s)")

    def _render_frames_now(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        t_before = max(0.0, it.cut - 0.12)
        bgr_before = core.read_frame(it.video_path, t_before)
        self._set_box_bgr(self.lbl_before[1], bgr_before, f"Frame indisponível ({t_before:.2f}s)")
        t_after = self.player_bar.current_time
        if t_after < it.cut and self.cb_play_second_only.isChecked():
            t_after = min(max(0.0, (it.duration or it.cut + 1.0) - 0.05), it.cut + 0.12)
        self._render_live_after(t_after)

    def _pick_output_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Pasta de saída", self.out_dir_edit.text())
        if d:
            self.out_dir_edit.setText(d)

    def _cancel_export(self) -> None:
        self._cancelled = True
        self._log("Cancelamento solicitado…")

    def _export_batch(self) -> None:
        if not self.items:
            QMessageBox.information(self, "Lista vazia", "Adicione vídeos antes de separar as cenas.")
            return
        self.pause_playback()
        out_dir = self.out_dir_edit.text().strip() or str(RAIZ / "edicoes" / "cenas_separadas")
        export_first = self.cb_export_first.isChecked()
        keep_audio = self.cb_keep_audio.isChecked()
        clean = self.cb_clean_meta.isChecked()
        ac_cfg = self.anti_copy_ctrl.get_config()

        self._cancelled = False
        self.btn_export.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.progress.setValue(0)
        ac_tag = " + Anti-Cópia ON" if ac_cfg.enabled else ""
        self._log(f"Iniciando separação de {len(self.items)} vídeo(s){ac_tag} → {out_dir}")

        w = ui_common.Worker(
            video_tools.split_scenes_batch,
            self.items,
            out_dir,
            export_first=export_first,
            keep_audio=keep_audio,
            clean=clean,
            anti_copy_cfg=ac_cfg,
            cancel_cb=lambda: self._cancelled,
        )
        w.kwargs["progress_cb"] = w.signals.progress.emit
        self._active_workers.append(w)

        def _cleanup() -> None:
            if w in self._active_workers:
                self._active_workers.remove(w)
            self.btn_export.setEnabled(True)
            self.btn_cancel.setEnabled(False)

        def _done(res: dict) -> None:
            _cleanup()
            self.progress.setValue(100)
            self._refresh_list()
            self._log(f"✓ Concluído: {res['ok']} ok, {res['failed']} falha(s). Pasta: {out_dir}")
            outs = [p for p in (res.get("outputs") or []) if p and Path(p).is_file()]
            if outs:
                import app_bus

                app_bus.get_bus().emit_media_attached(
                    outs,
                    kind="video",
                    source="separador_cena",
                    target_tools=["trocar_video", "postador"],
                    profile_id=self.profile.id if self.profile else "",
                )

        def _fail(err: str) -> None:
            _cleanup()
            self._log(f"✗ Erro na exportação: {err}")
            QMessageBox.warning(self, "Erro", err)

        w.signals.progress.connect(lambda p: self.progress.setValue(int(p * 100)))
        w.signals.done.connect(_done)
        w.signals.failed.connect(_fail)
        self.pool.start(w)
