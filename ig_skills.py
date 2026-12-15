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
