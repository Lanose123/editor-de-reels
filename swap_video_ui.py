"""Aba 🎞 Trocar Vídeo: substitui a 1ª ou 2ª cena de Reels de referência por vídeos da modelo em lote."""
from __future__ import annotations

import itertools
import random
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
    QSpinBox,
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
import profiles
import ui_common
import video_tools

RAIZ = Path(__file__).resolve().parent


class SwapVideoPage(QWidget):
    """Interface dark slate para substituir a 1ª ou 2ª cena de Reels por vídeos da modelo."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.profile: profiles.ModelProfile | None = None
        self.ref_reels: list[str] = []
        self.model_videos: list[str] = []
        self.items: list[video_tools.SwapVideoItem] = []
        self.current_idx: int = -1
        self.pool = QThreadPool.globalInstance()
        self._active_workers: list[ui_common.Worker] = []
        self._cancelled: bool = False
        self._syncing: bool = False
        self._ref_reader = ui_common.VideoFrameReader()
        self._mod_reader = ui_common.VideoFrameReader()
        self._caption_cache: tuple[tuple, object] | None = None

        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(45)
        self._preview_timer.timeout.connect(self._render_preview_now)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ---- Top header ----
        hdr = QFrame()
        hdr.setFixedHeight(44)
        hdr.setStyleSheet("QFrame { background: #161922; border-bottom: 1px solid #2A2F3D; }")
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(14, 0, 14, 0)
        hl.setSpacing(10)
        t_lbl = QLabel("🎞  Trocar Vídeo — Substituição de Cena em Lote")
        t_lbl.setStyleSheet("font-size: 10.5pt; font-weight: 700; color: #F1F5F9;")
        self.summary_lbl = QLabel("0 itens na fila")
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
        # COLUNA ESQUERDA: Fontes + Fila de Troca
        # ==========================================================
        left = QFrame()
        left.setMinimumWidth(200)
        left.setStyleSheet("QFrame { background: #161922; border: none; }")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(10, 10, 10, 10)
        ll.setSpacing(8)

        src_tabs = QTabWidget()
        src_tabs.setObjectName("underline")

        # Tab Reels de referência
        t_ref = QWidget()
        trl = QVBoxLayout(t_ref)
        trl.setContentsMargins(0, 8, 0, 0)
        trl.setSpacing(6)
        self.ref_list = QListWidget()
        rb = QHBoxLayout()
        b_add_r = QPushButton("+ Reels")
        b_add_r.clicked.connect(self._add_ref_reels)
        b_auto_r = QPushButton("📂 De Reels")
        b_auto_r.setToolTip("Carregar de reels-a-serem-utilizados / reels-a-serem-usados")
        b_auto_r.clicked.connect(self._load_default_reels)
        b_clr_r = QPushButton("Limpar")
        b_clr_r.clicked.connect(self._clear_refs)
        rb.addWidget(b_add_r)
        rb.addWidget(b_auto_r)
        rb.addWidget(b_clr_r)
        trl.addWidget(self.ref_list, 1)
        trl.addLayout(rb)
        src_tabs.addTab(t_ref, "Reels Ref.")

        # Tab Vídeos da Modelo
        t_mod = QWidget()
        tml = QVBoxLayout(t_mod)
        tml.setContentsMargins(0, 8, 0, 0)
        tml.setSpacing(6)
        self.mod_list = QListWidget()
        mb = QHBoxLayout()
        b_add_m = QPushButton("+ Vídeos")
        b_add_m.clicked.connect(self._add_model_videos)
        b_dir_m = QPushButton("📂 Pasta")
        b_dir_m.clicked.connect(self._add_model_folder)
        b_clr_m = QPushButton("Limpar")
        b_clr_m.clicked.connect(self._clear_models)
        mb.addWidget(b_add_m)
        mb.addWidget(b_dir_m)
        mb.addWidget(b_clr_m)
        tml.addWidget(self.mod_list, 1)
        tml.addLayout(mb)
        src_tabs.addTab(t_mod, "Vídeos Modelo")

        ll.addWidget(src_tabs, 2)

        # Pareamento
        prow = QHBoxLayout()
        self.pair_mode = QComboBox()
        self.pair_mode.addItem("Em ordem", "ordem")
        self.pair_mode.addItem("Aleatório", "aleatorio")
        self.pair_mode.addItem("Todas combinações", "combinacoes")
        b_build = QPushButton("Montar fila")
        b_build.clicked.connect(self._build_queue)
        prow.addWidget(self.pair_mode, 1)
        prow.addWidget(b_build)
        ll.addLayout(prow)

        q_lbl = QLabel("Fila de Troca")
        q_lbl.setStyleSheet("color: #CBD5E1; font-weight: 600; font-size: 9pt;")
        ll.addWidget(q_lbl)

        self.queue_list = QListWidget()
        self.queue_list.currentRowChanged.connect(self._select_item)
        ll.addWidget(self.queue_list, 2)

        split.addWidget(left)

        # ==========================================================
        # CENTRO: Prévia Reel Ref x Vídeo da Modelo + ponto de corte
        # ==========================================================
        center = QFrame()
        center.setStyleSheet("QFrame { background: #0B0D12; border: none; }")
        cl = QVBoxLayout(center)
        cl.setContentsMargins(16, 14, 16, 14)
        cl.setSpacing(12)

        self.role_banner = QLabel("Monte a fila para visualizar a troca de cena")
        self.role_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.role_banner.setStyleSheet(
            "background: #161922; border: 1px solid #2A2F3D; border-radius: 8px; "
            "color: #93C5FD; font-weight: 600; padding: 6px 10px;"
        )
        cl.addWidget(self.role_banner)

        prev_row = QHBoxLayout()
        prev_row.setSpacing(12)
        self.ref_box = self._make_preview_box("Reel Original (Referência)")
        self.mod_box = self._make_preview_box("Resultado ao Vivo (Troca + Legenda + Anti-Cópia)")
        prev_row.addWidget(self.ref_box[0], 1)
        prev_row.addWidget(self.mod_box[0], 1)
        cl.addLayout(prev_row, 1)

        self.player_bar = ui_common.RealtimePlayerBar(fps=25, show_ratio=True)
        self.player_bar.timeChanged.connect(self._on_player_time_changed)
        self.player_bar.set_time_mapper(self._map_playback_time)
        cl.addWidget(self.player_bar)
        anti_copy_ui.get_store().changed.connect(self._on_anticopy_changed)

        cut_bar = QFrame()
        cut_bar.setStyleSheet("QFrame { background: #161922; border: 1px solid #2A2F3D; border-radius: 10px; }")
        cbl = QHBoxLayout(cut_bar)
        cbl.setContentsMargins(12, 8, 12, 8)
        cbl.addWidget(QLabel("Ponto de corte (s):"))
        self.cut_spin = QDoubleSpinBox()
        self.cut_spin.setRange(0.0, 600.0)
        self.cut_spin.setSingleStep(0.05)
        self.cut_spin.setDecimals(2)
        self.cut_spin.setSuffix(" s")
        self.cut_spin.valueChanged.connect(self._on_item_edited)
        cbl.addWidget(self.cut_spin)
        b_det = QPushButton("🔍 Detectar corte")
        b_det.clicked.connect(self._detect_current_cut)
        cbl.addWidget(b_det)
        cbl.addStretch(1)
        cl.addWidget(cut_bar)

        split.addWidget(center)

        # ==========================================================
        # DIREITA: Opções de substituição, texto editável e exportação
        # ==========================================================
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setMinimumWidth(235)
        right_scroll.setStyleSheet("QScrollArea { background: #161922; border: none; }")
        right = QFrame()
        right.setStyleSheet("QFrame { background: #161922; border: none; }")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(12, 12, 12, 12)
        rl.setSpacing(8)

        rl.addWidget(QLabel("Qual cena substituir:"))
        self.part_combo = QComboBox()
        self.part_combo.addItem("Substituir 1ª cena (antes do corte)", "first")
        self.part_combo.addItem("Substituir 2ª cena (depois do corte)", "second")
        self.part_combo.currentIndexChanged.connect(self._on_item_edited)
        rl.addWidget(self.part_combo)

        rl.addWidget(QLabel("Enquadramento 9:16:"))
        self.fit_combo = QComboBox()
        self.fit_combo.addItem("Preencher tela (cover)", "cover")
        self.fit_combo.addItem("Conter inteiro (contain)", "contain")
        self.fit_combo.currentIndexChanged.connect(self._on_item_edited)
        rl.addWidget(self.fit_combo)

        rl.addWidget(QLabel("Duração da cena substituta (2ª cena):"))
        self.dur_combo = QComboBox()
        self.dur_combo.addItem("Igualar duração do Reel ref.", "match_ref")
        self.dur_combo.addItem("Usar vídeo da modelo inteiro", "model_full")
        self.dur_combo.currentIndexChanged.connect(self._on_item_edited)
        rl.addWidget(self.dur_combo)

        self.cb_keep_ref_audio = QCheckBox("Manter áudio do Reel de referência")
        self.cb_keep_ref_audio.setChecked(True)
        self.cb_keep_ref_audio.toggled.connect(self._on_item_edited)
        rl.addWidget(self.cb_keep_ref_audio)

        self.cb_clean_meta = QCheckBox("Limpar metadados (EXIF/encoder)")
        self.cb_clean_meta.setChecked(True)
        rl.addWidget(self.cb_clean_meta)

        # ---- Bloco de Texto Identificado & Reescrito ----
        rl.addWidget(QLabel("Texto na tela (identificado e editável):"))
        txt_acts = QHBoxLayout()
        self.btn_detect_text = QPushButton("🔍 Identificar OCR")
        self.btn_detect_text.setToolTip("Lê o texto do Reel de referência via OCR para reescrever editável na tela (nunca recorta pixels).")
        self.btn_detect_text.clicked.connect(self._detect_current_text)
        self.btn_ai_rewrite = QPushButton("✨ Reescrever IA")
        self.btn_ai_rewrite.setToolTip("Reescreve o texto com IA (sem leetspeak), preservando gancho e emojis.")
        self.btn_ai_rewrite.clicked.connect(self._ai_rewrite_current_caption)
        txt_acts.addWidget(self.btn_detect_text, 1)
        txt_acts.addWidget(self.btn_ai_rewrite, 1)
        rl.addLayout(txt_acts)

        self.cap_edit = QTextEdit()
        self.cap_edit.setMaximumHeight(74)
        self.cap_edit.setPlaceholderText("Clique em 'Identificar OCR' ou digite o texto aqui para reescrever na tela…")
        self.cap_edit.textChanged.connect(self._on_item_edited)
        rl.addWidget(self.cap_edit)

        self.cb_remove_orig_text = QCheckBox("Apagar texto original da cena mantida (delogo)")
        self.cb_remove_orig_text.setChecked(True)
        self.cb_remove_orig_text.toggled.connect(self._on_item_edited)
        rl.addWidget(self.cb_remove_orig_text)

        txt_row1 = QHBoxLayout()
        txt_row1.addWidget(QLabel("Tam:"))
        self.cap_size_spin = QSpinBox()
        self.cap_size_spin.setRange(20, 110)
        self.cap_size_spin.setValue(54)
        self.cap_size_spin.setSuffix(" px")
        self.cap_size_spin.valueChanged.connect(self._on_item_edited)
        txt_row1.addWidget(self.cap_size_spin)
        txt_row1.addWidget(QLabel("Pos Y:"))
        self.cap_posy_spin = QDoubleSpinBox()
        self.cap_posy_spin.setRange(0.05, 0.92)
        self.cap_posy_spin.setSingleStep(0.03)
        self.cap_posy_spin.setDecimals(2)
        self.cap_posy_spin.setValue(0.25)
        self.cap_posy_spin.valueChanged.connect(self._on_item_edited)
        txt_row1.addWidget(self.cap_posy_spin)
        rl.addLayout(txt_row1)

        txt_row2 = QHBoxLayout()
        self.cap_style_combo = QComboBox()
        self.cap_style_combo.addItem("Contorno preto", "outline")
        self.cap_style_combo.addItem("Sombra", "shadow")
        self.cap_style_combo.addItem("Fundo em pílula", "box")
        self.cap_style_combo.currentIndexChanged.connect(self._on_item_edited)
        self.btn_cap_color = QPushButton("Cor")
        self.btn_cap_color.setFixedWidth(68)
        self.btn_cap_color.setStyleSheet(ui_common.color_button_style((255, 255, 255)))
        self.btn_cap_color.clicked.connect(self._pick_caption_color)
        txt_row2.addWidget(self.cap_style_combo, 1)
        txt_row2.addWidget(self.btn_cap_color)
        rl.addLayout(txt_row2)

        b_apply_all = QPushButton("Aplicar opções a toda a fila")
        b_apply_all.clicked.connect(self._apply_to_all)
        rl.addWidget(b_apply_all)

        rl.addWidget(QLabel("Pasta de saída:"))
        out_row = QHBoxLayout()
        self.out_dir_edit = QLineEdit(str(RAIZ / "edicoes" / "trocar_video"))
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
        rl.addWidget(self.progress)

        self.btn_export = QPushButton("🎞  Exportar lote")
        self.btn_export.setObjectName("primary")
        self.btn_export.setMinimumHeight(38)
        self.btn_export.clicked.connect(self._export_batch)
        rl.addWidget(self.btn_export)

        self.btn_cancel = QPushButton("Cancelar")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel_export)
        rl.addWidget(self.btn_cancel)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMinimumHeight(90)
        self.log_view.setMaximumBlockCount(150)
        self.log_view.setStyleSheet("font-family: monospace; font-size: 8.2pt; background: #0B0D12;")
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
        img = QLabel("—")
        img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        img.setMinimumSize(140, 220)
        img.setStyleSheet("color: #64748B; background: #0B0D12; border-radius: 8px; border: none;")
        bl.addWidget(hdr)
        bl.addWidget(img, 1)
        return box, img

    def set_profile(self, prof: profiles.ModelProfile | None) -> None:
        self.profile = prof
        if prof is not None:
            self.out_dir_edit.setText(str(prof.folder / "trocar_video"))
        else:
            self.out_dir_edit.setText(str(RAIZ / "edicoes" / "trocar_video"))

    def _log(self, msg: str) -> None:
        ui_common.append_timestamped_log(self.log_view, msg)

    def _run_async(self, fn, on_done, on_error=None) -> None:
        ui_common.run_async_worker(
            self.pool,
            self._active_workers,
            fn,
            on_done=on_done,
            on_error=on_error or (lambda err: self._log(f"Erro: {err}")),
        )

    def _refresh_sources(self) -> None:
        self.ref_list.clear()
        for r in self.ref_reels:
            self.ref_list.addItem(Path(r).name)
        self.mod_list.clear()
        for m in self.model_videos:
            self.mod_list.addItem(Path(m).name)

    def _add_ref_reels(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "Selecionar Reels de referência", "", "Vídeos (*.mp4 *.mov *.m4v *.webm *.mkv)"
        )
        if files:
            self.ref_reels.extend([f for f in files if f not in self.ref_reels])
            self._refresh_sources()

    def _load_default_reels(self) -> None:
        found = [
            p for p in batch_create.list_reels_audio_sources()
            if Path(p).suffix.lower() in video_tools.VIDEO_EXTS
        ]
        if not found:
            QMessageBox.information(self, "Sem Reels", "Nenhum vídeo encontrado em reels-a-serem-utilizados / reels-a-serem-usados.")
            return
        added = 0
        for f in found:
            if f not in self.ref_reels:
                self.ref_reels.append(f)
                added += 1
        self._refresh_sources()
        self._log(f"{added} Reel(s) de referência carregados.")

    def _clear_refs(self) -> None:
        self.ref_reels.clear()
        self._refresh_sources()

    def _add_model_videos(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "Selecionar vídeos da modelo", "", "Vídeos (*.mp4 *.mov *.m4v *.webm *.mkv)"
        )
        if files:
            self.model_videos.extend([f for f in files if f not in self.model_videos])
            self._refresh_sources()

    def _add_model_folder(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Pasta com vídeos da modelo")
        if d:
            found = video_tools.list_videos_in_dir(d)
            self.model_videos.extend([f for f in found if f not in self.model_videos])
            self._refresh_sources()

    def _clear_models(self) -> None:
        self.model_videos.clear()
        self._refresh_sources()

    def _build_queue(self) -> None:
        if not self.ref_reels or not self.model_videos:
            QMessageBox.information(
                self,
                "Fontes necessárias",
                "Adicione pelo menos 1 Reel de referência e 1 vídeo da modelo.",
            )
            return
        mode = self.pair_mode.currentData()
        part = self.part_combo.currentData() or "first"
        fit = self.fit_combo.currentData() or "cover"
        dur_mode = self.dur_combo.currentData() or "match_ref"
        keep_aud = self.cb_keep_ref_audio.isChecked()

        refs = list(self.ref_reels)
        mods = list(self.model_videos)
        items: list[video_tools.SwapVideoItem] = []

        if mode == "combinacoes":
            for r, m in itertools.product(refs, mods):
                items.append(video_tools.SwapVideoItem(
                    ref_reel=r, model_video=m, replace_part=part, fit=fit,
                    keep_ref_audio=keep_aud, duration_mode=dur_mode,
                ))
        else:
            if mode == "aleatorio":
                random.shuffle(refs)
                random.shuffle(mods)
            n = max(len(refs), len(mods))
            for i in range(n):
                items.append(video_tools.SwapVideoItem(
                    ref_reel=refs[i % len(refs)],
                    model_video=mods[i % len(mods)],
                    replace_part=part,
                    fit=fit,
                    keep_ref_audio=keep_aud,
                    duration_mode=dur_mode,
                ))

        self.items = items
        self._refresh_queue()
        self._log(f"Fila montada com {len(self.items)} item(ns).")

    def _refresh_queue(self) -> None:
        cur = self.queue_list.currentRow()
        self.queue_list.blockSignals(True)
        self.queue_list.clear()
        for idx, it in enumerate(self.items, 1):
            p_lbl = "1ª cena" if it.replace_part == "first" else "2ª cena"
            c_lbl = f"{it.cut:.2f}s" if it.cut > 0 else "auto"
            li = QListWidgetItem(
                f"{idx}. {Path(it.ref_reel).name} ⇄ {Path(it.model_video).name}\n"
                f"   Troca: {p_lbl} • Corte: {c_lbl} • {it.status}"
            )
            self.queue_list.addItem(li)
        self.queue_list.blockSignals(False)
        self.summary_lbl.setText(f"{len(self.items)} item(ns) na fila")
        if 0 <= cur < len(self.items):
            self.queue_list.setCurrentRow(cur)
        elif self.items:
            self.queue_list.setCurrentRow(0)

    def _select_item(self, row: int) -> None:
        self.player_bar.stop(reset=True)
        self.current_idx = row
        if not (0 <= row < len(self.items)):
            return
        it = self.items[row]
        self._sync_inspector(it)
        self._sync_player_for_item(it, reset=True)
        if it.cut <= 0:
            self._detect_current_cut()
        else:
            self._preview_timer.start()

    def _compute_total_duration(self, it: video_tools.SwapVideoItem) -> tuple[float, float, float]:
        ref_dur = self._ref_reader.duration(it.ref_reel)
        if ref_dur <= 0.1:
            try:
                ref_dur = float(core.probe(it.ref_reel).duration or 5.0)
            except Exception:
                ref_dur = 5.0
        mod_dur = self._mod_reader.duration(it.model_video)
        if mod_dur <= 0.1:
            try:
                mod_dur = float(core.probe(it.model_video).duration or 3.0)
            except Exception:
                mod_dur = 3.0
        if it.replace_part == "second" and it.duration_mode != "match_ref":
            total_dur = max(0.5, float(it.cut) + max(0.2, mod_dur))
        else:
            total_dur = max(0.5, ref_dur)
        return total_dur, max(0.2, ref_dur), max(0.2, mod_dur)

    def _sync_player_for_item(self, it: video_tools.SwapVideoItem, *, reset: bool = False) -> None:
        total_dur, _, _ = self._compute_total_duration(it)
        self.player_bar.set_range(0.0, total_dur, reset_to_start=reset)
        aud_path = it.ref_reel if it.keep_ref_audio else it.model_video
        self.player_bar.set_audio_source(aud_path, offset_s=0.0, enabled=True)

    def _map_playback_time(self, t: float) -> float:
        if not (0 <= self.current_idx < len(self.items)):
            return t
        ac_cfg = self.anti_copy_ctrl.get_config()
        if not ac_cfg.enabled:
            return t
        it = self.items[self.current_idx]
        total_dur, _, _ = self._compute_total_duration(it)
        plan = anti_copy.get_preview_engine().get_preview_plan(
            ac_cfg,
            duration=total_dur,
            has_audio=True,
            has_sensitive_text=bool((it.caption or "").strip()),
        )
        return anti_copy.get_preview_engine().next_time_skipping_cuts(plan, t)

    def _on_anticopy_changed(self, _cfg=None) -> None:
        if 0 <= self.current_idx < len(self.items):
            self._render_live_at(self.player_bar.current_time)

    def _on_player_time_changed(self, t: float) -> None:
        self._render_live_at(t)

    def pause_playback(self) -> None:
        self.player_bar.pause()

    def shutdown(self) -> None:
        self.player_bar.shutdown()
        if self._preview_timer.isActive():
            self._preview_timer.stop()
        self._ref_reader.close()
        self._mod_reader.close()
        try:
            anti_copy_ui.get_store().changed.disconnect(self._on_anticopy_changed)
        except Exception:
            pass

    def _sync_inspector(self, it: video_tools.SwapVideoItem) -> None:
        self._syncing = True
        try:
            self.cut_spin.setValue(max(0.0, float(it.cut)))
            self.part_combo.setCurrentIndex(max(0, self.part_combo.findData(it.replace_part)))
            self.fit_combo.setCurrentIndex(max(0, self.fit_combo.findData(it.fit)))
            self.dur_combo.setCurrentIndex(max(0, self.dur_combo.findData(it.duration_mode)))
            self.cb_keep_ref_audio.setChecked(bool(it.keep_ref_audio))
            self.cap_edit.setPlainText(it.caption)
            self.cb_remove_orig_text.setChecked(bool(it.remove_original_text))
            self.cap_size_spin.setValue(max(20, min(110, int(it.caption_font_size))))
            self.cap_posy_spin.setValue(max(0.05, min(0.92, float(it.caption_pos_y))))
            self.cap_style_combo.setCurrentIndex(max(0, self.cap_style_combo.findData(it.caption_style or "outline")))
            self.btn_cap_color.setStyleSheet(ui_common.color_button_style(tuple(it.caption_color)[:3]))
            if it.replace_part == "first":
                self.role_banner.setText("Fluxo: [1ª cena = Vídeo da Modelo]  ➜  [2ª cena = Reel de Referência]")
            else:
                self.role_banner.setText("Fluxo: [1ª cena = Reel de Referência]  ➜  [2ª cena = Vídeo da Modelo]")
        finally:
            self._syncing = False

    def _on_item_edited(self) -> None:
        if self._syncing or not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        it.cut = float(self.cut_spin.value())
        it.replace_part = self.part_combo.currentData() or "first"
        it.fit = self.fit_combo.currentData() or "cover"
        it.duration_mode = self.dur_combo.currentData() or "match_ref"
        it.keep_ref_audio = self.cb_keep_ref_audio.isChecked()
        it.caption = self.cap_edit.toPlainText()
        it.remove_original_text = self.cb_remove_orig_text.isChecked()
        it.caption_font_size = int(self.cap_size_spin.value())
        it.caption_pos_y = float(self.cap_posy_spin.value())
        it.caption_style = self.cap_style_combo.currentData() or "outline"
        if it.replace_part == "first":
            self.role_banner.setText("Fluxo: [1ª cena = Vídeo da Modelo]  ➜  [2ª cena = Reel de Referência]")
        else:
            self.role_banner.setText("Fluxo: [1ª cena = Reel de Referência]  ➜  [2ª cena = Vídeo da Modelo]")
        self._sync_player_for_item(it, reset=False)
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
            return video_tools.detect_video_text(it.ref_reel, sample_time=t_sample)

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
                self._sync_inspector(it)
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
                    self._sync_inspector(it)
                    self._preview_timer.start()
                self._log("Texto reescrito com IA (editável).")

        def _err(err: str) -> None:
            self.btn_ai_rewrite.setEnabled(True)
            self.btn_ai_rewrite.setText("✨ Reescrever IA")
            self._log(f"Erro na reescrita IA: {err}")

        self._run_async(_work, _done, _err)

    def _detect_current_cut(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        row = self.current_idx
        it = self.items[row]

        def _work():
            return video_tools.detect_scene_cut(it.ref_reel)

        def _done(res) -> None:
            cut, _info = res
            it.cut = float(cut)
            self._refresh_queue()
            if self.current_idx == row:
                self._sync_inspector(it)
                self._sync_player_for_item(it, reset=False)
                self._preview_timer.start()

        self._run_async(_work, _done, lambda err: self._log(f"Falha ao detectar corte: {err}"))

    def _apply_to_all(self) -> None:
        if not self.items:
            return
        part = self.part_combo.currentData() or "first"
        fit = self.fit_combo.currentData() or "cover"
        dur_mode = self.dur_combo.currentData() or "match_ref"
        keep_aud = self.cb_keep_ref_audio.isChecked()
        rem_txt = self.cb_remove_orig_text.isChecked()
        f_sz = int(self.cap_size_spin.value())
        pos_y = float(self.cap_posy_spin.value())
        style = self.cap_style_combo.currentData() or "outline"
        col = self.items[self.current_idx].caption_color if (0 <= self.current_idx < len(self.items)) else (255, 255, 255)
        for it in self.items:
            it.replace_part = part
            it.fit = fit
            it.duration_mode = dur_mode
            it.keep_ref_audio = keep_aud
            it.remove_original_text = rem_txt
            it.caption_font_size = f_sz
            it.caption_pos_y = pos_y
            it.caption_style = style
            it.caption_color = col
        self._refresh_queue()
        self._log(f"Opções de cena e estilo de texto aplicadas a todos os {len(self.items)} item(ns) da fila.")

    def _get_caption_layer(self, it: video_tools.SwapVideoItem, w: int, h: int):
        cap = (it.caption or "").strip()
        if not cap:
            return None
        scale_f = float(w) / max(360.0, float(it.ref_width or 1080))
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
        """Prévia rápida de remoção de texto queimado (espelha o delogo do render FFmpeg)."""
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

    def _draw_pixmap(self, lbl: QLabel, bgr) -> None:
        if bgr is None:
            lbl.setPixmap(QPixmap())
            lbl.setText("Sem prévia")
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

    def _render_live_at(self, t: float) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        total_dur, ref_dur, mod_dur = self._compute_total_duration(it)
        t_cur = max(0.0, float(t))
        cut = max(0.0, float(it.cut))

        # Lado esquerdo: frame sincronizado do Reel original de referência
        ref_t = min(t_cur, max(0.0, ref_dur - 0.03))
        ref_bgr = self._ref_reader.read_at(it.ref_reel, ref_t)
        self._draw_pixmap(self.ref_box[1], ref_bgr)

        # Lado direito: resultado combinado em tempo real (cena ativa + remoção de texto + legenda editável + Anti-Cópia)
        out_w, out_h = 540, 960
        if it.replace_part == "first":
            in_model = t_cur < cut
            if in_model:
                mod_t = (t_cur % mod_dur) if mod_dur > 0.1 else 0.0
                src = self._mod_reader.read_at(it.model_video, mod_t)
                res = core.fit_photo(src, out_w, out_h, mode=it.fit) if src is not None else None
            else:
                res = core.fit_photo(ref_bgr, out_w, out_h, mode="cover") if ref_bgr is not None else None
        else:
            in_model = t_cur >= cut
            if in_model:
                rel_t = max(0.0, t_cur - cut)
                mod_t = (rel_t % mod_dur) if (it.duration_mode == "match_ref" and mod_dur > 0.1) else min(rel_t, max(0.0, mod_dur - 0.03))
                src = self._mod_reader.read_at(it.model_video, mod_t)
                res = core.fit_photo(src, out_w, out_h, mode=it.fit) if src is not None else None
            else:
                res = core.fit_photo(ref_bgr, out_w, out_h, mode="cover") if ref_bgr is not None else None

        if res is not None:
            if (not in_model) and it.remove_original_text and it.detected_text_boxes:
                res = self._blur_boxes_preview(res, it.detected_text_boxes, it.ref_width, it.ref_height)
            cap = (it.caption or "").strip()
            if cap:
                layer = self._get_caption_layer(it, out_w, out_h)
                if layer is not None:
                    res = core.apply_layer(res, layer)
            ac_cfg = self.anti_copy_ctrl.get_config()
            if ac_cfg.enabled:
                res = anti_copy.get_preview_engine().apply_preview_frame(
                    res,
                    ac_cfg,
                    duration=total_dur,
                    current_t=t_cur,
                    frame_idx=self.player_bar.frame_index,
                    has_sensitive_text=bool(cap),
                )
        self._draw_pixmap(self.mod_box[1], res)

    def _render_preview_now(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        self._render_live_at(self.player_bar.current_time)

    def _pick_output_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Pasta de saída", self.out_dir_edit.text())
        if d:
            self.out_dir_edit.setText(d)

    def _cancel_export(self) -> None:
        self._cancelled = True
        self._log("Cancelamento solicitado…")

    def _export_batch(self) -> None:
        if not self.items:
            QMessageBox.information(self, "Fila vazia", "Monte a fila antes de exportar.")
            return
        self.pause_playback()
        out_dir = Path(self.out_dir_edit.text().strip() or str(RAIZ / "edicoes" / "trocar_video"))
        clean = self.cb_clean_meta.isChecked()
        ac_cfg = self.anti_copy_ctrl.get_config()

        self._cancelled = False
        self.btn_export.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.progress.setValue(0)
        ac_tag = " + Anti-Cópia ON" if ac_cfg.enabled else ""
        self._log(f"Exportando {len(self.items)} vídeo(s){ac_tag} para {out_dir}…")

        items_snap = list(self.items)

        def _run_all() -> tuple[int, int]:
            ok = 0
            failed = 0
            total = len(items_snap)
            for idx, it in enumerate(items_snap, 1):
                if self._cancelled:
                    break
                out_name = f"troca_{idx:03d}_{Path(it.ref_reel).stem}.mp4"
                try:
                    video_tools.render_swap_video(
                        it,
                        out_dir / out_name,
                        clean=clean,
                        anti_copy_cfg=ac_cfg,
                        cancel_cb=lambda: self._cancelled,
                    )
                    ok += 1
                except Exception as exc:
                    it.status = "Erro"
                    it.error = str(exc)
                    failed += 1
                w.signals.progress.emit(idx / max(1, total))
            return ok, failed

        w = ui_common.Worker(_run_all)
        self._active_workers.append(w)

        def _cleanup() -> None:
            if w in self._active_workers:
                self._active_workers.remove(w)
            self.btn_export.setEnabled(True)
            self.btn_cancel.setEnabled(False)

        def _done(res: tuple[int, int]) -> None:
            _cleanup()
            ok, failed = res
            self.progress.setValue(100)
            self._refresh_queue()
            self._log(f"✓ Lote concluído: {ok} gerado(s), {failed} falha(s). Pasta: {out_dir}")
            out_files = [it.out_path for it in items_snap if it.out_path and Path(it.out_path).is_file()]
            if out_files:
                import app_bus

                app_bus.get_bus().emit_media_attached(
                    out_files,
                    kind="video",
                    source="trocar_video",
                    target_tools=["postador"],
                    profile_id=self.profile.id if self.profile else "",
                )

        def _fail(err: str) -> None:
            _cleanup()
            self._log(f"✗ Erro: {err}")
            QMessageBox.warning(self, "Erro na exportação", err)

        w.signals.progress.connect(lambda p: self.progress.setValue(int(p * 100)))
        w.signals.done.connect(_done)
        w.signals.failed.connect(_fail)
        self.pool.start(w)
