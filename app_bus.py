"""Barramento IPC em processo, referências canônicas e shutdown ordenado (Fase 2.2).

Integra `Trocar Foto`, `Criar em Lote`, `Trocar Vídeo`, `Separador de Cena`, `Flow` e `Postador`
sem cópias duplicadas de mídia e sem acoplar a lógica de negócio ao PySide6.

Eventos canônicos:
- `perfil_alterado`
- `midia_anexada`
- `fila_atualizada`
- `progresso_tarefa`
- `cancelamento_solicitado`
- `encerramento_app`
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import app_logging

logger = app_logging.get_logger(__name__)

RAIZ = Path(__file__).resolve().parent
DEFAULT_IPC_STORE_PATH = RAIZ / "edicoes" / "ipc_state.json"

EVENT_PERFIL_ALTERADO = "perfil_alterado"
EVENT_MIDIA_ANEXADA = "midia_anexada"
EVENT_FILA_ATUALIZADA = "fila_atualizada"
EVENT_PROGRESSO_TAREFA = "progresso_tarefa"
EVENT_CANCELAMENTO_SOLICITADO = "cancelamento_solicitado"
EVENT_ENCERRAMENTO_APP = "encerramento_app"

MAX_MEDIA_REFS = 2000

CANONICAL_EVENTS = (
    EVENT_PERFIL_ALTERADO,
    EVENT_MIDIA_ANEXADA,
    EVENT_FILA_ATUALIZADA,
    EVENT_PROGRESSO_TAREFA,
    EVENT_CANCELAMENTO_SOLICITADO,
    EVENT_ENCERRAMENTO_APP,
)

# Fases estritas do protocolo de shutdown ordenado
SHUTDOWN_PHASE_TIMERS = 10
SHUTDOWN_PHASE_CANCEL = 20
SHUTDOWN_PHASE_DRIVERS = 30
SHUTDOWN_PHASE_VIEWS = 40
SHUTDOWN_PHASE_PERSIST = 50


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def to_canonical_relpath(path: str | Path, root_dir: str | Path = RAIZ) -> str:
    """Converte `path` em caminho relativo POSIX contra `root_dir` (evita duplicação de arquivos)."""
    raw = str(path or "").strip()
    if not raw:
        return ""
    p = Path(raw)
    root = Path(root_dir).resolve()
    try:
        resolved = p.resolve() if p.is_absolute() else (root / p).resolve()
        return Path(os.path.relpath(resolved, root)).as_posix()
    except ValueError:
        return p.as_posix()


def resolve_canonical_path(rel_or_abs: str, root_dir: str | Path = RAIZ) -> Path:
    """Resolve referência canônica contra `root_dir`."""
    p = Path(str(rel_or_abs or "").strip())
    if p.is_absolute():
        return p
    return (Path(root_dir).resolve() / p).resolve()


@dataclass
class MediaRef:
    """Referência canônica leve (ID + caminho relativo), sem copiar o arquivo físico."""

    ref_id: str
    kind: str  # "video" | "image" | "audio" | "reelsproj"
    rel_path: str
    source_tool: str = ""
    profile_id: str = ""
    meta: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=_now_iso)

    def resolve(self, root_dir: str | Path = RAIZ) -> Path:
        return resolve_canonical_path(self.rel_path, root_dir=root_dir)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "MediaRef":
        d = data or {}
        return cls(
            ref_id=str(d.get("ref_id", "")),
            kind=str(d.get("kind", "video")),
            rel_path=str(d.get("rel_path", "")),
            source_tool=str(d.get("source_tool", "")),
            profile_id=str(d.get("profile_id", "")),
            meta=dict(d.get("meta") or {}),
            created_at=str(d.get("created_at") or _now_iso()),
        )


def make_media_ref(
    path: str | Path,
    *,
    kind: str = "video",
    source_tool: str = "",
    root_dir: str | Path = RAIZ,
    profile_id: str = "",
    meta: dict[str, Any] | None = None,
) -> MediaRef:
    """Cria `MediaRef` com ID determinístico baseado em `(kind, rel_path)` para deduplicação."""
    rel = to_canonical_relpath(path, root_dir=root_dir)
    digest = hashlib.sha1(f"{kind}:{rel}".encode("utf-8")).hexdigest()[:12]
    return MediaRef(
        ref_id=f"{kind[:3]}_{digest}",
        kind=kind,
        rel_path=rel,
        source_tool=source_tool,
        profile_id=profile_id,
        meta=dict(meta or {}),
    )


@dataclass(frozen=True)
class IPCEvent:
    name: str
    payload: dict[str, Any]
    source: str
    timestamp: str


class IPCStore:
    """Estado compartilhado entre ferramentas com `Lock` e persistência atômica (`.tmp` + `os.replace`)."""

    def __init__(self, store_path: str | Path | None = None, *, root_dir: str | Path = RAIZ) -> None:
        self._lock = threading.Lock()
        self._io_lock = threading.Lock()
        self.root_dir = Path(root_dir).resolve()
        self.store_path = Path(store_path) if store_path is not None else DEFAULT_IPC_STORE_PATH
        self.active_profile_id: str = ""
        self.media_refs: dict[str, MediaRef] = {}
        self.queue_counts: dict[str, dict[str, Any]] = {}
        self.task_progress: dict[str, dict[str, Any]] = {}

    def set_active_profile(self, profile_id: str, *, persist: bool = True) -> None:
        with self._lock:
            self.active_profile_id = str(profile_id or "")
        if persist:
            self.save()

    def register_media(self, refs: list[MediaRef], *, persist: bool = True) -> list[MediaRef]:
        added: list[MediaRef] = []
        with self._lock:
            for ref in refs:
                if not ref.rel_path:
                    continue
                self.media_refs[ref.ref_id] = ref
                added.append(ref)
            while len(self.media_refs) > MAX_MEDIA_REFS:
                del self.media_refs[next(iter(self.media_refs))]
        if persist and added:
            self.save()
        return added

    def list_media(self, *, kind: str | None = None, profile_id: str | None = None) -> list[MediaRef]:
        with self._lock:
            items = list(self.media_refs.values())
        if kind:
            items = [m for m in items if m.kind == kind]
        if profile_id:
            items = [m for m in items if (not m.profile_id or m.profile_id == profile_id)]
        return items

    def update_queue_snapshot(self, tool: str, count: int, summary: str = "") -> None:
        with self._lock:
            self.queue_counts[str(tool)] = {
                "count": int(count),
                "summary": str(summary or ""),
                "updated_at": _now_iso(),
            }

    def update_task_progress(self, task_id: str, progress: float, status: str = "", tool: str = "") -> None:
        with self._lock:
            self.task_progress[str(task_id)] = {
                "progress": max(0.0, min(1.0, float(progress))),
                "status": str(status or ""),
                "tool": str(tool or ""),
                "updated_at": _now_iso(),
            }

    def save(self) -> None:
        with self._io_lock:
            self._save_locked()

    def _save_locked(self) -> None:
        with self._lock:
            payload = {
                "schema_version": 1,
                "active_profile_id": self.active_profile_id,
                "media_refs": [m.to_dict() for m in self.media_refs.values()],
                "queue_counts": dict(self.queue_counts),
                "updated_at": _now_iso(),
            }
            target = self.store_path
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_suffix(target.suffix + ".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, target)
        except OSError as exc:
            logger.warning("Falha ao persistir estado IPC em %s: %s", target, exc)

    def load(self) -> None:
        if not self.store_path.exists():
            return
        try:
            data = json.loads(self.store_path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning("Falha ao carregar estado IPC em %s: %s", self.store_path, exc)
            return
        if not isinstance(data, dict):
            return
        with self._lock:
            self.active_profile_id = str(data.get("active_profile_id", ""))
            self.media_refs.clear()
            for raw in data.get("media_refs") or []:
                if isinstance(raw, dict):
                    ref = MediaRef.from_dict(raw)
                    if ref.ref_id and ref.rel_path:
                        self.media_refs[ref.ref_id] = ref
            qc = data.get("queue_counts")
            if isinstance(qc, dict):
                self.queue_counts = dict(qc)


class AppBus:
    """Barramento pub/sub em processo + protocolo de shutdown ordenado."""

    def __init__(self, store: IPCStore | None = None) -> None:
        self._lock = threading.Lock()
        self.store = store or IPCStore()
        self._subscribers: dict[str, list[Callable[[IPCEvent], None]]] = {ev: [] for ev in CANONICAL_EVENTS}
        self._wildcard_subscribers: list[Callable[[IPCEvent], None]] = []
        self._history: deque[IPCEvent] = deque(maxlen=250)
        self._shutdown_hooks: list[tuple[int, str, Callable[[], None]]] = []
        self._shutdown_done = False

    def subscribe(self, event_name: str, callback: Callable[[IPCEvent], None]) -> None:
        with self._lock:
            if event_name == "*":
                if callback not in self._wildcard_subscribers:
                    self._wildcard_subscribers.append(callback)
            else:
                bucket = self._subscribers.setdefault(event_name, [])
                if callback not in bucket:
                    bucket.append(callback)

    def unsubscribe(self, event_name: str, callback: Callable[[IPCEvent], None]) -> None:
        with self._lock:
            if event_name == "*":
                if callback in self._wildcard_subscribers:
                    self._wildcard_subscribers.remove(callback)
            else:
                bucket = self._subscribers.get(event_name, [])
                if callback in bucket:
                    bucket.remove(callback)

    def publish(self, event_name: str, payload: dict[str, Any] | None = None, *, source: str = "app") -> IPCEvent:
        ev = IPCEvent(
            name=str(event_name),
            payload=dict(payload or {}),
            source=str(source or "app"),
            timestamp=_now_iso(),
        )
        with self._lock:
            self._history.append(ev)
            listeners = list(self._subscribers.get(ev.name, ())) + list(self._wildcard_subscribers)
        logger.debug("IPC [%s] de %s: %s", ev.name, ev.source, list(ev.payload.keys()))
        for cb in listeners:
            try:
                cb(ev)
            except Exception as exc:
                logger.warning("Erro em listener IPC (%s -> %s): %s", ev.name, getattr(cb, "__name__", cb), exc)
        return ev

    def history(self, event_name: str | None = None) -> list[IPCEvent]:
        with self._lock:
            items = list(self._history)
        if event_name:
            return [e for e in items if e.name == event_name]
        return items

    # Helpers canônicos
    def emit_profile_changed(self, profile_id: str, profile: Any = None, *, source: str = "app") -> IPCEvent:
        self.store.set_active_profile(profile_id, persist=True)
        return self.publish(
            EVENT_PERFIL_ALTERADO,
            {"profile_id": str(profile_id or ""), "profile": profile},
            source=source,
        )

    def emit_media_attached(
        self,
        paths_or_refs: list[str | Path | MediaRef],
        *,
        kind: str = "video",
        source: str = "app",
        target_tools: list[str] | None = None,
        profile_id: str = "",
        meta: dict[str, Any] | None = None,
    ) -> IPCEvent:
        refs: list[MediaRef] = []
        eff_profile = profile_id or self.store.active_profile_id
        for item in paths_or_refs:
            if isinstance(item, MediaRef):
                refs.append(item)
            else:
                refs.append(
                    make_media_ref(
                        item,
                        kind=kind,
                        source_tool=source,
                        root_dir=self.store.root_dir,
                        profile_id=eff_profile,
                        meta=meta,
                    )
                )
        registered = self.store.register_media(refs, persist=True)
        return self.publish(
            EVENT_MIDIA_ANEXADA,
            {
                "kind": kind,
                "refs": registered,
                "paths": [str(r.resolve(self.store.root_dir)) for r in registered],
                "target_tools": list(target_tools or []),
                "profile_id": eff_profile,
            },
            source=source,
        )

    def emit_queue_updated(self, tool: str, count: int, *, summary: str = "", source: str = "app") -> IPCEvent:
        self.store.update_queue_snapshot(tool, count, summary=summary)
        return self.publish(
            EVENT_FILA_ATUALIZADA,
            {"tool": tool, "count": int(count), "summary": summary},
            source=source,
        )

    def emit_task_progress(
        self,
        task_id: str,
        progress: float,
        *,
        status: str = "",
        tool: str = "",
        source: str = "app",
    ) -> IPCEvent:
        self.store.update_task_progress(task_id, progress, status=status, tool=tool)
        return self.publish(
            EVENT_PROGRESSO_TAREFA,
            {"task_id": task_id, "progress": max(0.0, min(1.0, float(progress))), "status": status, "tool": tool},
            source=source,
        )

    def request_cancel(self, task_id: str = "*", *, source: str = "app") -> IPCEvent:
        return self.publish(EVENT_CANCELAMENTO_SOLICITADO, {"task_id": task_id}, source=source)

    # Protocolo de shutdown ordenado
    def register_shutdown_hook(self, phase: int, name: str, fn: Callable[[], None]) -> None:
        with self._lock:
            self._shutdown_hooks = [h for h in self._shutdown_hooks if h[1] != name]
            self._shutdown_hooks.append((int(phase), str(name), fn))

    def run_ordered_shutdown(self, *, source: str = "app") -> list[str]:
        """Executa shutdown na ordem estrita: timers -> cancelamento -> drivers -> views -> persistência."""
        with self._lock:
            if self._shutdown_done:
                return []
            self._shutdown_done = True
            hooks = sorted(self._shutdown_hooks, key=lambda h: (h[0], h[1]))

        executed: list[str] = []
        self.request_cancel("*", source=source)
        self.publish(EVENT_ENCERRAMENTO_APP, {"hooks": [h[1] for h in hooks]}, source=source)

        for phase, name, fn in hooks:
            try:
                logger.info("Shutdown [fase %d]: executando '%s'", phase, name)
                fn()
                executed.append(name)
            except Exception as exc:
                logger.warning("Shutdown [fase %d] falhou em '%s': %s", phase, name, exc)

        self.store.save()
        return executed


_GLOBAL_BUS: AppBus | None = None
_BUS_LOCK = threading.Lock()


def get_bus() -> AppBus:
    global _GLOBAL_BUS
    with _BUS_LOCK:
        if _GLOBAL_BUS is None:
            store = IPCStore()
            store.load()
            _GLOBAL_BUS = AppBus(store=store)
        return _GLOBAL_BUS


def create_qt_bridge(bus: AppBus | None = None, parent=None):
    """Cria ponte opcional Qt (`QObject` com sinais canônicos) para consumo seguro na UI thread."""
    from PySide6.QtCore import QObject, Signal

    target_bus = bus or get_bus()

    class QtAppBusBridge(QObject):
        perfil_alterado = Signal(object)
        midia_anexada = Signal(object)
        fila_atualizada = Signal(object)
        progresso_tarefa = Signal(object)
        cancelamento_solicitado = Signal(object)
        encerramento_app = Signal(object)

        def __init__(self, b: AppBus, p=None) -> None:
            super().__init__(p)
            self._bus = b
            self._sig_map = {
                EVENT_PERFIL_ALTERADO: self.perfil_alterado,
                EVENT_MIDIA_ANEXADA: self.midia_anexada,
                EVENT_FILA_ATUALIZADA: self.fila_atualizada,
                EVENT_PROGRESSO_TAREFA: self.progresso_tarefa,
                EVENT_CANCELAMENTO_SOLICITADO: self.cancelamento_solicitado,
                EVENT_ENCERRAMENTO_APP: self.encerramento_app,
            }
            self._bus.subscribe("*", self._dispatch)

        def _dispatch(self, ev: IPCEvent) -> None:
            sig = self._sig_map.get(ev.name)
            if sig is not None:
                sig.emit(ev)

        def close(self) -> None:
            self._bus.unsubscribe("*", self._dispatch)

    return QtAppBusBridge(target_bus, parent)
