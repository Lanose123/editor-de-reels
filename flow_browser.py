"""Automação de navegador persistente para geração em massa no Google Flow.

Suporta fluxo com ingredientes de identidade fixa da modelo (`Folha` + `Foto 3x4`)
combinados com múltiplas imagens de referência, mantendo sessão persistente do Google
em `perfis/<modelo>/flow_browser/`.

Inclui:
- Thread dedicada para Playwright Sync API (respeitando afinidade de greenlet)
- Mitigação básica de fingerprint (`navigator.webdriver = undefined`)
- Detecção de login pendente, fim de créditos/limite diário e recusa por política
- Download automático em resolução máxima com fallback via fetch autenticado + escrita atômica
- Retry automático com backoff em falhas transitórias de UI/rede
"""
from __future__ import annotations

import base64
import os
import queue
import random
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Protocol

import flow_queue

FLOW_URL = "https://labs.google/fx/tools/flow"

_AUTH_URL_PARTS = (
    "accounts.google.com",
    "/signin",
    "/servicelogin",
    "/v3/signin",
)
_CREDITS_TEXT_PARTS = (
    "out of credits",
    "no ai credits",
    "not enough credits",
    "insufficient credits",
    "daily limit reached",
    "usage limit reached",
    "créditos esgotados",
    "sem créditos",
    "limite diário atingido",
    "limite de uso atingido",
    "upgrade to continue",
)
_POLICY_TEXT_PARTS = (
    "violates our policies",
    "policy violation",
    "couldn't generate",
    "unable to generate",
    "blocked by safety",
    "viola nossas políticas",
    "não foi possível gerar",
)


class FlowBlockerDetected(RuntimeError):
    """Levantada quando falta login Google, há desafio de conta ou os créditos acabaram."""


class FlowGenerationRefused(RuntimeError):
    """Levantada quando o Flow recusa apenas o item atual por filtro/política."""


class FlowDriver(Protocol):
    def generate_item(
        self,
        ingredients: list[str],
        prompt: str,
        out_dir: str | Path,
        *,
        mode: str = "image",
        aspect_ratio: str = "9:16",
        status_cb: Callable[[str], None] | None = None,
        cancel_cb: Callable[[], bool] | None = None,
    ) -> list[str]: ...


def detect_flow_blocker(url: str, body_text: str = "") -> tuple[str | None, str]:
    """Analisa URL e texto da página do Google Flow.

    Retorna `(mensagem, tipo)` onde `tipo` é `"auth"`, `"credits"`, `"policy"` ou `""`.
    """
    u = (url or "").lower()
    for part in _AUTH_URL_PARTS:
        if part in u:
            return "Login na conta Google pendente ou sessão expirada no Google Flow.", "auth"

    low = (body_text or "").lower()
    for phrase in _CREDITS_TEXT_PARTS:
        if phrase in low:
            return f"Créditos/limite do Google Flow atingido ('{phrase}'). Fila pausada.", "credits"
    for phrase in _POLICY_TEXT_PARTS:
        if phrase in low:
            return f"Geração recusada pelo filtro do Google Flow ('{phrase}').", "policy"
    return None, ""


def collect_ingredients(sheet_photo: str, portrait_3x4: str, ref_image: str) -> list[str]:
    """Monta e valida a lista ordenada de ingredientes `[Folha, 3x4, Referência]`."""
    ref_p = Path(ref_image) if ref_image else None
    if not ref_p or not ref_p.is_file():
        raise FileNotFoundError(f"Imagem de referência não encontrada: {ref_image}")

    out: list[str] = []
    for cand in (sheet_photo, portrait_3x4):
        if cand:
            p = Path(cand)
            if p.is_file() and str(p) not in out:
                out.append(str(p))

    if not out:
        raise ValueError(
            "Configure pelo menos a imagem Folha ou a Foto 3x4 da modelo antes de iniciar a fila."
        )

    if str(ref_p) not in out:
        out.append(str(ref_p))
    return out


def has_qt_webengine() -> bool:
    try:
        from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: F401
        return True
    except Exception:
        return False


def has_playwright() -> bool:
    try:
        import playwright.sync_api  # noqa: F401
        return True
    except Exception:
        return False


def generate_with_retries(
    driver: FlowDriver,
    item: flow_queue.FlowJobItem,
    config: flow_queue.FlowConfig,
    *,
    sheet_photo: str,
    portrait_3x4: str,
    out_dir: str | Path,
    log_cb: Callable[[str], None] | None = None,
    status_cb: Callable[[str], None] | None = None,
    cancel_cb: Callable[[], bool] | None = None,
) -> list[str]:
    """Executa geração no Google Flow com retry/backoff em erros transitórios.

    Propaga `FlowBlockerDetected` e `FlowGenerationRefused` imediatamente sem desperdício de créditos.
    """
    ingredients = collect_ingredients(sheet_photo, portrait_3x4, item.ref_image)
    attempts = max(1, int(config.max_retries) + 1)
    last_exc: Exception | None = None

    for attempt in range(1, attempts + 1):
        if cancel_cb and cancel_cb():
            raise RuntimeError("Operação cancelada pelo usuário.")
        try:
            if log_cb:
                log_cb(
                    f"Tentativa {attempt}/{attempts} — {Path(item.ref_image).name} "
                    f"({len(ingredients)} ingredientes)…"
                )
            outputs = driver.generate_item(
                ingredients,
                item.prompt or config.default_prompt,
                out_dir,
                mode=item.mode or config.mode,
                aspect_ratio=item.aspect_ratio or config.aspect_ratio,
                status_cb=status_cb,
                cancel_cb=cancel_cb,
            )
            if not outputs:
                raise RuntimeError("Nenhum arquivo gerado foi baixado do Google Flow.")
            return outputs
        except (FlowBlockerDetected, FlowGenerationRefused):
            raise
        except Exception as exc:
            last_exc = exc
            if log_cb:
                log_cb(f"Falha na tentativa {attempt}/{attempts}: {exc}")
            if attempt < attempts:
                wait_s = min(20, 4 * attempt)
                if log_cb:
                    log_cb(f"Aguardando {wait_s}s antes da próxima tentativa…")
                time.sleep(wait_s)

    assert last_exc is not None
    raise last_exc


class PlaywrightFlowDriver:
    """Driver persistente do Google Flow usando Playwright Chromium em thread dedicada."""

    def __init__(
        self,
        session_dir: str | Path,
        *,
        flow_url: str = FLOW_URL,
        headless: bool = False,
        timeout_seconds: int = 180,
    ) -> None:
        self.session_dir = Path(session_dir)
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.flow_url = (flow_url or FLOW_URL).strip()
        self.headless = headless
        self.timeout_seconds = max(30, int(timeout_seconds))
        self._pw = None
        self._ctx = None
        self._page = None
        self._cmd_q: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None

    def _ensure_thread(self) -> None:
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

        self._thread = threading.Thread(target=_loop, name="PlaywrightFlowDriver", daemon=True)
        self._thread.start()

    def _call(self, fn):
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
            except Exception:
                pass
            self._close_impl()

        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self._ctx = self._pw.chromium.launch_persistent_context(
            user_data_dir=str(self.session_dir),
            headless=self.headless,
            accept_downloads=True,
            viewport={"width": 1280, "height": 860},
            args=["--disable-blink-features=AutomationControlled"],
        )
        self._ctx.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        )
        self._page = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()

    def _close_impl(self) -> None:
        try:
            if self._ctx is not None:
                self._ctx.close()
        except Exception:
            pass
        try:
            if self._pw is not None:
                self._pw.stop()
        except Exception:
            pass
        self._page = None
        self._ctx = None
        self._pw = None

    def close(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            self._cmd_q.put(None)
            self._thread.join(timeout=5)
        self._thread = None

    def open_flow(self) -> None:
        def _go() -> None:
            self._ensure_open_impl()
            assert self._page is not None
            self._page.goto(self.flow_url, wait_until="domcontentloaded", timeout=45000)

        self._call(_go)

    def check_session(self) -> tuple[bool, str]:
        def _chk() -> tuple[bool, str]:
            self._ensure_open_impl()
            assert self._page is not None
            if not self._page.url or self._page.url == "about:blank":
                self._page.goto(self.flow_url, wait_until="domcontentloaded", timeout=45000)
                self._page.wait_for_timeout(1500)
            body = ""
            try:
                body = self._page.inner_text("body")[:2500]
            except Exception:
                pass
            msg, kind = detect_flow_blocker(self._page.url, body)
            if kind == "auth":
                return False, msg or "Login pendente no Google."
            if kind == "credits":
                return False, msg or "Sem créditos no Google Flow."
            if "flow" in (self._page.url or "").lower() or "labs.google" in (self._page.url or "").lower():
                return True, "Sessão Google Flow ativa."
            return False, "Abra o Google Flow e conclua o login."

        return self._call(_chk)

    def generate_item(
        self,
        ingredients: list[str],
        prompt: str,
        out_dir: str | Path,
        *,
        mode: str = "image",
        aspect_ratio: str = "9:16",
        status_cb: Callable[[str], None] | None = None,
        cancel_cb: Callable[[], bool] | None = None,
    ) -> list[str]:
        return self._call(
            lambda: self._generate_item_impl(
                ingredients,
                prompt,
                out_dir,
                mode=mode,
                aspect_ratio=aspect_ratio,
                status_cb=status_cb,
                cancel_cb=cancel_cb,
            )
        )

    def _check_blockers_on_page(self) -> None:
        assert self._page is not None
        body = ""
        try:
            body = self._page.inner_text("body")[:3000]
        except Exception:
            pass
        msg, kind = detect_flow_blocker(self._page.url, body)
        if kind in ("auth", "credits"):
            raise FlowBlockerDetected(msg or "Bloqueio na conta do Google Flow.")
        if kind == "policy":
            raise FlowGenerationRefused(msg or "Geração recusada pelo filtro do Google Flow.")

    def _find_prompt_box(self):
        assert self._page is not None
        selectors = [
            'textarea[placeholder*="prompt" i]',
            'textarea[placeholder*="describe" i]',
            'textarea[placeholder*="descreva" i]',
            'textarea[aria-label*="prompt" i]',
            'div[contenteditable="true"][role="textbox"]',
            "textarea",
        ]
        for sel in selectors:
            loc = self._page.locator(sel).first
            try:
                if loc.count() > 0 and loc.is_visible():
                    return loc
            except Exception:
                continue
        return None

    def _snapshot_media_srcs(self) -> set[str]:
        assert self._page is not None
        try:
            srcs = self._page.evaluate(
                """() => {
                    const out = [];
                    for (const el of document.querySelectorAll('img, video, video source')) {
                        const s = el.currentSrc || el.src || '';
                        if (s) out.push(s);
                    }
                    return out;
                }"""
            )
            return set(srcs or [])
        except Exception:
            return set()

    def _upload_ingredients(self, ingredients: list[str]) -> None:
        assert self._page is not None
        p = self._page

        # Limpa ingredientes anteriores se houver botão de remover chips de anexo
        try:
            p.evaluate(
                """() => {
                    for (const b of document.querySelectorAll('button[aria-label*="Remove" i], button[aria-label*="Remover" i]')) {
                        const r = b.getBoundingClientRect();
                        if (r.width > 0 && r.height > 0 && r.width < 48) b.click();
                    }
                }"""
            )
            p.wait_for_timeout(400)
        except Exception:
            pass

        # Tenta input[type=file] existente com suporte a múltiplos arquivos ou envio sequencial
        file_input = p.locator('input[type="file"]').first
        if file_input.count() > 0:
            is_multi = False
            try:
                is_multi = bool(file_input.get_attribute("multiple") is not None)
            except Exception:
                pass
            if is_multi:
                file_input.set_input_files(ingredients)
                p.wait_for_timeout(1200)
                return
            for ing in ingredients:
                file_input.set_input_files(ing)
                p.wait_for_timeout(random.randint(700, 1200))
            return

        # Se não há input[type=file] montado no DOM, aciona botão de adicionar ingrediente/upload
        add_selectors = [
            'button:has-text("Add")',
            'button:has-text("Adicionar")',
            'button:has-text("Ingredients")',
            'button:has-text("Ingredientes")',
            'button[aria-label*="Add" i]',
            'button[aria-label*="Upload" i]',
            'button[aria-label*="Adicionar" i]',
            'button[aria-label*="image" i]',
        ]
        for ing in ingredients:
            uploaded = False
            for sel in add_selectors:
                btn = p.locator(sel).first
                try:
                    if btn.count() > 0 and btn.is_visible():
                        with p.expect_file_chooser(timeout=4000) as fc_info:
                            btn.click()
                        fc_info.value.set_files(ing)
                        uploaded = True
                        p.wait_for_timeout(random.randint(800, 1300))
                        break
                except Exception:
                    fi = p.locator('input[type="file"]').first
                    if fi.count() > 0:
                        fi.set_input_files(ing)
                        uploaded = True
                        p.wait_for_timeout(random.randint(800, 1300))
                        break
            if not uploaded:
                raise RuntimeError(
                    f"Não foi possível anexar o ingrediente {Path(ing).name} no Google Flow. "
                    "Verifique se um projeto está aberto no navegador."
                )

    def _download_generated_media(
        self,
        new_srcs: list[str],
        out_dir: Path,
        ref_stem: str,
        mode: str,
    ) -> list[str]:
        assert self._page is not None
        p = self._page
        out_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        saved: list[str] = []

        # 1) Tenta download nativo pelo botão Download/Baixar do Flow (máxima resolução)
        for sel in (
            'button[aria-label*="Download" i]',
            'button[aria-label*="Baixar" i]',
            'button:has-text("Download")',
            'button:has-text("Baixar")',
        ):
            btn = p.locator(sel).last
            try:
                if btn.count() > 0 and btn.is_visible():
                    with p.expect_download(timeout=15000) as dl_info:
                        btn.click()
                    dl = dl_info.value
                    ext = Path(dl.suggested_filename or "").suffix or (".mp4" if mode == "video" else ".png")
                    dst = out_dir / f"flow_{ref_stem}_{ts}{ext}"
                    tmp = dst.with_suffix(dst.suffix + ".tmp")
                    dl.save_as(str(tmp))
                    os.replace(tmp, dst)
                    saved.append(str(dst))
                    return saved
            except Exception:
                continue

        # 2) Fallback: baixa o(s) novo(s) src autenticado(s) via fetch() -> base64 -> escrita atômica
        for idx, src in enumerate(new_srcs[:4], 1):
            try:
                b64_data = p.evaluate(
                    """async (url) => {
                        const r = await fetch(url);
                        const blob = await r.blob();
                        return await new Promise((resolve, reject) => {
                            const fr = new FileReader();
                            fr.onloadend = () => resolve({ dataUrl: fr.result, mime: blob.type || '' });
                            fr.onerror = reject;
                            fr.readAsDataURL(blob);
                        });
                    }""",
                    src,
                )
                data_url = str((b64_data or {}).get("dataUrl", ""))
                mime = str((b64_data or {}).get("mime", "")).lower()
                if "," not in data_url:
                    continue
                raw_bytes = base64.b64decode(data_url.split(",", 1)[1])
                if len(raw_bytes) < 2048:
                    continue
                if "mp4" in mime or "video" in mime:
                    ext = ".mp4"
                elif "jpeg" in mime or "jpg" in mime:
                    ext = ".jpg"
                elif "webp" in mime:
                    ext = ".webp"
                else:
                    ext = ".png"
                dst = out_dir / f"flow_{ref_stem}_{ts}_{idx}{ext}"
                tmp = dst.with_suffix(dst.suffix + ".tmp")
                tmp.write_bytes(raw_bytes)
                os.replace(tmp, dst)
                saved.append(str(dst))
            except Exception:
                continue

        return saved

    def _generate_item_impl(
        self,
        ingredients: list[str],
        prompt: str,
        out_dir: str | Path,
        *,
        mode: str = "image",
        aspect_ratio: str = "9:16",
        status_cb: Callable[[str], None] | None = None,
        cancel_cb: Callable[[], bool] | None = None,
    ) -> list[str]:
        self._ensure_open_impl()
        assert self._page is not None
        p = self._page

        if status_cb:
            status_cb("Abrindo Google Flow")
        if not p.url or ("flow" not in p.url.lower() and "labs.google" not in p.url.lower()):
            p.goto(self.flow_url, wait_until="domcontentloaded", timeout=45000)
            p.wait_for_timeout(2000)

        self._check_blockers_on_page()

        # Se estiver na home do Flow sem caixa de prompt, tenta abrir/criar novo projeto
        prompt_box = self._find_prompt_box()
        if prompt_box is None:
            for sel in ('button:has-text("New project")', 'button:has-text("Novo projeto")', 'a:has-text("New project")'):
                btn = p.locator(sel).first
                try:
                    if btn.count() > 0 and btn.is_visible():
                        btn.click()
                        p.wait_for_timeout(2200)
                        break
                except Exception:
                    continue
            prompt_box = self._find_prompt_box()
            if prompt_box is None:
                self._check_blockers_on_page()
                raise RuntimeError(
                    "Caixa de prompt do Google Flow não encontrada. Abra um projeto no navegador do Flow."
                )

        # Seleciona modo (Image / Video) e proporção se disponíveis
        mode_labels = ("Image", "Imagem") if mode == "image" else ("Video", "Vídeo")
        for lbl in mode_labels:
            btn = p.locator(f'button:has-text("{lbl}"), [role="tab"]:has-text("{lbl}")').first
            try:
                if btn.count() > 0 and btn.is_visible():
                    btn.click()
                    p.wait_for_timeout(400)
                    break
            except Exception:
                pass

        ar_btn = p.locator(f'button:has-text("{aspect_ratio}"), [role="option"]:has-text("{aspect_ratio}")').first
        try:
            if ar_btn.count() > 0 and ar_btn.is_visible():
                ar_btn.click()
                p.wait_for_timeout(300)
        except Exception:
            pass

        before_srcs = self._snapshot_media_srcs()

        if status_cb:
            status_cb("Enviando ingredientes (Folha + 3x4 + Ref)")
        self._upload_ingredients(ingredients)

        if cancel_cb and cancel_cb():
            raise RuntimeError("Operação cancelada pelo usuário.")

        if status_cb:
            status_cb("Preenchendo prompt")
        prompt_box = self._find_prompt_box()
        if prompt_box is None:
            raise RuntimeError("Caixa de prompt desapareceu após anexar ingredientes.")
        prompt_box.click()
        p.wait_for_timeout(250)
        try:
            prompt_box.fill("")
            prompt_box.fill(prompt)
        except Exception:
            p.keyboard.press("Control+A")
            p.keyboard.press("Backspace")
            p.keyboard.insert_text(prompt)
        p.wait_for_timeout(random.randint(400, 800))

        # Clica no botão Gerar/Enviar
        if status_cb:
            status_cb("Gerando mídia no Flow")
        clicked_gen = False
        for sel in (
            'button:has-text("Generate")',
            'button:has-text("Gerar")',
            'button:has-text("Create")',
            'button:has-text("Criar")',
            'button[aria-label*="Generate" i]',
            'button[aria-label*="Send" i]',
            'button[type="submit"]',
        ):
            btn = p.locator(sel).last
            try:
                if btn.count() > 0 and btn.is_visible() and btn.is_enabled():
                    btn.click()
                    clicked_gen = True
                    break
            except Exception:
                continue
        if not clicked_gen:
            p.keyboard.press("Enter")

        # Polling aguardando nova mídia de alta resolução aparecer
        deadline = time.time() + self.timeout_seconds
        new_media: list[str] = []
        while time.time() < deadline:
            if cancel_cb and cancel_cb():
                raise RuntimeError("Operação cancelada pelo usuário.")
            p.wait_for_timeout(2500)
            self._check_blockers_on_page()

            try:
                found = p.evaluate(
                    """(mode) => {
                        const out = [];
                        if (mode === 'video') {
                            for (const v of document.querySelectorAll('video')) {
                                const s = v.currentSrc || v.src || (v.querySelector('source') ? v.querySelector('source').src : '');
                                if (s) out.push(s);
                            }
                        } else {
                            for (const img of document.querySelectorAll('img')) {
                                const s = img.currentSrc || img.src || '';
                                if (s && img.complete && img.naturalWidth >= 400 && img.naturalHeight >= 400) {
                                    out.push(s);
                                }
                            }
                        }
                        return out;
                    }""",
                    mode,
                )
            except Exception:
                found = []

            fresh = [s for s in (found or []) if s not in before_srcs]
            if fresh:
                new_media = fresh
                p.wait_for_timeout(1200)
                break

        if not new_media:
            raise RuntimeError(
                f"Tempo esgotado ({self.timeout_seconds}s) aguardando o Google Flow concluir a geração."
            )

        if status_cb:
            status_cb("Baixando resultado")
        ref_stem = Path(ingredients[-1]).stem
        saved = self._download_generated_media(new_media, Path(out_dir), ref_stem, mode)
        if not saved:
            raise RuntimeError("Geração apareceu na tela, mas não foi possível baixar o arquivo.")
        return saved
