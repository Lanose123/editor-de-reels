"""Integração com a API do Gemini para geração de legendas, reescrita e combinação em massa."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

import ig_skills
import profiles
import ui_common

AVAILABLE_MODELS = [
    ("Gemini 3.8 Flash", "gemini-3.8-flash"),
    ("Gemini 3.6 Flash", "gemini-3.6-flash"),
    ("Gemini 3.5 Flash Lite", "gemini-3.5-flash-lite"),
    ("Gemini 3.1 Flash Lite", "gemini-3.1-flash-lite"),
]
GEMINI_MODEL = "gemini-3.6-flash"


def get_model() -> str:
    cfg = ui_common.load_config()
    return (cfg.get("gemini_model") or GEMINI_MODEL).strip()


def set_model(model_id: str) -> None:
    cfg = ui_common.load_config()
    cfg["gemini_model"] = model_id.strip()
    ui_common.save_config(cfg)


def get_api_key() -> str:
    cfg = ui_common.load_config()
    return (cfg.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY") or "").strip()


def set_api_key(key: str) -> None:
    cfg = ui_common.load_config()
    cfg["gemini_api_key"] = key.strip()
    ui_common.save_config(cfg)


def _call_gemini(prompt: str, api_key: str | None = None) -> str:
    key = (api_key or get_api_key()).strip()
    if not key:
        raise RuntimeError("Chave da API do Gemini não configurada. Adicione em ⚙ Config AI.")
    model = get_model()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.9},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Erro Gemini ({e.code}): {body[:200]}") from e
    cands = data.get("candidates") or []
    if not cands:
        raise RuntimeError("Gemini não retornou resposta.")
    parts = (cands[0].get("content") or {}).get("parts") or []
    return "".join(p.get("text", "") for p in parts).strip()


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


def test_connection(api_key: str) -> str:
    return _call_gemini("Responda apenas: OK", api_key=api_key)


def generate_captions(profile: profiles.ModelProfile, count: int = 10, topic: str = "") -> list[str]:
    formulas = "\n".join(f"- {f}" for f in ig_skills.HOOK_FORMULAS)
    prompt = (
        "Você é um estrategista de Reels/TikTok/Kwai focado em retenção e conversão.\n"
        "Gere exatamente {count} frases/legendas curtas em português do Brasil, naturais e humanas "
        "(sem travessões '—', sem clichês de IA).\n\n"
        f"PERFIL DA MODELO:\n{_profile_context(profile)}\n\n"
        f"FÓRMULAS DE HOOK:\n{formulas}\n\n"
        f"Tema/contexto extra: {topic or 'livre dentro do estilo da modelo'}\n\n"
        "Retorne APENAS um JSON válido no formato: [\"frase 1\", \"frase 2\", ...]"
    ).format(count=count)
    raw = _call_gemini(prompt)
    m = raw[raw.find("[") : raw.rfind("]") + 1] if "[" in raw and "]" in raw else ""
    if m:
        try:
            items = json.loads(m)
            return [ig_skills.humanize_text(str(x)) for x in items if str(x).strip()]
        except Exception:
            pass
    return [ig_skills.humanize_text(ln.lstrip("-•0123456789. ")) for ln in raw.splitlines() if ln.strip()][:count]


def rewrite_caption(caption: str, profile: profiles.ModelProfile, instruction: str = "") -> str:
    prompt = (
        "Reescreva a legenda abaixo para Reels/TikTok/Kwai mantendo a voz da modelo, "
        "mais natural, humana e com gancho forte nos primeiros 2 segundos.\n\n"
        f"PERFIL:\n{_profile_context(profile)}\n\n"
        f"LEGENDA ORIGINAL: {caption}\n"
        f"INSTRUÇÃO: {instruction or 'melhorar retenção e conversão'}\n\n"
        "Retorne APENAS a nova legenda, sem aspas extras."
    )
    return ig_skills.humanize_text(_call_gemini(prompt))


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
    raw = _call_gemini(prompt)
    m = raw[raw.find("{") : raw.rfind("}") + 1] if "{" in raw and "}" in raw else ""
    if m:
        try:
            return json.loads(m)
        except Exception:
            pass
    return {"combos": [], "dicas": [ig_skills.humanize_text(raw)]}
