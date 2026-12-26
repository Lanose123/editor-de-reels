"""Catálogo unificado e declarativo de modelos de IA por finalidade (Fase 2.3).

Centraliza metadados de todos os modelos usados pelo Editor de Reels:
- `copy_rewrite`: legendas, ganchos, reescrita e otimização de fila (rápido vs. forte)
- `vision_ocr`: leitura/visão e OCR de frames
- `image_flow`: geração de imagens no Google Flow (Nano Banana 3 + fallback 2.1)
"""
from __future__ import annotations

from dataclasses import dataclass

PURPOSE_COPY_REWRITE = "copy_rewrite"
PURPOSE_VISION_OCR = "vision_ocr"
PURPOSE_IMAGE_FLOW = "image_flow"

TASK_BATCH_FAST = "batch_fast"
TASK_HOOK_STRONG = "hook_strong"
TASK_VISION_OCR = "vision_ocr"
TASK_IMAGE_FLOW = "image_flow"
TASK_DEFAULT = "default"


@dataclass(frozen=True)
class ModelSpec:
    id: str
    label: str
    provider: str           # "google_gemini" | "google_flow" | "local_ocr"
    purpose: str            # "copy_rewrite" | "vision_ocr" | "image_flow"
    tier: str               # "fast" | "strong" | "default"
    supports_fallback: bool
    fallback_id: str
    timeout_s: int
    status: str             # "active" | "fallback" | "experimental" | "deprecated"
    notes: str = ""

    def display_label(self) -> str:
        tier_txt = "Rápido" if self.tier == "fast" else ("Forte" if self.tier == "strong" else "Padrão")
        fb_txt = f"→ {self.fallback_id}" if (self.supports_fallback and self.fallback_id) else "sem fallback"
        return f"{self.label} [{tier_txt} • {self.timeout_s}s • {fb_txt}]"


MODEL_CATALOG: tuple[ModelSpec, ...] = (
    # --- Copy / Reescrita (Gemini API) ---
    ModelSpec(
        id="gemini-3.8-flash",
        label="Gemini 3.8 Flash",
        provider="google_gemini",
        purpose=PURPOSE_COPY_REWRITE,
        tier="strong",
        supports_fallback=True,
        fallback_id="gemini-3.6-flash",
        timeout_s=45,
        status="active",
        notes="Maior qualidade para ganchos, reescrita e otimização de fila.",
    ),
    ModelSpec(
        id="gemini-3.6-flash",
        label="Gemini 3.6 Flash",
        provider="google_gemini",
        purpose=PURPOSE_COPY_REWRITE,
        tier="strong",
        supports_fallback=True,
        fallback_id="gemini-3.5-flash-lite",
        timeout_s=45,
        status="active",
        notes="Equilíbrio entre velocidade e criatividade em PT-BR.",
    ),
    ModelSpec(
        id="gemini-3.5-flash-lite",
        label="Gemini 3.5 Flash Lite",
        provider="google_gemini",
        purpose=PURPOSE_COPY_REWRITE,
        tier="fast",
        supports_fallback=True,
        fallback_id="gemini-3.1-flash-lite",
        timeout_s=30,
        status="active",
        notes="Alta velocidade e baixo custo para lotes grandes de legendas.",
    ),
    ModelSpec(
        id="gemini-3.1-flash-lite",
        label="Gemini 3.1 Flash Lite",
        provider="google_gemini",
        purpose=PURPOSE_COPY_REWRITE,
        tier="fast",
        supports_fallback=False,
        fallback_id="",
        timeout_s=30,
        status="fallback",
        notes="Fallback final estável para alta disponibilidade.",
    ),
    # --- Visão / OCR ---
    ModelSpec(
        id="local-ocr-default",
        label="OCR Local (Tesseract / WinOCR)",
        provider="local_ocr",
        purpose=PURPOSE_VISION_OCR,
        tier="fast",
        supports_fallback=False,
        fallback_id="",
        timeout_s=15,
        status="active",
        notes="OCR offline local já integrado em ocr.py.",
    ),
    ModelSpec(
        id="gemini-3.6-flash",
        label="Gemini 3.6 Flash (Visão)",
        provider="google_gemini",
        purpose=PURPOSE_VISION_OCR,
        tier="strong",
        supports_fallback=True,
        fallback_id="gemini-3.5-flash-lite",
        timeout_s=45,
        status="active",
        notes="Análise visual multimodal via Gemini API.",
    ),
    ModelSpec(
        id="gemini-3.5-flash-lite",
        label="Gemini 3.5 Flash Lite (Visão)",
        provider="google_gemini",
        purpose=PURPOSE_VISION_OCR,
        tier="fast",
        supports_fallback=False,
        fallback_id="",
        timeout_s=30,
        status="fallback",
        notes="Fallback rápido para visão multimodal.",
    ),
    # --- Geração de Imagem / Google Flow ---
    ModelSpec(
        id="Nano Banana 3",
        label="Nano Banana 3 (Flow 1K • Padrão)",
        provider="google_flow",
        purpose=PURPOSE_IMAGE_FLOW,
        tier="strong",
        supports_fallback=True,
        fallback_id="Nano Banana 2.1",
        timeout_s=180,
        status="active",
        notes="Modelo padrão do SOP operacional do Google Flow (modo Imagem 9:16 x4).",
    ),
    ModelSpec(
        id="Nano Banana 2.1",
        label="Nano Banana 2.1 (Flow • Fallback)",
        provider="google_flow",
        purpose=PURPOSE_IMAGE_FLOW,
        tier="fast",
        supports_fallback=False,
        fallback_id="",
        timeout_s=180,
        status="fallback",
        notes="Fallback automático quando Nano Banana 3 atinge limite diário.",
    ),
)

DEFAULT_MODELS_BY_TASK: dict[str, str] = {
    TASK_DEFAULT: "gemini-3.6-flash",
    TASK_BATCH_FAST: "gemini-3.5-flash-lite",
    TASK_HOOK_STRONG: "gemini-3.8-flash",
    TASK_VISION_OCR: "local-ocr-default",
    TASK_IMAGE_FLOW: "Nano Banana 3",
}


@dataclass(frozen=True)
class ModelExecutionResult:
    requested_model: str
    effective_model: str
    effective_label: str
    used_fallback: bool
    attempts: int
    latency_ms: int
    task: str = TASK_DEFAULT
    error: str = ""

    def badge_text(self) -> str:
        if self.error:
            return f"✗ Erro ({self.requested_model}): {self.error[:80]}"
        if self.used_fallback:
            return (
                f"⚠ Fallback ativo: respondeu {self.effective_label} "
                f"(pedido: {self.requested_model} • {self.latency_ms}ms)"
            )
        return f"✓ Modelo efetivo: {self.effective_label} ({self.latency_ms}ms • {self.task})"


@dataclass(frozen=True)
class PreflightResult:
    ok: bool
    provider: str
    model_id: str
    endpoint: str
    status_code: int | None
    latency_ms: int
    message: str
    fallback_available: str = ""


def list_models(*, purpose: str | None = None, provider: str | None = None) -> list[ModelSpec]:
    out = list(MODEL_CATALOG)
    if purpose:
        out = [m for m in out if m.purpose == purpose]
    if provider:
        out = [m for m in out if m.provider == provider]
    return out


def get_model_spec(model_id: str, *, purpose: str | None = None) -> ModelSpec | None:
    target = (model_id or "").strip()
    if not target:
        return None
    for m in MODEL_CATALOG:
        if m.id == target and (purpose is None or m.purpose == purpose):
            return m
    if purpose is not None:
        for m in MODEL_CATALOG:
            if m.id == target:
                return m
    return None


def default_model_for_task(task: str) -> str:
    return DEFAULT_MODELS_BY_TASK.get(task, DEFAULT_MODELS_BY_TASK[TASK_DEFAULT])


def build_fallback_chain(primary_id: str, *, purpose: str = PURPOSE_COPY_REWRITE) -> list[ModelSpec]:
    """Constrói a cadeia ordenada de modelos `[primário, fallback_1, ...]` sem repetições."""
    pool = list_models(purpose=purpose)
    by_id = {m.id: m for m in pool}
    chain: list[ModelSpec] = []
    seen: set[str] = set()

    cur_id = (primary_id or "").strip()
    if cur_id and cur_id in by_id:
        cur = by_id[cur_id]
        chain.append(cur)
        seen.add(cur.id)
        while cur.supports_fallback and cur.fallback_id and cur.fallback_id not in seen and cur.fallback_id in by_id:
            cur = by_id[cur.fallback_id]
            chain.append(cur)
            seen.add(cur.id)
    elif cur_id:
        # Modelo customizado fora do catálogo padrão: tenta primeiro e depois cai no catálogo
        chain.append(
            ModelSpec(
                id=cur_id,
                label=cur_id,
                provider="google_gemini",
                purpose=purpose,
                tier="default",
                supports_fallback=True,
                fallback_id="",
                timeout_s=45,
                status="experimental",
            )
        )
        seen.add(cur_id)

    for m in pool:
        if m.id not in seen and m.provider == (chain[0].provider if chain else m.provider):
            chain.append(m)
            seen.add(m.id)
    return chain
