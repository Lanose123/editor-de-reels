"""Automação de navegador persistente para publicação de Instagram Reels.

Suporta dois backends:
1) Navegador Embutido QtWebEngine (dentro da aba do app, se PySide6-Addons estiver instalado).
2) Playwright Chromium persistente (`user_data_dir` isolado por conta/perfil).

Inclui:
- Sessão persistente (cookies/localStorage salvos entre execuções)
- Proxy opcional e bloqueio opcional de mídias pesadas fora do fluxo de upload
- Detecção de desafio/checkpoint/bloqueio temporário (pausa automática da fila)
- Retry automático com backoff em falhas transitórias de UI/timeout
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Callable, Protocol

import app_logging
import poster_queue

logger = app_logging.get_logger(__name__)

IG_URL = "https://www.instagram.com/"

_CHALLENGE_URL_PARTS = ("/challenge/", "/accounts/suspended/", "/accounts/login", "/two_factor")
_CHALLENGE_TEXT_PARTS = (
    "suspicious login",
    "confirm it's you",
    "confirme que é você",
    "atividade suspeita",
    "try again later",
    "tente novamente mais tarde",
    "action blocked",
    "ação bloqueada",
    "we restrict certain activity",
    "restringimos determinadas atividades",
    "help us confirm",
)


class ChallengeDetected(RuntimeError):
    """Levantado quando o Instagram exibe checkpoint, 2FA, login expirado ou bloqueio."""


class PostDriver(Protocol):
    def upload_reel(
        self,
        video_path: str,
        caption: str,
        first_comment: str = "",
        status_cb: Callable[[str], None] | None = None,
    ) -> None: ...


def detect_challenge(url: str, body_text: str = "") -> str | None:
    """Retorna descrição do bloqueio/desafio caso detectado na URL ou texto da página."""
    u = (url or "").lower()
    for part in _CHALLENGE_URL_PARTS:
        if part in u:
            if "login" in part or "two_factor" in part:
                return "Sessão expirada ou login/2FA pendente no Instagram."
            return f"Checkpoint/bloqueio detectado na URL ({part})."
    low = (body_text or "").lower()
    for phrase in _CHALLENGE_TEXT_PARTS:
        if phrase in low:
            return f"Desafio ou bloqueio temporário detectado: '{phrase}'."
    return None


def publish_with_retries(
    driver: PostDriver,
    item: poster_queue.QueueItem,
    config: poster_queue.SchedulerConfig,
    log_cb: Callable[[str], None] | None = None,
    status_cb: Callable[[str], None] | None = None,
    cancel_cb: Callable[[], bool] | None = None,
) -> None:
    """Executa upload_reel com até `config.max_retries` tentativas e backoff.
    Propaga `ChallengeDetected` imediatamente sem retentar para pausar a fila com segurança.
    """
    vpath = Path(item.video_path)
    if not vpath.is_file():
        raise FileNotFoundError(f"Arquivo de vídeo não encontrado: {item.video_path}")

    attempts = max(1, int(config.max_retries) + 1)
    last_exc: Exception | None = None
    for attempt in range(1, attempts + 1):
        if cancel_cb and cancel_cb():
            raise RuntimeError("Operação cancelada pelo usuário.")
        try:
            if log_cb:
                log_cb(f"Tentativa {attempt}/{attempts} para {vpath.name}…")
            driver.upload_reel(
                str(vpath),
                item.caption,
                item.first_comment,
                status_cb=status_cb,
            )
            return
        except ChallengeDetected:
            raise
        except Exception as exc:
            last_exc = exc
            item.retries = attempt
            if log_cb:
                log_cb(f"Falha na tentativa {attempt}/{attempts}: {exc}")
            if attempt < attempts:
                wait_s = min(15, 3 * attempt)
                if log_cb:
                    log_cb(f"Aguardando {wait_s}s antes de tentar novamente…")
                time.sleep(wait_s)
    assert last_exc is not None
    raise last_exc


def has_qt_webengine() -> bool:
    try:
        from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: F401
        return True
    except Exception as exc:
        logger.debug("QtWebEngine indisponível: %s", exc)
        return False


def has_playwright() -> bool:
    try:
        import playwright.sync_api  # noqa: F401
        return True
    except Exception as exc:
        logger.debug("Playwright indisponível: %s", exc)
        return False


class PlaywrightInstagramDriver:
    """Driver persistente usando Playwright Chromium (`user_data_dir` isolado por sessão).

    Todas as chamadas ao Playwright rodam numa única thread dedicada para respeitar
    a afinidade de thread do greenlet mesmo quando acionado por Workers do Qt.
    """

    def __init__(
        self,
        session_dir: str | Path,
        proxy_server: str = "",
        block_heavy_media: bool = True,
        headless: bool = False,
    ) -> None:
        import queue
        import threading

        self.session_dir = Path(session_dir)
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.proxy_server = proxy_server.strip()
        self.block_heavy_media = block_heavy_media
        self.headless = headless
        self._pw = None
        self._ctx = None
        self._page = None
        self._uploading = False
        self._cmd_q: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None

    def _ensure_thread(self) -> None:
        import threading

        if self._thread is not None and self._thread.is_alive():
            return

        def _loop() -> None:
            while True:
                item = self._cmd_q.get()
                if item is None:
                    self._close_impl()
                    break
                fn, done_ev, box = item
                try:
                    box["res"] = fn()
                except BaseException as exc:
                    box["err"] = exc
                finally:
                    done_ev.set()

        self._thread = threading.Thread(target=_loop, name="PlaywrightDriver", daemon=True)
        self._thread.start()

    def _call(self, fn):
        import threading

        self._ensure_thread()
        ev = threading.Event()
        box: dict = {}
        self._cmd_q.put((fn, ev, box))
        ev.wait()
        if "err" in box:
            raise box["err"]
        return box.get("res")

    def _ensure_open_impl(self) -> None:
        if self._page is not None:
            try:
                if not self._page.is_closed():
                    return
            except Exception as exc:
                logger.debug("Estado anterior da aba Playwright inválido, reabrindo: %s", exc)
            self._close_impl()
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        kwargs: dict = {
            "user_data_dir": str(self.session_dir),
            "headless": self.headless,
            "viewport": {"width": 1200, "height": 820},
            "args": ["--disable-blink-features=AutomationControlled"],
        }
        if self.proxy_server:
            kwargs["proxy"] = {"server": self.proxy_server}
        self._ctx = self._pw.chromium.launch_persistent_context(**kwargs)
        try:
            self._ctx.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined});")
        except Exception as exc:
            logger.debug("add_init_script webdriver indisponível: %s", exc)
        self._page = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()

        if self.block_heavy_media:
            def _route_handler(route) -> None:
                if not self._uploading and route.request.resource_type in ("media", "font"):
                    route.abort()
                else:
                    route.continue_()
            self._page.route("**/*", _route_handler)

    def ensure_open(self) -> None:
        self._call(self._ensure_open_impl)

    def open_login(self) -> None:
        def _do() -> None:
            self._ensure_open_impl()
            assert self._page is not None
            self._page.goto(IG_URL, wait_until="domcontentloaded", timeout=30000)
        self._call(_do)

    def check_session(self) -> tuple[bool, str]:
        def _do() -> tuple[bool, str]:
            self._ensure_open_impl()
            assert self._page is not None
            self._page.goto(IG_URL, wait_until="domcontentloaded", timeout=30000)
            self._page.wait_for_timeout(1800)
            has_login = self._page.locator('input[name="username"], input[name="password"]').count() > 0
            if has_login:
                return False, "Faça login no Instagram no navegador persistente."
            txt = self._page.inner_text("body")[:2000] if self._page.locator("body").count() else ""
            has_nav = (
                self._page.locator(
                    'svg[aria-label="New post"], svg[aria-label="Nova publicação"], '
                    'svg[aria-label="Home"], svg[aria-label="Página inicial"]'
                ).count() > 0
            )
            ch = detect_challenge(self._page.url, txt)
            if ch and not has_nav:
                return False, ch
            return True, "Sessão ativa no Instagram."
        return self._call(_do)

    def get_last_post_time(self):
        """Abre o perfil no Playwright, lê `<time datetime>` do post mais recente e retorna datetime local."""
        from datetime import datetime

        def _do():
            self._ensure_open_impl()
            assert self._page is not None
            p = self._page
            p.goto(IG_URL, wait_until="domcontentloaded", timeout=30000)
            p.wait_for_timeout(1800)
            self._assert_safe()

            opened_prof = False
            for sel in (
                'a[role="link"]:has(svg[aria-label="Perfil"])',
                'a[role="link"]:has(svg[aria-label="Profile"])',
                'a[role="link"]:has(img[alt*="Foto do perfil" i])',
                'a[role="link"]:has(img[alt*="profile picture" i])',
                'a[role="link"]:has-text("Perfil")',
                'a[role="link"]:has-text("Profile")',
            ):
                loc = p.locator(sel).first
                if loc.count() > 0 and loc.is_visible():
                    loc.click(timeout=4000)
                    opened_prof = True
                    break
            if not opened_prof:
                return None

            p.wait_for_timeout(2000)
            post = p.locator('a[href*="/reel/"], a[href*="/p/"]').first
            if post.count() == 0:
                return None
            post.click(timeout=4000)
            p.wait_for_timeout(2000)

            iso = ""
            t_loc = p.locator("time[datetime]").first
            if t_loc.count() > 0:
                iso = (t_loc.get_attribute("datetime") or "").strip()

            for csel in ('svg[aria-label="Fechar"]', 'svg[aria-label="Close"]', 'button[aria-label="Fechar"]', 'button[aria-label="Close"]'):
                cl = p.locator(csel).first
                if cl.count() > 0 and cl.is_visible():
                    try:
                        cl.click(timeout=2000)
                    except Exception as exc:
                        logger.debug("Falha ao fechar modal de post após ler horário: %s", exc)
                    break

            if not iso:
                return None
            dt_utc = datetime.fromisoformat(iso.replace("Z", "+00:00"))
            return dt_utc.astimezone().replace(tzinfo=None)

        return self._call(_do)

    def _assert_safe(self) -> None:
        assert self._page is not None
        txt = ""
        try:
            txt = self._page.inner_text("body")[:2000]
        except Exception as exc:
            logger.debug("Falha ao ler texto da página em _assert_safe: %s", exc)
        ch = detect_challenge(self._page.url, txt)
        if ch:
            raise ChallengeDetected(ch)

    def upload_reel(
        self,
        video_path: str,
        caption: str,
        first_comment: str = "",
        status_cb: Callable[[str], None] | None = None,
    ) -> None:
        return self._call(lambda: self._upload_reel_impl(video_path, caption, first_comment, status_cb))

    def _upload_reel_impl(
        self,
        video_path: str,
        caption: str,
        first_comment: str = "",
        status_cb: Callable[[str], None] | None = None,
    ) -> None:
        self._ensure_open_impl()
        assert self._page is not None
        p = self._page
        self._uploading = True
        try:
            if status_cb:
                status_cb("Fazendo upload")
            p.goto(IG_URL, wait_until="domcontentloaded", timeout=30000)
            p.wait_for_timeout(2000)
            self._assert_safe()

            # 1) Abrir modal de criação ("Criar" / "New post")
            create_selectors = [
                'svg[aria-label="New post"]',
                'svg[aria-label="Nova publicação"]',
                '[aria-label="New post"]',
                '[aria-label="Nova publicação"]',
                'a:has-text("Criar")',
                'a:has-text("Create")',
                'span:has-text("Criar")',
                'span:has-text("Create")',
            ]
            clicked = False
            for sel in create_selectors:
                loc = p.locator(sel).first
                if loc.count() > 0:
                    loc.click(timeout=5000)
                    clicked = True
                    break
            if not clicked:
                raise RuntimeError("Botão 'Criar / New post' não encontrado no Instagram.")

            p.wait_for_timeout(1200)
            # Submenu opcional "Post" / "Publicação" / "Reel"
            for sub in ('span:has-text("Publicação")', 'span:has-text("Post")', 'span:has-text("Reel")'):
                loc = p.locator(sub).first
                if loc.count() > 0 and loc.is_visible():
                    try:
                        loc.click(timeout=2000)
                        break
                    except Exception as exc:
                        logger.debug("Submenu '%s' não clicável no modal Criar: %s", sub, exc)

            # 2) Injetar vídeo no input[type="file"]
            file_input = p.locator('input[type="file"]').first
            file_input.wait_for(state="attached", timeout=10000)
            file_input.set_input_files(video_path)
            p.wait_for_timeout(3500)
            self._assert_safe()

            # 2.5) Selecionar proporção "Original" no corte antes de avançar
            for crop_sel in (
                'svg[aria-label="Selecionar corte"]',
                'svg[aria-label="Select crop"]',
                '[aria-label*="corte" i]',
                '[aria-label*="crop" i]',
            ):
                cloc = p.locator(crop_sel).first
                if cloc.count() > 0 and cloc.is_visible():
                    cloc.click(timeout=3000)
                    p.wait_for_timeout(700)
                    orig = p.locator('span:text-is("Original"), button:has-text("Original"), div[role="button"]:has-text("Original")').first
                    if orig.count() > 0 and orig.is_visible():
                        orig.click(timeout=3000)
                        p.wait_for_timeout(600)
                    break

            # 3) Avançar telas de corte / filtros ("Avançar" / "Next")
            for _ in range(3):
                advanced = False
                for nxt in ('button:has-text("Avançar")', 'button:has-text("Next")', 'div[role="button"]:has-text("Avançar")', 'div[role="button"]:has-text("Next")'):
                    loc = p.locator(nxt).first
                    if loc.count() > 0 and loc.is_visible():
                        loc.click(timeout=5000)
                        p.wait_for_timeout(1800)
                        advanced = True
                        break
                if not advanced:
                    break

            # 4) Preencher legenda
            if caption.strip():
                cap_selectors = [
                    'div[aria-label*="Escreva uma legenda"]',
                    'div[aria-label*="Write a caption"]',
                    'textarea[aria-label*="legenda"]',
                    'textarea[aria-label*="caption"]',
                    'div[role="textbox"]',
                ]
                for sel in cap_selectors:
                    loc = p.locator(sel).first
                    if loc.count() > 0 and loc.is_visible():
                        loc.click(timeout=4000)
                        p.keyboard.type(caption, delay=12)
                        break

            # 5) Publicar ("Compartilhar" / "Share")
            if status_cb:
                status_cb("Publicando")
            shared = False
            for sh in ('button:has-text("Compartilhar")', 'button:has-text("Share")', 'div[role="button"]:has-text("Compartilhar")', 'div[role="button"]:has-text("Share")'):
                loc = p.locator(sh).first
                if loc.count() > 0 and loc.is_visible():
                    loc.click(timeout=6000)
                    shared = True
                    break
            if not shared:
                raise RuntimeError("Botão 'Compartilhar / Share' não encontrado.")

            # Aguardar confirmação (até 90s para upload + processamento do vídeo)
            for _ in range(45):
                p.wait_for_timeout(2000)
                self._assert_safe()
                body = ""
                try:
                    body = p.inner_text("body").lower()
                except Exception as exc:
                    logger.debug("Falha transitória ao ler confirmação de publicação: %s", exc)
                if any(ok in body for ok in ("seu reel foi compartilhado", "sua publicação foi compartilhada", "your reel has been shared", "your post has been shared")):
                    break

            # 6) Comentário inicial opcional
            if first_comment.strip():
                p.wait_for_timeout(2000)
                for csel in ('textarea[aria-label*="Adicione um comentário"]', 'textarea[aria-label*="Add a comment"]', 'textarea[placeholder*="comentário"]', 'textarea[placeholder*="comment"]'):
                    loc = p.locator(csel).first
                    if loc.count() > 0 and loc.is_visible():
                        loc.click(timeout=4000)
                        p.keyboard.type(first_comment, delay=12)
                        p.keyboard.press("Enter")
                        p.wait_for_timeout(1500)
                        break
        except Exception as exc:
            msg = str(exc).lower()
            if "closed" in msg or "target" in msg:
                self._close_impl()
            raise
        finally:
            self._uploading = False

    def _close_impl(self) -> None:
        try:
            if self._ctx is not None:
                self._ctx.close()
        except Exception as exc:
            logger.debug("Falha ao fechar contexto Playwright IG: %s", exc)
        try:
            if self._pw is not None:
                self._pw.stop()
        except Exception as exc:
            logger.debug("Falha ao parar runtime Playwright IG: %s", exc)
        self._ctx = None
        self._page = None
        self._pw = None

    def close(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            self._cmd_q.put(None)
            self._thread.join(timeout=5)
        else:
            self._close_impl()
        self._thread = None
