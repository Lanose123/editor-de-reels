"""Emojis do menu e reconhecimento automático dos emojis da frase original.

O reconhecimento desenha cada emoji da lista com a fonte de emoji do sistema
(Segoe UI Emoji no Windows) e compara forma + cores com o emoji recortado do Reels.
Os desenhos do Instagram/iPhone são diferentes dos do Windows, então a comparação é
por "parecido": cores e silhueta. Se nenhum for parecido o bastante, nada é inserido.
"""
from __future__ import annotations

import numpy as np

CATEGORIES: list[tuple[str, str]] = [
    ("Carinhas", "😀 😃 😄 😁 😆 😅 🤣 😂 🙂 🙃 😉 😊 😇 🥰 😍 🤩 😘 😗 😚 😙 😋 😛 😜 🤪 😝 🤑 🤗 🤭 🤫 🤔 🤐 🤨 😐 😑 😶 😏 😒 🙄 😬 😮‍💨 🤥 😌 😔 😪 🤤 😴 😷 🤒 🥵 🥶 🥴 😵 🤯 🤠 🥳 😎 🤓 🧐 😕 😟 🙁 😮 😯 😲 😳 🥺 🥹 😦 😧 😨 😰 😥 😢 😭 😱 😖 😣 😞 😓 😩 😫 🥱 😤 😡 😠 🤬 😈 👿 💀 ☠️ 💩 🤡 👻 👽 🙈 🙉 🙊"),
    ("Corações", "❤️ 🧡 💛 💚 💙 💜 🖤 🤍 🤎 💔 ❤️‍🔥 💕 💞 💓 💗 💖 💘 💝 💟 ❣️ 💋 💌"),
    ("Mãos", "👍 👎 👌 🤌 🤏 ✌️ 🤞 🤟 🤘 🤙 👈 👉 👆 👇 ☝️ ✋ 🤚 🖐️ 🖖 👋 👏 🙌 👐 🤲 🤝 🙏 ✍️ 💅 💪 🫶 🫦 👀 👅 👄"),
    ("Pessoas", "👶 👧 🧒 👦 👩 🧑 👨 👱‍♀️ 👸 🤴 💃 🕺 🙋‍♀️ 🙅‍♀️ 🙆‍♀️ 🤷‍♀️ 🤦‍♀️ 💁‍♀️ 🙇‍♀️ 🧚‍♀️ 👯‍♀️ 💏 💑"),
    ("Coisas", "🔥 ✨ 💫 ⭐ 🌟 ⚡ 💥 💯 💢 💦 💧 💨 🎉 🎊 🎁 🎈 🍑 🍆 🍒 🍓 🍌 🌶️ 🍷 🍾 🥂 🍺 🍫 🍭 🍬 🧁 🎂 💎 💍 👑 💄 👙 👠 👗 🩲 🩱 📸 📱 💻 🎥 🎬 🎧 🎤 💰 💸 💵 🔒 🔞 🚫 ⛔ ❌ ✅ ❗ ❓ ‼️ ⁉️ ⚠️ 🆘 🔴 🟢 🔵 ⬆️ ⬇️ ➡️ ⬅️ 👉🏻"),
    ("Natureza", "🌹 🌷 🌸 🌺 🌻 🌼 💐 🍀 🌈 ☀️ 🌙 ⭐ ☁️ 🌊 🐍 🐱 🐶 🐰 🦋 🐝 🐒 🦄 🐷 🐻 🐼 🦊"),
]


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
