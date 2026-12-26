"""Ferramentas inspiradas no `instagram-agent-skill`:
- Humanizer (remove caracteres invisíveis, travessões e clichês de IA)
- Hook Score (pontuação de força do gancho nos primeiros 2s)
- Prévia de legenda do feed (corte nos primeiros 125 caracteres antes do '... mais')
"""
from __future__ import annotations

import re

# Caracteres invisíveis / marcas d'água de texto geradas por LLMs (preserva \u200D ZWJ de emojis compostos)
_INVISIBLE_RE = re.compile(r"[\u200B\u200C\u200E\u200F\u202A-\u202E\u2060-\u206F\uFEFF\u00AD]")

# Clichês comuns de IA em PT-BR e EN que derrubam retenção
_AI_SLOP = (
    "no mundo de hoje", "em um mundo onde", "mergulhe", "desbloqueie",
    "eleve seu", "transforme sua", "não é apenas", "aqui está o segredo",
    "descubra como", "clique no link da bio agora mesmo",
)

HOOK_FORMULAS = [
    "Contraste / Quebra de expectativa ('Todo mundo acha X, mas...')",
    "Confissão direta / Vulnerabilidade ('Eu não deveria contar isso, mas...')",
    "Curiosidade aberta ('O que acontece quando...')",
    "Desafio / Provocação ('Duvido você não...')",
    "Nicho específico ('Se você gosta de [estilo], para tudo...')",
    "POV / Situação íntima ('POV: você chegou em casa e...')",
]


def humanize_text(text: str) -> str:
    """Remove caracteres invisíveis, travessões de IA e normaliza espaços."""
    if not text:
        return ""
    s = _INVISIBLE_RE.sub("", text)
    s = s.replace("—", ", ").replace("–", "-")
    s = s.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"\s+,", ",", s)
    return s.strip()


def score_hook(text: str) -> tuple[int, list[str]]:
    """Pontua um hook/legenda de 0 a 100 e devolve dicas rápidas."""
    s = humanize_text(text)
    if not s:
        return 0, ["Escreva uma frase para avaliar."]
    score = 60
    tips: list[str] = []
    words = s.split()
    if len(words) <= 12:
        score += 15
    elif len(words) > 22:
        score -= 15
        tips.append("Encurte para caber em até 2 linhas na tela.")
    if any(ch in s for ch in ("?", "!", "👀", "🔥", "😈", "🖤")):
        score += 10
    if re.search(r"\b(eu|você|tu|meu|minha|seu|sua)\b", s, re.I):
        score += 10
    else:
        tips.append("Fale direto com 'você' ou em 1ª pessoa ('eu').")
    low = s.lower()
    if any(slop in low for slop in _AI_SLOP):
        score -= 25
        tips.append("Evite clichês de IA ('descubra como', 'transforme sua', etc.).")
    if "—" in text:
        tips.append("Travessão (—) removido pelo humanizador.")
    return max(0, min(100, score)), tips


def feed_fold_preview(caption: str, limit: int = 125) -> tuple[str, str]:
    """Separa o que aparece antes e depois do '... mais' no feed do Instagram."""
    s = humanize_text(caption)
    if len(s) <= limit:
        return s, ""
    return s[:limit].rstrip() + "…", s[limit:].lstrip()


_HIGH_RISK_WORDS = (
    "onlyfans", "privacy", "xvideos", "porno", "pornô", "nudes", "pack",
    "putaria", "sexo", "transar", "gozar", "buceta", "caralho", "boquete",
    "whatsapp", "telegram", "pix", "compre agora", "https://", "http://", "www.",
)
_EXPLICIT_CTA_RE = re.compile(r"\blink\s+na\s+bio\b", re.I)
_LEETSPEAK_RISK_RE = re.compile(
    r"(?<!\w)(?:l1nk|b10|b1o|p4l_|p_4l|g0z0l|trnz|cmsinh@|b0c@|tam@nh|su4|gzd|gstz|va1)(?!\w)",
    re.I,
)


def score_risk(
    text: str,
    *,
    has_audio: bool = True,
    duration: float = 5.0,
    clean_metadata: bool = True,
) -> tuple[int, str, list[str]]:
    """Calcula o Risk Score (0-100) de shadowban/alcance/qualidade do vídeo.

    Retorna (score, nivel ['Baixo'|'Médio'|'Alto'], motivos).
    Quanto MENOR o score, mais seguro e limpo para Instagram/TikTok/Kwai.
    """
    s = humanize_text(text)
    low = s.lower()
    risk = 0
    reasons: list[str] = []

    flagged = [w for w in _HIGH_RISK_WORDS if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", low)]
    if flagged:
        risk += min(70, 35 * len(flagged))
        reasons.append(
            f"Termos de alto risco/shadowban: {', '.join(flagged[:4])} "
            "(remova ou troque por curiosidade limpa, sem leetspeak)."
        )

    leet_hits = sorted({m.group(0) for m in _LEETSPEAK_RISK_RE.finditer(low)})
    if leet_hits:
        risk += min(45, 25 * len(leet_hits))
        reasons.append(
            f"Leetspeak detectado ({', '.join(leet_hits[:4])}) dispara filtro anti-spam — "
            "reescreva em português natural."
        )

    if _EXPLICIT_CTA_RE.search(low):
        risk += 20
        reasons.append(
            "CTA explícito ('link na bio') na tela reduz alcance — "
            "use chamada natural de curiosidade (ex.: 'a resposta tá na bio 👇' ou 'te conto no privado 👀') "
            "ou deixe no 1º comentário."
        )

    letters = [c for c in s if c.isalpha()]
    if len(letters) >= 12 and sum(1 for c in letters if c.isupper()) / len(letters) > 0.65:
        risk += 10
        reasons.append("Excesso de MAIÚSCULAS pode parecer spam.")

    if "!!!" in s or "???" in s:
        risk += 8
        reasons.append("Evite repetir pontuação (!!! / ???).")

    words = s.split()
    if len(words) > 28:
        risk += 12
        reasons.append("Texto muito longo na tela (> 28 palavras) derruba retenção.")

    if not clean_metadata:
        risk += 15
        reasons.append("Metadados ativados: marque 'Limpar metadados' para evitar rastros de software.")

    if duration < 2.0:
        risk += 10
        reasons.append("Duração muito curta (< 2s) pode prejudicar a entrega.")

    if not has_audio:
        risk += 5
        reasons.append("Sem áudio: adicionar trilha costuma melhorar retenção e entrega.")

    risk = max(0, min(100, risk))
    level = "Alto" if risk >= 60 else ("Médio" if risk >= 30 else "Baixo")
    if not reasons:
        reasons.append("Nenhum fator de risco detectado — pronto para postar.")
    return risk, level, reasons

