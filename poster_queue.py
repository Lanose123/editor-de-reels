"""Fila de postagem em massa e motor de agendamento espaçado (Scheduler + Jitter)."""
from __future__ import annotations

import json
import os
import random
import re
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

VALID_STATUSES = ("queued", "running", "posted", "failed", "paused")
VALID_ACCOUNT_STATUSES = ("active", "paused", "checkpoint")


def _norm_account_id(raw: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", (raw or "").strip().lstrip("@").lower()).strip("-")
    return s or uuid.uuid4().hex[:8]


@dataclass
class AccountConfig:
    account_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    handle: str = ""
    label: str = ""
    status: str = "active"  # active | paused | checkpoint
    proxy_server: str = ""
    block_heavy_media: bool = True
    last_posted_at: str = ""
    next_run_at: str = ""


@dataclass
class QueueItem:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    video_path: str = ""
    caption: str = ""
    first_comment: str = ""
    status: str = "queued"  # queued | running | posted | failed | paused
    assigned_account_id: str = ""
    claim_token: str = ""
    attempt_count: int = 0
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
    """Gerencia a lista de vídeos para postagem, contas, distribuição e persistência JSON atômica."""

    def __init__(
        self,
        items: list[QueueItem] | None = None,
        config: SchedulerConfig | None = None,
        last_posted_at: str = "",
        accounts: list[AccountConfig] | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self.items: list[QueueItem] = list(items or [])
        self.config: SchedulerConfig = config or SchedulerConfig()
        self.last_posted_at: str = last_posted_at
        self.accounts: list[AccountConfig] = list(accounts or [])

    def add_videos(
        self,
        paths: list[str],
        default_caption: str = "",
        *,
        caption: str = "",
        first_comment: str = "",
    ) -> list[QueueItem]:
        added: list[QueueItem] = []
        eff_cap = caption if caption else default_caption
        with self._lock:
            for p in paths:
                if not p:
                    continue
                item = QueueItem(video_path=str(p), caption=eff_cap, first_comment=first_comment)
                self.items.append(item)
                added.append(item)
            if added and self.active_accounts():
                self.distribute_pending(only_unassigned=True)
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

    def next_pending(self, account_id: str = "") -> QueueItem | None:
        with self._lock:
            for it in self.items:
                if it.status in ("queued", "paused"):
                    if account_id and it.assigned_account_id and it.assigned_account_id != account_id:
                        continue
                    return it
            return None

    # ---------- Gestão Multi-Contas ----------

    def active_accounts(self) -> list[AccountConfig]:
        with self._lock:
            return [a for a in self.accounts if a.status == "active"]

    def get_account(self, account_id: str) -> AccountConfig | None:
        with self._lock:
            for a in self.accounts:
                if a.account_id == account_id:
                    return a
            return None

    def add_account(
        self,
        handle: str,
        label: str = "",
        proxy_server: str = "",
        block_heavy_media: bool = True,
        account_id: str = "",
    ) -> AccountConfig:
        with self._lock:
            aid = _norm_account_id(account_id or handle or label)
            existing = {a.account_id for a in self.accounts}
            base = aid
            i = 2
            while aid in existing:
                aid = f"{base}-{i}"
                i += 1
            acc = AccountConfig(
                account_id=aid,
                handle=handle.strip(),
                label=(label or handle or aid).strip(),
                status="active",
                proxy_server=proxy_server.strip(),
                block_heavy_media=bool(block_heavy_media),
            )
            self.accounts.append(acc)
            return acc

    def remove_account(self, account_id: str, redistribute: bool = True) -> bool:
        with self._lock:
            idx = next((i for i, a in enumerate(self.accounts) if a.account_id == account_id), -1)
            if idx < 0:
                return False
            self.accounts.pop(idx)
            for it in self.items:
                if it.assigned_account_id == account_id and it.status not in ("running", "posted"):
                    it.assigned_account_id = ""
            if redistribute:
                self.distribute_pending(only_unassigned=True)
            return True

    def set_account_status(self, account_id: str, status: str, redistribute: bool = True) -> bool:
        if status not in VALID_ACCOUNT_STATUSES:
            return False
        with self._lock:
            acc = self.get_account(account_id)
            if acc is None:
                return False
            acc.status = status
            if status in ("paused", "checkpoint") and redistribute:
                self.redistribute_from_account(account_id)
            return True

    def _is_video_busy_elsewhere(self, video_path: str, exclude_item_id: str = "") -> bool:
        if not video_path:
            return False
        for it in self.items:
            if it.id == exclude_item_id:
                continue
            if it.video_path == video_path and it.status == "running":
                return True
        return False

    def distribute_pending(self, only_unassigned: bool = False) -> int:
        """Distribui itens pendentes (queued/paused) por menor carga entre contas active."""
        with self._lock:
            actives = [a for a in self.accounts if a.status == "active"]
            if not actives:
                return 0
            active_ids = {a.account_id for a in actives}
            loads: dict[str, int] = {a.account_id: 0 for a in actives}

            for it in self.items:
                if it.status in ("queued", "paused", "running") and it.assigned_account_id in active_ids:
                    if not only_unassigned or it.status == "running":
                        if only_unassigned:
                            loads[it.assigned_account_id] += 1

            if not only_unassigned:
                # Mantém carga apenas dos itens já em running; redistribui os queued/paused por menor carga
                loads = {a.account_id: 0 for a in actives}
                for it in self.items:
                    if it.status == "running" and it.assigned_account_id in active_ids:
                        loads[it.assigned_account_id] += 1

            changed = 0
            seen_videos_active: set[str] = {
                it.video_path
                for it in self.items
                if it.video_path and it.status in ("running", "queued", "paused") and it.assigned_account_id in active_ids
                and (only_unassigned or it.status == "running")
            }

            for it in self.items:
                if it.status not in ("queued", "paused"):
                    continue  # Nunca reatribui running ou posted
                if only_unassigned and it.assigned_account_id in active_ids:
                    continue
                if not only_unassigned and it.video_path and it.video_path in seen_videos_active:
                    # Evita duplicidade de vídeo em duas contas no mesmo ciclo
                    it.assigned_account_id = ""
                    continue
                target_id = min(loads, key=lambda aid: loads[aid])
                if it.assigned_account_id != target_id:
                    changed += 1
                it.assigned_account_id = target_id
                loads[target_id] += 1
                if it.video_path:
                    seen_videos_active.add(it.video_path)
            return changed

    def redistribute_from_account(self, account_id: str) -> int:
        """Libera itens queued/paused da conta afetada e redistribui entre contas active."""
        with self._lock:
            for it in self.items:
                if it.assigned_account_id == account_id and it.status in ("queued", "paused"):
                    it.assigned_account_id = ""
            return self.distribute_pending(only_unassigned=True)

    def claim_next_for_account(self, account_id: str) -> QueueItem | None:
        """Reserva atomicamente o próximo item da conta para execução sem duplicidade."""
        with self._lock:
            acc = self.get_account(account_id)
            if acc is not None and acc.status != "active":
                return None
            for it in self.items:
                if it.status not in ("queued", "paused"):
                    continue
                if it.assigned_account_id and it.assigned_account_id != account_id:
                    continue
                if self._is_video_busy_elsewhere(it.video_path, exclude_item_id=it.id):
                    continue
                it.assigned_account_id = account_id
                it.status = "running"
                it.claim_token = uuid.uuid4().hex[:12]
                it.attempt_count += 1
                it.retries = max(0, it.attempt_count - 1)
                return it
            return None

    def release_claim(
        self,
        item_id: str,
        claim_token: str,
        new_status: str,
        error_log: str = "",
        posted_at: str = "",
    ) -> bool:
        if new_status not in VALID_STATUSES:
            return False
        with self._lock:
            for it in self.items:
                if it.id != item_id:
                    continue
                if it.claim_token and claim_token and it.claim_token != claim_token:
                    return False
                it.status = new_status
                it.claim_token = ""
                if error_log:
                    it.error_log = error_log
                if new_status == "posted":
                    ts = posted_at or datetime.now().isoformat(timespec="seconds")
                    it.posted_at = ts
                    self.last_posted_at = ts
                    acc = self.get_account(it.assigned_account_id)
                    if acc is not None:
                        acc.last_posted_at = ts
                return True
            return False

    # ---------- Scheduler e Atraso ----------

    def compute_next_delay_seconds(self, rng: random.Random | None = None) -> int:
        r = rng or random
        lo = max(1, int(self.config.min_interval_minutes)) * 60
        hi = max(lo, int(self.config.max_interval_minutes) * 60)
        base = r.randint(lo, hi)
        jit = max(0, int(self.config.jitter_seconds))
        delta = r.randint(-jit, jit) if jit > 0 else 0
        return max(10, base + delta)

    def apply_comment_to_all(self, comment: str, only_pending: bool = False) -> int:
        with self._lock:
            count = 0
            for it in self.items:
                if only_pending and it.status not in ("queued", "paused"):
                    continue
                it.first_comment = comment
                count += 1
            return count

    def get_last_posted_at(self, account_id: str = "") -> datetime | None:
        with self._lock:
            candidates: list[datetime] = []
            if account_id:
                acc = self.get_account(account_id)
                if acc is not None and acc.last_posted_at:
                    try:
                        candidates.append(datetime.fromisoformat(acc.last_posted_at))
                    except ValueError:
                        pass
                for it in self.items:
                    if it.assigned_account_id == account_id and it.posted_at:
                        try:
                            candidates.append(datetime.fromisoformat(it.posted_at))
                        except ValueError:
                            pass
                return max(candidates) if candidates else None

            if self.last_posted_at:
                try:
                    candidates.append(datetime.fromisoformat(self.last_posted_at))
                except ValueError:
                    pass
            for acc in self.accounts:
                if acc.last_posted_at:
                    try:
                        candidates.append(datetime.fromisoformat(acc.last_posted_at))
                    except ValueError:
                        pass
            for it in self.items:
                if it.posted_at:
                    try:
                        candidates.append(datetime.fromisoformat(it.posted_at))
                    except ValueError:
                        pass
            return max(candidates) if candidates else None

    def is_overdue_for_post(self, now: datetime | None = None, account_id: str = "") -> tuple[bool, int]:
        """Retorna (True, minutos_passados) se o tempo desde o último post for >= max_interval_minutes."""
        last_dt = self.get_last_posted_at(account_id=account_id)
        if last_dt is None:
            return False, 0
        ref = now or datetime.now()
        elapsed_sec = (ref - last_dt).total_seconds()
        max_sec = max(1, int(self.config.max_interval_minutes)) * 60
        return elapsed_sec >= max_sec, max(0, int(elapsed_sec // 60))

    def schedule_next_item(
        self,
        now: datetime | None = None,
        rng: random.Random | None = None,
        account_id: str = "",
    ) -> tuple[QueueItem | None, int]:
        with self._lock:
            nxt = self.next_pending(account_id=account_id)
            if nxt is None:
                return None, 0
            delay = self.compute_next_delay_seconds(rng=rng)
            ref = now or datetime.now()
            last_dt = self.get_last_posted_at(account_id=account_id)
            if last_dt is not None:
                elapsed = max(0.0, (ref - last_dt).total_seconds())
                delay = max(10, int(delay - elapsed))
            sched_iso = (ref + timedelta(seconds=delay)).isoformat(timespec="seconds")
            nxt.scheduled_for = sched_iso
            if account_id:
                acc = self.get_account(account_id)
                if acc is not None:
                    acc.next_run_at = sched_iso
            return nxt, delay

    # ---------- Persistência Atômica ----------

    def save_accounts(self, path: str | Path) -> None:
        with self._lock:
            p = Path(path)
            p.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "versao": 1,
                "accounts": [asdict(a) for a in self.accounts],
            }
            tmp = p.with_suffix(p.suffix + ".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, p)

    @classmethod
    def load_accounts(cls, path: str | Path) -> list[AccountConfig]:
        p = Path(path)
        if not p.exists():
            return []
        data = json.loads(p.read_text(encoding="utf-8"))
        acc_fields = set(AccountConfig.__dataclass_fields__.keys())
        out: list[AccountConfig] = []
        for raw in data.get("accounts", []):
            if not isinstance(raw, dict):
                continue
            clean = {k: v for k, v in raw.items() if k in acc_fields}
            st = clean.get("status", "active")
            clean["status"] = st if st in VALID_ACCOUNT_STATUSES else "active"
            out.append(AccountConfig(**clean))
        return out

    def save(self, path: str | Path) -> None:
        with self._lock:
            p = Path(path)
            p.parent.mkdir(parents=True, exist_ok=True)
            last_dt = self.get_last_posted_at()
            payload = {
                "versao": 2,
                "last_posted_at": last_dt.isoformat(timespec="seconds") if last_dt else self.last_posted_at,
                "config": asdict(self.config),
                "accounts": [asdict(a) for a in self.accounts],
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

        acc_fields = set(AccountConfig.__dataclass_fields__.keys())
        accounts: list[AccountConfig] = []
        for raw in data.get("accounts", []):
            if not isinstance(raw, dict):
                continue
            clean_a = {k: v for k, v in raw.items() if k in acc_fields}
            st_a = clean_a.get("status", "active")
            clean_a["status"] = st_a if st_a in VALID_ACCOUNT_STATUSES else "active"
            accounts.append(AccountConfig(**clean_a))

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
            clean["claim_token"] = ""
            items.append(QueueItem(**clean))
        return cls(
            items=items,
            config=cfg,
            last_posted_at=str(data.get("last_posted_at", "")),
            accounts=accounts,
        )
