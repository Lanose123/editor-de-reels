"""Leitura da frase do Reels (OCR) para o usuário conferir e editar.

Ordem de tentativa, tudo offline:
1) OCR nativo do Windows 10/11 (Windows.Media.Ocr) — pacotes `winrt-*` do requirements;
   usa o idioma português se estiver instalado no Windows, senão o idioma do usuário.
2) Tesseract, se estiver instalado (PATH ou C:\\Program Files\\Tesseract-OCR).
Se nada estiver disponível, devolve "" e o usuário digita a frase.

A imagem enviada ao OCR é limpa antes: só as letras detectadas, em preto sobre branco,
ampliadas — sem foto, roupa ou contorno atrapalhando.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def clean_text_image(roi_bgr: np.ndarray, alpha: np.ndarray, key_rgb: tuple[int, int, int], tolerance: int) -> np.ndarray:
    """Letras (cor das letras ∩ máscara) em preto sobre branco, ampliadas e com margem."""
    key = np.array(key_rgb[::-1], dtype=np.int16)
    # alpha ~1 = miolo da máscara (sem a folga de 1 px que puxava fundo claro pra dentro)
    letters = (np.abs(roi_bgr.astype(np.int16) - key).max(axis=2) <= tolerance) & (alpha > 0.97)
    img = np.where(letters, 0, 255).astype(np.uint8)
    h = img.shape[0]
    scale = 2.0 if h < 400 else 1.0
    if scale != 1.0:
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    img = cv2.copyMakeBorder(img, 24, 24, 24, 24, cv2.BORDER_CONSTANT, value=255)
    return img


# ---------- Windows.Media.Ocr ----------

def _windows_ocr(gray: np.ndarray) -> list[str] | None:
    if os.name != "nt":
        return None
    try:
        import asyncio

        from winrt.windows.globalization import Language
        from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
        from winrt.windows.media.ocr import OcrEngine
        from winrt.windows.storage.streams import DataWriter
    except Exception:
        return None

    bgra = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGRA)
    h, w = bgra.shape[:2]

    async def run() -> list[str]:
        engine = None
        for tag in ("pt-BR", "pt-PT", "pt"):
            try:
                lang = Language(tag)
                if OcrEngine.is_language_supported(lang):
                    engine = OcrEngine.try_create_from_language(lang)
                    break
            except Exception:
                continue
        if engine is None:
            engine = OcrEngine.try_create_from_user_profile_languages()
        if engine is None:
            return []
        writer = DataWriter()
        writer.write_bytes(bytes(bgra.tobytes()))
        bmp = SoftwareBitmap.create_copy_from_buffer(writer.detach_buffer(), BitmapPixelFormat.BGRA8, w, h)
        result = await engine.recognize_async(bmp)
        return [ln.text for ln in result.lines]

    try:
        return asyncio.run(run())
    except Exception:
        return None


# ---------- Tesseract ----------

def _find_tesseract() -> str | None:
    exe = shutil.which("tesseract")
    if exe:
        return exe
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
            cand = Path(base) / "Tesseract-OCR" / "tesseract.exe"
            if base and cand.exists():
                return str(cand)
    return None


def _tesseract_ocr(gray: np.ndarray) -> list[str] | None:
    exe = _find_tesseract()
    if not exe:
        return None
    tmp = Path(tempfile.mkdtemp(prefix="ocr_"))
    try:
        src = tmp / "frase.png"
        cv2.imwrite(str(src), gray)
        langs = subprocess.run([exe, "--list-langs"], capture_output=True, text=True, creationflags=NO_WINDOW).stdout
        lang = "por" if "\npor" in langs else "eng"
        res = subprocess.run(
            [exe, str(src), "stdout", "-l", lang, "--psm", "6"],
            capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW,
        )
        return [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
    except Exception:
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def available() -> str:
    """Nome do OCR que será usado ('windows', 'tesseract' ou '')."""
    if os.name == "nt":
        try:
            import winrt.windows.media.ocr  # noqa: F401
            return "windows"
        except Exception:
            pass
    return "tesseract" if _find_tesseract() else ""


def read_lines(gray: np.ndarray) -> list[str]:
    """Lê as linhas de texto de uma imagem preto-sobre-branco."""
    for fn in (_windows_ocr, _tesseract_ocr):
        lines = fn(gray)
        if lines:
            return [_tidy(ln) for ln in lines if _tidy(ln)]
    return []


# Palavras que o OCR costuma ler sem acento e que sem acento não existem em português.
_ACCENTS = {
    "voce": "você", "voces": "vocês", "nao": "não", "ne": "né", "so": "só", "ja": "já",
    "tambem": "também", "entao": "então", "ate": "até", "mae": "mãe",
    "tao": "tão", "voçe": "você", "porem": "porém", "alguem": "alguém", "ninguem": "ninguém",
    "sao": "são", "estao": "estão", "vao": "vão", "irmao": "irmão", "coracao": "coração",
}


def _fix_word(m: re.Match) -> str:
    w = m.group(0)
    low = w.lower()
    rep = _ACCENTS.get(low)
    if not rep:
        return w
    if w.isupper() and len(w) > 1:
        return rep.upper()
    if w[0].isupper():
        return rep[0].upper() + rep[1:]
    return rep


def _tidy(s: str) -> str:
    s = " ".join(s.split())
    # aspas tipográficas que o OCR costuma trocar
    s = s.replace("''", '"').replace("``", '"')
    return re.sub(r"[A-Za-zÀ-ÿ]+", _fix_word, s)
