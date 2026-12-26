"""Aba 📤 Postador em Massa: fila persistente, navegador embutido/persistente e scheduler com jitter."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool, QTimer, QUrl
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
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

import gemini_helper
import ig_poster_browser
import poster_queue
import profiles
import ui_common

RAIZ = Path(__file__).resolve().parent
DEFAULT_SESSIONS_DIR = RAIZ / "poster_sessions"


class PosterPage(QWidget):
    """Aba Postador em Massa com navegador embutido/persistente e publicação espaçada."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.profile: profiles.ModelProfile | None = None
        self.queue = poster_queue.PostQueue()
        self.queue_file: Path = RAIZ / "edicoes" / "poster_queue.json"
        self.pool = QThreadPool.globalInstance()
        self._active_workers: list[ui_common.Worker] = []

        self._driver: ig_poster_browser.PlaywrightInstagramDriver | None = None
        self._web_view = None
        self._web_profile = None
        self._state: str = "Idle"  # Idle | Aguardando janela | Fazendo upload | Publicando | Pausado | Erro
        self._countdown_sec: int = 0
        self._paused: bool = False
        self._cancelled: bool = False
        self._posting_now: bool = False
        self._auto_started: bool = False
        self._current_item_idx: int = -1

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
        # COLUNA ESQUERDA: Fila e Anexação de Mídia
        # ==========================================================
        left = QFrame()
        left.setMinimumWidth(250)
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

        # Edição rápida do item selecionado
        c_ed, el_ed = ui_common.card("Edição rápida do item")
        el_ed.addWidget(QLabel("Legenda do post"))
        self.cap_edit = QTextEdit()
        self.cap_edit.setMaximumHeight(68)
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
        # CENTRO: Navegador Embutido / Sessão Persistente + Logs
        # ==========================================================
        center = QFrame()
        center.setStyleSheet("QFrame { background: #0B0D12; border: none; }")
        cl = QVBoxLayout(center)
        cl.setContentsMargins(12, 10, 12, 10)
        cl.setSpacing(8)

        nav_bar = QHBoxLayout()
        self.session_lbl = QLabel("Sessão: padrão")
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

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumHeight(150)
        self.log_view.setStyleSheet("background: #0F1117; border: 1px solid #2A2F3D; border-radius: 8px; font-family: monospace; font-size: 8.5pt;")

        # Área do navegador embutido (QtWebEngine se disponível, senão painel de sessão Playwright)
        self.browser_box = QFrame()
        self.browser_box.setStyleSheet("QFrame { background: #161922; border: 1px solid #2A2F3D; border-radius: 10px; }")
        bl = QVBoxLayout(self.browser_box)
        bl.setContentsMargins(6, 6, 6, 6)
        self._init_browser_widget(bl)
        cl.addWidget(self.browser_box, 3)

        log_hdr = QLabel("Log de Eventos")
        log_hdr.setObjectName("section")
        cl.addWidget(log_hdr)
        cl.addWidget(self.log_view, 1)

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

        self.cb_pause_chal = QCheckBox("Pausar em desafio/bloqueio")
        self.cb_pause_chal.setChecked(self.queue.config.pause_on_challenge)
        self.cb_block_media = QCheckBox("Bloquear mídias pesadas")
        self.cb_block_media.setChecked(self.queue.config.block_heavy_media)
        self.proxy_edit = QLineEdit()
        self.proxy_edit.setPlaceholderText("Proxy opcional (http://user:pass@host:port)")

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
        cfgl.addWidget(QLabel("Proxy"))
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
        split.setSizes([280, 460, 280])
        root.addWidget(split)

        if self.queue_file.exists():
            self._load_queue_path(self.queue_file)

    # ---------- Navegador Embutido / Sessão ----------

    def _session_dir(self) -> Path:
        if self.profile is not None:
            return self.profile.folder / "ig_browser"
        return DEFAULT_SESSIONS_DIR / "default"

    def _init_browser_widget(self, layout: QVBoxLayout) -> None:
        if ig_poster_browser.has_qt_webengine():
            try:
                from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
                from PySide6.QtWebEngineWidgets import QWebEngineView

                class _PosterWebPage(QWebEnginePage):
                    def __init__(self, prof, parent=None) -> None:
                        super().__init__(prof, parent)
                        self.next_file: str | None = None

                    def chooseFiles(self, mode, old_files, accepted_mime_types):
                        if self.next_file:
                            f = self.next_file
                            self.next_file = None
                            return [f]
                        return super().chooseFiles(mode, old_files, accepted_mime_types)

                self._web_profile = QWebEngineProfile("InstagramPoster", self)
                self._web_profile.setPersistentStoragePath(str(self._session_dir() / "qt_storage"))
                self._web_profile.setCachePath(str(self._session_dir() / "qt_cache"))
                self._web_profile.setPersistentCookiesPolicy(
                    QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies
                )
                self._web_view = QWebEngineView(self)
                page = _PosterWebPage(self._web_profile, self._web_view)
                self._web_view.setPage(page)
                self._web_view.loadFinished.connect(self._on_web_load_finished)
                self._web_view.setUrl(QUrl(ig_poster_browser.IG_URL))
                layout.addWidget(self._web_view, 1)
                self._log("Navegador embutido QtWebEngine inicializado com sessão persistente.")
                return
            except Exception as exc:
                self._log(f"Aviso: QtWebEngine indisponível ({exc}); usando Playwright persistente.")

        info = QLabel(
            "Sessão Persistente do Instagram (Chromium isolado)\n\n"
            "Clique em '🌐 Abrir Instagram (Login)' acima para entrar na sua conta.\n"
            "Os cookies e a sessão ficam salvos localmente para as próximas postagens."
        )
        info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        info.setWordWrap(True)
        info.setStyleSheet("color: #8E94A5; padding: 20px;")
        layout.addWidget(info, 1)

    def _get_driver(self) -> ig_poster_browser.PlaywrightInstagramDriver:
        if self._driver is None:
            self._driver = ig_poster_browser.PlaywrightInstagramDriver(
                session_dir=self._session_dir(),
                proxy_server=self.queue.config.proxy_server,
                block_heavy_media=self.queue.config.block_heavy_media,
                headless=False,
            )
        return self._driver

    def _open_instagram(self) -> None:
        if self._web_view is not None:
            self._web_view.setUrl(QUrl(ig_poster_browser.IG_URL))
            self._web_view.setFocus()
            self._log("Instagram carregado no navegador embutido. Faça login na tela ao lado.")
            return
        if not ig_poster_browser.has_playwright():
            QMessageBox.information(
                self,
                "Playwright necessário",
                "Instale o Playwright para automação de upload:\n"
                "pip install playwright && playwright install chromium",
            )
            return
        try:
            self._get_driver().open_login()
            self._log(f"Navegador aberto com perfil persistente em {self._session_dir()}")
        except Exception as exc:
            QMessageBox.warning(self, "Erro no navegador", str(exc))

    def _check_session(self) -> None:
        if self._web_view is not None:
            import json as _json

            js = """
            (() => {
                try {
                    const url = location.href || '';
                    const hasLoginForm = !!document.querySelector('input[name="username"], input[name="password"]');
                    const hasNav = !!document.querySelector('svg[aria-label="New post"], svg[aria-label="Nova publicação"], svg[aria-label="Home"], svg[aria-label="Página inicial"], [aria-label="New post"], [aria-label="Nova publicação"]');
                    const text = (document.body && document.body.innerText ? document.body.innerText.slice(0, 2000) : '');
                    return JSON.stringify({ url, hasLoginForm, hasNav, text });
                } catch (e) {
                    return JSON.stringify({ error: String(e) });
                }
            })()
            """

            def _on_res(raw) -> None:
                try:
                    res = _json.loads(raw) if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})
                except Exception:
                    res = {}
                if not res or res.get("error"):
                    self._set_session_badge("Erro", "bad")
                    self._log(f"Não foi possível ler o estado da página: {res.get('error', raw)}")
                    return
                url = str(res.get("url", ""))
                txt = str(res.get("text", ""))
                ch = ig_poster_browser.detect_challenge(url, txt)
                if res.get("hasLoginForm"):
                    self._set_session_badge("Login pendente", "warn")
                    self._log("Faça login no Instagram no navegador embutido.")
                elif ch and not res.get("hasNav"):
                    self._set_session_badge("Desafio/Login", "bad")
                    self._log(ch)
                elif res.get("hasNav") or ("instagram.com" in url and "/accounts/login" not in url):
                    self._set_session_badge("Sessão ativa", "ok")
                    self._log("Sessão ativa verificada no navegador embutido.")
                    if (
                        not self._auto_started
                        and self.btn_start.isEnabled()
                        and self.queue.next_pending() is not None
                        and not self._posting_now
                    ):
                        self._auto_started = True
                        self._log("Ligando fila automaticamente de acordo com o último vídeo postado...")
                        self._start_queue()
                else:
                    self._set_session_badge("Login pendente", "warn")
                    self._log("Aguardando login no Instagram.")

            self._web_view.page().runJavaScript(js, _on_res)
            return

        if not ig_poster_browser.has_playwright():
            self._set_session_badge("Sem Playwright", "warn")
            return
        try:
            ok, msg = self._get_driver().check_session()
            self._set_session_badge("Sessão ativa" if ok else "Login pendente", "ok" if ok else "warn")
            self._log(msg)
        except Exception as exc:
            self._set_session_badge("Erro", "bad")
            self._log(f"Erro ao verificar sessão: {exc}")

    def _set_session_badge(self, text: str, kind: str) -> None:
        self.session_status_lbl.setText(text)
        self.session_status_lbl.setObjectName(f"badge_{kind}")
        self.session_status_lbl.style().unpolish(self.session_status_lbl)
        self.session_status_lbl.style().polish(self.session_status_lbl)

    # ---------- Perfil e Fila ----------

    def _on_web_load_finished(self, ok: bool) -> None:
        if ok and not self._auto_started:
            QTimer.singleShot(1800, self._check_session)

    def set_profile(self, prof: profiles.ModelProfile | None) -> None:
        self.profile = prof
        self._auto_started = False
        if prof is not None:
            self.session_lbl.setText(f"Sessão: {prof.name}")
            self.queue_file = prof.folder / "poster_queue.json"
        else:
            self.session_lbl.setText("Sessão: padrão")
            self.queue_file = RAIZ / "edicoes" / "poster_queue.json"
        if self._driver is not None:
            self._driver.close()
            self._driver = None
        if self.queue_file.exists():
            self._load_queue_path(self.queue_file)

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
        except Exception:
            pass
        return len(added)

    def stop_timers(self) -> None:
        """Fase 1 do shutdown ordenado: interrompe timers ativos da aba Postador."""
        if self._tick_timer.isActive():
            self._tick_timer.stop()

    def shutdown(self) -> None:
        """Encerra driver Playwright, libera QWebEnginePage/Profile sem vazamento e salva fila."""
        import app_logging

        lg = app_logging.get_logger("poster_ui")
        self.stop_timers()
        self._cancelled = True
        self._paused = True
        self._posting_now = False

        if self._driver is not None:
            try:
                self._driver.close()
            except Exception as exc:
                lg.warning("Falha ao fechar driver Playwright do Postador: %s", exc)
            self._driver = None

        if self._web_view is not None:
            try:
                self._web_view.stop()
                page = self._web_view.page()
                # Desvincula QWebEnginePage antes de liberar QWebEngineProfile (evita leak Qt)
                if page is not None:
                    self._web_view.setPage(None)
                    page.deleteLater()
                self._web_view.deleteLater()
            except Exception as exc:
                lg.warning("Falha ao liberar QWebEngineView do Postador: %s", exc)
            self._web_view = None

        if self._web_profile is not None:
            try:
                self._web_profile.deleteLater()
            except Exception as exc:
                lg.warning("Falha ao liberar QWebEngineProfile do Postador: %s", exc)
            self._web_profile = None

        try:
            self._autosave()
        except Exception as exc:
            lg.warning("Falha ao salvar fila do Postador no shutdown: %s", exc)

    def _import_reelsproj(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Importar de projeto .reelsproj", "", "Projeto (*.reelsproj)"
        )
        if not path:
            return
        try:
            added = self.queue.import_from_reelsproj(path)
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
            self._sync_ui_from_config()
            self._refresh_queue_list()
            self._log(f"Fila carregada ({len(self.queue.items)} itens).")
        except Exception as exc:
            self._log(f"Erro ao carregar fila: {exc}")

    def _autosave(self) -> None:
        try:
            self.queue.save(self.queue_file)
        except Exception:
            pass

    def _refresh_queue_list(self) -> None:
        cur = self.queue_list.currentRow()
        self.queue_list.clear()
        icons = {"queued": "🕒", "running": "🚀", "posted": "✅", "failed": "❌", "paused": "⏸"}
        for idx, it in enumerate(self.queue.items, 1):
            ic = icons.get(it.status, "•")
            name = Path(it.video_path).name if it.video_path else "(sem vídeo)"
            extra = it.posted_at or it.scheduled_for or it.status
            self.queue_list.addItem(QListWidgetItem(f"{ic} {idx}. {name}  [{it.status}]\n    {extra}"))
        if 0 <= cur < len(self.queue.items):
            self.queue_list.setCurrentRow(cur)
        elif self.queue.items:
            self.queue_list.setCurrentRow(0)

    def _on_select_item(self, row: int) -> None:
        self._current_item_idx = row
        if not (0 <= row < len(self.queue.items)):
            self.cap_edit.clear()
            self.comment_edit.clear()
            self.item_err_lbl.clear()
            return
        it = self.queue.items[row]
        self.cap_edit.blockSignals(True)
        self.comment_edit.blockSignals(True)
        self.cap_edit.setPlainText(it.caption)
        self.comment_edit.setText(it.first_comment)
        self.item_err_lbl.setText(it.error_log)
        self.cap_edit.blockSignals(False)
        self.comment_edit.blockSignals(False)

    def _on_item_text_edited(self) -> None:
        if not (0 <= self._current_item_idx < len(self.queue.items)):
            return
        it = self.queue.items[self._current_item_idx]
        it.caption = self.cap_edit.toPlainText()
        it.first_comment = self.comment_edit.text()
        self._autosave()

    def _move_up(self) -> None:
        row = self.queue_list.currentRow()
        new_r = self.queue.move_up(row)
        self._refresh_queue_list()
        self.queue_list.setCurrentRow(new_r)
        self._autosave()

    def _move_down(self) -> None:
        row = self.queue_list.currentRow()
        new_r = self.queue.move_down(row)
        self._refresh_queue_list()
        self.queue_list.setCurrentRow(new_r)
        self._autosave()

    def _duplicate_item(self) -> None:
        row = self.queue_list.currentRow()
        if self.queue.duplicate(row) is not None:
            self._refresh_queue_list()
            self.queue_list.setCurrentRow(row + 1)
            self._autosave()

    def _remove_item(self) -> None:
        row = self.queue_list.currentRow()
        if 0 <= row < len(self.queue.items):
            self.queue.remove(row)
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
        for w in (self.spin_min, self.spin_max, self.spin_jit, self.spin_retries,
                  self.cb_pause_chal, self.cb_block_media, self.proxy_edit):
            w.blockSignals(True)
        self.spin_min.setValue(cfg.min_interval_minutes)
        self.spin_max.setValue(cfg.max_interval_minutes)
        self.spin_jit.setValue(cfg.jitter_seconds)
        self.spin_retries.setValue(cfg.max_retries)
        self.cb_pause_chal.setChecked(cfg.pause_on_challenge)
        self.cb_block_media.setChecked(cfg.block_heavy_media)
        self.proxy_edit.setText(cfg.proxy_server)
        for w in (self.spin_min, self.spin_max, self.spin_jit, self.spin_retries,
                  self.cb_pause_chal, self.cb_block_media, self.proxy_edit):
            w.blockSignals(False)

    def _set_worker_state(self, state: str, kind: str = "neutral") -> None:
        self._state = state
        self.worker_badge.setText(state)
        self.worker_badge.setObjectName(f"badge_{kind}")
        self.worker_badge.style().unpolish(self.worker_badge)
        self.worker_badge.style().polish(self.worker_badge)

    def _log(self, msg: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_view.appendPlainText(f"[{ts}] {msg}")

    def _start_queue(self) -> None:
        if self.queue.next_pending() is None:
            QMessageBox.information(self, "Fila vazia", "Não há vídeos pendentes na fila.")
            return
        self._cancelled = False
        self._paused = False
        self.btn_start.setEnabled(False)
        self.btn_pause.setEnabled(True)
        self.btn_pause.setText("⏸  Pausar")
        self.btn_cancel.setEnabled(True)
        if getattr(self, "_web_view", None) is not None:
            self._check_ig_last_post_then_schedule()
        else:
            self._schedule_or_finish()

    def _check_ig_last_post_then_schedule(self) -> None:
        page = self._web_view.page()
        self._set_worker_state("Verificando último post...", "warn")
        self._log("Verificando horário do último post no Instagram...")

        js_go_profile = """
        (() => {
            const prof = document.querySelector(
                'a[role="link"] svg[aria-label="Perfil" i], ' +
                'a[role="link"] svg[aria-label="Profile" i], ' +
                'a[role="link"] img[alt*="Foto do perfil" i], ' +
                'a[role="link"] img[alt*="profile picture" i]'
            );
            if (prof) {
                const a = prof.closest('a');
                if (a) { a.click(); return true; }
            }
            for (const a of document.querySelectorAll('a[role="link"]')) {
                const t = (a.innerText || '').trim().toLowerCase();
                if (t === 'perfil' || t === 'profile') { a.click(); return true; }
            }
            return false;
        })()
        """

        def _after_profile(ok) -> None:
            if self._cancelled:
                self._finish_queue("Idle")
                return
            if not ok:
                self._log("Não foi possível abrir o perfil para checar o último post; usando registro local.")
                self._schedule_or_finish()
                return

            def _open_latest_post() -> None:
                if self._cancelled:
                    self._finish_queue("Idle")
                    return
                js_open = """
                (() => {
                    const post = document.querySelector('a[href*="/reel/"], a[href*="/p/"]');
                    if (post) { post.click(); return true; }
                    return false;
                })()
                """

                def _after_open(found_post) -> None:
                    if self._cancelled:
                        self._finish_queue("Idle")
                        return
                    if not found_post:
                        self._log("Nenhum post anterior encontrado no perfil.")
                        self._schedule_or_finish()
                        return

                    def _read_time() -> None:
                        if self._cancelled:
                            self._finish_queue("Idle")
                            return
                        js_time = """
                        (() => {
                            const t = document.querySelector('time[datetime]');
                            const iso = t ? (t.getAttribute('datetime') || '') : '';
                            const closeBtn = document.querySelector(
                                'svg[aria-label="Fechar" i], svg[aria-label="Close" i], ' +
                                'button[aria-label="Fechar" i], button[aria-label="Close" i]'
                            );
                            if (closeBtn) {
                                const btn = closeBtn.closest('button,div[role="button"]') || closeBtn;
                                btn.click();
                            }
                            return iso;
                        })()
                        """

                        def _after_time(iso_str) -> None:
                            if isinstance(iso_str, str) and iso_str.strip():
                                try:
                                    dt_utc = datetime.fromisoformat(iso_str.strip().replace("Z", "+00:00"))
                                    dt_local = dt_utc.astimezone().replace(tzinfo=None)
                                    cur_local = self.queue.get_last_posted_at()
                                    if cur_local is None or dt_local > cur_local:
                                        self.queue.last_posted_at = dt_local.isoformat(timespec="seconds")
                                        self._autosave()
                                    mins = max(0, int((datetime.now() - dt_local).total_seconds() // 60))
                                    self._log(
                                        f"Último post no Instagram: {dt_local.strftime('%d/%m %H:%M')} (há {mins} min)."
                                    )
                                except Exception:
                                    self._log("Não foi possível interpretar a data do último post.")
                            else:
                                self._log("Data do último post não encontrada na página; usando registro local.")
                            QTimer.singleShot(500, self._schedule_or_finish)

                        page.runJavaScript(js_time, _after_time)

                    QTimer.singleShot(2200, _read_time)

                page.runJavaScript(js_open, _after_open)

            QTimer.singleShot(2200, _open_latest_post)

        page.runJavaScript(js_go_profile, _after_profile)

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

        def _work() -> dict:
            return gemini_helper.optimize_poster_queue(prof, items_data)

        w = ui_common.Worker(_work)
        self._active_workers.append(w)

        def _cleanup() -> None:
            if w in self._active_workers:
                self._active_workers.remove(w)

        def _done(res: dict) -> None:
            _cleanup()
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
            self._on_select_item(self._current_item_idx)
            self._refresh_queue_list()
            self._autosave()
            self._log(f"✓ Gemini otimizou {updated} itens da fila.")
            dicas = "\n• ".join(res.get("dicas") or [])
            if dicas:
                QMessageBox.information(self, "Otimização Gemini", f"✓ {updated} itens otimizados.\n\nDicas:\n• {dicas}")

        def _fail(err: str) -> None:
            _cleanup()
            self._log(f"Erro Gemini: {err}")
            QMessageBox.warning(self, "Gemini", err)

        w.signals.done.connect(_done)
        w.signals.failed.connect(_fail)
        self.pool.start(w)

    def _schedule_or_finish(self) -> None:
        if self._cancelled:
            self._finish_queue("Idle")
            return
        nxt = self.queue.next_pending()
        if nxt is None:
            self._finish_queue("Idle")
            self._log("Todos os vídeos da fila foram processados.")
            return
        overdue, elapsed_min = self.queue.is_overdue_for_post()
        if overdue:
            self._log(
                f"⏰ Último post foi há {elapsed_min} min (≥ máx {self.queue.config.max_interval_minutes} min). "
                f"Postando 1 Reels imediatamente ({Path(nxt.video_path).name})!"
            )
            self._post_next_now(schedule_after=True)
            return
        nxt, delay = self.queue.schedule_next_item()
        if nxt is None:
            self._finish_queue("Idle")
            return
        self._countdown_sec = delay
        self._set_worker_state("Aguardando janela", "warn")
        self._refresh_queue_list()
        self._autosave()
        self._log(f"Próximo agendado ({Path(nxt.video_path).name}) em {delay // 60}m {delay % 60}s.")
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

    def _post_next_now(self, schedule_after: bool = False) -> None:
        if self._posting_now:
            return
        nxt = self.queue.next_pending()
        if nxt is None:
            QMessageBox.information(self, "Sem pendentes", "Não há vídeos pendentes na fila.")
            return
        if not ig_poster_browser.has_playwright():
            QMessageBox.warning(
                self,
                "Playwright necessário",
                "Instale o Playwright para publicar automaticamente:\n"
                "pip install playwright && playwright install chromium",
            )
            return

        self._posting_now = True
        nxt.status = "running"
        nxt.error_log = ""
        self._set_worker_state("Fazendo upload", "warn")
        self._refresh_queue_list()
        self._autosave()

        if self._web_view is not None:
            self._post_via_qtwebengine(nxt, schedule_after=schedule_after)
            return

        driver = self._get_driver()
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

        w = ui_common.Worker(_work)
        self._active_workers.append(w)

        def _cleanup() -> None:
            if w in self._active_workers:
                self._active_workers.remove(w)
            self._posting_now = False

        def _done(ts: str) -> None:
            _cleanup()
            for msg in logs:
                self._log(msg)
            nxt.status = "posted"
            nxt.posted_at = ts
            self.queue.last_posted_at = ts
            self._log(f"✓ Publicado: {Path(nxt.video_path).name}")
            self._refresh_queue_list()
            self._autosave()
            if schedule_after and not self._cancelled and not self._paused:
                self._schedule_or_finish()
            else:
                self._set_worker_state("Idle", "ok")

        def _fail(err: str) -> None:
            _cleanup()
            for msg in logs:
                self._log(msg)
            is_challenge = any(k in err.lower() for k in ("checkpoint", "login", "2fa", "bloqueio", "desafio", "sessão"))
            if is_challenge and cfg.pause_on_challenge:
                nxt.status = "paused"
                nxt.error_log = err
                self._paused = True
                self._set_worker_state("Pausado", "bad")
                self.btn_pause.setEnabled(True)
                self.btn_pause.setText("▶  Retomar")
                self._log(f"⚠ Pausado automaticamente: {err}")
                QMessageBox.warning(self, "Desafio / Login no Instagram", err)
            else:
                nxt.status = "failed"
                nxt.error_log = err
                self._set_worker_state("Erro", "bad")
                self._log(f"✗ Falha em {Path(nxt.video_path).name}: {err}")
                if schedule_after and not cfg.pause_on_error and not self._cancelled:
                    self._schedule_or_finish()
            self._refresh_queue_list()
            self._autosave()

        w.signals.done.connect(_done)
        w.signals.failed.connect(_fail)
        self.pool.start(w)

    def _post_via_qtwebengine(self, nxt: poster_queue.QueueItem, schedule_after: bool = False) -> None:
        import json as _json

        page = self._web_view.page()
        vpath = Path(nxt.video_path)
        if not vpath.is_file():
            self._posting_now = False
            nxt.status = "failed"
            nxt.error_log = f"Arquivo não encontrado: {nxt.video_path}"
            self._set_worker_state("Erro", "bad")
            self._refresh_queue_list()
            self._autosave()
            return

        self._log(f"Iniciando upload no navegador embutido: {vpath.name}")
        page.next_file = str(vpath)

        def _finish_ok() -> None:
            self._posting_now = False
            nxt.status = "posted"
            nxt.posted_at = datetime.now().isoformat(timespec="seconds")
            self.queue.last_posted_at = nxt.posted_at
            self._log(f"✓ Publicado: {vpath.name}")
            self._refresh_queue_list()
            self._autosave()
            if schedule_after and not self._cancelled and not self._paused:
                self._schedule_or_finish()
            else:
                self._set_worker_state("Idle", "ok")

        def _finish_err(err: str, is_chal: bool = False) -> None:
            self._posting_now = False
            page.next_file = None
            if is_chal and self.queue.config.pause_on_challenge:
                nxt.status = "paused"
                nxt.error_log = err
                self._paused = True
                self._set_worker_state("Pausado", "bad")
                self.btn_pause.setEnabled(True)
                self.btn_pause.setText("▶  Retomar")
                self._log(f"⚠ Pausado automaticamente: {err}")
                QMessageBox.warning(self, "Desafio / Login no Instagram", err)
            else:
                nxt.status = "failed"
                nxt.error_log = err
                self._set_worker_state("Erro", "bad")
                self._log(f"✗ Falha em {vpath.name}: {err}")
                if schedule_after and not self.queue.config.pause_on_error and not self._cancelled:
                    self._schedule_or_finish()
            self._refresh_queue_list()
            self._autosave()

        # Passo 1: clicar em Criar / Nova publicação
        js_create = """
        (() => {
            const sels = [
                'svg[aria-label="New post"]', 'svg[aria-label="Nova publicação"]',
                '[aria-label="New post"]', '[aria-label="Nova publicação"]'
            ];
            for (const s of sels) {
                const el = document.querySelector(s);
                if (el) { (el.closest('a,button,div[role="button"]') || el).click(); return true; }
            }
            for (const el of document.querySelectorAll('a,span,div[role="button"]')) {
                const t = (el.innerText || '').trim();
                if (t === 'Criar' || t === 'Create') { el.click(); return true; }
            }
            return false;
        })()
        """

        def _send_trusted_click(x: float, y: float) -> None:
            from PySide6.QtCore import QEvent, QPointF
            from PySide6.QtGui import QMouseEvent
            from PySide6.QtWidgets import QApplication

            target = self._web_view.focusProxy() or self._web_view
            pt = QPointF(x, y)
            g_pt = QPointF(target.mapToGlobal(pt.toPoint()))
            for ev_type, btn_state in (
                (QEvent.Type.MouseButtonPress, Qt.MouseButton.LeftButton),
                (QEvent.Type.MouseButtonRelease, Qt.MouseButton.NoButton),
            ):
                ev = QMouseEvent(
                    ev_type, pt, g_pt,
                    Qt.MouseButton.LeftButton, btn_state, Qt.KeyboardModifier.NoModifier,
                )
                QApplication.sendEvent(target, ev)

        def _step_select_file(attempts: int = 0) -> None:
            js_file = """
            (() => {
                try {
                    const dlg = document.querySelector('[role="dialog"]') || document;
                    for (const el of dlg.querySelectorAll('button,div[role="button"]')) {
                        const t = (el.innerText || '').trim().toLowerCase();
                        if (
                            t.includes('selecionar no computador') ||
                            t.includes('selecionar do computador') ||
                            t.includes('select from computer') ||
                            t.includes('selecionar arquivo') ||
                            t.includes('select file')
                        ) {
                            const r = el.getBoundingClientRect();
                            if (r.width > 0 && r.height > 0) {
                                return JSON.stringify({ action: 'click_coords', x: r.left + r.width / 2, y: r.top + r.height / 2 });
                            }
                        }
                    }
                    for (const el of document.querySelectorAll('span,a,button,div[role="button"]')) {
                        const t = (el.innerText || '').trim().toLowerCase();
                        if (t === 'publicação' || t === 'post' || t === 'reel') {
                            const r = el.getBoundingClientRect();
                            if (r.width > 0 && r.height > 0) {
                                el.click();
                                return JSON.stringify({ action: 'submenu' });
                            }
                        }
                    }
                    const btns = Array.from(dlg.querySelectorAll('button')).filter(b => {
                        const t = (b.innerText || '').trim().toLowerCase();
                        const r = b.getBoundingClientRect();
                        return r.width > 60 && r.height > 20 && t && !t.includes('fechar') && !t.includes('close');
                    });
                    if (btns.length > 0) {
                        const r = btns[0].getBoundingClientRect();
                        return JSON.stringify({ action: 'click_coords', x: r.left + r.width / 2, y: r.top + r.height / 2 });
                    }
                    return JSON.stringify({ action: 'not_found' });
                } catch (e) {
                    return JSON.stringify({ action: 'error', err: String(e) });
                }
            })()
            """

            def _on_file_pos(raw) -> None:
                try:
                    res = _json.loads(raw) if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})
                except Exception:
                    res = {}
                act = res.get("action")
                if act == "submenu" and attempts < 3:
                    QTimer.singleShot(900, lambda: _step_select_file(attempts + 1))
                    return
                if act == "click_coords":
                    _send_trusted_click(float(res["x"]), float(res["y"]))
                    QTimer.singleShot(3500, lambda: _step_set_original(0))
                    return
                if attempts < 4:
                    QTimer.singleShot(1000, lambda: _step_select_file(attempts + 1))
                else:
                    _finish_err("Botão 'Selecionar no/do computador' não encontrado no modal.")

            page.runJavaScript(js_file, _on_file_pos)

        def _step_set_original(tries: int) -> None:
            if self._cancelled:
                _finish_err("Cancelado pelo usuário.")
                return
            js_crop = """
            (() => {
                try {
                    const dlg = document.querySelector('[role="dialog"]') || document;
                    for (const b of dlg.querySelectorAll('button,div[role="button"]')) {
                        const t = (b.innerText || '').trim();
                        if (t === 'OK' || t === 'Ok') { b.click(); return 'ok_modal'; }
                    }
                    // Se o menu de proporção já estiver aberto, clica em "Original"
                    for (const el of document.querySelectorAll('span,button,div[role="button"],div[role="menuitem"]')) {
                        const t = (el.innerText || '').trim().toLowerCase();
                        if (t === 'original') {
                            const r = el.getBoundingClientRect();
                            if (r.width > 0 && r.height > 0) {
                                el.click();
                                return 'picked_original';
                            }
                        }
                    }
                    // Caso contrário, abre o botão de corte/proporção ("Selecionar corte" / "Select crop")
                    const cropSels = [
                        'svg[aria-label="Selecionar corte"]',
                        'svg[aria-label="Select crop"]',
                        '[aria-label*="corte" i]',
                        '[aria-label*="crop" i]',
                        'svg[aria-label*="proporção" i]'
                    ];
                    for (const s of cropSels) {
                        const el = dlg.querySelector(s);
                        if (el) {
                            (el.closest('button,div[role="button"]') || el).click();
                            return 'opened_crop';
                        }
                    }
                    // Verifica se já está na tela de corte ("Avançar" visível) aguardando carregar
                    for (const b of dlg.querySelectorAll('button,div[role="button"]')) {
                        const t = (b.innerText || '').trim();
                        if (t === 'Avançar' || t === 'Next') return 'waiting_crop_btn';
                    }
                    return 'not_ready';
                } catch (e) {
                    return 'error';
                }
            })()
            """

            def _after_crop(res) -> None:
                if res == "picked_original":
                    self._log("Proporção 'Original' selecionada.")
                    QTimer.singleShot(800, lambda: _step_next(0))
                elif res in ("ok_modal", "opened_crop") and tries < 6:
                    QTimer.singleShot(900, lambda: _step_set_original(tries + 1))
                elif res == "waiting_crop_btn" and tries < 3:
                    QTimer.singleShot(1000, lambda: _step_set_original(tries + 1))
                elif res == "not_ready" and tries < 6:
                    QTimer.singleShot(1200, lambda: _step_set_original(tries + 1))
                else:
                    _step_next(0)

            page.runJavaScript(js_crop, _after_crop)

        def _step_next(tries: int) -> None:
            if self._cancelled:
                _finish_err("Cancelado pelo usuário.")
                return
            js_next = """
            (() => {
                for (const b of document.querySelectorAll('button,div[role="button"]')) {
                    const t = (b.innerText || '').trim();
                    if (t === 'OK' || t === 'Ok') { b.click(); return 'next'; }
                }
                for (const b of document.querySelectorAll('button,div[role="button"]')) {
                    const t = (b.innerText || '').trim();
                    if (t === 'Avançar' || t === 'Next') { b.click(); return 'next'; }
                }
                for (const b of document.querySelectorAll('button,div[role="button"]')) {
                    const t = (b.innerText || '').trim();
                    if (t === 'Compartilhar' || t === 'Share') { return 'ready_share'; }
                }
                return 'none';
            })()
            """

            def _after_next(res) -> None:
                if res == "next" and tries < 8:
                    QTimer.singleShot(1800, lambda: _step_next(tries + 1))
                elif res == "ready_share":
                    _step_caption_and_share()
                elif tries < 8:
                    QTimer.singleShot(1500, lambda: _step_next(tries + 1))
                else:
                    _finish_err("Não foi possível avançar para a tela de legenda/compartilhar.")

            page.runJavaScript(js_next, _after_next)

        def _insert_text_with_fallback(text: str, box_selector_js: str, on_done) -> None:
            text_json = _json.dumps(text)
            js_find_box = f"""
            (() => {{
                {box_selector_js}
                if (!box) return JSON.stringify({{found: false}});
                box.scrollIntoView({{block: 'center'}});
                const r = box.getBoundingClientRect();
                return JSON.stringify({{
                    found: true,
                    x: r.left + r.width / 2,
                    y: r.top + r.height / 2,
                    tag: box.tagName
                }});
            }})()
            """

            def _after_find(raw) -> None:
                try:
                    info = _json.loads(raw) if isinstance(raw, str) else {}
                except Exception:
                    info = {}
                if not info.get("found"):
                    on_done(False)
                    return

                _send_trusted_click(float(info["x"]), float(info["y"]))

                def _do_insert() -> None:
                    js_ins = f"""
                    (() => {{
                        {box_selector_js}
                        if (!box) return JSON.stringify({{ok: false, val: ''}});
                        const txt = {text_json};
                        box.focus();
                        if (box.tagName === 'TEXTAREA' || box.tagName === 'INPUT') {{
                            const proto = box.tagName === 'TEXTAREA'
                                ? window.HTMLTextAreaElement.prototype
                                : window.HTMLInputElement.prototype;
                            const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
                            if (setter) setter.call(box, txt);
                            else box.value = txt;
                            box.dispatchEvent(new InputEvent('input', {{bubbles: true, data: txt, inputType: 'insertText'}}));
                            box.dispatchEvent(new Event('change', {{bubbles: true}}));
                            return JSON.stringify({{ok: (box.value || '').trim().length > 0, val: (box.value || '').trim()}});
                        }}
                        try {{
                            const sel = window.getSelection();
                            const range = document.createRange();
                            range.selectNodeContents(box);
                            sel.removeAllRanges();
                            sel.addRange(range);
                        }} catch (e) {{}}
                        document.execCommand('insertText', false, txt);
                        box.dispatchEvent(new InputEvent('input', {{bubbles: true, data: txt, inputType: 'insertText'}}));
                        const cur = (box.innerText || box.textContent || '').trim();
                        return JSON.stringify({{ok: cur.length > 0, val: cur}});
                    }})()
                    """

                    def _after_ins(res_raw) -> None:
                        try:
                            res = _json.loads(res_raw) if isinstance(res_raw, str) else {}
                        except Exception:
                            res = {}
                        if res.get("ok"):
                            on_done(True)
                            return
                        # Fallback: trusted Ctrl+V paste via clipboard + QKeyEvent
                        try:
                            from PySide6.QtWidgets import QApplication
                            from PySide6.QtGui import QKeyEvent
                            from PySide6.QtCore import Qt, QEvent
                            cb = QApplication.clipboard()
                            if cb is not None:
                                cb.setText(text)
                            target = self._web_view.focusProxy() or self._web_view
                            ev_p = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier, "v")
                            ev_r = QKeyEvent(QEvent.Type.KeyRelease, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier, "v")
                            QApplication.postEvent(target, ev_p)
                            QApplication.postEvent(target, ev_r)
                        except Exception:
                            pass
                        QTimer.singleShot(350, lambda: on_done(True))

                    page.runJavaScript(js_ins, _after_ins)

                QTimer.singleShot(280, _do_insert)

            page.runJavaScript(js_find_box, _after_find)

        def _step_caption_and_share() -> None:
            self._set_worker_state("Publicando", "warn")

            def _click_share() -> None:
                js_share = """
                (() => {
                    for (const b of document.querySelectorAll('button,div[role="button"]')) {
                        const t = (b.innerText || '').trim();
                        if (t === 'Compartilhar' || t === 'Share') {
                            const r = b.getBoundingClientRect();
                            if (r.width > 0 && r.height > 0) {
                                b.click();
                                return JSON.stringify({ok: true, x: r.left + r.width / 2, y: r.top + r.height / 2});
                            }
                        }
                    }
                    return JSON.stringify({ok: false});
                })()
                """

                def _after_share(raw) -> None:
                    try:
                        info = _json.loads(raw) if isinstance(raw, str) else {}
                    except Exception:
                        info = {}
                    if info.get("ok") and info.get("x") is not None:
                        _send_trusted_click(float(info["x"]), float(info["y"]))
                    QTimer.singleShot(4000, lambda: _wait_done(0))

                page.runJavaScript(js_share, _after_share)

            cap_text = (nxt.caption or "").strip()
            if not cap_text:
                _click_share()
                return

            cap_sel = """
                const box = document.querySelector(
                    'div[aria-label*="Escreva uma legenda" i], ' +
                    'div[aria-label*="Write a caption" i], ' +
                    'div[contenteditable="true"][aria-label*="legenda" i], ' +
                    'div[contenteditable="true"][aria-label*="caption" i], ' +
                    'textarea[aria-label*="legenda" i], ' +
                    'textarea[aria-label*="caption" i], ' +
                    'div[contenteditable="true"][role="textbox"], ' +
                    'div[role="textbox"]'
                );
            """

            def _after_cap(inserted: bool) -> None:
                if not inserted:
                    self._log("Aviso: caixa de legenda não encontrada; tentando compartilhar mesmo assim.")
                else:
                    self._log("Legenda preenchida no editor do Instagram.")
                QTimer.singleShot(700, _click_share)

            _insert_text_with_fallback(cap_text, cap_sel, _after_cap)

        def _step_post_first_comment() -> None:
            cmt_text = (nxt.first_comment or "").strip()
            if not cmt_text:
                _finish_ok()
                return

            self._log("Postando primeiro comentário no Reel publicado...")
            cmt_sel = """
                const box = document.querySelector(
                    'textarea[aria-label*="Adicione um comentário" i], ' +
                    'textarea[aria-label*="Add a comment" i], ' +
                    'textarea[placeholder*="comentário" i], ' +
                    'textarea[placeholder*="comment" i], ' +
                    'div[contenteditable="true"][aria-label*="comentário" i], ' +
                    'div[contenteditable="true"][aria-label*="comment" i]'
                );
            """

            def _try_submit_comment(attempt: int) -> None:
                if self._cancelled:
                    _finish_ok()
                    return

                def _after_cmt_insert(inserted: bool) -> None:
                    if not inserted:
                        if attempt == 0:
                            # Fecha modal "Reel compartilhado" e navega para o perfil -> último reel
                            js_nav_profile = """
                            (() => {
                                const closeBtn = document.querySelector(
                                    'svg[aria-label="Fechar" i], svg[aria-label="Close" i], ' +
                                    'button[aria-label="Fechar" i], button[aria-label="Close" i]'
                                );
                                if (closeBtn) {
                                    const btn = closeBtn.closest('button,div[role="button"]') || closeBtn;
                                    btn.click();
                                }
                                const prof = document.querySelector(
                                    'a[role="link"] svg[aria-label="Perfil" i], ' +
                                    'a[role="link"] svg[aria-label="Profile" i], ' +
                                    'a[role="link"] img[alt*="Foto do perfil" i], ' +
                                    'a[role="link"] img[alt*="profile picture" i]'
                                );
                                if (prof) {
                                    const a = prof.closest('a');
                                    if (a) { a.click(); return 'profile'; }
                                }
                                return 'closed';
                            })()
                            """

                            def _after_nav(_res) -> None:
                                def _open_latest_reel() -> None:
                                    js_open_reel = """
                                    (() => {
                                        const post = document.querySelector('a[href*="/reel/"], a[href*="/p/"]');
                                        if (post) { post.click(); return true; }
                                        return false;
                                    })()
                                    """
                                    page.runJavaScript(
                                        js_open_reel,
                                        lambda _ok: QTimer.singleShot(2500, lambda: _try_submit_comment(1)),
                                    )

                                QTimer.singleShot(2500, _open_latest_reel)

                            page.runJavaScript(js_nav_profile, _after_nav)
                            return

                        self._log("Aviso: campo de comentário não encontrado após publicar o Reel.")
                        _finish_ok()
                        return

                    def _click_post_btn() -> None:
                        js_pub = """
                        (() => {
                            for (const b of document.querySelectorAll('button,div[role="button"],input[type="submit"]')) {
                                const t = (b.innerText || b.value || '').trim().toLowerCase();
                                if (t === 'publicar' || t === 'post') {
                                    const r = b.getBoundingClientRect();
                                    if (r.width > 0 && r.height > 0) {
                                        b.click();
                                        return JSON.stringify({ok: true, x: r.left + r.width / 2, y: r.top + r.height / 2});
                                    }
                                }
                            }
                            return JSON.stringify({ok: false});
                        })()
                        """

                        def _after_pub(raw) -> None:
                            try:
                                info = _json.loads(raw) if isinstance(raw, str) else {}
                            except Exception:
                                info = {}
                            if info.get("ok") and info.get("x") is not None:
                                _send_trusted_click(float(info["x"]), float(info["y"]))
                                self._log("✓ Primeiro comentário enviado.")
                            else:
                                # Fallback: pressiona Enter no campo de comentário
                                try:
                                    from PySide6.QtWidgets import QApplication
                                    from PySide6.QtGui import QKeyEvent
                                    from PySide6.QtCore import Qt, QEvent
                                    target = self._web_view.focusProxy() or self._web_view
                                    QApplication.postEvent(target, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier))
                                    QApplication.postEvent(target, QKeyEvent(QEvent.Type.KeyRelease, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier))
                                    self._log("✓ Primeiro comentário enviado (Enter).")
                                except Exception:
                                    self._log("Aviso: botão 'Publicar' comentário não encontrado.")
                            QTimer.singleShot(2200, _finish_ok)

                        page.runJavaScript(js_pub, _after_pub)

                    QTimer.singleShot(600, _click_post_btn)

                _insert_text_with_fallback(cmt_text, cmt_sel, _after_cmt_insert)

            _try_submit_comment(0)

        def _wait_done(polls: int) -> None:
            if self._cancelled:
                _finish_err("Cancelado pelo usuário.")
                return
            js_chk = """
            (() => {
                const body = (document.body && document.body.innerText ? document.body.innerText : '').toLowerCase();
                if (body.includes('seu reel foi compartilhado') || body.includes('sua publicação foi compartilhada') ||
                    body.includes('your reel has been shared') || body.includes('your post has been shared')) {
                    return 'done';
                }
                return body.slice(0, 1500);
            })()
            """

            def _after_chk(res) -> None:
                if res == "done" or polls >= 20:
                    _step_post_first_comment()
                else:
                    ch = ig_poster_browser.detect_challenge(self._web_view.url().toString(), str(res or ""))
                    if ch:
                        _finish_err(ch, is_chal=True)
                    else:
                        QTimer.singleShot(2500, lambda: _wait_done(polls + 1))

            page.runJavaScript(js_chk, _after_chk)

        def _after_create(ok) -> None:
            if not ok:
                _finish_err("Botão 'Criar / Nova publicação' não encontrado. Verifique se a sessão está logada.", is_chal=True)
                return
            QTimer.singleShot(1400, _step_select_file)

        page.runJavaScript(js_create, _after_create)
