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
        model_name: str = "Nano Banana 3",
        resolution: str = "1k",
        thinking_level: str = "Baixo",
        batch_count: int = 4,
        identity_count: int = 0,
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
    identity_count = max(0, len(ingredients) - 1)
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
                model_name=config.model_name,
                resolution=config.resolution,
                thinking_level=config.thinking_level,
                batch_count=config.batch_count,
                identity_count=identity_count,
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
        self._pinned_identity: tuple[str, ...] | None = None
        self._pinned_url: str = ""
        self._settings_sig: tuple | None = None
        self._settings_url: str = ""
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

    def _pick_flow_page(self) -> None:
        if self._ctx is None:
            return
        pages = [pg for pg in self._ctx.pages if not pg.is_closed()]
        if not pages:
            self._page = self._ctx.new_page()
            return
        for pg in reversed(pages):
            u = (pg.url or "").lower()
            if "flow" in u or "labs.google" in u:
                self._page = pg
                return
        self._page = pages[-1]

    def _ensure_open_impl(self) -> None:
        if self._ctx is not None:
            try:
                self._pick_flow_page()
                if self._page is not None and not self._page.is_closed():
                    return
            except Exception:
                pass
            self._close_impl()

        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        base_kwargs = {
            "user_data_dir": str(self.session_dir),
            "headless": self.headless,
            "accept_downloads": True,
            "viewport": {"width": 1280, "height": 860},
            "args": [
                "--disable-blink-features=AutomationControlled",
                "--no-first-run",
                "--no-default-browser-check",
            ],
        }
        # Prefere Google Chrome real (evita HTTP 403 no endpoint do Google Flow); fallback para Chromium do Playwright
        try:
            self._ctx = self._pw.chromium.launch_persistent_context(channel="chrome", **base_kwargs)
        except Exception:
            self._ctx = self._pw.chromium.launch_persistent_context(**base_kwargs)

        self._ctx.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        )
        self._pick_flow_page()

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
        self._pinned_identity = None
        self._pinned_url = ""
        self._settings_sig = None
        self._settings_url = ""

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
                has_box = self._find_prompt_box() is not None
                if has_box:
                    return True, "Sessão Google Flow ativa (editor pronto)."
                return True, "Sessão Google Flow ativa (abra ou crie um projeto na página)."
            return False, "Abra o Google Flow e conclua o login."

        return self._call(_chk)

    def inspect_dom(self) -> str:
        """Retorna um diagnóstico compacto dos elementos visíveis do Google Flow para depuração."""
        def _diag() -> str:
            self._ensure_open_impl()
            assert self._page is not None
            p = self._page
            info = p.evaluate(
                """() => {
                    const vis = (el) => {
                        const r = el.getBoundingClientRect();
                        return r.width > 0 && r.height > 0;
                    };
                    const files = Array.from(document.querySelectorAll('input[type="file"]')).map(el => ({
                        id: el.id || '', accept: el.accept || '', multiple: !!el.multiple, visible: vis(el)
                    }));
                    const editors = Array.from(document.querySelectorAll('[contenteditable="true"], textarea')).filter(vis).map(el => ({
                        tag: el.tagName, id: el.id || '', role: el.getAttribute('role') || '',
                        slate: el.getAttribute('data-slate-editor') || '',
                        placeholder: el.getAttribute('placeholder') || el.getAttribute('aria-label') || ''
                    }));
                    const btns = Array.from(document.querySelectorAll('button, [role="button"]')).filter(vis).slice(0, 35).map(el => {
                        const r = el.getBoundingClientRect();
                        return {
                            txt: (el.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 40),
                            aria: (el.getAttribute('aria-label') || '').slice(0, 40),
                            disabled: !!el.disabled || el.getAttribute('aria-disabled') === 'true',
                            xy: [Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)]
                        };
                    });
                    return { url: location.href, files, editors, btns };
                }"""
            )
            lines = [
                f"URL: {info.get('url', '')}",
                f"Frames: {len(p.frames)} | input[file]: {len(info.get('files', []))} -> {info.get('files', [])}",
                f"Editores: {info.get('editors', [])}",
                "Botões visíveis:",
            ]
            for b in info.get("btns", []):
                lines.append(f"  txt={b['txt']!r} aria={b['aria']!r} dis={b['disabled']} xy={b['xy']}")
            return "\n".join(lines)

        return self._call(_diag)

    def generate_item(
        self,
        ingredients: list[str],
        prompt: str,
        out_dir: str | Path,
        *,
        mode: str = "image",
        aspect_ratio: str = "9:16",
        model_name: str = "Nano Banana 3",
        resolution: str = "1k",
        thinking_level: str = "Baixo",
        batch_count: int = 4,
        identity_count: int = 0,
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
                model_name=model_name,
                resolution=resolution,
                thinking_level=thinking_level,
                batch_count=batch_count,
                identity_count=identity_count,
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
            '[data-slate-editor="true"]',
            '#PINHOLE_TEXT_AREA_ELEMENT_ID',
            'div[contenteditable="true"][role="textbox"]',
            'div[contenteditable="true"]',
            'textarea[placeholder*="prompt" i]',
            'textarea[placeholder*="describe" i]',
            'textarea[placeholder*="descreva" i]',
            'textarea[placeholder*="create" i]',
            'textarea[placeholder*="generate" i]',
            'textarea[aria-label*="prompt" i]',
            "textarea",
        ]
        for frame in self._page.frames:
            for sel in selectors:
                loc = frame.locator(sel).first
                try:
                    if loc.count() > 0 and loc.is_visible():
                        return loc
                except Exception:
                    continue
        return None

    def _snapshot_media_srcs(self) -> set[str]:
        """Coleta todas as URLs de <img> e <video> no documento principal e iframes."""
        assert self._page is not None
        all_srcs: set[str] = set()
        for frame in self._page.frames:
            try:
                srcs = frame.evaluate(
                    """() => {
                        const out = [];
                        for (const el of document.querySelectorAll('img, video, video source')) {
                            const s = el.currentSrc || el.src || '';
                            if (s) out.push(s);
                        }
                        return out;
                    }"""
                )
                for s in (srcs or []):
                    all_srcs.add(s)
            except Exception:
                continue
        return all_srcs

    def _count_attached_chips(self) -> int:
        assert self._page is not None
        total = 0
        for frame in self._page.frames:
            try:
                cnt = frame.evaluate(
                    """() => {
                        let c = 0;
                        const sels = [
                            'button[aria-label*="Remove" i]',
                            'button[aria-label*="Remover" i]',
                            'button[aria-label*="Delete" i]',
                            'button:has(i)',
                        ];
                        for (const b of document.querySelectorAll('button')) {
                            const r = b.getBoundingClientRect();
                            if (r.width <= 0 || r.height <= 0) continue;
                            const txt = (b.innerText || '').trim().toLowerCase();
                            const aria = (b.getAttribute('aria-label') || '').toLowerCase();
                            if ((txt === 'close' || txt === 'cancel' || aria.includes('remove') || aria.includes('remover')) && r.width < 48) {
                                c++;
                            }
                        }
                        for (const img of document.querySelectorAll('img')) {
                            const r = img.getBoundingClientRect();
                            if (r.width >= 24 && r.width <= 160 && r.height >= 24 && r.height <= 160 && r.top > window.innerHeight * 0.45) {
                                c++;
                            }
                        }
                        return c;
                    }"""
                )
                total += int(cnt or 0)
            except Exception:
                continue
        return total

    def _confirm_crop_modal_if_open(self) -> bool:
        """Clica em 'Crop and Save' / 'Cortar e salvar' / 'Save' caso o Flow abra modal de recorte."""
        assert self._page is not None
        p = self._page
        crop_sels = (
            'button:has-text("Crop and Save")',
            'button:has-text("Crop and save")',
            'button:has-text("Cortar e salvar")',
            'button:has-text("Save")',
            'button:has-text("Salvar")',
            'button:has-text("Confirm")',
            'button:has-text("Confirmar")',
        )
        for _ in range(4):
            p.wait_for_timeout(600)
            for frame in p.frames:
                for sel in crop_sels:
                    btn = frame.locator(sel).last
                    try:
                        if btn.count() > 0 and btn.is_visible() and btn.is_enabled():
                            box = btn.bounding_box()
                            if box:
                                p.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                            else:
                                btn.click()
                            p.wait_for_timeout(1200)
                            return True
                    except Exception:
                        continue
        return False

    def _find_all_file_inputs(self):
        assert self._page is not None
        found = []
        for frame in self._page.frames:
            locs = frame.locator('input[type="file"]')
            try:
                n = locs.count()
            except Exception:
                n = 0
            for i in range(n):
                found.append((frame, locs.nth(i)))
        return found

    def _remove_composer_chips(self, keep_first: int = 0) -> int:
        """Remove chips/anexos do composer mantendo os `keep_first` primeiros (Folha + 3x4 fixos)."""
        assert self._page is not None
        removed = 0
        try:
            removed = int(
                self._page.evaluate(
                    """(keepFirst) => {
                        const btns = [];
                        for (const b of document.querySelectorAll('button')) {
                            const r = b.getBoundingClientRect();
                            if (r.width <= 0 || r.height <= 0 || r.width >= 48 || r.top < window.innerHeight * 0.45) continue;
                            const txt = (b.innerText || '').trim().toLowerCase();
                            const aria = (b.getAttribute('aria-label') || '').toLowerCase();
                            if (txt === 'close' || txt === 'cancel' || aria.includes('remove') || aria.includes('remover')) {
                                btns.push({ el: b, x: r.left });
                            }
                        }
                        btns.sort((a, b) => a.x - b.x);
                        let count = 0;
                        for (let i = btns.length - 1; i >= keepFirst; i--) {
                            btns[i].el.click();
                            count++;
                        }
                        return count;
                    }""",
                    keep_first,
                )
                or 0
            )
        except Exception:
            pass
        return removed

    def _upload_ingredients(
        self,
        ingredients: list[str],
        *,
        identity_count: int = 0,
        status_cb: Callable[[str], None] | None = None,
    ) -> None:
        assert self._page is not None
        p = self._page

        fixed_id = tuple(ingredients[:identity_count]) if identity_count > 0 else ()
        cur_chips = self._count_attached_chips()
        reuse_pinned = bool(
            fixed_id
            and self._pinned_identity == fixed_id
            and self._pinned_url == (p.url or "")
            and cur_chips >= identity_count
        )

        if reuse_pinned:
            # Mantém Folha + 3x4 já subidas e remove apenas a referência anterior!
            self._remove_composer_chips(keep_first=identity_count)
            p.wait_for_timeout(500)
            to_upload = list(ingredients[identity_count:])
            if status_cb and to_upload:
                status_cb(
                    f"Folha + 3x4 já fixadas no Flow — subindo apenas a referência {Path(to_upload[0]).name}…"
                )
        else:
            # 1º item do lote (ou mudou de modelo/projeto): sobe Folha + 3x4 + Referência 1 de uma vez!
            self._remove_composer_chips(keep_first=0)
            p.wait_for_timeout(500)
            to_upload = list(ingredients)
            if status_cb:
                status_cb(f"1º envio do lote: subindo Folha + 3x4 + referência de uma vez ({len(to_upload)} arquivos)…")

        if not to_upload:
            return

        before_chips = self._count_attached_chips()
        before_imgs = self._snapshot_media_srcs()

        # 1) Tenta input[type="file"] já montado no DOM (envia todos de uma vez se suportar multiple!)
        file_inputs = self._find_all_file_inputs()
        uploaded_count = 0

        if file_inputs:
            chosen = file_inputs[0][1]
            for _fr, loc in file_inputs:
                try:
                    acc = (loc.get_attribute("accept") or "").lower()
                    if "image" in acc or not acc:
                        chosen = loc
                        break
                except Exception:
                    pass

            is_multi = False
            try:
                is_multi = bool(chosen.get_attribute("multiple") is not None)
            except Exception:
                pass

            if is_multi and len(to_upload) > 1:
                try:
                    chosen.set_input_files(to_upload)
                    p.wait_for_timeout(1600)
                    for _ in range(len(to_upload)):
                        if not self._confirm_crop_modal_if_open():
                            break
                    uploaded_count = len(to_upload)
                except Exception:
                    uploaded_count = 0

            if uploaded_count == 0:
                for idx, ing in enumerate(to_upload, 1):
                    if status_cb:
                        status_cb(f"Anexando {idx}/{len(to_upload)}: {Path(ing).name}")
                    try:
                        chosen.set_input_files(ing)
                        p.wait_for_timeout(1200)
                        self._confirm_crop_modal_if_open()
                        p.wait_for_timeout(random.randint(600, 1000))
                        uploaded_count += 1
                    except Exception:
                        break

        # 2) Se não havia input[type="file"] (ou falhou), clica no botão '+' / 'add_2' / 'Upload'
        if uploaded_count < len(to_upload):
            add_selectors = (
                'button:has-text("add_2")',
                'button:has(i:text-is("add_2"))',
                'button:has(span:text-is("add_2"))',
                'button:has(i:text-is("add"))',
                'button:has(span:text-is("add"))',
                'button:has(i:text-is("add_photo_alternate"))',
                'button:has(i:text-is("upload"))',
                'button[aria-label*="Add" i]',
                'button[aria-label*="Upload" i]',
                'button[aria-label*="Adicionar" i]',
                'button[aria-label*="Fazer upload" i]',
                'button:has-text("Upload")',
                'button:has-text("Fazer upload")',
                'button:has-text("Add")',
                'button:has-text("Adicionar")',
            )
            remaining = to_upload[uploaded_count:]
            for idx, ing in enumerate(remaining, uploaded_count + 1):
                if status_cb:
                    status_cb(f"Anexando {idx}/{len(to_upload)}: {Path(ing).name}")
                ok_one = False
                for frame in p.frames:
                    if ok_one:
                        break
                    for sel in add_selectors:
                        btn = frame.locator(sel).last
                        try:
                            if btn.count() == 0 or not btn.is_visible():
                                continue
                            box = btn.bounding_box()
                            try:
                                with p.expect_file_chooser(timeout=3000) as fc_info:
                                    if box:
                                        p.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                                    else:
                                        btn.click()
                                fc = fc_info.value
                                if fc.is_multiple() and idx == 1 and len(to_upload) > 1:
                                    fc.set_files(to_upload)
                                    uploaded_count = len(to_upload)
                                    ok_one = True
                                else:
                                    fc.set_files(ing)
                                    uploaded_count += 1
                                    ok_one = True
                            except Exception:
                                p.wait_for_timeout(500)
                                sub_fi = self._find_all_file_inputs()
                                if sub_fi:
                                    sub_fi[-1][1].set_input_files(ing)
                                    uploaded_count += 1
                                    ok_one = True
                                else:
                                    for up_sel in (
                                        'button:has-text("Upload")',
                                        'button:has-text("Fazer upload")',
                                        '[role="menuitem"]:has-text("Upload")',
                                        '[role="menuitem"]:has-text("Fazer upload")',
                                    ):
                                        up_btn = frame.locator(up_sel).first
                                        if up_btn.count() > 0 and up_btn.is_visible():
                                            with p.expect_file_chooser(timeout=4000) as fc2:
                                                up_btn.click()
                                            fc2.value.set_files(ing)
                                            uploaded_count += 1
                                            ok_one = True
                                            break
                            if ok_one:
                                p.wait_for_timeout(1200)
                                self._confirm_crop_modal_if_open()
                                p.wait_for_timeout(random.randint(600, 1000))
                                break
                        except Exception:
                            continue
                if uploaded_count >= len(to_upload):
                    break

        after_chips = self._count_attached_chips()
        after_imgs = self._snapshot_media_srcs()
        if uploaded_count == 0 or (after_chips <= before_chips and len(after_imgs) <= len(before_imgs)):
            self._pinned_identity = None
            self._pinned_url = ""
            raise RuntimeError(
                "Upload das imagens não foi confirmado no Google Flow (nenhum anexo novo apareceu no composer). "
                "Abra um projeto no Flow e clique em '🔎 DOM' para verificar os botões."
            )

        if fixed_id:
            self._pinned_identity = fixed_id
            self._pinned_url = p.url or ""

    def _find_create_button_box(self) -> dict | None:
        """Localiza o botão real de Criar/Gerar (`arrow_forward` / ícone de envio) e devolve sua bounding box."""
        assert self._page is not None
        p = self._page
        selectors = (
            'button:has-text("arrow_forward")',
            'button:has(i:text-is("arrow_forward"))',
            'button:has(span:text-is("arrow_forward"))',
            'button:has(i:text-is("east"))',
            'button:has(i:text-is("send"))',
            'button[aria-label*="Create" i]',
            'button[aria-label*="Generate" i]',
            'button[aria-label*="Gerar" i]',
            'button[aria-label*="Criar" i]',
            'button[aria-label*="Submit" i]',
            'button[aria-label*="Enviar" i]',
            'button:has-text("Generate")',
            'button:has-text("Gerar")',
            'button:has-text("Create")',
            'button:has-text("Criar")',
            'button[type="submit"]',
        )
        for frame in p.frames:
            for sel in selectors:
                locs = frame.locator(sel)
                try:
                    cnt = locs.count()
                except Exception:
                    cnt = 0
                for i in range(cnt - 1, -1, -1):
                    btn = locs.nth(i)
                    try:
                        if not btn.is_visible():
                            continue
                        if not btn.is_enabled():
                            continue
                        aria_dis = (btn.get_attribute("aria-disabled") or "").lower()
                        if aria_dis == "true":
                            continue
                        box = btn.bounding_box()
                        if box and box["width"] > 10 and box["height"] > 10:
                            return box
                    except Exception:
                        continue
        return None

    def _collect_candidate_outputs(self, mode: str) -> list[tuple[object, str]]:
        """Escaneia documento principal + iframes atrás de mídias geradas pelo Google Flow."""
        assert self._page is not None
        out: list[tuple[object, str]] = []
        seen: set[str] = set()
        for frame in self._page.frames:
            try:
                found = frame.evaluate(
                    """(mode) => {
                        const res = [];
                        if (mode === 'video') {
                            for (const v of document.querySelectorAll('video')) {
                                const s = v.currentSrc || v.src || (v.querySelector('source') ? v.querySelector('source').src : '');
                                if (s) res.push(s);
                            }
                            return res;
                        }
                        for (const img of document.querySelectorAll('img')) {
                            const s = img.currentSrc || img.src || '';
                            if (!s || !img.complete) continue;
                            const r = img.getBoundingClientRect();
                            // Ignora miniaturas pequenas da barra de anexos/composer
                            if (r.width < 120 || r.height < 120) continue;
                            if (img.naturalWidth < 380 || img.naturalHeight < 380) continue;
                            const isFlowMedia = s.includes('getMediaUrlRedirect') || s.includes('storage.googleapis.com') || s.includes('googleusercontent.com') || s.startsWith('blob:');
                            if (isFlowMedia) {
                                res.push(s);
                            }
                        }
                        return res;
                    }""",
                    mode,
                )
                for src in (found or []):
                    if src not in seen:
                        seen.add(src)
                        out.append((frame, src))
            except Exception:
                continue
        return out

    def _download_generated_media(
        self,
        new_items: list[tuple[object, str]],
        out_dir: Path,
        ref_stem: str,
        mode: str,
        max_files: int = 4,
    ) -> list[str]:
        assert self._page is not None
        p = self._page
        out_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        saved: list[str] = []
        limit = max(1, int(max_files))

        # 1) Baixa diretamente cada nova mídia via fetch() no frame autenticado (preserva cookies/blob)
        for idx, (frame, src) in enumerate(new_items[:limit], 1):
            try:
                b64_data = frame.evaluate(
                    """async (url) => {
                        const r = await fetch(url, { credentials: 'include' });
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
                if len(raw_bytes) < 4096:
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

        if saved:
            return saved

        # 2) Fallback: botão nativo Download/Baixar do Flow
        for frame in p.frames:
            for sel in (
                'button[aria-label*="Download" i]',
                'button[aria-label*="Baixar" i]',
                'button:has(i:text-is("download"))',
                'button:has-text("Download")',
                'button:has-text("Baixar")',
            ):
                btn = frame.locator(sel).last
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

        return saved

    def _click_first_visible(
        self,
        selectors: tuple[str, ...],
        *,
        root: object | None = None,
        prefer_last: bool = False,
    ) -> bool:
        assert self._page is not None
        p = self._page
        targets = [root] if root is not None else list(p.frames)
        for scope in targets:
            for sel in selectors:
                try:
                    base_loc = scope.locator(sel)
                    cnt = base_loc.count()
                    if cnt <= 0:
                        continue
                    order = range(cnt - 1, -1, -1) if prefer_last else range(cnt)
                    for idx in order:
                        loc = base_loc.nth(idx)
                        if not (loc.is_visible() and loc.is_enabled()):
                            continue
                        box = loc.bounding_box()
                        if box:
                            p.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                        else:
                            loc.click()
                        p.wait_for_timeout(320)
                        return True
                except Exception:
                    continue
        return False

    def _find_settings_popover(self) -> object | None:
        """Localiza o container do popover de configurações aberto (Radix/MUI/dialog)."""
        assert self._page is not None
        popover_sels = (
            '[data-radix-popper-content-wrapper]:has-text("Nível de raciocínio")',
            '[data-radix-popper-content-wrapper]:has-text("Thinking")',
            '[data-radix-popper-content-wrapper]:has-text("1k")',
            '[data-radix-popper-content-wrapper]:has-text("x4")',
            '[role="dialog"]:has-text("Nível de raciocínio")',
            '[role="dialog"]:has-text("Thinking")',
            '[role="dialog"]:has-text("1k")',
            '[role="dialog"]:has-text("x4")',
            '[role="menu"]:has-text("1k")',
            '[role="menu"]:has-text("x4")',
        )
        for frame in self._page.frames:
            for sel in popover_sels:
                try:
                    loc = frame.locator(sel).last
                    if loc.count() > 0 and loc.is_visible():
                        return loc
                except Exception:
                    continue
        return None

    def _popover_has_visible(self, root: object | None, selectors: tuple[str, ...]) -> bool:
        assert self._page is not None
        targets = [root] if root is not None else list(self._page.frames)
        for scope in targets:
            for sel in selectors:
                try:
                    loc = scope.locator(sel).last
                    if loc.count() > 0 and loc.is_visible():
                        return True
                except Exception:
                    continue
        return False

    def _ensure_flow_settings(
        self,
        *,
        mode: str = "image",
        aspect_ratio: str = "9:16",
        model_name: str = "Nano Banana 3",
        resolution: str = "1k",
        thinking_level: str = "Baixo",
        batch_count: int = 4,
        status_cb: Callable[[str], None] | None = None,
    ) -> None:
        """Abre o popover de configurações do Google Flow e aplica sempre o padrão configurado.

        Padrão: Imagem | 9:16 | Nano Banana 3 | 1k | Nível de raciocínio: Baixo | x4.
        """
        assert self._page is not None
        p = self._page
        sig = (mode, aspect_ratio, model_name, resolution, thinking_level, int(batch_count))
        if self._settings_sig == sig and self._settings_url == (p.url or ""):
            return

        if status_cb:
            status_cb(
                f"Aplicando padrão no Flow: {mode.upper()} • {aspect_ratio} • "
                f"{model_name} • {resolution} • {thinking_level} • x{batch_count}"
            )

        # Se o popover já não estiver aberto, clica no botão trigger na barra do prompt
        popover = self._find_settings_popover()
        if popover is None:
            popover_open = self._click_first_visible((
                'button:has-text("Nano Banana")',
                'button:has-text("Imagen")',
                'button:has-text("Veo")',
                'button:has-text("x4")',
                'button:has-text("x1")',
                'button:has-text("x2")',
                'button:has-text("x3")',
                'button:has(i:text-is("tune"))',
                'button:has(span:text-is("tune"))',
                'button[aria-label*="Settings" i]',
                'button[aria-label*="Configurações" i]',
            ))
            if not popover_open:
                return
            p.wait_for_timeout(450)
            popover = self._find_settings_popover()

        # Quando não encontramos wrapper explícito, prefer_last evita clicar no trigger da barra principal
        use_last = popover is None

        # 1) Modo (Imagem / Vídeo)
        if mode == "image":
            self._click_first_visible(
                (
                    'button:has-text("Imagem")',
                    'button:has-text("Image")',
                    '[role="tab"]:has-text("Imagem")',
                    '[role="tab"]:has-text("Image")',
                ),
                root=popover,
                prefer_last=use_last,
            )
        else:
            self._click_first_visible(
                (
                    'button:has-text("Vídeo")',
                    'button:has-text("Video")',
                    '[role="tab"]:has-text("Vídeo")',
                    '[role="tab"]:has-text("Video")',
                ),
                root=popover,
                prefer_last=use_last,
            )

        # 2) Proporção (9:16, 3:4, 1:1, 16:9) — só abre o sub-menu se ainda não estiver na desejada
        if aspect_ratio and not self._popover_has_visible(
            popover, (f'button:has-text("{aspect_ratio}")',)
        ):
            ar_open = self._click_first_visible(
                (
                    'button:has-text("16:9")',
                    'button:has-text("9:16")',
                    'button:has-text("4:3")',
                    'button:has-text("3:4")',
                    'button:has-text("1:1")',
                ),
                root=popover,
                prefer_last=True,
            )
            if ar_open:
                self._click_first_visible(
                    (
                        f'[role="option"]:has-text("{aspect_ratio}")',
                        f'[role="menuitem"]:has-text("{aspect_ratio}")',
                        f'li:has-text("{aspect_ratio}")',
                        f'button:has-text("{aspect_ratio}")',
                    ),
                    prefer_last=True,
                )

        # 3) Modelo (Nano Banana 3) — só abre o sub-menu se o popover não mostrar o modelo desejado
        if model_name and not self._popover_has_visible(
            popover, (f'button:has-text("{model_name}")',)
        ):
            mod_open = self._click_first_visible(
                (
                    'button:has-text("Nano Banana")',
                    'button:has-text("Imagen")',
                    'button:has-text("Veo")',
                ),
                root=popover,
                prefer_last=True,
            )
            if mod_open:
                self._click_first_visible(
                    (
                        f'[role="option"]:has-text("{model_name}")',
                        f'[role="menuitem"]:has-text("{model_name}")',
                        f'li:has-text("{model_name}")',
                        f'button:has-text("{model_name}")',
                    ),
                    prefer_last=True,
                )

        # 4) Resolução (1k / 2k)
        if resolution:
            self._click_first_visible(
                (
                    f'button:text-is("{resolution}")',
                    f'button:text-is("{resolution.upper()}")',
                    f'[role="radio"]:has-text("{resolution}")',
                ),
                root=popover,
                prefer_last=use_last,
            )

        # 5) Nível de raciocínio (Baixo / Médio / Alto)
        think_map = {
            "Baixo": ("Baixo", "Low"),
            "Médio": ("Médio", "Medium"),
            "Alto": ("Alto", "High"),
        }
        think_labels = think_map.get(thinking_level, (thinking_level,))
        self._click_first_visible(
            tuple(
                sel for lbl in think_labels for sel in (f'button:text-is("{lbl}")', f'button:has-text("{lbl}")')
            ),
            root=popover,
            prefer_last=use_last,
        )

        # 6) Quantidade por geração (x4)
        cnt_lbl = f"x{max(1, min(4, int(batch_count)))}"
        self._click_first_visible(
            (
                f'button:text-is("{cnt_lbl}")',
                f'[role="radio"]:text-is("{cnt_lbl}")',
                f'button:has-text("{cnt_lbl}")',
            ),
            root=popover,
            prefer_last=use_last,
        )

        # Fecha popover sem perder as seleções
        try:
            p.keyboard.press("Escape")
            p.wait_for_timeout(350)
        except Exception:
            pass

        self._settings_sig = sig
        self._settings_url = p.url or ""

    def _generate_item_impl(
        self,
        ingredients: list[str],
        prompt: str,
        out_dir: str | Path,
        *,
        mode: str = "image",
        aspect_ratio: str = "9:16",
        model_name: str = "Nano Banana 3",
        resolution: str = "1k",
        thinking_level: str = "Baixo",
        batch_count: int = 4,
        identity_count: int = 0,
        status_cb: Callable[[str], None] | None = None,
        cancel_cb: Callable[[], bool] | None = None,
    ) -> list[str]:
        self._ensure_open_impl()
        assert self._page is not None
        p = self._page
        try:
            p.bring_to_front()
        except Exception:
            pass

        if status_cb:
            status_cb("Verificando página do Google Flow…")
        if not p.url or ("flow" not in p.url.lower() and "labs.google" not in p.url.lower()):
            p.goto(self.flow_url, wait_until="domcontentloaded", timeout=45000)
            p.wait_for_timeout(2000)

        self._check_blockers_on_page()

        # Se estiver na home sem caixa de prompt, clica em New project / Novo projeto
        prompt_box = self._find_prompt_box()
        if prompt_box is None:
            for sel in ('button:has-text("New project")', 'button:has-text("Novo projeto")', 'a:has-text("New project")'):
                btn = p.locator(sel).first
                try:
                    if btn.count() > 0 and btn.is_visible():
                        btn.click()
                        p.wait_for_timeout(2500)
                        break
                except Exception:
                    continue
            prompt_box = self._find_prompt_box()
            if prompt_box is None:
                self._check_blockers_on_page()
                raise RuntimeError(
                    "Caixa de prompt do Google Flow não encontrada. Abra um projeto no navegador do Flow."
                )

        # 0) Garante a configuração padrão sempre: Imagem | 9:16 | Nano Banana 3 | 1k | Baixo | x4
        self._ensure_flow_settings(
            mode=mode,
            aspect_ratio=aspect_ratio,
            model_name=model_name,
            resolution=resolution,
            thinking_level=thinking_level,
            batch_count=batch_count,
            status_cb=status_cb,
        )

        # 1) Sobe Folha + 3x4 + Ref 1 de uma vez no 1º item; nos seguintes reaproveita Folha + 3x4 e troca só a Ref
        self._upload_ingredients(ingredients, identity_count=identity_count, status_cb=status_cb)

        if cancel_cb and cancel_cb():
            raise RuntimeError("Operação cancelada pelo usuário.")

        # 2) Preenche prompt via Slate.js / Input.insertText (p.keyboard.insert_text) e valida leitura de volta
        if status_cb:
            status_cb("Preenchendo prompt no editor do Flow…")
        prompt_box = self._find_prompt_box()
        if prompt_box is None:
            raise RuntimeError("Caixa de prompt desapareceu após anexar ingredientes.")
        box_rect = prompt_box.bounding_box()
        if box_rect:
            p.mouse.click(box_rect["x"] + box_rect["width"] / 2, box_rect["y"] + box_rect["height"] / 2)
        else:
            prompt_box.click()
        p.wait_for_timeout(300)
        p.keyboard.press("Control+A")
        p.wait_for_timeout(100)
        p.keyboard.press("Backspace")
        p.wait_for_timeout(150)
        clean_prompt = " ".join(ln.strip() for ln in (prompt or "").splitlines() if ln.strip())
        p.keyboard.insert_text(clean_prompt)
        p.wait_for_timeout(600)

        try:
            typed_val = (prompt_box.inner_text() or "").strip()
        except Exception:
            try:
                typed_val = (prompt_box.input_value() or "").strip()
            except Exception:
                typed_val = ""
        if len(typed_val) < min(10, len(clean_prompt)):
            try:
                prompt_box.fill(clean_prompt)
                p.wait_for_timeout(400)
            except Exception:
                pass

        # 3) Tira snapshot de TODAS as mídias existentes DEPOIS do upload (evita baixar miniatura do anexo!)
        before_srcs = self._snapshot_media_srcs()

        # 4) Clica no botão real Criar/Gerar (`arrow_forward`) com clique real de mouse (CDP)
        btn_box = self._find_create_button_box()
        if btn_box is None:
            raise RuntimeError(
                "Botão de gerar ('arrow_forward' / Create) não encontrado ou desabilitado no Google Flow. "
                "Verifique se o prompt/modo estão ativos ou clique em '🔎 DOM'."
            )
        if status_cb:
            status_cb(
                f"Disparando geração (x{batch_count}, clique em x={int(btn_box['x'] + btn_box['width']/2)}, "
                f"y={int(btn_box['y'] + btn_box['height']/2)})…"
            )
        p.mouse.click(btn_box["x"] + btn_box["width"] / 2, btn_box["y"] + btn_box["height"] / 2)

        # Espera inicial para o Flow iniciar o job antes do polling
        p.wait_for_timeout(5000)

        # 5) Polling aguardando todas as mídias (ex.: x4) estabilizarem
        expected = max(1, int(batch_count)) if mode == "image" else 1
        deadline = time.time() + self.timeout_seconds
        stable_candidate: list[tuple[object, str]] = []
        prev_fresh_urls: list[str] = []
        stable_polls = 0

        while time.time() < deadline:
            if cancel_cb and cancel_cb():
                raise RuntimeError("Operação cancelada pelo usuário.")
            self._check_blockers_on_page()

            cands = self._collect_candidate_outputs(mode)
            fresh = [(fr, src) for fr, src in cands if src not in before_srcs]
            fresh_urls = [src for _, src in fresh]

            if fresh_urls:
                if fresh_urls == prev_fresh_urls:
                    stable_polls += 1
                else:
                    prev_fresh_urls = fresh_urls
                    stable_polls = 1
                # Se atingiu a quantidade esperada (x4) por 2 polls, ou se estabilizou por 4 polls (~12s)
                if (len(fresh_urls) >= expected and stable_polls >= 2) or stable_polls >= 4:
                    stable_candidate = fresh
                    break
            p.wait_for_timeout(3000)

        if not stable_candidate:
            raise RuntimeError(
                f"Tempo esgotado ({self.timeout_seconds}s) aguardando nova mídia do Google Flow."
            )

        if status_cb:
            status_cb(f"Baixando {min(len(stable_candidate), expected)} resultado(s) gerado(s)…")
        ref_stem = Path(ingredients[-1]).stem
        saved = self._download_generated_media(
            stable_candidate, Path(out_dir), ref_stem, mode, max_files=expected
        )
        if not saved:
            raise RuntimeError("Geração concluída na tela, mas não foi possível baixar o arquivo.")
        return saved
