"""Aba 📤 Postador em Massa: fila multi-contas persistente, sessões Playwright isoladas e scheduler com jitter."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import shutil

from PySide6.QtCore import Qt, QThreadPool, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import app_logging
import gemini_helper
import ig_poster_browser
import poster_queue
import profiles
import ui_common

logger = app_logging.get_logger(__name__)

RAIZ = Path(__file__).resolve().parent
DEFAULT_SESSIONS_DIR = RAIZ / "poster_sessions"


class _AddAccountDialog(QDialog):
    """Diálogo compacto para adicionar uma conta do Instagram com proxy/economia de banda próprios."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Adicionar conta Instagram")
        self.resize(380, 210)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.handle_edit = QLineEdit()
        self.handle_edit.setPlaceholderText("@minha_conta")
        self.label_edit = QLineEdit()
        self.label_edit.setPlaceholderText("Rótulo opcional (ex.: Conta Principal)")
        self.proxy_edit = QLineEdit()
        self.proxy_edit.setPlaceholderText("Opcional: http://user:pass@host:port")
        self.cb_block = QCheckBox("Bloquear mídias pesadas fora do upload")
        self.cb_block.setChecked(True)
        form.addRow("Usuário / @handle:", self.handle_edit)
        form.addRow("Rótulo:", self.label_edit)
        form.addRow("Proxy:", self.proxy_edit)
        form.addRow("", self.cb_block)
        lay.addLayout(form)

        row = QHBoxLayout()
        row.addStretch(1)
        b_cancel = QPushButton("Cancelar")
        b_cancel.clicked.connect(self.reject)
        b_ok = QPushButton("Adicionar conta")
        b_ok.setObjectName("primary")
        b_ok.clicked.connect(self._confirm)
        row.addWidget(b_cancel)
        row.addWidget(b_ok)
        lay.addLayout(row)

    def _confirm(self) -> None:
        if not self.handle_edit.text().strip():
            QMessageBox.warning(self, "Campo obrigatório", "Informe o @handle ou nome da conta.")
            return
        self.accept()


class PosterPage(QWidget):
    """Aba Postador em Massa convergente em Playwright persistente com suporte Multi-Contas."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.profile: profiles.ModelProfile | None = None
        self.queue = poster_queue.PostQueue()
        self.queue_file: Path = RAIZ / "edicoes" / "poster_queue.json"
        self.pool = QThreadPool.globalInstance()
        self._active_workers: list[ui_common.Worker] = []

        # Pool de drivers Playwright isolados por account_id (1 sessão persistente por conta)
        self._drivers: dict[str, ig_poster_browser.PlaywrightInstagramDriver] = {}
        self._state: str = "Idle"
        self._countdown_sec: int = 0
        self._paused: bool = False
        self._cancelled: bool = False
        self._posting_now: bool = False
        self._current_item_id: str = ""
        self._visible_indices: list[int] = []

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(1000)
        self._tick_timer.timeout.connect(self._on_tick)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setHandleWidth(1)
        split.setChildrenCollapsible(False)

        # ==========================================================
        # COLUNA ESQUERDA: Fila Unificada + Filtro por Conta + Edição
        # ==========================================================
        left = QFrame()
        left.setMinimumWidth(260)
        left.setStyleSheet("QFrame { background: #161922; border: none; }")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(10, 10, 10, 10)
        ll.setSpacing(8)

        lbl_q = QLabel("Fila de Postagem (Reels)")
        lbl_q.setObjectName("section")
        ll.addWidget(lbl_q)

        row_add = QHBoxLayout()
        b_add_v = QPushButton("+ Vídeos (.mp4)")
        b_add_v.clicked.connect(self._add_videos)
        b_imp_p = QPushButton("Importar .reelsproj")
        b_imp_p.clicked.connect(self._import_reelsproj)
        row_add.addWidget(b_add_v)
        row_add.addWidget(b_imp_p)
        ll.addLayout(row_add)

        flt_row = QHBoxLayout()
        flt_row.addWidget(QLabel("Filtrar conta:"))
        self.account_filter = QComboBox()
        self.account_filter.currentIndexChanged.connect(self._refresh_queue_list)
        flt_row.addWidget(self.account_filter, 1)
        ll.addLayout(flt_row)

        self.queue_list = QListWidget()
        self.queue_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.queue_list.setWordWrap(True)
        self.queue_list.currentRowChanged.connect(self._on_select_item)
        ll.addWidget(self.queue_list, 2)

        row_ord = QHBoxLayout()
        b_up = QPushButton("▲")
        b_up.setToolTip("Subir")
        b_up.clicked.connect(self._move_up)
        b_dn = QPushButton("▼")
        b_dn.setToolTip("Descer")
        b_dn.clicked.connect(self._move_down)
        b_dup = QPushButton("Duplicar")
        b_dup.clicked.connect(self._duplicate_item)
        b_rem = QPushButton("Remover")
        b_rem.clicked.connect(self._remove_item)
        row_ord.addWidget(b_up)
        row_ord.addWidget(b_dn)
        row_ord.addWidget(b_dup)
        row_ord.addWidget(b_rem)
        ll.addLayout(row_ord)

        row_io = QHBoxLayout()
        b_save_q = QPushButton("Salvar Fila")
        b_save_q.clicked.connect(self._save_queue_dialog)
        b_load_q = QPushButton("Carregar Fila")
        b_load_q.clicked.connect(self._load_queue_dialog)
        row_io.addWidget(b_save_q)
        row_io.addWidget(b_load_q)
        ll.addLayout(row_io)

        c_ed, el_ed = ui_common.card("Edição rápida do item")
        el_ed.addWidget(QLabel("Legenda do post"))
        self.cap_edit = QTextEdit()
        self.cap_edit.setMaximumHeight(66)
        self.cap_edit.textChanged.connect(self._on_item_text_edited)
        el_ed.addWidget(self.cap_edit)
        el_ed.addWidget(QLabel("1º Comentário (opcional — CTA/ponte)"))
        row_com = QHBoxLayout()
        self.comment_edit = QLineEdit()
        self.comment_edit.setPlaceholderText("Ex.: O link tá na bio 🔗")
        self.comment_edit.textChanged.connect(self._on_item_text_edited)
        b_com_all = QPushButton("Aplicar a todos")
        b_com_all.setToolTip("Copia este 1º comentário para todos os vídeos da fila")
        b_com_all.clicked.connect(self._apply_comment_to_all)
        row_com.addWidget(self.comment_edit, 1)
        row_com.addWidget(b_com_all)
        el_ed.addLayout(row_com)

        b_opt_gem = QPushButton("✨  Otimizar fila com Gemini")
        b_opt_gem.setObjectName("gemini")
        b_opt_gem.clicked.connect(self._optimize_with_gemini)
        el_ed.addWidget(b_opt_gem)

        self.item_err_lbl = QLabel("")
        self.item_err_lbl.setStyleSheet("color: #F87171; font-size: 8.5pt;")
        self.item_err_lbl.setWordWrap(True)
        el_ed.addWidget(self.item_err_lbl)
        ll.addWidget(c_ed)

        split.addWidget(left)

        # ==========================================================
        # CENTRO: Gestão Multi-Contas Playwright + Logs
        # ==========================================================
        center = QFrame()
        center.setStyleSheet("QFrame { background: #0B0D12; border: none; }")
        cl = QVBoxLayout(center)
        cl.setContentsMargins(12, 10, 12, 10)
        cl.setSpacing(8)

        nav_bar = QHBoxLayout()
        self.session_lbl = QLabel("Sessão Playwright: padrão")
        self.session_lbl.setStyleSheet("color: #93C5FD; font-weight: 600;")
        self.btn_open_ig = QPushButton("🌐 Abrir Instagram (Login)")
        self.btn_open_ig.setObjectName("primary")
        self.btn_open_ig.clicked.connect(self._open_instagram)
        self.btn_check_ig = QPushButton("🔄 Verificar Sessão")
        self.btn_check_ig.clicked.connect(self._check_session)
        self.session_status_lbl = ui_common.badge("Aguardando", "neutral")
        nav_bar.addWidget(self.session_lbl, 1)
        nav_bar.addWidget(self.btn_open_ig)
        nav_bar.addWidget(self.btn_check_ig)
        nav_bar.addWidget(self.session_status_lbl)
        cl.addLayout(nav_bar)

        # Painel de Contas Isoladas (Multi-Contas)
        c_acc, al = ui_common.card("Contas Instagram (Sessões Playwright Isoladas)")
        acc_btns = QHBoxLayout()
        b_add_acc = QPushButton("+ Conta")
        b_add_acc.clicked.connect(self._add_account_dialog)
        self.btn_toggle_acc = QPushButton("⏸ Pausar / Reativar")
        self.btn_toggle_acc.clicked.connect(self._toggle_selected_account)
        b_dist = QPushButton("⚖ Distribuir Fila")
        b_dist.setToolTip("Distribui itens pendentes por menor carga entre contas ativas (round-robin)")
        b_dist.clicked.connect(self._distribute_queue)
        b_del_acc = QPushButton("Remover")
        b_del_acc.clicked.connect(self._remove_selected_account)
        acc_btns.addWidget(b_add_acc)
        acc_btns.addWidget(self.btn_toggle_acc)
        acc_btns.addWidget(b_dist)
        acc_btns.addWidget(b_del_acc)
        al.addLayout(acc_btns)

        self.accounts_list = QListWidget()
        self.accounts_list.setMaximumHeight(165)
        self.accounts_list.currentRowChanged.connect(self._on_select_account)
        al.addWidget(self.accounts_list)

        self.driver_info_lbl = QLabel(
            "Backend: Playwright Chromium persistente (sem QtWebEngine / zero vazamento de páginas).\n"
            "Cada conta mantém cookies e pasta próprios em perfis/<modelo>/ig_accounts/<conta>/."
        )
        self.driver_info_lbl.setWordWrap(True)
        self.driver_info_lbl.setStyleSheet("color: #8E94A5; font-size: 8.4pt;")
        al.addWidget(self.driver_info_lbl)
        cl.addWidget(c_acc)

        log_hdr = QLabel("Log de Eventos")
        log_hdr.setObjectName("section")
        cl.addWidget(log_hdr)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setStyleSheet(
            "background: #0F1117; border: 1px solid #2A2F3D; border-radius: 8px; "
            "font-family: monospace; font-size: 8.5pt;"
        )
        cl.addWidget(self.log_view, 2)

        split.addWidget(center)

        # ==========================================================
        # DIREITA: Motor de Publicação Espaçada (Scheduler + Jitter)
        # ==========================================================
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        right_scroll.setMinimumWidth(260)

        right = QFrame()
        right.setStyleSheet("QFrame { background: #161922; border: none; }")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(12, 10, 12, 12)
        rl.setSpacing(10)

        c_st, sl = ui_common.card("Status do Postador")
        self.worker_badge = ui_common.badge("Idle", "neutral")
        self.countdown_lbl = QLabel("Próxima postagem: —")
        self.countdown_lbl.setStyleSheet("font-size: 11pt; font-weight: 700; color: #F1F3F9;")
        sl.addWidget(self.worker_badge)
        sl.addWidget(self.countdown_lbl)
        rl.addWidget(c_st)

        c_cfg, cfgl = ui_common.card("Intervalo e Segurança")
        self.spin_min = QSpinBox()
        self.spin_min.setRange(1, 720)
        self.spin_min.setValue(self.queue.config.min_interval_minutes)
        self.spin_min.setSuffix(" min")
        self.spin_max = QSpinBox()
        self.spin_max.setRange(1, 720)
        self.spin_max.setValue(self.queue.config.max_interval_minutes)
        self.spin_max.setSuffix(" min")
        self.spin_jit = QSpinBox()
        self.spin_jit.setRange(0, 1800)
        self.spin_jit.setValue(self.queue.config.jitter_seconds)
        self.spin_jit.setSuffix(" s")
        self.spin_retries = QSpinBox()
        self.spin_retries.setRange(0, 5)
        self.spin_retries.setValue(self.queue.config.max_retries)

        self.cb_pause_chal = QCheckBox("Pausar conta em desafio/checkpoint")
        self.cb_pause_chal.setChecked(self.queue.config.pause_on_challenge)
        self.cb_block_media = QCheckBox("Bloquear mídias pesadas")
        self.cb_block_media.setChecked(self.queue.config.block_heavy_media)
        self.proxy_edit = QLineEdit()
        self.proxy_edit.setPlaceholderText("Proxy global opcional (http://user:pass@host:port)")

        for w in (self.spin_min, self.spin_max, self.spin_jit, self.spin_retries):
            w.valueChanged.connect(self._sync_config_from_ui)
        self.cb_pause_chal.toggled.connect(self._sync_config_from_ui)
        self.cb_block_media.toggled.connect(self._sync_config_from_ui)
        self.proxy_edit.textChanged.connect(self._sync_config_from_ui)

        cfgl.addWidget(QLabel("Intervalo mínimo (min)"))
        cfgl.addWidget(self.spin_min)
        cfgl.addWidget(QLabel("Intervalo máximo (min)"))
        cfgl.addWidget(self.spin_max)
        cfgl.addWidget(QLabel("Jitter aleatório (± seg)"))
        cfgl.addWidget(self.spin_jit)
        cfgl.addWidget(QLabel("Tentativas (retry)"))
        cfgl.addWidget(self.spin_retries)
        cfgl.addWidget(self.cb_pause_chal)
        cfgl.addWidget(self.cb_block_media)
        cfgl.addWidget(QLabel("Proxy padrão"))
        cfgl.addWidget(self.proxy_edit)
        rl.addWidget(c_cfg)

        self.btn_start = QPushButton("▶  Iniciar Fila")
        self.btn_start.setObjectName("primary")
        self.btn_start.setMinimumHeight(36)
        self.btn_start.clicked.connect(self._start_queue)

        self.btn_pause = QPushButton("⏸  Pausar")
        self.btn_pause.clicked.connect(self._toggle_pause)
        self.btn_pause.setEnabled(False)

        self.btn_now = QPushButton("⚡  Postar Próximo Agora (Teste)")
        self.btn_now.clicked.connect(self._post_next_now)

        self.btn_cancel = QPushButton("⏹  Cancelar")
        self.btn_cancel.clicked.connect(self._cancel_queue)
        self.btn_cancel.setEnabled(False)

        rl.addWidget(self.btn_start)
        rl.addWidget(self.btn_pause)
        rl.addWidget(self.btn_now)
        rl.addWidget(self.btn_cancel)
        rl.addStretch(1)

        right_scroll.setWidget(right)
        split.addWidget(right_scroll)
        split.setSizes([285, 455, 280])
        root.addWidget(split)

        if self.queue_file.exists():
            self._load_queue_path(self.queue_file)
        else:
            self._ensure_default_account()
            self._refresh_accounts_ui()

    # ---------- Multi-Contas e Drivers Playwright ----------

    def _ensure_default_account(self) -> poster_queue.AccountConfig:
        if not self.queue.accounts:
            lbl = self.profile.name if self.profile is not None else "Principal"
            acc = self.queue.add_account(
                handle=lbl.lower().replace(" ", "_"),
                label=lbl,
                proxy_server=self.queue.config.proxy_server,
                block_heavy_media=self.queue.config.block_heavy_media,
                account_id="principal",
            )
            self._autosave()
            return acc
        return self.queue.accounts[0]

    def _selected_account(self) -> poster_queue.AccountConfig:
        row = self.accounts_list.currentRow()
        if 0 <= row < len(self.queue.accounts):
            return self.queue.accounts[row]
        return self._ensure_default_account()

    def _account_session_dir(self, account_id: str) -> Path:
        aid = account_id or "principal"
        if self.profile is not None:
            dst = self.profile.get_account_session_dir(aid)
            # Migração transparente da estrutura legada `ig_browser/` para `ig_accounts/principal/`
            legacy = self.profile.folder / "ig_browser"
            if aid == "principal" and legacy.exists() and not dst.exists():
                try:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(legacy, dst, dirs_exist_ok=True)
                    logger.info("Sessão legada ig_browser migrada para %s", dst)
                except Exception as exc:
                    logger.warning("Falha ao migrar ig_browser legado: %s", exc)
            return dst
        return DEFAULT_SESSIONS_DIR / aid

    def _get_driver(self, account_id: str = "") -> ig_poster_browser.PlaywrightInstagramDriver:
        acc = self.queue.get_account(account_id) if account_id else self._selected_account()
        if acc is None:
            acc = self._ensure_default_account()
        aid = acc.account_id
        drv = self._drivers.get(aid)
        if drv is None:
            proxy = (acc.proxy_server or self.queue.config.proxy_server or "").strip()
            block_media = bool(acc.block_heavy_media if acc.block_heavy_media is not None else self.queue.config.block_heavy_media)
            drv = ig_poster_browser.PlaywrightInstagramDriver(
                session_dir=self._account_session_dir(aid),
                proxy_server=proxy,
                block_heavy_media=block_media,
                headless=False,
            )
            self._drivers[aid] = drv
        return drv

    def _close_all_drivers(self) -> None:
        for aid, drv in list(self._drivers.items()):
            try:
                drv.close()
            except Exception as exc:
                logger.warning("Falha ao fechar driver Playwright da conta '%s': %s", aid, exc)
        self._drivers.clear()

    def _refresh_accounts_ui(self) -> None:
        self._ensure_default_account()
        cur_row = self.accounts_list.currentRow()
        cur_flt = self.account_filter.currentData()

        self.accounts_list.blockSignals(True)
        self.accounts_list.clear()
        status_icons = {"active": "🟢", "paused": "⏸", "checkpoint": "🔴"}
        for acc in self.queue.accounts:
            ic = status_icons.get(acc.status, "•")
            last_txt = acc.last_posted_at[-8:] if acc.last_posted_at else "sem post"
            pending_n = sum(
                1
                for it in self.queue.items
                if it.assigned_account_id == acc.account_id and it.status in ("queued", "paused", "running")
            )
            self.accounts_list.addItem(
                QListWidgetItem(f"{ic} {acc.label} (@{acc.handle or acc.account_id}) [{acc.status}] • {pending_n} fila • últ: {last_txt}")
            )
        self.accounts_list.blockSignals(False)
        if 0 <= cur_row < len(self.queue.accounts):
            self.accounts_list.setCurrentRow(cur_row)
        elif self.queue.accounts:
            self.accounts_list.setCurrentRow(0)

        self.account_filter.blockSignals(True)
        self.account_filter.clear()
        self.account_filter.addItem("Todas as contas", "")
        for acc in self.queue.accounts:
            self.account_filter.addItem(f"{acc.label} (@{acc.handle or acc.account_id})", acc.account_id)
        idx = self.account_filter.findData(cur_flt)
        self.account_filter.setCurrentIndex(idx if idx >= 0 else 0)
        self.account_filter.blockSignals(False)
        self._on_select_account(self.accounts_list.currentRow())

    def _on_select_account(self, row: int) -> None:
        if 0 <= row < len(self.queue.accounts):
            acc = self.queue.accounts[row]
            self.session_lbl.setText(f"Sessão Playwright: {acc.label} (@{acc.handle or acc.account_id})")
            self.btn_toggle_acc.setText("▶ Reativar" if acc.status != "active" else "⏸ Pausar")

    def _add_account_dialog(self) -> None:
        dlg = _AddAccountDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        acc = self.queue.add_account(
            handle=dlg.handle_edit.text().strip(),
            label=dlg.label_edit.text().strip(),
            proxy_server=dlg.proxy_edit.text().strip(),
            block_heavy_media=dlg.cb_block.isChecked(),
        )
        self.queue.distribute_pending(only_unassigned=True)
        self._refresh_accounts_ui()
        self._refresh_queue_list()
        self._autosave()
        self._log(f"Conta adicionada: {acc.label} (@{acc.handle}) — sessão isolada pronta.")

    def _toggle_selected_account(self) -> None:
        acc = self._selected_account()
        new_st = "active" if acc.status != "active" else "paused"
        self.queue.set_account_status(acc.account_id, new_st, redistribute=True)
        self._refresh_accounts_ui()
        self._refresh_queue_list()
        self._autosave()
        self._log(f"Conta {acc.label} alterada para '{new_st}'.")

    def _remove_selected_account(self) -> None:
        if len(self.queue.accounts) <= 1:
            QMessageBox.information(self, "Conta única", "Mantenha ao menos 1 conta ativa no Postador.")
            return
        acc = self._selected_account()
        drv = self._drivers.pop(acc.account_id, None)
        if drv is not None:
            drv.close()
        self.queue.remove_account(acc.account_id, redistribute=True)
        self._refresh_accounts_ui()
        self._refresh_queue_list()
        self._autosave()
        self._log(f"Conta removida: {acc.label}. Itens pendentes redistribuídos.")

    def _distribute_queue(self) -> None:
        changed = self.queue.distribute_pending(only_unassigned=False)
        self._refresh_accounts_ui()
        self._refresh_queue_list()
        self._autosave()
        self._log(f"Fila redistribuída por menor carga entre contas ativas ({changed} item(ns) atualizado(s)).")

    # ---------- Sessão Instagram (Playwright) ----------

    def _open_instagram(self) -> None:
        if not ig_poster_browser.has_playwright():
            QMessageBox.information(
                self,
                "Playwright necessário",
                "Instale o Playwright para automação de upload:\n"
                "pip install playwright && playwright install chromium",
            )
            return
        acc = self._selected_account()
        self._log(f"Abrindo Chromium persistente para {acc.label} em {self._account_session_dir(acc.account_id)}…")
        ui_common.run_async_worker(
            self.pool,
            self._active_workers,
            lambda: self._get_driver(acc.account_id).open_login(),
            on_done=lambda _: self._log(f"Instagram aberto para {acc.label}. Conclua o login/2FA manualmente."),
            on_error=lambda err: QMessageBox.warning(self, "Erro no navegador", err),
        )

    def _check_session(self) -> None:
        if not ig_poster_browser.has_playwright():
            ui_common.set_status_badge(self.session_status_lbl, "Sem Playwright", "warn")
            return
        acc = self._selected_account()
        ui_common.set_status_badge(self.session_status_lbl, "Verificando…", "warn")

        def _done(res: tuple[bool, str]) -> None:
            ok, msg = res
            ui_common.set_status_badge(self.session_status_lbl, "Sessão ativa" if ok else "Login pendente", "ok" if ok else "warn")
            self._log(f"[{acc.label}] {msg}")

        def _err(err: str) -> None:
            ui_common.set_status_badge(self.session_status_lbl, "Erro", "bad")
            self._log(f"[{acc.label}] Erro ao verificar sessão: {err}")

        ui_common.run_async_worker(
            self.pool,
            self._active_workers,
            lambda: self._get_driver(acc.account_id).check_session(),
            on_done=_done,
            on_error=_err,
        )

    # ---------- Perfil e Fila ----------

    def set_profile(self, prof: profiles.ModelProfile | None) -> None:
        self.profile = prof
        self._close_all_drivers()
        if prof is not None:
            self.queue_file = prof.folder / "poster_queue.json"
        else:
            self.queue_file = RAIZ / "edicoes" / "poster_queue.json"
        if self.queue_file.exists():
            self._load_queue_path(self.queue_file)
        else:
            self.queue = poster_queue.PostQueue()
            self._ensure_default_account()
            self._sync_ui_from_config()
            self._refresh_accounts_ui()
            self._refresh_queue_list()

    def _add_videos(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "Selecionar vídeos .mp4", "", "Vídeos (*.mp4 *.mov *.m4v)"
        )
        if files:
            self.enqueue_media_paths(files)

    def enqueue_media_paths(self, paths: list[str], *, caption: str = "", first_comment: str = "") -> int:
        """Anexa vídeos à fila do Postador sem duplicar `video_path` já enfileirado."""
        existing = {str(Path(it.video_path).resolve()) for it in self.queue.items if it.video_path}
        fresh: list[str] = []
        for p in paths:
            if not p:
                continue
            rp = str(Path(p).resolve())
            if rp not in existing and Path(p).is_file():
                existing.add(rp)
                fresh.append(str(p))
        if not fresh:
            return 0
        added = self.queue.add_videos(fresh, caption=caption, first_comment=first_comment)
        self._refresh_accounts_ui()
        self._refresh_queue_list()
        self._autosave()
        try:
            import app_bus

            app_bus.get_bus().emit_queue_updated(
                "postador",
                len(self.queue.items),
                summary=f"+{len(added)} vídeo(s) anexado(s)",
                source="postador",
            )
        except Exception as exc:
            logger.debug("Falha ao emitir queue_updated no app_bus: %s", exc)
        return len(added)

    def stop_timers(self) -> None:
        """Fase 1 do shutdown ordenado: interrompe timers ativos da aba Postador."""
        if self._tick_timer.isActive():
            self._tick_timer.stop()

    def shutdown(self) -> None:
        """Encerra drivers Playwright isolados e persiste fila atomicamente."""
        self.stop_timers()
        self._cancelled = True
        self._paused = True
        self._posting_now = False
        self._close_all_drivers()
        try:
            self._autosave()
        except Exception as exc:
            logger.warning("Falha ao salvar fila do Postador no shutdown: %s", exc)

    def _import_reelsproj(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Importar de projeto .reelsproj", "", "Projeto (*.reelsproj)"
        )
        if not path:
            return
        try:
            added = self.queue.import_from_reelsproj(path)
            self.queue.distribute_pending(only_unassigned=True)
            self._refresh_accounts_ui()
            self._refresh_queue_list()
            self._autosave()
            self._log(f"{len(added)} vídeos importados de {Path(path).name}.")
        except Exception as exc:
            QMessageBox.warning(self, "Erro ao importar", str(exc))

    def _save_queue_dialog(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Salvar fila", str(self.queue_file), "JSON (*.json)")
        if path:
            self.queue.save(path)
            self._log(f"Fila salva em {path}.")

    def _load_queue_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Carregar fila", str(self.queue_file.parent), "JSON (*.json)")
        if path:
            self._load_queue_path(Path(path))

    def _load_queue_path(self, path: Path) -> None:
        try:
            self.queue = poster_queue.PostQueue.load(path)
            self._ensure_default_account()
            self._sync_ui_from_config()
            self._refresh_accounts_ui()
            self._refresh_queue_list()
            self._log(f"Fila carregada ({len(self.queue.items)} itens, {len(self.queue.accounts)} conta(s)).")
        except Exception as exc:
            self._log(f"Erro ao carregar fila: {exc}")

    def _autosave(self) -> None:
        try:
            self.queue.save(self.queue_file)
        except Exception as exc:
            logger.warning("Falha no autosave da fila do Postador: %s", exc)

    def _item_by_row(self, row: int) -> tuple[int, poster_queue.QueueItem | None]:
        if 0 <= row < len(self._visible_indices):
            real_idx = self._visible_indices[row]
            if 0 <= real_idx < len(self.queue.items):
                return real_idx, self.queue.items[real_idx]
        return -1, None

    def _refresh_queue_list(self) -> None:
        flt_acc = self.account_filter.currentData() or ""
        cur_id = self._current_item_id
        self.queue_list.blockSignals(True)
        self.queue_list.clear()
        self._visible_indices.clear()

        icons = {"queued": "🕒", "running": "🚀", "posted": "✅", "failed": "❌", "paused": "⏸"}
        selected_row = -1
        for real_idx, it in enumerate(self.queue.items):
            if flt_acc and it.assigned_account_id != flt_acc:
                continue
            self._visible_indices.append(real_idx)
            ic = icons.get(it.status, "•")
            name = Path(it.video_path).name if it.video_path else "(sem vídeo)"
            acc = self.queue.get_account(it.assigned_account_id)
            acc_tag = f"@{acc.handle or acc.account_id}" if acc is not None else "sem conta"
            extra = it.posted_at or it.scheduled_for or it.status
            self.queue_list.addItem(
                QListWidgetItem(f"{ic} {real_idx + 1}. {name}  [{it.status}] • {acc_tag}\n    {extra}")
            )
            if it.id == cur_id:
                selected_row = len(self._visible_indices) - 1

        self.queue_list.blockSignals(False)
        if selected_row >= 0:
            self.queue_list.setCurrentRow(selected_row)
        elif self._visible_indices:
            self.queue_list.setCurrentRow(0)
        else:
            self._on_select_item(-1)

    def _on_select_item(self, row: int) -> None:
        _, it = self._item_by_row(row)
        if it is None:
            self._current_item_id = ""
            self.cap_edit.blockSignals(True)
            self.comment_edit.blockSignals(True)
            self.cap_edit.clear()
            self.comment_edit.clear()
            self.item_err_lbl.clear()
            self.cap_edit.blockSignals(False)
            self.comment_edit.blockSignals(False)
            return
        self._current_item_id = it.id
        self.cap_edit.blockSignals(True)
        self.comment_edit.blockSignals(True)
        self.cap_edit.setPlainText(it.caption)
        self.comment_edit.setText(it.first_comment)
        self.item_err_lbl.setText(it.error_log)
        self.cap_edit.blockSignals(False)
        self.comment_edit.blockSignals(False)

    def _on_item_text_edited(self) -> None:
        _, it = self._item_by_row(self.queue_list.currentRow())
        if it is None:
            return
        it.caption = self.cap_edit.toPlainText()
        it.first_comment = self.comment_edit.text()
        self._autosave()

    def _move_up(self) -> None:
        real_idx, it = self._item_by_row(self.queue_list.currentRow())
        if it is None:
            return
        self.queue.move_up(real_idx)
        self._refresh_queue_list()
        self._autosave()

    def _move_down(self) -> None:
        real_idx, it = self._item_by_row(self.queue_list.currentRow())
        if it is None:
            return
        self.queue.move_down(real_idx)
        self._refresh_queue_list()
        self._autosave()

    def _duplicate_item(self) -> None:
        real_idx, it = self._item_by_row(self.queue_list.currentRow())
        if it is None:
            return
        dup = self.queue.duplicate(real_idx)
        if dup is not None:
            self._current_item_id = dup.id
            self._refresh_queue_list()
            self._autosave()

    def _remove_item(self) -> None:
        real_idx, it = self._item_by_row(self.queue_list.currentRow())
        if it is None:
            return
        if it.status == "running":
            QMessageBox.information(self, "Item em execução", "Não é possível remover um item que está sendo publicado.")
            return
        self.queue.remove(real_idx)
        self._refresh_accounts_ui()
        self._refresh_queue_list()
        self._autosave()

    # ---------- Config & Scheduler ----------

    def _sync_config_from_ui(self) -> None:
        cfg = self.queue.config
        cfg.min_interval_minutes = self.spin_min.value()
        cfg.max_interval_minutes = max(cfg.min_interval_minutes, self.spin_max.value())
        cfg.jitter_seconds = self.spin_jit.value()
        cfg.max_retries = self.spin_retries.value()
        cfg.pause_on_challenge = self.cb_pause_chal.isChecked()
        cfg.block_heavy_media = self.cb_block_media.isChecked()
        cfg.proxy_server = self.proxy_edit.text().strip()
        self._autosave()

    def _sync_ui_from_config(self) -> None:
        cfg = self.queue.config
        widgets = (
            self.spin_min, self.spin_max, self.spin_jit, self.spin_retries,
            self.cb_pause_chal, self.cb_block_media, self.proxy_edit,
        )
        for w in widgets:
            w.blockSignals(True)
        self.spin_min.setValue(cfg.min_interval_minutes)
        self.spin_max.setValue(cfg.max_interval_minutes)
        self.spin_jit.setValue(cfg.jitter_seconds)
        self.spin_retries.setValue(cfg.max_retries)
        self.cb_pause_chal.setChecked(cfg.pause_on_challenge)
        self.cb_block_media.setChecked(cfg.block_heavy_media)
        self.proxy_edit.setText(cfg.proxy_server)
        for w in widgets:
            w.blockSignals(False)

    def _set_worker_state(self, state: str, kind: str = "neutral") -> None:
        self._state = state
        ui_common.set_status_badge(self.worker_badge, state, kind)

    def _log(self, msg: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_view.appendPlainText(f"[{ts}] {msg}")

    def _apply_comment_to_all(self) -> None:
        if not self.queue.items:
            return
        txt = self.comment_edit.text()
        n = self.queue.apply_comment_to_all(txt, only_pending=False)
        self._refresh_queue_list()
        self._autosave()
        self._log(f"1º comentário aplicado a {n} vídeos da fila.")

    def _optimize_with_gemini(self) -> None:
        if not self.queue.items:
            QMessageBox.information(self, "Fila vazia", "Adicione vídeos à fila antes de otimizar.")
            return
        prof = self.profile
        items_data = [
            {"video_path": it.video_path, "caption": it.caption, "first_comment": it.first_comment}
            for it in self.queue.items
        ]
        self._log("⏳ Otimizando legendas e 1º comentários com Gemini…")

        def _done(res: dict) -> None:
            updated = 0
            for entry in res.get("items") or []:
                try:
                    idx = int(entry.get("idx"))
                except (TypeError, ValueError):
                    continue
                if 0 <= idx < len(self.queue.items):
                    if entry.get("caption"):
                        self.queue.items[idx].caption = str(entry["caption"])
                    if entry.get("first_comment"):
                        self.queue.items[idx].first_comment = str(entry["first_comment"])
                    updated += 1
            self._on_select_item(self.queue_list.currentRow())
            self._refresh_queue_list()
            self._autosave()
            self._log(f"✓ Gemini otimizou {updated} itens da fila.")
            dicas = "\n• ".join(res.get("dicas") or [])
            if dicas:
                QMessageBox.information(self, "Otimização Gemini", f"✓ {updated} itens otimizados.\n\nDicas:\n• {dicas}")

        ui_common.run_async_worker(
            self.pool,
            self._active_workers,
            lambda: gemini_helper.optimize_poster_queue(prof, items_data),
            on_done=_done,
            on_error=lambda err: (self._log(f"Erro Gemini: {err}"), QMessageBox.warning(self, "Gemini", err)),
        )

    def _pick_ready_account(self) -> poster_queue.AccountConfig | None:
        actives = self.queue.active_accounts()
        if not actives:
            return None
        # Prioriza conta ativa que tenha item pendente atribuído (ou menor carga)
        for acc in actives:
            if self.queue.next_pending(account_id=acc.account_id) is not None:
                return acc
        return actives[0]

    def _start_queue(self) -> None:
        self._ensure_default_account()
        if not self.queue.active_accounts():
            QMessageBox.warning(self, "Sem contas ativas", "Reative ao menos uma conta antes de iniciar a fila.")
            return
        self.queue.distribute_pending(only_unassigned=True)
        self._refresh_accounts_ui()
        self._refresh_queue_list()
        if self.queue.next_pending() is None:
            QMessageBox.information(self, "Fila vazia", "Não há vídeos pendentes na fila.")
            return
        self._cancelled = False
        self._paused = False
        self.btn_start.setEnabled(False)
        self.btn_pause.setEnabled(True)
        self.btn_pause.setText("⏸  Pausar")
        self.btn_cancel.setEnabled(True)

        if ig_poster_browser.has_playwright():
            acc = self._pick_ready_account() or self._selected_account()
            self._set_worker_state("Verificando último post…", "warn")
            self._log(f"[{acc.label}] Verificando horário do último post no Instagram via Playwright…")

            def _after_check(dt_local) -> None:
                if self._cancelled:
                    self._finish_queue("Idle")
                    return
                if dt_local is not None:
                    iso = dt_local.isoformat(timespec="seconds")
                    cur_local = self.queue.get_last_posted_at(account_id=acc.account_id)
                    if cur_local is None or dt_local > cur_local:
                        acc.last_posted_at = iso
                        self.queue.last_posted_at = iso
                        self._autosave()
                    mins = max(0, int((datetime.now() - dt_local).total_seconds() // 60))
                    self._log(f"[{acc.label}] Último post no Instagram: {dt_local.strftime('%d/%m %H:%M')} (há {mins} min).")
                else:
                    self._log(f"[{acc.label}] Usando registro local de último post.")
                self._schedule_or_finish()

            ui_common.run_async_worker(
                self.pool,
                self._active_workers,
                lambda: self._get_driver(acc.account_id).get_last_post_time(),
                on_done=_after_check,
                on_error=lambda err: (self._log(f"Aviso ao checar último post ({err}); seguindo com registro local."), self._schedule_or_finish()),
            )
        else:
            self._schedule_or_finish()

    def _schedule_or_finish(self) -> None:
        if self._cancelled:
            self._finish_queue("Idle")
            return
        acc = self._pick_ready_account()
        if acc is None:
            self._finish_queue("Pausado")
            self._log("⚠ Nenhuma conta ativa disponível para postagem.")
            return
        nxt = self.queue.next_pending(account_id=acc.account_id)
        if nxt is None:
            self._finish_queue("Idle")
            self._log("Todos os vídeos da fila foram processados.")
            return
        overdue, elapsed_min = self.queue.is_overdue_for_post(account_id=acc.account_id)
        if overdue:
            self._log(
                f"⏰ [{acc.label}] Último post foi há {elapsed_min} min (≥ máx {self.queue.config.max_interval_minutes} min). "
                f"Postando imediatamente ({Path(nxt.video_path).name})!"
            )
            self._post_next_now(schedule_after=True, account_id=acc.account_id)
            return
        nxt, delay = self.queue.schedule_next_item(account_id=acc.account_id)
        if nxt is None:
            self._finish_queue("Idle")
            return
        self._countdown_sec = delay
        self._set_worker_state("Aguardando janela", "warn")
        self._refresh_accounts_ui()
        self._refresh_queue_list()
        self._autosave()
        self._log(f"[{acc.label}] Próximo agendado ({Path(nxt.video_path).name}) em {delay // 60}m {delay % 60}s.")
        if not self._tick_timer.isActive():
            self._tick_timer.start()

    def _on_tick(self) -> None:
        if self._paused or self._posting_now or self._cancelled:
            return
        if self._countdown_sec > 0:
            self._countdown_sec -= 1
            m, s = divmod(self._countdown_sec, 60)
            h, m = divmod(m, 60)
            self.countdown_lbl.setText(f"Próxima postagem: {h:02d}:{m:02d}:{s:02d}")
            return
        self._tick_timer.stop()
        self._post_next_now(schedule_after=True)

    def _toggle_pause(self) -> None:
        self._paused = not self._paused
        if self._paused:
            self._set_worker_state("Pausado", "warn")
            self.btn_pause.setText("▶  Retomar")
            self._log("Fila pausada pelo usuário.")
        else:
            self._set_worker_state("Aguardando janela", "warn")
            self.btn_pause.setText("⏸  Pausar")
            self._log("Fila retomada.")

    def _cancel_queue(self) -> None:
        self._cancelled = True
        self._tick_timer.stop()
        self._finish_queue("Idle")
        self._log("Fila cancelada.")

    def _finish_queue(self, state: str) -> None:
        self._tick_timer.stop()
        self._countdown_sec = 0
        self.countdown_lbl.setText("Próxima postagem: —")
        self._set_worker_state(state, "neutral")
        self.btn_start.setEnabled(True)
        self.btn_pause.setEnabled(False)
        self.btn_cancel.setEnabled(False)

    def _post_next_now(self, schedule_after: bool = False, account_id: str = "") -> None:
        if self._posting_now:
            return
        if not ig_poster_browser.has_playwright():
            QMessageBox.warning(
                self,
                "Playwright necessário",
                "Instale o Playwright para publicar automaticamente:\n"
                "pip install playwright && playwright install chromium",
            )
            return

        acc = self.queue.get_account(account_id) if account_id else (self._pick_ready_account() or self._selected_account())
        if acc is None or acc.status != "active":
            QMessageBox.warning(self, "Sem conta ativa", "Nenhuma conta ativa disponível para postagem.")
            return

        nxt = self.queue.claim_next_for_account(acc.account_id)
        if nxt is None:
            QMessageBox.information(self, "Sem pendentes", "Não há vídeos pendentes disponíveis para esta conta.")
            return

        self._posting_now = True
        claim_tok = nxt.claim_token
        self._set_worker_state(f"Fazendo upload ({acc.label})", "warn")
        self._refresh_accounts_ui()
        self._refresh_queue_list()
        self._autosave()

        driver = self._get_driver(acc.account_id)
        cfg = self.queue.config
        logs: list[str] = []

        def _work() -> str:
            ig_poster_browser.publish_with_retries(
                driver,
                nxt,
                cfg,
                log_cb=logs.append,
                cancel_cb=lambda: self._cancelled,
            )
            return datetime.now().isoformat(timespec="seconds")

        def _done(ts: str) -> None:
            self._posting_now = False
            for msg in logs:
                self._log(f"[{acc.label}] {msg}")
            self.queue.release_claim(nxt.id, claim_tok, "posted", posted_at=ts)
            self._log(f"✓ [{acc.label}] Publicado: {Path(nxt.video_path).name}")
            self._refresh_accounts_ui()
            self._refresh_queue_list()
            self._autosave()
            if schedule_after and not self._cancelled and not self._paused:
                self._schedule_or_finish()
            else:
                self._set_worker_state("Idle", "ok")

        def _fail(err: str) -> None:
            self._posting_now = False
            for msg in logs:
                self._log(f"[{acc.label}] {msg}")
            is_challenge = any(k in err.lower() for k in ("checkpoint", "login", "2fa", "bloqueio", "desafio", "sessão"))
            if is_challenge and cfg.pause_on_challenge:
                self.queue.release_claim(nxt.id, claim_tok, "paused", error_log=err)
                # Pausa APENAS a conta afetada e redistribui pendentes para outras contas ativas
                self.queue.set_account_status(acc.account_id, "checkpoint", redistribute=True)
                self._log(f"⚠ Conta {acc.label} marcada como checkpoint e pausada: {err}")
                if self.queue.active_accounts() and schedule_after and not self._cancelled:
                    self._log("↪ Outras contas ativas continuam operando com itens redistribuídos.")
                    self._schedule_or_finish()
                else:
                    self._paused = True
                    self._set_worker_state("Checkpoint", "bad")
                    self.btn_pause.setEnabled(True)
                    self.btn_pause.setText("▶  Retomar")
                    QMessageBox.warning(self, f"Desafio / Login ({acc.label})", err)
            else:
                self.queue.release_claim(nxt.id, claim_tok, "failed", error_log=err)
                self._set_worker_state("Erro", "bad")
                self._log(f"✗ [{acc.label}] Falha em {Path(nxt.video_path).name}: {err}")
                if schedule_after and not cfg.pause_on_error and not self._cancelled:
                    self._schedule_or_finish()
            self._refresh_accounts_ui()
            self._refresh_queue_list()
            self._autosave()

        ui_common.run_async_worker(self.pool, self._active_workers, _work, on_done=_done, on_error=_fail)
