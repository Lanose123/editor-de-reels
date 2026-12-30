"""Aba ⚡ Automação Flow: geração em massa no Google Flow usando Folha + Foto 3x4 + Referências."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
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
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import flow_browser
import flow_queue
import gemini_helper
import profiles
import ui_common

RAIZ = Path(__file__).resolve().parent
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")


class FlowAutomationPage(QWidget):
    """Automação em lote no Google Flow (Folha + 3x4 da modelo + lote de referências)."""

    profile_updated = Signal(object)
    _log_signal = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._log_signal.connect(self._log)
        self.profile: profiles.ModelProfile | None = None
        self.queue = flow_queue.FlowQueue()
        self.queue_file: Path = RAIZ / "edicoes" / "flow_queue.json"
        self.pool = QThreadPool.globalInstance()
        self._active_workers: list[ui_common.Worker] = []
        self._driver: flow_browser.PlaywrightFlowDriver | None = None
        self._thumb_cache: dict[tuple[str, int, int], QIcon] = {}

        self._current_idx: int = -1
        self._running_queue: bool = False
        self._generating_now: bool = False
        self._paused: bool = False
        self._cancelled: bool = False
        self._countdown_sec: int = 0
        self._syncing_ui: bool = False

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(1000)
        self._tick_timer.timeout.connect(self._on_tick)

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
        t_lbl = QLabel("⚡  Automação Google Flow — Geração / Face Swap em Massa")
        t_lbl.setStyleSheet("font-size: 10.5pt; font-weight: 700; color: #F1F5F9;")
        self.session_badge = ui_common.badge("Sessão não verificada", "neutral")
        self.worker_badge = ui_common.badge("Idle", "neutral")
        self.stats_lbl = QLabel("0/0 concluídos")
        self.stats_lbl.setStyleSheet("color: #93C5FD; font-weight: 600; font-size: 8.8pt;")
        hl.addWidget(t_lbl)
        hl.addStretch(1)
        hl.addWidget(self.stats_lbl)
        hl.addWidget(self.session_badge)
        hl.addWidget(self.worker_badge)
        outer.addWidget(hdr)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setHandleWidth(1)
        split.setChildrenCollapsible(False)
        outer.addWidget(split, 1)

        # ==========================================================
        # COLUNA ESQUERDA: Identidade Fixa + Fila de Referências
        # ==========================================================
        left = QFrame()
        left.setMinimumWidth(215)
        left.setStyleSheet("QFrame { background: #161922; border: none; }")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(10, 10, 10, 10)
        ll.setSpacing(8)

        # Card de Identidade Fixa da Modelo (Folha + 3x4)
        id_box = QFrame()
        id_box.setStyleSheet("QFrame { background: #0B0D12; border: 1px solid #2A2F3D; border-radius: 10px; }")
        idl = QVBoxLayout(id_box)
        idl.setContentsMargins(8, 8, 8, 8)
        idl.setSpacing(6)
        id_hdr = QLabel("Identidade da Modelo (Ingredientes Fixos)")
        id_hdr.setStyleSheet("color: #E2E8F0; font-weight: 700; font-size: 8.8pt; border: none;")
        idl.addWidget(id_hdr)

        row_sheet = QHBoxLayout()
        self.sheet_status = QLabel("📄 Folha: não definida")
        self.sheet_status.setStyleSheet("color: #94A3B8; font-size: 8.4pt; border: none;")
        b_sheet = QPushButton("Escolher Folha")
        b_sheet.clicked.connect(self._pick_sheet_photo)
        row_sheet.addWidget(self.sheet_status, 1)
        row_sheet.addWidget(b_sheet)
        idl.addLayout(row_sheet)

        row_3x4 = QHBoxLayout()
        self.p34_status = QLabel("🪪 Foto 3x4: não definida")
        self.p34_status.setStyleSheet("color: #94A3B8; font-size: 8.4pt; border: none;")
        b_3x4 = QPushButton("Escolher 3x4")
        b_3x4.clicked.connect(self._pick_3x4_photo)
        row_3x4.addWidget(self.p34_status, 1)
        row_3x4.addWidget(b_3x4)
        idl.addLayout(row_3x4)
        ll.addWidget(id_box)

        # Referências em lote
        ref_hdr = QLabel("Imagens de Referência (Lote)")
        ref_hdr.setStyleSheet("color: #CBD5E1; font-weight: 600; font-size: 9pt;")
        ll.addWidget(ref_hdr)

        row_add = QHBoxLayout()
        b_add_refs = QPushButton("+ Referências")
        b_add_refs.clicked.connect(self._add_references)
        b_add_dir = QPushButton("📂 Pasta")
        b_add_dir.clicked.connect(self._add_references_folder)
        b_retry_fail = QPushButton("↻ Falhas")
        b_retry_fail.setToolTip("Reenfileirar itens com falha")
        b_retry_fail.clicked.connect(self._reset_failed)
        row_add.addWidget(b_add_refs)
        row_add.addWidget(b_add_dir)
        row_add.addWidget(b_retry_fail)
        ll.addLayout(row_add)

        self.ref_list = QListWidget()
        self.ref_list.setIconSize(QSize(38, 50))
        self.ref_list.currentRowChanged.connect(self._select_item)
        ll.addWidget(self.ref_list, 1)

        row_ord = QHBoxLayout()
        b_up = QPushButton("↑")
        b_up.clicked.connect(self._move_up)
        b_dn = QPushButton("↓")
        b_dn.clicked.connect(self._move_down)
        b_rem = QPushButton("Remover")
        b_rem.clicked.connect(self._remove_item)
        row_ord.addWidget(b_up)
        row_ord.addWidget(b_dn)
        row_ord.addWidget(b_rem, 1)
        ll.addLayout(row_ord)

        split.addWidget(left)

        # ==========================================================
        # CENTRO: Prévia dos Ingredientes + Resultado + Prompt
        # ==========================================================
        center = QFrame()
        center.setStyleSheet("QFrame { background: #0B0D12; border: none; }")
        cl = QVBoxLayout(center)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(10)

        # Linha visual: Folha + 3x4 + Referência -> Resultado
        cards_row = QHBoxLayout()
        cards_row.setSpacing(8)
        self.pv_sheet = self._make_slot_box("1. Folha (Sheet)")
        self.pv_3x4 = self._make_slot_box("2. Foto 3x4")
        self.pv_ref = self._make_slot_box("3. Referência Atual")
        self.pv_out = self._make_slot_box("Resultado Gerado")
        cards_row.addWidget(self.pv_sheet[0], 1)
        cards_row.addWidget(self.pv_3x4[0], 1)
        cards_row.addWidget(self.pv_ref[0], 1)
        cards_row.addWidget(self.pv_out[0], 1)
        cl.addLayout(cards_row, 2)

        # Prompt do item
        p_card = QFrame()
        p_card.setStyleSheet("QFrame { background: #161922; border: 1px solid #2A2F3D; border-radius: 10px; }")
        pl = QVBoxLayout(p_card)
        pl.setContentsMargins(10, 10, 10, 10)
        pl.setSpacing(6)

        ph = QHBoxLayout()
        ph_lbl = QLabel("Prompt de Geração (Item selecionado / Padrão)")
        ph_lbl.setStyleSheet("color: #E2E8F0; font-weight: 600; border: none;")
        b_apply_p = QPushButton("Aplicar a todos pendentes")
        b_apply_p.clicked.connect(self._apply_prompt_all)
        b_gem_p = QPushButton("✨ Otimizar prompt (Gemini)")
        b_gem_p.setObjectName("gemini")
        b_gem_p.clicked.connect(self._optimize_prompt_gemini)
        ph.addWidget(ph_lbl, 1)
        ph.addWidget(b_gem_p)
        ph.addWidget(b_apply_p)
        pl.addLayout(ph)

        self.prompt_edit = QTextEdit()
        self.prompt_edit.setMaximumHeight(98)
        self.prompt_edit.setPlainText(flow_queue.DEFAULT_FLOW_PROMPT)
        self.prompt_edit.textChanged.connect(self._on_prompt_edited)
        pl.addWidget(self.prompt_edit)

        self.countdown_lbl = QLabel("Próxima geração: —")
        self.countdown_lbl.setStyleSheet("color: #93C5FD; font-family: monospace; font-size: 8.8pt; border: none;")
        pl.addWidget(self.countdown_lbl)
        cl.addWidget(p_card, 1)

        split.addWidget(center)

        # ==========================================================
        # DIREITA: Sessão Google Flow, Configs, Controles e Log
        # ==========================================================
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.Shape.NoFrame)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        right_scroll.setMinimumWidth(235)
        right_scroll.setStyleSheet("QScrollArea { background: #161922; border: none; }")
        right = QFrame()
        right.setStyleSheet("QFrame { background: #161922; border: none; }")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(12, 12, 12, 12)
        rl.setSpacing(8)

        ses_row = QHBoxLayout()
        b_open = QPushButton("🌐 Abrir Flow")
        b_open.clicked.connect(self._open_flow_browser)
        b_chk = QPushButton("✔ Sessão")
        b_chk.clicked.connect(self._check_flow_session)
        b_dom = QPushButton("🔎 DOM")
        b_dom.setToolTip("Inspecionar botões e inputs da página atual do Google Flow no log")
        b_dom.clicked.connect(self._inspect_flow_dom)
        ses_row.addWidget(b_open)
        ses_row.addWidget(b_chk)
        ses_row.addWidget(b_dom)
        rl.addLayout(ses_row)

        rl.addWidget(QLabel("Modo de geração:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Imagem (Face Swap / Image-to-Image)", "image")
        self.mode_combo.addItem("Vídeo (Ingredients to Video)", "video")
        self.mode_combo.currentIndexChanged.connect(self._on_config_edited)
        rl.addWidget(self.mode_combo)

        ar_row = QHBoxLayout()
        ar_row.addWidget(QLabel("Proporção:"))
        self.ar_combo = QComboBox()
        for ar in flow_queue.VALID_ASPECT_RATIOS:
            self.ar_combo.addItem(ar, ar)
        self.ar_combo.currentIndexChanged.connect(self._on_config_edited)
        ar_row.addWidget(self.ar_combo, 1)
        b_def_cfg = QPushButton("↺ Padrão")
        b_def_cfg.setToolTip(
            "Restaurar padrão fixo do Google Flow: Imagem • 9:16 • Nano Banana 3 • 1k • Baixo • x4"
        )
        b_def_cfg.clicked.connect(self._reset_default_flow_settings)
        ar_row.addWidget(b_def_cfg)
        rl.addLayout(ar_row)

        mod_row = QHBoxLayout()
        mod_row.addWidget(QLabel("Modelo:"))
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        for m_name in flow_queue.VALID_FLOW_MODELS:
            self.model_combo.addItem(m_name, m_name)
        self.model_combo.setCurrentText("Nano Banana 3")
        self.model_combo.currentTextChanged.connect(self._on_config_edited)
        mod_row.addWidget(self.model_combo, 1)
        rl.addLayout(mod_row)

        preset_row = QHBoxLayout()
        preset_row.setSpacing(6)
        self.res_combo = QComboBox()
        self.res_combo.setToolTip("Resolução da geração no Google Flow")
        for r_val in flow_queue.VALID_FLOW_RESOLUTIONS:
            self.res_combo.addItem(r_val, r_val)
        self.res_combo.currentIndexChanged.connect(self._on_config_edited)

        self.think_combo = QComboBox()
        self.think_combo.setToolTip("Nível de raciocínio no Google Flow")
        for t_val in flow_queue.VALID_THINKING_LEVELS:
            self.think_combo.addItem(t_val, t_val)
        self.think_combo.currentIndexChanged.connect(self._on_config_edited)

        self.count_combo = QComboBox()
        self.count_combo.setToolTip("Quantidade de imagens por geração (x1 a x4)")
        for cnt in reversed(flow_queue.VALID_BATCH_COUNTS):
            self.count_combo.addItem(f"x{cnt}", cnt)
        self.count_combo.currentIndexChanged.connect(self._on_config_edited)

        preset_row.addWidget(self.res_combo, 1)
        preset_row.addWidget(self.think_combo, 2)
        preset_row.addWidget(self.count_combo, 1)
        rl.addLayout(preset_row)

        del_row = QHBoxLayout()
        del_row.addWidget(QLabel("Intervalo (s):"))
        self.min_delay_spin = QSpinBox()
        self.min_delay_spin.setRange(3, 600)
        self.min_delay_spin.setValue(15)
        self.min_delay_spin.valueChanged.connect(self._on_config_edited)
        self.max_delay_spin = QSpinBox()
        self.max_delay_spin.setRange(5, 900)
        self.max_delay_spin.setValue(35)
        self.max_delay_spin.valueChanged.connect(self._on_config_edited)
        del_row.addWidget(self.min_delay_spin)
        del_row.addWidget(QLabel("a"))
        del_row.addWidget(self.max_delay_spin)
        rl.addLayout(del_row)

        self.cb_include_3x4 = QCheckBox("Incluir Foto 3x4 como âncora extra")
        self.cb_include_3x4.setChecked(True)
        self.cb_include_3x4.toggled.connect(self._on_config_edited)
        rl.addWidget(self.cb_include_3x4)

        self.cb_prefer_2k = QCheckBox("Priorizar download em 2K individual")
        self.cb_prefer_2k.setChecked(True)
        self.cb_prefer_2k.toggled.connect(self._on_config_edited)
        rl.addWidget(self.cb_prefer_2k)

        self.cb_auto_attach = QCheckBox("Anexar gerados às fotos da modelo")
        self.cb_auto_attach.setChecked(True)
        self.cb_auto_attach.toggled.connect(self._on_config_edited)
        rl.addWidget(self.cb_auto_attach)

        rl.addWidget(QLabel("Pasta de saída:"))
        out_row = QHBoxLayout()
        self.out_dir_edit = QLineEdit(str(RAIZ / "edicoes" / "flow_gerados"))
        b_out = QPushButton("…")
        b_out.setFixedWidth(34)
        b_out.clicked.connect(self._pick_output_dir)
        out_row.addWidget(self.out_dir_edit, 1)
        out_row.addWidget(b_out)
        rl.addLayout(out_row)

        art_row = QHBoxLayout()
        b_kit = QPushButton("📄 prompts_kit.txt")
        b_kit.setToolTip("Abrir registro de prompts e arquivos gerados deste lote")
        b_kit.clicked.connect(self._open_prompts_kit)
        b_fail_j = QPushButton("⚠ flow_falhas.json")
        b_fail_j.setToolTip("Abrir log JSON de falhas/recusas do Google Flow desta modelo")
        b_fail_j.clicked.connect(self._open_failures_json)
        art_row.addWidget(b_kit)
        art_row.addWidget(b_fail_j)
        rl.addLayout(art_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        rl.addWidget(self.progress)

        self.btn_start = QPushButton("▶  Iniciar Fila no Flow")
        self.btn_start.setObjectName("primary")
        self.btn_start.setMinimumHeight(36)
        self.btn_start.clicked.connect(self._start_queue)
        rl.addWidget(self.btn_start)

        ctrl_row = QHBoxLayout()
        self.btn_test1 = QPushButton("⚡ Testar 1")
        self.btn_test1.clicked.connect(self._run_single_now)
        self.btn_pause = QPushButton("⏸ Pausar")
        self.btn_pause.setEnabled(False)
        self.btn_pause.clicked.connect(self._toggle_pause)
        self.btn_cancel = QPushButton("■ Cancelar")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel_queue)
        ctrl_row.addWidget(self.btn_test1)
        ctrl_row.addWidget(self.btn_pause)
        ctrl_row.addWidget(self.btn_cancel)
        rl.addLayout(ctrl_row)

        rl.addWidget(QLabel("Log de automação:"))
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMinimumHeight(90)
        self.log_view.setMaximumBlockCount(250)
        self.log_view.setStyleSheet("font-family: monospace; font-size: 8.2pt; background: #0B0D12;")
        rl.addWidget(self.log_view, 1)

        right_scroll.setWidget(right)
        split.addWidget(right_scroll)
        split.setSizes([240, 480, 270])

    @staticmethod
    def _make_slot_box(title: str) -> tuple[QFrame, QLabel]:
        box = QFrame()
        box.setStyleSheet("QFrame { background: #161922; border: 1px solid #2A2F3D; border-radius: 10px; }")
        bl = QVBoxLayout(box)
        bl.setContentsMargins(6, 6, 6, 6)
        bl.setSpacing(4)
        hdr = QLabel(title)
        hdr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hdr.setStyleSheet("color: #CBD5E1; font-weight: 600; font-size: 8.3pt; border: none;")
        img = QLabel("—")
        img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        img.setMinimumSize(80, 130)
        img.setStyleSheet("color: #64748B; background: #0B0D12; border-radius: 8px; border: none;")
        bl.addWidget(hdr)
        bl.addWidget(img, 1)
        return box, img

    def _set_badge(self, lbl: QLabel, text: str, kind: str) -> None:
        ui_common.set_status_badge(lbl, text, kind)

    def _log(self, msg: str) -> None:
        ui_common.append_timestamped_log(self.log_view, msg)

    def _run_async(self, fn, on_done, on_error=None) -> None:
        ui_common.run_async_worker(
            self.pool,
            self._active_workers,
            fn,
            on_done=on_done,
            on_error=on_error if on_error is not None else (lambda err: self._log(f"Erro: {err}")),
        )

    # ---------- Perfil e Sessão ----------

    def _session_dir(self) -> Path:
        if self.profile is not None:
            return self.profile.get_flow_session_dir()
        return RAIZ / "edicoes" / "flow_browser" / "default"

    def _get_driver(self) -> flow_browser.PlaywrightFlowDriver:
        if self._driver is None:
            self._driver = flow_browser.PlaywrightFlowDriver(
                session_dir=self._session_dir(),
                flow_url=self.queue.config.flow_url,
                headless=False,
            )
        return self._driver

    def shutdown(self) -> None:
        self._cancelled = True
        self._tick_timer.stop()
        if self._driver is not None:
            try:
                self._driver.close()
            except Exception:
                pass
            self._driver = None

    def set_profile(self, prof: profiles.ModelProfile | None) -> None:
        prev_id = self.profile.id if self.profile is not None else None
        new_id = prof.id if prof is not None else None
        self.profile = prof

        if prev_id is not None and prev_id == new_id:
            self._refresh_identity_preview()
            return

        if self._driver is not None:
            self._driver.close()
            self._driver = None
        if prof is not None:
            self.queue_file = prof.folder / "flow_queue.json"
            self.out_dir_edit.setText(str(prof.folder / "flow_gerados"))
        else:
            self.queue_file = RAIZ / "edicoes" / "flow_queue.json"
            self.out_dir_edit.setText(str(RAIZ / "edicoes" / "flow_gerados"))

        if self.queue_file.exists():
            try:
                self.queue = flow_queue.FlowQueue.load(self.queue_file)
            except Exception as exc:
                self._log(f"Aviso ao carregar fila Flow: {exc}")
                self.queue = flow_queue.FlowQueue()
        else:
            self.queue = flow_queue.FlowQueue()

        self._sync_config_ui()
        self._refresh_identity_preview()
        self._refresh_queue_list()

    def _autosave(self) -> None:
        try:
            self.queue.save(self.queue_file)
        except Exception:
            pass

    def _set_slot_pixmap(self, lbl: QLabel, path: str, fallback: str) -> None:
        if not path or not Path(path).is_file():
            lbl.setPixmap(QPixmap())
            lbl.setText(fallback)
            return
        pix = QPixmap(path)
        if pix.isNull():
            lbl.setPixmap(QPixmap())
            lbl.setText(Path(path).name)
            return
        lbl.setPixmap(
            pix.scaled(
                max(90, lbl.width() - 4),
                max(140, lbl.height() - 4),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _refresh_identity_preview(self) -> None:
        sheet = self.profile.sheet_photo if self.profile else ""
        p34 = self.profile.portrait_3x4 if self.profile else ""
        self.sheet_status.setText(f"📄 Folha: {Path(sheet).name}" if sheet else "📄 Folha: não definida")
        self.p34_status.setText(f"🪪 Foto 3x4: {Path(p34).name}" if p34 else "🪪 Foto 3x4: não definida")
        self._set_slot_pixmap(self.pv_sheet[1], sheet, "Sem Folha")
        self._set_slot_pixmap(self.pv_3x4[1], p34, "Sem 3x4")

    def _pick_sheet_photo(self) -> None:
        if self.profile is None:
            QMessageBox.warning(self, "Perfil", "Selecione um perfil de modelo primeiro.")
            return
        f, _ = QFileDialog.getOpenFileName(
            self, "Selecionar Imagem Folha (Character Sheet)", "", "Imagens (*.jpg *.jpeg *.png *.webp)"
        )
        if f:
            profiles.set_identity_photo(self.profile, f, "sheet")
            self._refresh_identity_preview()
            self.profile_updated.emit(self.profile)
            self._log(f"Imagem Folha atualizada: {Path(f).name}")

    def _pick_3x4_photo(self) -> None:
        if self.profile is None:
            QMessageBox.warning(self, "Perfil", "Selecione um perfil de modelo primeiro.")
            return
        f, _ = QFileDialog.getOpenFileName(
            self, "Selecionar Foto 3x4 da Modelo", "", "Imagens (*.jpg *.jpeg *.png *.webp)"
        )
        if f:
            profiles.set_identity_photo(self.profile, f, "3x4")
            self._refresh_identity_preview()
            self.profile_updated.emit(self.profile)
            self._log(f"Foto 3x4 atualizada: {Path(f).name}")

    # ---------- Fila de Referências ----------

    def _thumb_icon(self, path: str) -> QIcon | None:
        key = (path, 38, 50)
        if key in self._thumb_cache:
            return self._thumb_cache[key]
        pix = QPixmap(path)
        if pix.isNull():
            return None
        ic = QIcon(pix.scaled(38, 50, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        self._thumb_cache[key] = ic
        return ic

    def _add_references(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "Selecionar imagens de referência", "", "Imagens (*.jpg *.jpeg *.png *.webp *.bmp)"
        )
        if files:
            added = self.queue.add_references(files, prompt=self.prompt_edit.toPlainText())
            self._refresh_queue_list()
            self._autosave()
            self._log(f"{len(added)} referência(s) adicionada(s) à fila.")

    def _add_references_folder(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Pasta com imagens de referência")
        if not d:
            return
        found = sorted(str(p) for p in Path(d).rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
        added = self.queue.add_references(found, prompt=self.prompt_edit.toPlainText())
        self._refresh_queue_list()
        self._autosave()
        self._log(f"{len(added)} referência(s) carregadas de {Path(d).name}.")

    def _reset_failed(self) -> None:
        n = self.queue.reset_failed()
        self._refresh_queue_list()
        self._autosave()
        self._log(f"{n} item(ns) com falha voltaram para a fila.")

    def _move_up(self) -> None:
        row = self.ref_list.currentRow()
        if row > 0:
            nxt = self.queue.move_up(row)
            self._refresh_queue_list()
            self.ref_list.setCurrentRow(nxt)
            self._autosave()

    def _move_down(self) -> None:
        row = self.ref_list.currentRow()
        if 0 <= row < len(self.queue.items) - 1:
            nxt = self.queue.move_down(row)
            self._refresh_queue_list()
            self.ref_list.setCurrentRow(nxt)
            self._autosave()

    def _remove_item(self) -> None:
        row = self.ref_list.currentRow()
        if self.queue.remove(row):
            self._refresh_queue_list()
            self._autosave()

    def _refresh_queue_list(self) -> None:
        cur = self.ref_list.currentRow()
        self.ref_list.blockSignals(True)
        self.ref_list.clear()
        icons = {"queued": "⏳", "running": "⚡", "done": "✅", "failed": "❌", "paused": "⏸"}
        for idx, it in enumerate(self.queue.items, 1):
            em = icons.get(it.status, "•")
            li = QListWidgetItem(f"{em} {idx}. {Path(it.ref_image).name}\n   {it.status} • {it.mode} ({it.aspect_ratio})")
            ic = self._thumb_icon(it.ref_image)
            if ic is not None:
                li.setIcon(ic)
            self.ref_list.addItem(li)
        self.ref_list.blockSignals(False)

        st = self.queue.stats()
        self.stats_lbl.setText(f"{st['done']}/{st['total']} concluídos")
        if st["total"] > 0:
            self.progress.setValue(int((st["done"] / st["total"]) * 100))
        else:
            self.progress.setValue(0)

        if 0 <= cur < len(self.queue.items):
            self.ref_list.setCurrentRow(cur)
        elif self.queue.items:
            self.ref_list.setCurrentRow(0)
        else:
            self._current_idx = -1
            self._set_slot_pixmap(self.pv_ref[1], "", "Sem referência")
            self._set_slot_pixmap(self.pv_out[1], "", "Aguardando")

    def _select_item(self, row: int) -> None:
        self._current_idx = row
        if not (0 <= row < len(self.queue.items)):
            return
        it = self.queue.items[row]
        self._syncing_ui = True
        try:
            self.prompt_edit.setPlainText(it.prompt)
        finally:
            self._syncing_ui = False
        self._set_slot_pixmap(self.pv_ref[1], it.ref_image, "Sem referência")
        out_p = it.output_paths[-1] if it.output_paths else ""
        self._set_slot_pixmap(self.pv_out[1], out_p, "Ainda não gerado")

    def _on_prompt_edited(self) -> None:
        if self._syncing_ui:
            return
        txt = self.prompt_edit.toPlainText()
        self.queue.config.default_prompt = txt
        if 0 <= self._current_idx < len(self.queue.items):
            self.queue.items[self._current_idx].prompt = txt
        self._autosave()

    def _apply_prompt_all(self) -> None:
        n = self.queue.apply_prompt_to_all(self.prompt_edit.toPlainText(), only_pending=True)
        self._autosave()
        self._log(f"Prompt aplicado a {n} item(ns) pendentes.")

    def _optimize_prompt_gemini(self) -> None:
        if self.profile is None:
            QMessageBox.warning(self, "Perfil", "Selecione um perfil de modelo primeiro.")
            return
        prof = self.profile
        cur_prompt = self.prompt_edit.toPlainText().strip() or flow_queue.DEFAULT_FLOW_PROMPT
        self._log("⏳ Otimizando prompt com Gemini…")

        def _work() -> str:
            instr = (
                f"Melhore este prompt em inglês para geração consistente no Google Flow (Character Sheet + 3x4 + Reference Image) "
                f"adaptando sutilezas visuais ao estilo da modelo ({prof.niche_style or 'natural'}). "
                f"Retorne APENAS o prompt final limpo em inglês, sem markdown:\n\n{cur_prompt}"
            )
            return gemini_helper._call_gemini(instr)

        def _done(new_p: str) -> None:
            if new_p.strip():
                self.prompt_edit.setPlainText(new_p.strip())
                self._log("✓ Prompt otimizado pelo Gemini.")

        self._run_async(_work, _done, lambda err: QMessageBox.warning(self, "Gemini", err))

    # ---------- Configurações ----------

    def _sync_config_ui(self) -> None:
        self._syncing_ui = True
        try:
            cfg = self.queue.config
            self.mode_combo.setCurrentIndex(max(0, self.mode_combo.findData(cfg.mode)))
            self.ar_combo.setCurrentIndex(max(0, self.ar_combo.findData(cfg.aspect_ratio)))
            model_txt = (cfg.model_name or "Nano Banana 3").strip()
            idx_m = self.model_combo.findText(model_txt)
            if idx_m >= 0:
                self.model_combo.setCurrentIndex(idx_m)
            else:
                self.model_combo.setCurrentText(model_txt)
            self.res_combo.setCurrentIndex(max(0, self.res_combo.findData(cfg.resolution)))
            self.think_combo.setCurrentIndex(max(0, self.think_combo.findData(cfg.thinking_level)))
            self.count_combo.setCurrentIndex(max(0, self.count_combo.findData(int(cfg.batch_count))))
            self.min_delay_spin.setValue(max(3, int(cfg.delay_min_seconds)))
            self.max_delay_spin.setValue(max(5, int(cfg.delay_max_seconds)))
            self.cb_include_3x4.setChecked(bool(cfg.include_3x4))
            self.cb_prefer_2k.setChecked(bool(cfg.prefer_2k_download))
            self.cb_auto_attach.setChecked(bool(cfg.auto_attach_to_profile))
            if cfg.output_dir:
                self.out_dir_edit.setText(cfg.output_dir)
            if cfg.default_prompt:
                self.prompt_edit.setPlainText(cfg.default_prompt)
        finally:
            self._syncing_ui = False

    def _on_config_edited(self) -> None:
        if self._syncing_ui:
            return
        cfg = self.queue.config
        cfg.mode = self.mode_combo.currentData() or "image"
        cfg.aspect_ratio = self.ar_combo.currentData() or "9:16"
        cfg.model_name = (self.model_combo.currentText() or "Nano Banana 3").strip() or "Nano Banana 3"
        cfg.resolution = self.res_combo.currentData() or "1k"
        cfg.thinking_level = self.think_combo.currentData() or "Baixo"
        cfg.batch_count = int(self.count_combo.currentData() or 4)
        cfg.delay_min_seconds = int(self.min_delay_spin.value())
        cfg.delay_max_seconds = max(cfg.delay_min_seconds, int(self.max_delay_spin.value()))
        cfg.include_3x4 = self.cb_include_3x4.isChecked()
        cfg.prefer_2k_download = self.cb_prefer_2k.isChecked()
        cfg.auto_attach_to_profile = self.cb_auto_attach.isChecked()
        cfg.output_dir = self.out_dir_edit.text().strip()
        self._autosave()

    def _reset_default_flow_settings(self) -> None:
        cfg = self.queue.config
        cfg.mode = "image"
        cfg.aspect_ratio = "9:16"
        cfg.model_name = "Nano Banana 3"
        cfg.resolution = "1k"
        cfg.thinking_level = "Baixo"
        cfg.batch_count = 4
        cfg.include_3x4 = True
        cfg.prefer_2k_download = True
        self._sync_config_ui()
        self._autosave()
        self._log("Padrão Google Flow restaurado: Imagem • 9:16 • Nano Banana 3 • 1k • Baixo • x4.")

    def _pick_output_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Pasta de saída", self.out_dir_edit.text())
        if d:
            self.out_dir_edit.setText(d)
            self._on_config_edited()

    def _open_local_artifact(self, path: Path, missing_msg: str) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        if path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        else:
            QMessageBox.information(self, "Arquivo ainda não gerado", f"{missing_msg}\n\nCaminho esperado:\n{path}")

    def _open_prompts_kit(self) -> None:
        base_out = Path(self.out_dir_edit.text().strip() or str(RAIZ / "edicoes" / "flow_gerados"))
        self._open_local_artifact(
            base_out / "prompts_kit.txt",
            "Nenhum `prompts_kit.txt` foi gerado ainda nesta pasta de saída.",
        )

    def _open_failures_json(self) -> None:
        if self.profile is not None:
            p = self.profile.get_flow_failures_path()
        else:
            p = RAIZ / "edicoes" / "flow_falhas.json"
        self._open_local_artifact(
            p,
            "Nenhuma falha registrada ainda em `flow_falhas.json` para esta modelo.",
        )

    # ---------- Navegador Google Flow ----------

    def _open_flow_browser(self) -> None:
        if not flow_browser.has_playwright():
            QMessageBox.information(
                self,
                "Playwright necessário",
                "Instale o Playwright e o Chromium:\n"
                "pip install playwright && playwright install chromium",
            )
            return
        self._log(f"Abrindo Google Flow (sessão persistente em {self._session_dir()})…")
        self._run_async(
            lambda: self._get_driver().open_flow(),
            lambda _: self._log("Google Flow aberto. Faça login na conta Google e abra/crie um projeto."),
            lambda err: QMessageBox.warning(self, "Erro ao abrir Flow", err),
        )

    def _check_flow_session(self) -> None:
        if not flow_browser.has_playwright():
            self._set_badge(self.session_badge, "Sem Playwright", "warn")
            return
        self._run_async(
            lambda: self._get_driver().check_session(),
            lambda res: (
                self._set_badge(self.session_badge, "Flow ativo" if res[0] else "Login pendente", "ok" if res[0] else "warn"),
                self._log(res[1]),
            ),
            lambda err: (
                self._set_badge(self.session_badge, "Erro", "bad"),
                self._log(f"Erro ao verificar sessão: {err}"),
            ),
        )

    def _inspect_flow_dom(self) -> None:
        if not flow_browser.has_playwright():
            self._log("Playwright não instalado.")
            return
        self._log("🔎 Inspecionando DOM do Google Flow…")
        self._run_async(
            lambda: self._get_driver().inspect_dom(),
            lambda dump: self._log(f"--- DIAGNÓSTICO DOM ---\n{dump}\n-----------------------"),
            lambda err: self._log(f"Erro no diagnóstico DOM: {err}"),
        )

    # ---------- Motor de Fila ----------

    def _validate_ready(self) -> bool:
        if not flow_browser.has_playwright():
            QMessageBox.warning(self, "Playwright", "Instale o Playwright para automatizar o Google Flow.")
            return False
        if self.profile is None:
            QMessageBox.warning(self, "Perfil", "Selecione um perfil de modelo primeiro.")
            return False
        if not self.profile.sheet_photo or not Path(self.profile.sheet_photo).is_file():
            QMessageBox.warning(
                self,
                "Folha da modelo obrigatória",
                "Selecione a imagem Folha (Character Sheet) válida da modelo antes de iniciar.\n"
                "Regra operacional: sem folha anexada, o Flow não dispara gerações.",
            )
            return False
        if self.queue.next_pending() is None:
            QMessageBox.information(self, "Fila vazia", "Não há referências pendentes na fila.")
            return False
        return True

    def _start_queue(self) -> None:
        if not self._validate_ready():
            return
        self._running_queue = True
        self._paused = False
        self._cancelled = False
        self.btn_start.setEnabled(False)
        self.btn_test1.setEnabled(False)
        self.btn_pause.setEnabled(True)
        self.btn_pause.setText("⏸ Pausar")
        self.btn_cancel.setEnabled(True)
        self._dispatch_next(schedule_after=True)

    def _run_single_now(self) -> None:
        if not self._validate_ready():
            return
        self._running_queue = False
        self._paused = False
        self._cancelled = False
        self.btn_start.setEnabled(False)
        self.btn_test1.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self._dispatch_next(schedule_after=False)

    def _toggle_pause(self) -> None:
        self._paused = not self._paused
        if self._paused:
            self._set_badge(self.worker_badge, "Pausado", "warn")
            self.btn_pause.setText("▶ Retomar")
            self._log("Fila Flow pausada.")
        else:
            self._set_badge(self.worker_badge, "Aguardando", "warn")
            self.btn_pause.setText("⏸ Pausar")
            self._log("Fila Flow retomada.")

    def _cancel_queue(self) -> None:
        self._cancelled = True
        self._running_queue = False
        self._tick_timer.stop()
        self._finish_ui("Idle")
        self._log("Fila Flow cancelada pelo usuário.")

    def _finish_ui(self, state: str = "Idle") -> None:
        self._running_queue = False
        self._generating_now = False
        self._tick_timer.stop()
        self.btn_start.setEnabled(True)
        self.btn_test1.setEnabled(True)
        self.btn_pause.setEnabled(False)
        self.btn_cancel.setEnabled(False)
        self.countdown_lbl.setText("Próxima geração: —")
        self._set_badge(self.worker_badge, state, "ok" if state == "Idle" else "bad")

    def _schedule_next_or_finish(self) -> None:
        if self._cancelled or not self._running_queue:
            self._finish_ui("Idle")
            return
        if self.queue.next_pending() is None:
            self._finish_ui("Idle")
            self._log("✓ Todas as referências da fila foram processadas!")
            return
        delay = self.queue.compute_delay_seconds()
        self._countdown_sec = delay
        self._set_badge(self.worker_badge, "Aguardando", "warn")
        self._log(f"Aguardando {delay}s antes da próxima geração…")
        if not self._tick_timer.isActive():
            self._tick_timer.start()

    def _on_tick(self) -> None:
        if self._paused or self._generating_now or self._cancelled:
            return
        if self._countdown_sec > 0:
            self._countdown_sec -= 1
            self.countdown_lbl.setText(f"Próxima geração: {self._countdown_sec}s")
            return
        self._tick_timer.stop()
        self._dispatch_next(schedule_after=True)

    def _dispatch_next(self, schedule_after: bool) -> None:
        if self._cancelled:
            self._finish_ui("Idle")
            return
        nxt = self.queue.claim_next()
        if nxt is None:
            self._finish_ui("Idle")
            return
        assert self.profile is not None
        self._generating_now = True
        self._set_badge(self.worker_badge, "Gerando…", "warn")
        self._refresh_queue_list()
        self._autosave()

        sheet = self.profile.sheet_photo
        p34 = self.profile.portrait_3x4
        identity_anchor = self.profile.identity_prompt
        model_label = self.profile.name
        failures_path = self.profile.get_flow_failures_path()
        out_dir = self.out_dir_edit.text().strip() or str(self.profile.folder / "flow_gerados")
        cfg = self.queue.config
        claim_tok = nxt.claim_token

        def _work() -> tuple[str, list[str], str]:
            try:
                outs = flow_browser.generate_with_retries(
                    self._get_driver(),
                    nxt,
                    cfg,
                    sheet_photo=sheet,
                    portrait_3x4=p34,
                    out_dir=out_dir,
                    identity_anchor=identity_anchor,
                    model_label=model_label,
                    failures_json_path=failures_path,
                    log_cb=self._log_signal.emit,
                    status_cb=self._log_signal.emit,
                    cancel_cb=lambda: self._cancelled,
                )
                return ("ok", outs, "")
            except flow_browser.FlowBlockerDetected as exc:
                return ("blocker", [], str(exc))
            except flow_browser.FlowGenerationRefused as exc:
                return ("refused", [], str(exc))
            except Exception as exc:
                return ("error", [], str(exc))

        def _done(res: tuple[str, list[str], str]) -> None:
            kind, outs, err = res
            self._generating_now = False

            if kind == "ok":
                self.queue.release_claim(nxt.id, claim_tok, "done", output_paths=outs)
                self._log(f"✓ Gerado para {Path(nxt.ref_image).name}: {', '.join(Path(x).name for x in outs)}")
                if self.cb_auto_attach.isChecked() and self.profile is not None:
                    img_outs = [p for p in outs if Path(p).suffix.lower() in IMAGE_EXTS]
                    if img_outs:
                        profiles.attach_files(self.profile, img_outs, "photos")
                        self.profile_updated.emit(self.profile)
                if outs:
                    import app_bus

                    app_bus.get_bus().emit_media_attached(
                        outs,
                        kind="image",
                        source="flow",
                        target_tools=["trocar_foto", "criar_lote"],
                        profile_id=self.profile.id if self.profile else "",
                    )
                self._refresh_queue_list()
                self._autosave()
                if 0 <= self._current_idx < len(self.queue.items):
                    self._select_item(self._current_idx)
                if schedule_after:
                    self._schedule_next_or_finish()
                else:
                    self._finish_ui("Idle")
                return

            if kind == "blocker":
                self.queue.release_claim(nxt.id, claim_tok, "paused", error_log=err)
                self._refresh_queue_list()
                self._autosave()
                self._set_badge(self.session_badge, "Bloqueio/Login", "bad")
                self._log(f"⚠ {err}")
                if cfg.pause_on_auth_or_credits:
                    self._paused = True
                    self._set_badge(self.worker_badge, "Pausado", "bad")
                    self.btn_pause.setText("▶ Retomar")
                    QMessageBox.warning(self, "Google Flow pausado", err)
                    if not schedule_after:
                        self._finish_ui("Pausado")
                return

            # refused ou error pontual: marca failed e segue para a próxima referência
            self.queue.release_claim(nxt.id, claim_tok, "failed", error_log=err)
            self._refresh_queue_list()
            self._autosave()
            self._log(f"✗ Falha em {Path(nxt.ref_image).name}: {err}")
            if schedule_after and not self._cancelled:
                self._schedule_next_or_finish()
            else:
                self._finish_ui("Erro")

        def _fail(err: str) -> None:
            self._generating_now = False
            self.queue.release_claim(nxt.id, claim_tok, "failed", error_log=err)
            self._refresh_queue_list()
            self._autosave()
            self._finish_ui("Erro")
            self._log(f"✗ Erro inesperado: {err}")

        self._run_async(_work, _done, _fail)
