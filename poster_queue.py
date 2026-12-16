"""Fila de postagem em massa e motor de agendamento espaçado (Scheduler + Jitter)."""
from __future__ import annotations

import json
import os
import random
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

VALID_STATUSES = ("queued", "running", "posted", "failed", "paused")


@dataclass
class QueueItem:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    video_path: str = ""
    caption: str = ""
    first_comment: str = ""
    status: str = "queued"  # queued | running | posted | failed | paused
    scheduled_for: str = ""
    posted_at: str = ""
    error_log: str = ""
    retries: int = 0


@dataclass
class SchedulerConfig:
    min_interval_minutes: int = 60
    max_interval_minutes: int = 90
    jitter_seconds: int = 120
    max_retries: int = 2
    pause_on_challenge: bool = True
    pause_on_error: bool = False
    proxy_server: str = ""
    block_heavy_media: bool = True


class PostQueue:
    """Gerencia a lista de vídeos para postagem, persistência JSON e cálculo de janelas."""

    def __init__(
        self,
        items: list[QueueItem] | None = None,
        config: SchedulerConfig | None = None,
        last_posted_at: str = "",
    ) -> None:
        self.items: list[QueueItem] = list(items or [])
        self.config: SchedulerConfig = config or SchedulerConfig()
        self.last_posted_at: str = last_posted_at

    def add_videos(self, paths: list[str], default_caption: str = "") -> list[QueueItem]:
        added: list[QueueItem] = []
        for p in paths:
            if not p:
                continue
            item = QueueItem(video_path=str(p), caption=default_caption)
            self.items.append(item)
            added.append(item)
        return added

    def import_from_reelsproj(self, proj_path: str | Path, videos_dir: str | Path | None = None) -> list[QueueItem]:
        """Importa itens de um .reelsproj, associando vídeos renderizados quando encontrados."""
        p = Path(proj_path)
        data = json.loads(p.read_text(encoding="utf-8"))
        base = p.parent
        search_dir = Path(videos_dir) if videos_dir else (base / "Reels Editados")
        added: list[QueueItem] = []

        # 1) Itens do fluxo 'Criar em lote'
        batch_items = ((data.get("info") or {}).get("batch") or {}).get("items") or []
        for idx, raw in enumerate(batch_items, 1):
            if not isinstance(raw, dict):
                continue
            blocks = raw.get("text_blocks") or []
            cap = "\n".join(str(b.get("text", "")).strip() for b in blocks if str(b.get("text", "")).strip())
            if not cap:
                cap = str(raw.get("caption", "")).strip()
            cand = search_dir / f"reel_lote_{idx:03d}.mp4"
            vpath = str(cand) if cand.exists() else ""
            if vpath:
                item = QueueItem(video_path=vpath, caption=cap)
                self.items.append(item)
                added.append(item)

        # 2) Itens do fluxo 'Trocar foto' (reels)
        for raw in data.get("reels", []):
            if not isinstance(raw, dict):
                continue
            reel_rel = str(raw.get("reel", ""))
            cap = str((raw.get("text") or {}).get("phrase", "")).strip()
            reel_p = Path(reel_rel) if Path(reel_rel).is_absolute() else (base / reel_rel).resolve()
            # Tenta achar versão editada na pasta de saída; senão usa o caminho do reel
            edited = list(search_dir.glob(f"{reel_p.stem}*.mp4")) if search_dir.exists() else []
            vpath = str(edited[0]) if edited else str(reel_p)
            item = QueueItem(video_path=vpath, caption=cap)
            self.items.append(item)
            added.append(item)

        return added

    def move_up(self, idx: int) -> int:
        if 0 < idx < len(self.items):
            self.items[idx - 1], self.items[idx] = self.items[idx], self.items[idx - 1]
            return idx - 1
        return idx

    def move_down(self, idx: int) -> int:
        if 0 <= idx < len(self.items) - 1:
            self.items[idx + 1], self.items[idx] = self.items[idx], self.items[idx + 1]
            return idx + 1
        return idx

    def remove(self, idx: int) -> None:
        if 0 <= idx < len(self.items):
            self.items.pop(idx)

    def duplicate(self, idx: int) -> QueueItem | None:
        if not (0 <= idx < len(self.items)):
            return None
        src = self.items[idx]
        dup = QueueItem(
            video_path=src.video_path,
            caption=src.caption,
            first_comment=src.first_comment,
            status="queued",
        )
        self.items.insert(idx + 1, dup)
        return dup

    def next_pending(self) -> QueueItem | None:
        for it in self.items:
            if it.status in ("queued", "paused"):
                return it
        return None

    def compute_next_delay_seconds(self, rng: random.Random | None = None) -> int:
        r = rng or random
        lo = max(1, int(self.config.min_interval_minutes)) * 60
        hi = max(lo, int(self.config.max_interval_minutes) * 60)
        base = r.randint(lo, hi)
        jit = max(0, int(self.config.jitter_seconds))
        delta = r.randint(-jit, jit) if jit > 0 else 0
        return max(10, base + delta)

    def apply_comment_to_all(self, comment: str, only_pending: bool = False) -> int:
        count = 0
        for it in self.items:
            if only_pending and it.status not in ("queued", "paused"):
                continue
            it.first_comment = comment
            count += 1
        return count

    def get_last_posted_at(self) -> datetime | None:
        candidates: list[datetime] = []
        if self.last_posted_at:
            try:
                candidates.append(datetime.fromisoformat(self.last_posted_at))
            except ValueError:
                pass
        for it in self.items:
            if it.posted_at:
                try:
                    candidates.append(datetime.fromisoformat(it.posted_at))
                except ValueError:
                    pass
        return max(candidates) if candidates else None

    def is_overdue_for_post(self, now: datetime | None = None) -> tuple[bool, int]:
        """Retorna (True, minutos_passados) se o tempo desde o último post for >= max_interval_minutes."""
        last_dt = self.get_last_posted_at()
        if last_dt is None:
            return False, 0
        ref = now or datetime.now()
        elapsed_sec = (ref - last_dt).total_seconds()
        max_sec = max(1, int(self.config.max_interval_minutes)) * 60
        return elapsed_sec >= max_sec, max(0, int(elapsed_sec // 60))

    def schedule_next_item(self, now: datetime | None = None, rng: random.Random | None = None) -> tuple[QueueItem | None, int]:
        nxt = self.next_pending()
        if nxt is None:
            return None, 0
        delay = self.compute_next_delay_seconds(rng=rng)
        ref = now or datetime.now()
        last_dt = self.get_last_posted_at()
        if last_dt is not None:
            elapsed = max(0.0, (ref - last_dt).total_seconds())
            delay = max(10, int(delay - elapsed))
        nxt.scheduled_for = (ref + timedelta(seconds=delay)).isoformat(timespec="seconds")
        return nxt, delay

    def save(self, path: str | Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        last_dt = self.get_last_posted_at()
        payload = {
            "versao": 1,
            "last_posted_at": last_dt.isoformat(timespec="seconds") if last_dt else self.last_posted_at,
            "config": asdict(self.config),
            "items": [asdict(it) for it in self.items],
        }
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, p)

    @classmethod
    def load(cls, path: str | Path) -> "PostQueue":
        p = Path(path)
        if not p.exists():
            return cls()
        data = json.loads(p.read_text(encoding="utf-8"))
        cfg_raw = data.get("config") or {}
        cfg_fields = set(SchedulerConfig.__dataclass_fields__.keys())
        cfg = SchedulerConfig(**{k: v for k, v in cfg_raw.items() if k in cfg_fields})
        item_fields = set(QueueItem.__dataclass_fields__.keys())
        items: list[QueueItem] = []
        for raw in data.get("items", []):
            if not isinstance(raw, dict):
                continue
            st = raw.get("status", "queued")
            # Se fechou no meio de um envio, volta para queued para não travar
            if st == "running":
                st = "queued"
            clean = {k: v for k, v in raw.items() if k in item_fields}
            clean["status"] = st if st in VALID_STATUSES else "queued"
            items.append(QueueItem(**clean))
        return cls(items=items, config=cfg, last_posted_at=str(data.get("last_posted_at", "")))
