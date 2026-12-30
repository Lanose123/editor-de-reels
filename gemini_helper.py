"""Integração com a API do Gemini para geração de legendas, reescrita e combinação em massa."""
from __future__ import annotations

import contextlib
import contextvars
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

import app_logging
import emojis
import ig_skills
import model_catalog
import profiles
import ui_common

logger = app_logging.get_logger(__name__)

_TASK_CTX: contextvars.ContextVar[tuple[str, profiles.ModelProfile | None]] = contextvars.ContextVar(
    "gemini_task_ctx", default=(model_catalog.TASK_DEFAULT, None)
)


@contextlib.contextmanager
def _task_context(task: str, profile: profiles.ModelProfile | None):
    tok = _TASK_CTX.set((task, profile))
    try:
        yield
    finally:
        _TASK_CTX.reset(tok)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
AVAILABLE_MODELS = [
    (spec.label, spec.id)
    for spec in model_catalog.list_models(purpose=model_catalog.PURPOSE_COPY_REWRITE, provider="google_gemini")
]
GEMINI_MODEL = model_catalog.default_model_for_task(model_catalog.TASK_DEFAULT)

_EXEC_LOCK = threading.Lock()
_LAST_EXECUTION: model_catalog.ModelExecutionResult | None = None
_EXEC_LISTENERS: list[Callable[[model_catalog.ModelExecutionResult], None]] = []


def _record_execution(res: model_catalog.ModelExecutionResult) -> None:
    global _LAST_EXECUTION
    with _EXEC_LOCK:
        _LAST_EXECUTION = res
        listeners = list(_EXEC_LISTENERS)
    for cb in listeners:
        try:
            cb(res)
        except Exception as exc:
            logger.debug("Listener de execução de modelo falhou: %s", exc)


def get_last_execution() -> model_catalog.ModelExecutionResult | None:
    with _EXEC_LOCK:
        return _LAST_EXECUTION


def subscribe_execution(cb: Callable[[model_catalog.ModelExecutionResult], None]) -> None:
    with _EXEC_LOCK:
        if cb not in _EXEC_LISTENERS:
            _EXEC_LISTENERS.append(cb)


def unsubscribe_execution(cb: Callable[[model_catalog.ModelExecutionResult], None]) -> None:
    with _EXEC_LOCK:
        if cb in _EXEC_LISTENERS:
            _EXEC_LISTENERS.remove(cb)


def get_model() -> str:
    cfg = ui_common.load_config()
    return (cfg.get("gemini_model") or GEMINI_MODEL).strip()


def set_model(model_id: str) -> None:
    cfg = ui_common.load_config()
    cfg["gemini_model"] = (model_id or "").strip()
    ui_common.save_config(cfg)


def get_fast_model() -> str:
    cfg = ui_common.load_config()
    return (cfg.get("gemini_fast_model") or model_catalog.default_model_for_task(model_catalog.TASK_BATCH_FAST)).strip()


def set_fast_model(model_id: str) -> None:
    cfg = ui_common.load_config()
    cfg["gemini_fast_model"] = (model_id or "").strip()
    ui_common.save_config(cfg)


def get_strong_model() -> str:
    cfg = ui_common.load_config()
    return (cfg.get("gemini_strong_model") or model_catalog.default_model_for_task(model_catalog.TASK_HOOK_STRONG)).strip()


def set_strong_model(model_id: str) -> None:
    cfg = ui_common.load_config()
    cfg["gemini_strong_model"] = (model_id or "").strip()
    ui_common.save_config(cfg)


def resolve_model_for_task(
    task: str = model_catalog.TASK_DEFAULT,
    profile: profiles.ModelProfile | None = None,
) -> str:
    """Resolve o modelo ativo para uma tarefa: override do perfil -> config global -> catálogo."""
    ai = profile.ai_config if profile is not None else None
    if task == model_catalog.TASK_BATCH_FAST:
        if ai and (ai.fast_model or "").strip():
            return ai.fast_model.strip()
        cfg = ui_common.load_config()
        return (cfg.get("gemini_fast_model") or model_catalog.default_model_for_task(task)).strip()
    if task == model_catalog.TASK_HOOK_STRONG:
        if ai and (ai.strong_model or "").strip():
            return ai.strong_model.strip()
        cfg = ui_common.load_config()
        return (cfg.get("gemini_strong_model") or get_model() or model_catalog.default_model_for_task(task)).strip()
    if task == model_catalog.TASK_VISION_OCR:
        if ai and (ai.vision_model or "").strip():
            return ai.vision_model.strip()
        return model_catalog.default_model_for_task(task)
    if task == model_catalog.TASK_IMAGE_FLOW:
        if ai and (ai.flow_model or "").strip():
            return ai.flow_model.strip()
        return model_catalog.default_model_for_task(task)
    return get_model()


def get_api_key() -> str:
    cfg = ui_common.load_config()
    return (cfg.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY") or "").strip()


def set_api_key(key: str) -> None:
    cfg = ui_common.load_config()
    cfg["gemini_api_key"] = key.strip()
    ui_common.save_config(cfg)


def preflight_check(
    api_key: str | None = None,
    *,
    model_id: str | None = None,
    task: str = model_catalog.TASK_DEFAULT,
    profile: profiles.ModelProfile | None = None,
    timeout_s: int = 10,
) -> model_catalog.PreflightResult:
    """Valida chave API, endpoint HTTPS e disponibilidade do modelo antes de disparar lote/teste."""
    target_model = (model_id or resolve_model_for_task(task, profile=profile)).strip()
    endpoint = f"{GEMINI_API_BASE}/{target_model}"
    key = (api_key if api_key is not None else get_api_key()).strip()

    if not key:
        return model_catalog.PreflightResult(
            ok=False,
            provider="google_gemini",
            model_id=target_model,
            endpoint=endpoint,
            status_code=None,
            latency_ms=0,
            message="Chave da API Gemini ausente. Configure em ⚙ Config AI ou variável GEMINI_API_KEY.",
        )
    if len(key) < 12 or " " in key:
        return model_catalog.PreflightResult(
            ok=False,
            provider="google_gemini",
            model_id=target_model,
            endpoint=endpoint,
            status_code=None,
            latency_ms=0,
            message="Formato de chave da API Gemini inválido (muito curta ou contém espaços).",
        )

    chain = model_catalog.build_fallback_chain(target_model, purpose=model_catalog.PURPOSE_COPY_REWRITE)
    t0 = time.monotonic()
    primary_code: int | None = None
    primary_err = ""

    for idx, spec in enumerate(chain):
        url = f"{GEMINI_API_BASE}/{spec.id}?key={key}"
        req = urllib.request.Request(url, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=max(3, int(timeout_s))) as resp:
                code = int(getattr(resp, "status", 200) or 200)
                _ = resp.read(512)
            lat = int(round((time.monotonic() - t0) * 1000))
            if idx == 0:
                return model_catalog.PreflightResult(
                    ok=True,
                    provider=spec.provider,
                    model_id=spec.id,
                    endpoint=f"{GEMINI_API_BASE}/{spec.id}",
                    status_code=code,
                    latency_ms=lat,
                    message=f"Pré-flight OK: {spec.label} disponível ({lat}ms).",
                )
            return model_catalog.PreflightResult(
                ok=True,
                provider=spec.provider,
                model_id=target_model,
                endpoint=f"{GEMINI_API_BASE}/{spec.id}",
                status_code=code,
                latency_ms=lat,
                message=f"Primário '{target_model}' indisponível ({primary_code}), mas fallback '{spec.label}' está pronto ({lat}ms).",
                fallback_available=spec.id,
            )
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")[:180]
            if idx == 0:
                primary_code = int(exc.code)
                primary_err = body
            if exc.code in (400, 401, 403):
                lat = int(round((time.monotonic() - t0) * 1000))
                return model_catalog.PreflightResult(
                    ok=False,
                    provider=spec.provider,
                    model_id=spec.id,
                    endpoint=f"{GEMINI_API_BASE}/{spec.id}",
                    status_code=int(exc.code),
                    latency_ms=lat,
                    message=f"Chave API rejeitada pelo endpoint ({exc.code}): {body}",
                )
            logger.warning("Pré-flight falhou para %s (HTTP %s): %s", spec.id, exc.code, body)
        except urllib.error.URLError as exc:
            lat = int(round((time.monotonic() - t0) * 1000))
            return model_catalog.PreflightResult(
                ok=False,
                provider=spec.provider,
                model_id=spec.id,
                endpoint=f"{GEMINI_API_BASE}/{spec.id}",
                status_code=None,
                latency_ms=lat,
                message=f"Endpoint Gemini inacessível ({exc.reason}). Verifique internet/proxy.",
            )

    lat = int(round((time.monotonic() - t0) * 1000))
    return model_catalog.PreflightResult(
        ok=False,
        provider="google_gemini",
        model_id=target_model,
        endpoint=endpoint,
        status_code=primary_code,
        latency_ms=lat,
        message=f"Nenhum modelo da cadeia de fallback disponível (primário HTTP {primary_code}): {primary_err}",
    )


def _call_gemini(
    prompt: str,
    api_key: str | None = None,
    *,
    model_id: str | None = None,
    task: str | None = None,
    profile: profiles.ModelProfile | None = None,
) -> str:
    ctx_task, ctx_profile = _TASK_CTX.get()
    eff_task = task if task is not None else ctx_task
    eff_profile = profile if profile is not None else ctx_profile

    key = (api_key or get_api_key()).strip()
    if not key:
        raise RuntimeError("Chave da API do Gemini não configurada. Adicione em ⚙ Config AI.")

    primary = (model_id or resolve_model_for_task(eff_task, profile=eff_profile)).strip()
    chain = model_catalog.build_fallback_chain(primary, purpose=model_catalog.PURPOSE_COPY_REWRITE)
    payload_bytes = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.9},
    }).encode("utf-8")

    last_err: Exception | None = None
    total_attempts = 0
    t0 = time.monotonic()

    for idx, spec in enumerate(chain):
        model = spec.id
        url = f"{GEMINI_API_BASE}/{model}:generateContent?key={key}"
        for attempt in range(2):
            total_attempts += 1
            req = urllib.request.Request(
                url,
                data=payload_bytes,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=max(10, int(spec.timeout_s))) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                cands = data.get("candidates") or []
                if not cands:
                    raise RuntimeError("Gemini não retornou resposta.")
                parts = (cands[0].get("content") or {}).get("parts") or []
                text = "".join(p.get("text", "") for p in parts).strip()
                lat = int(round((time.monotonic() - t0) * 1000))
                exec_res = model_catalog.ModelExecutionResult(
                    requested_model=primary,
                    effective_model=model,
                    effective_label=spec.label,
                    used_fallback=(model != primary),
                    attempts=total_attempts,
                    latency_ms=lat,
                    task=eff_task,
                )
                _record_execution(exec_res)
                if exec_res.used_fallback:
                    logger.warning("Gemini fallback ativo (%s -> %s) em %dms", primary, model, lat)
                else:
                    logger.info("Gemini respondeu via %s (task=%s) em %dms", model, eff_task, lat)
                return text
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", errors="ignore")
                last_err = RuntimeError(f"Erro Gemini ({e.code} em {model}): {body[:200]}")
                logger.warning("Gemini HTTP %s em %s (tentativa %d): %s", e.code, model, attempt + 1, body[:140])
                if e.code in (429, 404, 500, 502, 503, 504):
                    if attempt == 0 and e.code != 404:
                        time.sleep(1.0 + idx * 0.3)
                        continue
                    break  # tenta próximo modelo de fallback
                _record_execution(
                    model_catalog.ModelExecutionResult(
                        requested_model=primary,
                        effective_model=model,
                        effective_label=spec.label,
                        used_fallback=(model != primary),
                        attempts=total_attempts,
                        latency_ms=int(round((time.monotonic() - t0) * 1000)),
                        task=eff_task,
                        error=str(last_err),
                    )
                )
                raise last_err from e
            except urllib.error.URLError as e:
                last_err = RuntimeError(f"Erro de conexão Gemini ({model}): {e.reason}")
                logger.warning("Erro de rede Gemini (%s): %s", model, e.reason)
                if attempt == 0:
                    time.sleep(1.0)
                    continue
                break

    err_msg = str(last_err) if last_err is not None else "Gemini indisponível no momento."
    _record_execution(
        model_catalog.ModelExecutionResult(
            requested_model=primary,
            effective_model="",
            effective_label=primary,
            used_fallback=False,
            attempts=total_attempts,
            latency_ms=int(round((time.monotonic() - t0) * 1000)),
            task=eff_task,
            error=err_msg,
        )
    )
    if last_err is not None:
        raise last_err
    raise RuntimeError(err_msg)


def _profile_context(profile: profiles.ModelProfile) -> str:
    ai = profile.ai_config
    lines = [
        f"Modelo: {profile.name}",
        f"Estilo/Nicho principal: {profile.niche_style or 'não informado'}",
    ]
    if ai.archetypes:
        lines.append(f"Arquétipos: {', '.join(ai.archetypes)}")
    if ai.tones:
        lines.append(f"Tom de voz: {', '.join(ai.tones)}")
    if ai.cta_styles:
        lines.append(f"Estilo de CTA: {', '.join(ai.cta_styles)}")
    if ai.caption_lengths:
        lines.append(f"Tamanho preferido: {', '.join(ai.caption_lengths)}")
    if ai.persona_notes:
        lines.append(f"Persona: {ai.persona_notes}")
    if ai.target_audience:
        lines.append(f"Público-alvo: {ai.target_audience}")
    if ai.must_include:
        lines.append(f"Incluir / Gatilhos: {ai.must_include}")
    if ai.avoid_words:
        lines.append(f"EVITAR: {ai.avoid_words}")
    if ai.extra_instructions:
        lines.append(f"Instruções extras: {ai.extra_instructions}")
    return "\n".join(lines)


_REF_PHRASES_CACHE: list[str] | None = None


def _load_reference_phrases() -> list[str]:
    global _REF_PHRASES_CACHE
    if _REF_PHRASES_CACHE is not None:
        return _REF_PHRASES_CACHE
    proj = Path(__file__).resolve().parent / "edicoes" / "projeto.reelsproj"
    out: list[str] = []
    if proj.exists():
        try:
            data = json.loads(proj.read_text(encoding="utf-8"))
            seen: set[str] = set()
            for r in data.get("reels", []):
                p = ((r.get("text") or {}).get("phrase") or "").strip()
                if p and p not in seen:
                    seen.add(p)
                    out.append(p)
        except Exception:
            pass
    _REF_PHRASES_CACHE = out
    return out


def _sample_reference_phrases(k: int = 16) -> str:
    import random
    refs = _load_reference_phrases()
    if not refs:
        return ""
    sample = random.sample(refs, min(k, len(refs)))
    return "\n".join(f"- {p.replace(chr(10), ' / ')}" for p in sample)


_LEET_CLEAN_MAP = {
    "b10": "bio",
    "b1o": "bio",
    "l1nk": "link",
    "su4": "sua",
    "va1": "vai",
    "b0c@": "boca",
    "tam@nh": "tamanho",
    "cmsinh@": "camisinha",
    "p4l_": "isso",
    "p_4l": "isso",
    "g0z0l": "gozou",
    "trnz": "transa",
    "gzd": "gostosa",
    "gstz": "gostosa",
    "menin0": "menino",
    "minh4": "minha",
    "tom4ndo": "tomando",
}


def _sanitize_clean_hook(text: str) -> str:
    """Remove leetspeak e emojis restritos preservando emojis compostos válidos e quebras de linha."""
    if not text:
        return ""
    out = text
    for bad_em in emojis.RESTRICTED_EMOJI_MEANINGS:
        out = out.replace(bad_em, "")
        # Remove também se vier com tom de pele / VS16 (ex.: 👌🏻)
        for cl in emojis.extract_emoji_clusters(out):
            if emojis.strip_emoji_modifiers(cl) == bad_em:
                out = out.replace(cl, "")
    for bad, clean in _LEET_CLEAN_MAP.items():
        out = re.sub(re.escape(bad), clean, out, flags=re.IGNORECASE)
    out = out.replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]{2,}", " ", ln).strip() for ln in out.split("\n")]
    joined = "\n".join(lines).strip()
    return re.sub(r"\n{3,}", "\n\n", joined)


def _enforce_user_emoji_rules(text: str, profile: profiles.ModelProfile) -> str:
    """Garante copy limpa (sem leetspeak/emojis restritos) e respeita emoji de link (🔗) quando pedido."""
    s = ig_skills.humanize_text(text)
    if not s:
        return s
    s = _sanitize_clean_hook(s)
    ai = profile.ai_config
    rules_blob = f"{ai.must_include} {ai.extra_instructions}".lower()
    wants_link_emoji = ("🔗" in rules_blob) or ("emoji" in rules_blob and ("link" in rules_blob or "l1nk" in rules_blob))
    if wants_link_emoji and "🔗" not in s:
        m = re.search(r"\b(link\s+na\s+bio|bio)\b", s, flags=re.I)
        if m:
            s = s[: m.start()] + "🔗 " + s[m.start() :]
    return s


def _mandatory_rules_block(profile: profiles.ModelProfile) -> str:
    ai = profile.ai_config
    rules = [
        "- USE EMOJIS UNICODE REAIS diretamente no texto (ex.: 🔗, 🔥, 🙈, 🤭, 😈, 👀, 👄, 🥺, 🗣️) combinando com o tom da frase.",
        "- NUNCA use leetspeak ou números/símbolos substituindo letras (proibido p4l_, g0z0l, b0c@, tam@nh, su4, b10, l1nk, cmsinh@).",
        "- NUNCA use emojis restritos de filtro (proibido 🐍, 🐸, 👌🏻, 👌, 🐣); substitua por tensão/curiosidade limpa.",
        "- Escreva em português coloquial real do Instagram brasileiro (vc, tá, pq, pra, frases curtas e diretas), sem cara de texto de IA.",
        "- NUNCA use travessão (—).",
    ]
    if ai.must_include:
        rules.append(f"- OBRIGATÓRIO INCLUIR (siga exatamente): {ai.must_include}")
    if ai.extra_instructions:
        rules.append(f"- INSTRUÇÕES OBRIGATÓRIAS DO USUÁRIO (prioridade máxima — siga literalmente, inclusive emojis pedidos como 🔗 para link na bio): {ai.extra_instructions}")
    if ai.avoid_words:
        rules.append(f"- PROIBIDO USAR: {ai.avoid_words}")
    return "\n".join(rules)


def test_connection(
    api_key: str,
    *,
    model_id: str | None = None,
    profile: profiles.ModelProfile | None = None,
    run_preflight: bool = True,
) -> str:
    if run_preflight:
        pf = preflight_check(api_key=api_key, model_id=model_id, profile=profile)
        if not pf.ok:
            raise RuntimeError(pf.message)
    reply = _call_gemini("Responda apenas: OK", api_key=api_key, model_id=model_id, profile=profile)
    ex = get_last_execution()
    if ex is not None:
        return f"{reply} | {ex.badge_text()}"
    return reply


def generate_captions(profile: profiles.ModelProfile, count: int = 10, topic: str = "") -> list[str]:
    formulas = "\n".join(f"- {f}" for f in ig_skills.HOOK_FORMULAS)
    refs = _sample_reference_phrases(16)
    ref_block = f"EXEMPLOS REAIS QUE PERFORMAM BEM (imite esse ritmo, naturalidade e uso de emojis, adaptando ao estilo da modelo):\n{refs}\n\n" if refs else ""
    prompt = (
        "Você é um estrategista de Reels/TikTok/Kwai focado em retenção e conversão.\n"
        f"Gere exatamente {count} frases/legendas curtas em português do Brasil.\n\n"
        f"PERFIL DA MODELO:\n{_profile_context(profile)}\n\n"
        f"REGRAS OBRIGATÓRIAS:\n{_mandatory_rules_block(profile)}\n\n"
        f"{ref_block}"
        f"FÓRMULAS DE HOOK:\n{formulas}\n\n"
        f"Tema/contexto extra: {topic or 'livre dentro do estilo da modelo'}\n\n"
        "Retorne APENAS um JSON válido UTF-8 com os emojis preservados, no formato: [\"frase 1\", \"frase 2\", ...]"
    )
    with _task_context(model_catalog.TASK_BATCH_FAST, profile):
        raw = _call_gemini(prompt)
    m = raw[raw.find("[") : raw.rfind("]") + 1] if "[" in raw and "]" in raw else ""
    if m:
        try:
            items = json.loads(m)
            return [_enforce_user_emoji_rules(str(x), profile) for x in items if str(x).strip()]
        except Exception as exc:
            logger.debug("Fallback de parse por linha em generate_captions: %s", exc)
    return [_enforce_user_emoji_rules(ln.lstrip("-•0123456789. "), profile) for ln in raw.splitlines() if ln.strip()][:count]


def rewrite_caption(caption: str, profile: profiles.ModelProfile, instruction: str = "") -> str:
    refs = _sample_reference_phrases(10)
    ref_block = f"EXEMPLOS REAIS DE REFERÊNCIA:\n{refs}\n\n" if refs else ""
    emoji_info = emojis.describe_emojis_for_ai(caption)
    if emoji_info:
        emoji_lines = "\n".join(
            f"- {e['emoji']} -> {e['meaning']}" + (" [RESTRITO: REMOVER/SUBSTITUIR]" if e["restricted"] else "")
            for e in emoji_info
        )
        emoji_block = f"EMOJIS DETECTADOS NO TEXTO ORIGINAL (interprete o sentido de cada um):\n{emoji_lines}\n\n"
    else:
        emoji_block = ""

    prompt = (
        "REGRA CRÍTICA DE ESCOPO: Trabalhe EXCLUSIVAMENTE sobre o TEXTO/GANCHO fornecido abaixo. "
        "NUNCA leia, transcreva, infira ou invente texto vindo de imagem ou vídeo de fundo.\n\n"
        "Reescreva o gancho/legenda abaixo para Reels mantendo a voz da modelo, "
        "mais natural, humana, sem leetspeak, sem emojis restritos, com gancho forte de tensão/curiosidade.\n\n"
        f"PERFIL:\n{_profile_context(profile)}\n\n"
        f"REGRAS OBRIGATÓRIAS:\n{_mandatory_rules_block(profile)}\n\n"
        f"{emoji_block}"
        f"{ref_block}"
        f"TEXTO/GANCHO ORIGINAL:\n{caption}\n\n"
        f"INSTRUÇÃO: {instruction or 'interpretar emojis, limpar termos restritos e melhorar retenção/conversão'}\n\n"
        "Retorne APENAS a nova legenda (com emojis Unicode reais permitidos), sem aspas extras."
    )
    with _task_context(model_catalog.TASK_HOOK_STRONG, profile):
        raw = _call_gemini(prompt)
    return _enforce_user_emoji_rules(raw, profile)


def rewrite_reelsproj_hooks(
    src_path: str | Path,
    dst_path: str | Path | None = None,
    profile: profiles.ModelProfile | None = None,
    only_indices: set[int] | None = None,
    use_ai: bool = True,
    instruction: str = "",
    min_cut_kenburns: float = 3.5,
) -> dict:
    """Reescreve ganchos (`text.phrase`) de um `.reelsproj` operando EXCLUSIVAMENTE sobre o texto fornecido.

    Nunca lê nem analisa mídia de fundo (`reel`/`photo`), preserva `boxes`, `layouts`, `font_size` e `color`,
    mantém `text.rewrite = True`, ativa `kenburns = True` para `cut >= 3.5s` e grava atomicamente.
    """
    src = Path(src_path)
    dst = Path(dst_path) if dst_path else src
    data = json.loads(src.read_text(encoding="utf-8"))
    if data.get("formato") != "editor-de-reels/projeto":
        raise ValueError("Este arquivo não é um projeto do Editor de Reels.")

    prof = profile or profiles.ModelProfile(id="padrao", name="Modelo")
    can_ai = bool(use_ai and get_api_key())
    reels = data.get("reels") or []
    rewritten = 0
    kenburns_enabled = 0

    for idx, item in enumerate(reels):
        if not isinstance(item, dict):
            continue
        cut_val = float(item.get("cut", 0.0) or 0.0)
        if cut_val >= min_cut_kenburns and not bool(item.get("kenburns", False)):
            item["kenburns"] = True
            kenburns_enabled += 1

        if only_indices is not None and idx not in only_indices:
            continue

        text_cfg = dict(item.get("text") or {})
        raw_phrase = str(text_cfg.get("phrase", "")).strip()
        if raw_phrase:
            if can_ai:
                new_phrase = rewrite_caption(raw_phrase, prof, instruction=instruction)
            else:
                new_phrase = _enforce_user_emoji_rules(raw_phrase, prof)
            if new_phrase and new_phrase != raw_phrase:
                text_cfg["phrase"] = new_phrase
                rewritten += 1
        text_cfg["rewrite"] = True
        item["text"] = text_cfg

    data["reels"] = reels
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, dst)
    return {
        "total": len(reels),
        "rewritten": rewritten,
        "kenburns_enabled": kenburns_enabled,
        "used_ai": can_ai,
        "output_path": str(dst),
    }


def recommend_batch_matches(
    profile: profiles.ModelProfile,
    images: list[str],
    audios: list[str],
    captions: list[str],
) -> dict:
    """Indica combinações ideais de foto + áudio + legenda e dicas de performance."""
    img_names = [Path(p).name for p in images]
    aud_names = [Path(p).name for p in audios]
    prompt = (
        "Analise os arquivos disponíveis e recomende as melhores combinações de (imagem, áudio, legenda) "
        "para maximizar retenção e conversão no Instagram/TikTok/Kwai.\n\n"
        f"PERFIL:\n{_profile_context(profile)}\n\n"
        f"IMAGENS ({len(img_names)}): {img_names}\n"
        f"ÁUDIOS ({len(aud_names)}): {aud_names}\n"
        f"LEGENDAS ({len(captions)}): {captions}\n\n"
        "Retorne APENAS um JSON válido com:\n"
        "{\n"
        '  "combos": [{"image_idx": 0, "audio_idx": 0, "caption_idx": 0, "motivo": "..."}],\n'
        '  "dicas": ["dica prática 1", "dica prática 2", "dica prática 3"]\n'
        "}"
    )
    with _task_context(model_catalog.TASK_HOOK_STRONG, profile):
        raw = _call_gemini(prompt)
    m = raw[raw.find("{") : raw.rfind("}") + 1] if "{" in raw and "}" in raw else ""
    if m:
        try:
            return json.loads(m)
        except Exception as exc:
            logger.debug("Fallback de parse em recommend_batch_matches: %s", exc)
    return {"combos": [], "dicas": [ig_skills.humanize_text(raw)]}


def optimize_poster_queue(
    profile: profiles.ModelProfile | None,
    items: list[dict],
) -> dict:
    """Otimiza legendas e 1º comentário dos itens da fila do Postador com foco em alcance, conversão e baixo risco."""
    prof_ctx = _profile_context(profile) if profile else "Modelo: padrão (sem perfil selecionado)"
    rules_blk = _mandatory_rules_block(profile) if profile else (
        "- USE EMOJIS UNICODE REAIS (ex.: 🔗, 🔥, 🙈, 🤭).\n"
        "- Evite termos banidos/shadowban; prefira linguagem natural do Instagram BR."
    )
    refs = _sample_reference_phrases(10)
    ref_block = f"EXEMPLOS REAIS DE REFERÊNCIA:\n{refs}\n\n" if refs else ""

    payload_items = [
        {"idx": i, "video": Path(str(it.get("video_path", ""))).name, "caption": it.get("caption", ""), "first_comment": it.get("first_comment", "")}
        for i, it in enumerate(items)
    ]
    prompt = (
        "Você é um estrategista de crescimento e conversão para Instagram Reels.\n"
        "Otimize a legenda (caption) e o 1º comentário (first_comment) de cada vídeo abaixo para:\n"
        "1) Aumentar retenção e comentários nos primeiros 125 caracteres da legenda;\n"
        "2) Reduzir risco de shadowban (NUNCA use leetspeak/números no lugar de letras nem termos explícitos; use chamada natural de curiosidade para a bio/privado ou CTA sutil no 1º comentário);\n"
        "3) Manter a voz e o nicho da modelo.\n\n"
        f"PERFIL:\n{prof_ctx}\n\n"
        f"REGRAS OBRIGATÓRIAS:\n{rules_blk}\n\n"
        f"{ref_block}"
        f"ITENS DA FILA:\n{json.dumps(payload_items, ensure_ascii=False)}\n\n"
        "Retorne APENAS um JSON válido no formato:\n"
        "{\n"
        '  "items": [{"idx": 0, "caption": "...", "first_comment": "..."}],\n'
        '  "dicas": ["dica 1", "dica 2"]\n'
        "}"
    )
    with _task_context(model_catalog.TASK_HOOK_STRONG, profile):
        raw = _call_gemini(prompt)
    m = raw[raw.find("{") : raw.rfind("}") + 1] if "{" in raw and "}" in raw else ""
    if not m:
        return {"items": [], "dicas": [ig_skills.humanize_text(raw)]}
    try:
        parsed = json.loads(m)
        out_items = []
        for entry in parsed.get("items") or []:
            if not isinstance(entry, dict):
                continue
            cap = str(entry.get("caption", ""))
            com = str(entry.get("first_comment", ""))
            if profile is not None:
                cap = _enforce_user_emoji_rules(cap, profile)
                com = _enforce_user_emoji_rules(com, profile)
            else:
                cap = _sanitize_clean_hook(ig_skills.humanize_text(cap))
                com = _sanitize_clean_hook(ig_skills.humanize_text(com))
            out_items.append({"idx": entry.get("idx"), "caption": cap, "first_comment": com})
        return {"items": out_items, "dicas": [ig_skills.humanize_text(str(d)) for d in (parsed.get("dicas") or [])]}
    except Exception as exc:
        logger.warning("Falha ao interpretar JSON de optimize_poster_queue: %s", exc)
        return {"items": [], "dicas": [ig_skills.humanize_text(raw)]}

