"""Fila thread-safe e persistência atômica para automação em lote no Google Flow.

Cada item combina a identidade fixa da modelo (imagem folha / character sheet + foto 3x4)
com uma imagem de referência (pose/roupa/cenário) para geração em massa no Google Flow.
"""
from __future__ import annotations

import json
import os
import random
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

VALID_FLOW_STATUSES = ("queued", "running", "done", "failed", "paused")
VALID_FLOW_MODES = ("image", "video")
VALID_ASPECT_RATIOS = ("9:16", "3:4", "1:1", "16:9")

DEFAULT_FLOW_PROMPT = (
    "Candid vertical 9:16 smartphone photo of the exact same woman from the attached reference sheet. "
    "Recreate the exact framing, pose, outfit style, lighting, and background environment of the reference image. "
    "Body kept exactly as in the reference, never slimmed down. "
    "Raw smartphone photo quality, real skin texture with pores, no studio look, no plastic skin, "
    "no beauty filter, no text, no watermark. Never change her face, hair color or body. "
    "No extra people, no distorted hands."
)

# Variações progressivas (1 detalhe mínimo da vestimenta por vez) em recusa de política no Flow
POLICY_WARDROBE_TWEAKS: tuple[str, ...] = (
    "Adjust only the neckline slightly higher for a casual everyday fit, keeping the exact same woman, pose, and scene.",
    "Use a relaxed casual cotton top with slightly fuller coverage, keeping the exact same face, hair, body, and setting.",
    "Add a light open casual cardigan or overshirt over the outfit, keeping the exact same woman, pose, and lighting.",
    "Keep a natural everyday modest casual streetwear version of the outfit, raw smartphone photo, same woman and scene.",
)


def build_identity_prompt(base_prompt: str, identity_anchor: str = "") -> str:
    """Injeta a âncora física da modelo no prompt sem duplicar se já estiver presente."""
    prompt = (base_prompt or DEFAULT_FLOW_PROMPT).strip()
    anchor = " ".join((identity_anchor or "").split()).strip().rstrip(".")
    if not anchor:
        return prompt
    if anchor.lower() in prompt.lower():
        return prompt
    marker = "attached reference sheet."
    idx = prompt.lower().find(marker)
    if idx >= 0:
        pos = idx + len(marker)
        return f"{prompt[:pos]} {anchor}.{prompt[pos:]}"
    return f"{anchor}. {prompt}"


def apply_policy_tweak(base_prompt: str, attempt_index: int) -> str:
    """Aplica ajuste mínimo de vestimenta nas tentativas 2..5 após recusa por política."""
    prompt = (base_prompt or DEFAULT_FLOW_PROMPT).strip()
    if attempt_index <= 1:
        return prompt
    tweak_idx = min(attempt_index - 2, len(POLICY_WARDROBE_TWEAKS) - 1)
    tweak = POLICY_WARDROBE_TWEAKS[tweak_idx]
    if tweak.lower() in prompt.lower():
        return prompt
    return f"{prompt} {tweak}"


@dataclass
class FlowJobItem:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    ref_image: str = ""
    prompt: str = DEFAULT_FLOW_PROMPT
    mode: str = "image"           # "image" | "video"
    aspect_ratio: str = "9:16"    # "9:16" | "3:4" | "1:1" | "16:9"
    status: str = "queued"        # queued | running | done | failed | paused
    output_paths: list[str] = field(default_factory=list)
    attempt_count: int = 0
    claim_token: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    finished_at: str = ""
    error_log: str = ""


VALID_FLOW_MODELS = ("Nano Banana 3", "Nano Banana 2.1", "Nano Banana 2", "Imagen 4", "Veo 3.1")
VALID_FLOW_RESOLUTIONS = ("1k", "2k")
VALID_THINKING_LEVELS = ("Baixo", "Médio", "Alto")
VALID_BATCH_COUNTS = (1, 2, 3, 4)


@dataclass
class FlowConfig:
    default_prompt: str = DEFAULT_FLOW_PROMPT
    mode: str = "image"
    aspect_ratio: str = "9:16"
    model_name: str = "Nano Banana 3"
    fallback_model_name: str = "Nano Banana 2.1"
    resolution: str = "1k"
    thinking_level: str = "Baixo"
    batch_count: int = 4
    include_3x4: bool = True
    prefer_2k_download: bool = True
    policy_max_retries: int = 5
    unusual_activity_wait_seconds: int = 300
    delay_min_seconds: int = 15
    delay_max_seconds: int = 35
    max_retries: int = 2
    pause_on_auth_or_credits: bool = True
    auto_attach_to_profile: bool = True
    output_dir: str = ""
    flow_url: str = "https://flow.google.com/"


class FlowQueue:
    """Fila persistente e thread-safe de gerações no Google Flow."""

    def __init__(
        self,
        items: list[FlowJobItem] | None = None,
        config: FlowConfig | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self.items: list[FlowJobItem] = list(items or [])
        self.config: FlowConfig = config or FlowConfig()

    def add_references(
        self,
        paths: list[str | Path],
        *,
        prompt: str = "",
        mode: str = "",
        aspect_ratio: str = "",
        dedupe: bool = True,
    ) -> list[FlowJobItem]:
        added: list[FlowJobItem] = []
        p_txt = (prompt or self.config.default_prompt or DEFAULT_FLOW_PROMPT).strip()
        m_val = mode if mode in VALID_FLOW_MODES else self.config.mode
        ar_val = aspect_ratio if aspect_ratio in VALID_ASPECT_RATIOS else self.config.aspect_ratio

        with self._lock:
            existing_pending = {
                str(Path(it.ref_image))
                for it in self.items
                if it.status in ("queued", "running", "paused") and it.ref_image
            }
            for raw_p in paths:
                if not raw_p:
                    continue
                s = str(raw_p)
                if dedupe and s in existing_pending:
                    continue
                item = FlowJobItem(
                    ref_image=s,
                    prompt=p_txt,
                    mode=m_val,
                    aspect_ratio=ar_val,
                )
                self.items.append(item)
                added.append(item)
                existing_pending.add(s)
        return added

    def remove(self, idx: int) -> bool:
        with self._lock:
            if 0 <= idx < len(self.items) and self.items[idx].status != "running":
                self.items.pop(idx)
                return True
            return False

    def move_up(self, idx: int) -> int:
        with self._lock:
            if 0 < idx < len(self.items):
                self.items[idx - 1], self.items[idx] = self.items[idx], self.items[idx - 1]
                return idx - 1
            return idx

    def move_down(self, idx: int) -> int:
        with self._lock:
            if 0 <= idx < len(self.items) - 1:
                self.items[idx + 1], self.items[idx] = self.items[idx], self.items[idx + 1]
                return idx + 1
            return idx

    def apply_prompt_to_all(self, prompt: str, only_pending: bool = True) -> int:
        txt = (prompt or "").strip()
        with self._lock:
            count = 0
            for it in self.items:
                if only_pending and it.status not in ("queued", "paused"):
                    continue
                it.prompt = txt
                count += 1
            return count

    def reset_failed(self) -> int:
        with self._lock:
            count = 0
            for it in self.items:
                if it.status == "failed":
                    it.status = "queued"
                    it.error_log = ""
                    it.claim_token = ""
                    count += 1
            return count

    def next_pending(self) -> FlowJobItem | None:
        with self._lock:
            for it in self.items:
                if it.status in ("queued", "paused"):
                    return it
            return None

    def claim_next(self) -> FlowJobItem | None:
        """Reserva atomicamente o próximo item pendente para geração."""
        with self._lock:
            for it in self.items:
                if it.status not in ("queued", "paused"):
                    continue
                it.status = "running"
                it.claim_token = uuid.uuid4().hex[:12]
                it.attempt_count += 1
                return it
            return None

    def release_claim(
        self,
        item_id: str,
        claim_token: str,
        new_status: str,
        *,
        output_paths: list[str] | None = None,
        error_log: str = "",
    ) -> bool:
        if new_status not in VALID_FLOW_STATUSES:
            return False
        with self._lock:
            for it in self.items:
                if it.id != item_id:
                    continue
                if it.claim_token and claim_token and it.claim_token != claim_token:
                    return False
                it.status = new_status
                it.claim_token = ""
                if output_paths:
                    for p in output_paths:
                        if p and p not in it.output_paths:
                            it.output_paths.append(str(p))
                if error_log:
                    it.error_log = error_log
                if new_status == "done":
                    it.finished_at = datetime.now().isoformat(timespec="seconds")
                    it.error_log = ""
                return True
            return False

    def compute_delay_seconds(self, rng: random.Random | None = None) -> int:
        r = rng or random
        lo = max(3, int(self.config.delay_min_seconds))
        hi = max(lo, int(self.config.delay_max_seconds))
        return r.randint(lo, hi)

    def stats(self) -> dict[str, int]:
        with self._lock:
            out = {"total": len(self.items), "queued": 0, "running": 0, "done": 0, "failed": 0, "paused": 0}
            for it in self.items:
                if it.status in out:
                    out[it.status] += 1
            return out

    def save(self, path: str | Path) -> None:
        with self._lock:
            p = Path(path)
            p.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "versao": 1,
                "config": asdict(self.config),
                "items": [asdict(it) for it in self.items],
            }
            tmp = p.with_suffix(p.suffix + ".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, p)

    @classmethod
    def load(cls, path: str | Path) -> "FlowQueue":
        p = Path(path)
        if not p.exists():
            return cls()
        data = json.loads(p.read_text(encoding="utf-8"))
        cfg_raw = data.get("config") or {}
        cfg_fields = set(FlowConfig.__dataclass_fields__.keys())
        clean_cfg = {k: v for k, v in cfg_raw.items() if k in cfg_fields and v is not None}
        cfg = FlowConfig(**clean_cfg)
        if cfg.mode not in VALID_FLOW_MODES:
            cfg.mode = "image"
        if cfg.aspect_ratio not in VALID_ASPECT_RATIOS:
            cfg.aspect_ratio = "9:16"
        if not str(cfg.model_name or "").strip():
            cfg.model_name = "Nano Banana 3"
        if not str(cfg.fallback_model_name or "").strip():
            cfg.fallback_model_name = "Nano Banana 2.1"
        if cfg.resolution not in VALID_FLOW_RESOLUTIONS:
            cfg.resolution = "1k"
        if cfg.thinking_level not in VALID_THINKING_LEVELS:
            cfg.thinking_level = "Baixo"
        try:
            bc = int(cfg.batch_count)
        except Exception:
            bc = 4
        cfg.batch_count = bc if bc in VALID_BATCH_COUNTS else 4
        cfg.include_3x4 = bool(cfg.include_3x4)
        cfg.prefer_2k_download = bool(cfg.prefer_2k_download)
        try:
            cfg.policy_max_retries = max(1, min(10, int(cfg.policy_max_retries)))
        except Exception:
            cfg.policy_max_retries = 5
        try:
            cfg.unusual_activity_wait_seconds = max(30, min(1800, int(cfg.unusual_activity_wait_seconds)))
        except Exception:
            cfg.unusual_activity_wait_seconds = 300
        if not str(cfg.flow_url or "").strip():
            cfg.flow_url = "https://flow.google.com/"

        item_fields = set(FlowJobItem.__dataclass_fields__.keys())
        items: list[FlowJobItem] = []
        for raw in data.get("items", []):
            if not isinstance(raw, dict):
                continue
            clean = {k: v for k, v in raw.items() if k in item_fields}
            st = clean.get("status", "queued")
            if st == "running":
                st = "queued"
            clean["status"] = st if st in VALID_FLOW_STATUSES else "queued"
            clean["claim_token"] = ""
            if not isinstance(clean.get("output_paths"), list):
                clean["output_paths"] = []
            items.append(FlowJobItem(**clean))
        return cls(items=items, config=cfg)


_FAILURES_LOCK = threading.RLock()


def record_flow_failure(
    path: str | Path,
    *,
    model_id: str,
    ref_image: str,
    prompt: str,
    reason: str,
    attempts: int = 1,
    status: str = "FALHADO NO FLOW",
) -> Path:
    """Registra item bloqueado/falhado no Flow em JSON atômico da modelo (`.tmp` + `os.replace`)."""
    p = Path(path)
    with _FAILURES_LOCK:
        p.parent.mkdir(parents=True, exist_ok=True)
        existing: list[dict] = []
        if p.exists():
            try:
                loaded = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    existing = loaded
                elif isinstance(loaded, dict) and isinstance(loaded.get("falhas"), list):
                    existing = loaded["falhas"]
            except Exception:
                existing = []
        existing.append(
            {
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "modelo": model_id,
                "status": status,
                "ref_image": str(ref_image),
                "ref_name": Path(ref_image).name if ref_image else "",
                "attempts": int(attempts),
                "reason": str(reason),
                "prompt": str(prompt),
            }
        )
        payload = {"versao": 1, "modelo": model_id, "falhas": existing}
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, p)
    return p


def append_prompt_kit(
    out_dir: str | Path,
    *,
    model_name: str,
    ref_image: str,
    prompt: str,
    output_paths: list[str],
    flow_model: str = "Nano Banana 3",
) -> Path:
    """Mantém `prompts_kit.txt` na pasta do kit com os prompts e arquivos gerados (escrita atômica)."""
    d = Path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    kit_file = d / "prompts_kit.txt"
    with _FAILURES_LOCK:
        prev = kit_file.read_text(encoding="utf-8") if kit_file.exists() else ""
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        files_block = "\n".join(f"  - {Path(fp).name}" for fp in output_paths)
        entry = (
            f"=== [{ts}] Modelo: {model_name or 'N/A'} | Flow: {flow_model} ===\n"
            f"Referência: {Path(ref_image).name if ref_image else 'N/A'}\n"
            f"Arquivos ({len(output_paths)}):\n{files_block}\n"
            f"Prompt:\n{prompt.strip()}\n\n"
        )
        tmp = kit_file.with_suffix(".txt.tmp")
        tmp.write_text(prev + entry, encoding="utf-8")
        os.replace(tmp, kit_file)
    return kit_file
