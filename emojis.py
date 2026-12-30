"""Emojis do menu e reconhecimento automático dos emojis da frase original.

O reconhecimento desenha cada emoji da lista com a fonte de emoji do sistema
(Segoe UI Emoji no Windows) e compara forma + cores com o emoji recortado do Reels.
Os desenhos do Instagram/iPhone são diferentes dos do Windows, então a comparação é
por "parecido": cores e silhueta. Se nenhum for parecido o bastante, nada é inserido.
"""
from __future__ import annotations

import re
import unicodedata
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import numpy as np

CATEGORIES: list[tuple[str, str]] = [
    ("Carinhas", "😀 😃 😄 😁 😆 😅 🤣 😂 🙂 🙃 😉 😊 😇 🥰 😍 🤩 😘 😗 😚 😙 😋 😛 😜 🤪 😝 🤑 🤗 🤭 🤫 🤔 🤐 🤨 😐 😑 😶 😏 😒 🙄 😬 😮‍💨 🤥 😌 😔 😪 🤤 😴 😷 🤒 🥵 🥶 🥴 😵 🤯 🤠 🥳 😎 🤓 🧐 😕 😟 🙁 😮 😯 😲 😳 🥺 🥹 😦 😧 😨 😰 😥 😢 😭 😱 😖 😣 😞 😓 😩 😫 🥱 😤 😡 😠 🤬 😈 👿 💀 ☠️ 💩 🤡 👻 👽 🙈 🙉 🙊"),
    ("Corações", "❤️ 🧡 💛 💚 💙 💜 🖤 🤍 🤎 💔 ❤️‍🔥 💕 💞 💓 💗 💖 💘 💝 💟 ❣️ 💋 💌"),
    ("Mãos", "👍 👎 👌 🤌 🤏 ✌️ 🤞 🤟 🤘 🤙 👈 👉 👆 👇 ☝️ ✋ 🤚 🖐️ 🖖 👋 👏 🙌 👐 🤲 🤝 🙏 ✍️ 💅 💪 🫶 🫦 👀 👅 👄"),
    ("Pessoas", "👶 👧 🧒 👦 👩 🧑 👨 👱‍♀️ 👸 🤴 💃 🕺 🙋‍♀️ 🙅‍♀️ 🙆‍♀️ 🤷‍♀️ 🤦‍♀️ 💁‍♀️ 🙇‍♀️ 🧚‍♀️ 👯‍♀️ 💏 💑"),
    ("Coisas", "🔥 ✨ 💫 ⭐ 🌟 ⚡ 💥 💯 💢 💦 💧 💨 🎉 🎊 🎁 🎈 🍑 🍆 🍒 🍓 🍌 🌶️ 🍷 🍾 🥂 🍺 🍫 🍭 🍬 🧁 🎂 💎 💍 👑 💄 👙 👠 👗 🩲 🩱 📸 📱 💻 🎥 🎬 🎧 🎤 💰 💸 💵 🔒 🔞 🚫 ⛔ ❌ ✅ ❗ ❓ ‼️ ⁉️ ⚠️ 🆘 🔴 🟢 🔵 ⬆️ ⬇️ ➡️ ⬅️ 👉🏻"),
    ("Natureza", "🌹 🌷 🌸 🌺 🌻 🌼 💐 🍀 🌈 ☀️ 🌙 ⭐ ☁️ 🌊 🐍 🐱 🐶 🐰 🦋 🐝 🐒 🦄 🐷 🐻 🐼 🦊"),
]

_SKIN_TONE_RANGE = (0x1F3FB, 0x1F3FF)
_REGIONAL_RANGE = (0x1F1E6, 0x1F1FF)
_ZWJ = 0x200D
_VS15 = 0xFE0E
_VS16 = 0xFE0F
_KEYCAP = 0x20E3

RESTRICTED_EMOJI_MEANINGS: dict[str, str] = {
    "🐍": "cobra / duplo sentido sexual (emoji restrito: substituir por expressão limpa de tensão/curiosidade)",
    "🐸": "sapo / duplo sentido anatômico (emoji restrito: substituir por texto sugestivo limpo sem emoji explícito)",
    "👌": "gesto de mão / duplo sentido (emoji restrito: substituir por tensão/sugestão limpa)",
    "🐣": "pintinho / duplo sentido anatômico (emoji restrito: substituir por curiosidade/provocação limpa)",
}

COMMON_EMOJI_MEANINGS: dict[str, str] = {
    "🔗": "link na bio",
    "👀": "olhar curioso / segredo / espiar no privado",
    "😈": "provocação / malícia",
    "🤭": "risadinha / confissão tímida",
    "🙈": "vergonha / segredo íntimo",
    "🔥": "intensidade / clima quente",
    "❤️‍🔥": "desejo / paixão intensa",
    "😮‍💨": "suspiro / tensão",
    "🗣️": "fala / comentário direto",
    "👇": "apontando para link/bio",
    "👄": "provocação / beijo",
    "🥺": "carência / pedido manhoso",
    "😭": "drama / exagero cômico",
    "🤣": "riso / humor",
}


def is_emoji_codepoint(ch: str) -> bool:
    if not ch:
        return False
    o = ord(ch[0])
    return (
        o >= 0x1F000
        or 0x2600 <= o <= 0x27BF
        or 0x2B00 <= o <= 0x2BFF
        or 0x2300 <= o <= 0x23FF
        or 0x2194 <= o <= 0x21AA
        or 0x25AA <= o <= 0x25FE
        or o in (0x200D, 0x203C, 0x2049, 0x20E3, 0x2122, 0x2139, 0x24C2, 0x2934, 0x2935, 0x3030, 0x303D, 0x3297, 0x3299, 0xFE0E, 0xFE0F)
    )


def _is_modifier(o: int) -> bool:
    return o in (_VS15, _VS16, _KEYCAP) or (_SKIN_TONE_RANGE[0] <= o <= _SKIN_TONE_RANGE[1])


def _consume_cluster(text: str, start: int) -> tuple[str, int, bool]:
    """Consome um cluster a partir de `start`. Retorna (token, next_idx, is_emoji)."""
    n = len(text)
    ch = text[start]
    o = ord(ch)

    # Sequência Keycap: [0-9#*] + optional VS16 + U+20E3
    if ch in "0123456789#*":
        j = start + 1
        if j < n and ord(text[j]) in (_VS15, _VS16):
            j += 1
        if j < n and ord(text[j]) == _KEYCAP:
            return text[start : j + 1], j + 1, True

    # Par de indicadores regionais (bandeiras, ex.: 🇧🇷)
    if _REGIONAL_RANGE[0] <= o <= _REGIONAL_RANGE[1]:
        if start + 1 < n and _REGIONAL_RANGE[0] <= ord(text[start + 1]) <= _REGIONAL_RANGE[1]:
            return text[start : start + 2], start + 2, True
        return ch, start + 1, True

    if not is_emoji_codepoint(ch) or o in (_ZWJ, _VS15, _VS16, _KEYCAP):
        return ch, start + 1, False

    i = start + 1
    while i < n:
        no = ord(text[i])
        if _is_modifier(no):
            i += 1
            continue
        if no == _ZWJ and i + 1 < n:
            i += 1  # consome ZWJ
            i += 1  # consome próximo codepoint ligado ao ZWJ
            while i < n and _is_modifier(ord(text[i])):
                i += 1
            continue
        break
    return text[start:i], i, True


def split_text_and_emojis(text: str) -> list[tuple[str, bool]]:
    """Separa texto comum de sequências de emojis (incluindo compostos, tons de pele, ZWJ, keycaps e bandeiras)."""
    if not text:
        return []
    segs: list[tuple[str, bool]] = []
    i = 0
    n = len(text)
    while i < n:
        tok, nxt, is_em = _consume_cluster(text, i)
        if segs and segs[-1][1] == is_em:
            segs[-1] = (segs[-1][0] + tok, is_em)
        else:
            segs.append((tok, is_em))
        i = nxt
    return segs


def extract_emoji_clusters(text: str) -> list[str]:
    """Extrai cada cluster de emoji completo (ZWJ, tom de pele, VS16, keycap, bandeira) na ordem em que aparece."""
    if not text:
        return []
    clusters: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        tok, nxt, is_em = _consume_cluster(text, i)
        if is_em:
            clusters.append(tok)
        i = nxt
    return clusters


def strip_emoji_modifiers(cluster: str) -> str:
    """Remove seletores de variação e modificadores de tom de pele para comparação de emoji base."""
    return "".join(
        ch for ch in cluster
        if ord(ch) not in (_VS15, _VS16) and not (_SKIN_TONE_RANGE[0] <= ord(ch) <= _SKIN_TONE_RANGE[1])
    )


def describe_emojis_for_ai(text: str) -> list[dict]:
    """Descreve os emojis encontrados no texto para orientar reescrita limpa pela IA."""
    out: list[dict] = []
    seen: set[str] = set()
    for cl in extract_emoji_clusters(text):
        if cl in seen:
            continue
        seen.add(cl)
        base = strip_emoji_modifiers(cl)
        restricted = cl in RESTRICTED_EMOJI_MEANINGS or base in RESTRICTED_EMOJI_MEANINGS
        meaning = (
            RESTRICTED_EMOJI_MEANINGS.get(cl)
            or RESTRICTED_EMOJI_MEANINGS.get(base)
            or COMMON_EMOJI_MEANINGS.get(cl)
            or COMMON_EMOJI_MEANINGS.get(base)
            or " / ".join(unicodedata.name(ch, "").lower() for ch in base if ord(ch) != _ZWJ)
        )
        out.append({
            "emoji": cl,
            "base": base,
            "restricted": restricted,
            "meaning": meaning,
        })
    return out


def all_emojis() -> list[str]:
    seen: list[str] = []
    for _, txt in CATEGORIES:
        for e in txt.split():
            if e not in seen:
                seen.append(e)
    return seen


# ---------- reconhecimento ----------

_BANK: dict | None = None
_BANK_FONT_KEY = None
_SIZE = 32


def _grad_hist(g: np.ndarray, cells: int = 4, bins: int = 8) -> np.ndarray:
    """Histograma de direções das bordas por região (forma de olhos, boca, contorno)."""
    import cv2
    import numpy as np

    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1)
    mag = np.hypot(gx, gy)
    ang = ((np.arctan2(gy, gx) % np.pi) / np.pi * bins).astype(int) % bins
    n = g.shape[0] // cells
    out = []
    for i in range(cells):
        for j in range(cells):
            m = mag[i * n : (i + 1) * n, j * n : (j + 1) * n].ravel()
            a = ang[i * n : (i + 1) * n, j * n : (j + 1) * n].ravel()
            out.append(np.bincount(a, weights=m, minlength=bins))
    h = np.concatenate(out)
    return h / (np.linalg.norm(h) + 1e-6)


def _features(rgba: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Imagem RGBA quadrada -> (forma: bordas por região, cores 8x8)."""
    import cv2
    import numpy as np

    img = cv2.resize(rgba, (_SIZE, _SIZE), interpolation=cv2.INTER_AREA).astype(np.float32)
    a = img[:, :, 3:4] / 255.0
    rgb = np.clip(img[:, :, :3] * a + 128.0 * (1 - a), 0, 255).astype(np.uint8)
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    colors = cv2.resize(rgb.astype(np.float32), (8, 8), interpolation=cv2.INTER_AREA).reshape(-1) / 255.0
    return _grad_hist(g), colors, _hue_hist(rgb, a[:, :, 0])


def _hue_hist(rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """Quanto de cada cor o emoji tem, sem importar onde (o desenho do iPhone e o do
    Windows mudam, mas a cobra continua verde e o rosto continua amarelo)."""
    import cv2
    import numpy as np

    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    m = alpha > 0.5
    if not m.any():
        return np.zeros(14, np.float32)
    h = hsv[:, :, 0][m].astype(int)
    sat = hsv[:, :, 1][m].astype(np.float32) / 255.0
    val = hsv[:, :, 2][m].astype(np.float32) / 255.0
    colored = (sat > 0.25) & (val > 0.2)
    hist = np.bincount((h[colored] * 12) // 180, minlength=12).astype(np.float32)
    dark = float(((~colored) & (val <= 0.35)).sum())
    light = float(((~colored) & (val > 0.35)).sum())
    out = np.concatenate([hist, [dark, light]]).astype(np.float32)
    return out / (out.sum() + 1e-6)


def _render(e: str, font) -> np.ndarray | None:
    import numpy as np
    from PIL import Image, ImageDraw

    size = getattr(font, "size", 64)
    canvas = Image.new("RGBA", (int(size * 1.6), int(size * 1.6)), (0, 0, 0, 0))
    try:
        ImageDraw.Draw(canvas).text((4, 4), e, font=font, embedded_color=True)
    except Exception:
        return None
    bb = canvas.getbbox()
    if not bb:
        return None
    im = canvas.crop(bb)
    side = max(im.width, im.height)
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    sq.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
    arr = np.asarray(sq)
    if arr[:, :, :3].max() == 0 and arr[:, :, 3].max() > 0:
        return None  # fonte sem cor (desenhou só contorno preto)
    return arr


def _bank(emoji_font) -> dict:
    global _BANK, _BANK_FONT_KEY
    key = (getattr(emoji_font, "path", None), getattr(emoji_font, "size", None))
    if _BANK is None or _BANK_FONT_KEY != key:
        bank = {}
        for e in all_emojis():
            arr = _render(e, emoji_font)
            if arr is not None:
                bank[e] = _features(arr)
        _BANK = bank
        _BANK_FONT_KEY = key
    return _BANK


def match(crop_rgba: np.ndarray, emoji_font) -> tuple[str, float] | None:
    """Emoji da lista mais parecido com o recorte (RGBA). Devolve (emoji, distância)."""
    if emoji_font is None or crop_rgba.size == 0:
        return None
    bank = _bank(emoji_font)
    if not bank:
        return None
    import numpy as np  # import tardio: o módulo carrega sem NumPy

    shape, colors, hues = _features(crop_rgba)
    best, best_d = None, 1e9
    for e, (sh2, c2, hu2) in bank.items():
        d = (
            (1.0 - float(shape @ sh2))
            + 3.0 * float(np.mean(np.abs(colors - c2)))
            + 0.6 * float(np.abs(hues - hu2).sum())
        )
        if d < best_d:
            best, best_d = e, d
    return (best, best_d) if best is not None else None


# distância abaixo da qual o emoji é considerado "parecido o bastante" para inserir
MATCH_MAX = 1.0
