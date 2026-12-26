"""Aba 🎞 Trocar Vídeo: substitui a 1ª ou 2ª cena de Reels de referência por vídeos da modelo em lote."""
from __future__ import annotations

import itertools
import random
from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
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
    QSplitter,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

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
        left.setMinimumWidth(260)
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
        self.ref_box = self._make_preview_box("Reel de Referência (cena mantida)")
        self.mod_box = self._make_preview_box("Vídeo da Modelo (cena substituta)")
        prev_row.addWidget(self.ref_box[0], 1)
        prev_row.addWidget(self.mod_box[0], 1)
        cl.addLayout(prev_row, 1)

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
        # DIREITA: Opções de substituição e exportação
        # ==========================================================
        right = QFrame()
        right.setMinimumWidth(260)
        right.setStyleSheet("QFrame { background: #161922; border: none; }")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(12, 12, 12, 12)
        rl.setSpacing(9)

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

        rl.addWidget(QLabel("Legenda sobreposta (opcional):"))
        self.cap_edit = QTextEdit()
        self.cap_edit.setMaximumHeight(68)
        self.cap_edit.setPlaceholderText("Deixe vazio para não desenhar texto novo")
        self.cap_edit.textChanged.connect(self._on_item_edited)
        rl.addWidget(self.cap_edit)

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
        self.log_view.setMaximumBlockCount(150)
        self.log_view.setStyleSheet("font-family: monospace; font-size: 8.2pt; background: #0B0D12;")
        rl.addWidget(self.log_view, 1)

        split.addWidget(right)
        split.setSizes([270, 540, 290])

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
        img.setMinimumSize(180, 310)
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
        self.log_view.appendPlainText(msg)

    def _run_async(self, fn, on_done, on_error=None) -> None:
        w = ui_common.Worker(fn)
        self._active_workers.append(w)

        def _cleanup() -> None:
            if w in self._active_workers:
                self._active_workers.remove(w)

        def _ok(res) -> None:
            _cleanup()
            on_done(res)

        def _fail(err: str) -> None:
            _cleanup()
            if on_error:
                on_error(err)
            else:
                self._log(f"Erro: {err}")

        w.signals.done.connect(_ok)
        w.signals.failed.connect(_fail)
        self.pool.start(w)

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
        self.current_idx = row
        if not (0 <= row < len(self.items)):
            return
        it = self.items[row]
        self._sync_inspector(it)
        if it.cut <= 0:
            self._detect_current_cut()
        else:
            self._preview_timer.start()

    def _sync_inspector(self, it: video_tools.SwapVideoItem) -> None:
        self._syncing = True
        try:
            self.cut_spin.setValue(max(0.0, float(it.cut)))
            self.part_combo.setCurrentIndex(max(0, self.part_combo.findData(it.replace_part)))
            self.fit_combo.setCurrentIndex(max(0, self.fit_combo.findData(it.fit)))
            self.dur_combo.setCurrentIndex(max(0, self.dur_combo.findData(it.duration_mode)))
            self.cb_keep_ref_audio.setChecked(bool(it.keep_ref_audio))
            self.cap_edit.setPlainText(it.caption)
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
        if it.replace_part == "first":
            self.role_banner.setText("Fluxo: [1ª cena = Vídeo da Modelo]  ➜  [2ª cena = Reel de Referência]")
        else:
            self.role_banner.setText("Fluxo: [1ª cena = Reel de Referência]  ➜  [2ª cena = Vídeo da Modelo]")
        self._preview_timer.start()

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
                self._preview_timer.start()

        self._run_async(_work, _done, lambda err: self._log(f"Falha ao detectar corte: {err}"))

    def _apply_to_all(self) -> None:
        if not self.items:
            return
        part = self.part_combo.currentData() or "first"
        fit = self.fit_combo.currentData() or "cover"
        dur_mode = self.dur_combo.currentData() or "match_ref"
        keep_aud = self.cb_keep_ref_audio.isChecked()
        for it in self.items:
            it.replace_part = part
            it.fit = fit
            it.duration_mode = dur_mode
            it.keep_ref_audio = keep_aud
        self._refresh_queue()
        self._log(f"Opções aplicadas a todos os {len(self.items)} item(ns) da fila.")

    def _render_preview_now(self) -> None:
        if not (0 <= self.current_idx < len(self.items)):
            return
        it = self.items[self.current_idx]
        ref_t = (it.cut + 0.2) if it.replace_part == "first" else max(0.0, it.cut - 0.2)

        def _draw(lbl: QLabel, path: str, t: float) -> None:
            bgr = core.read_frame(path, t)
            if bgr is None:
                lbl.setPixmap(QPixmap())
                lbl.setText("Sem prévia")
                return
            pix = QPixmap.fromImage(ui_common.to_qimage(bgr)).scaled(
                lbl.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            lbl.setPixmap(pix)

        _draw(self.ref_box[1], it.ref_reel, ref_t)
        _draw(self.mod_box[1], it.model_video, 0.25)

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
