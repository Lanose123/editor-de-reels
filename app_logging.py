"""Infraestrutura centralizada de logging estruturado (Fase 2.1).

Fornece:
- Arquivo rotativo UTF-8 em `logs/editor_de_reels.log` (`RotatingFileHandler`).
- Buffer circular thread-safe em memória (`UIMemoryLogHandler`) para o painel de logs na UI.
- Assinatura em tempo real (`subscribe` / `unsubscribe`) sem depender de PySide6.
"""
from __future__ import annotations

import logging
import threading
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Callable

RAIZ = Path(__file__).resolve().parent
DEFAULT_LOG_DIR = RAIZ / "logs"
DEFAULT_LOG_FILENAME = "editor_de_reels.log"
LOG_FORMAT = "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


@dataclass(frozen=True)
class LogEntry:
    timestamp: str
    levelno: int
    levelname: str
    logger_name: str
    message: str
    formatted: str


class UIMemoryLogHandler(logging.Handler):
    """Handler thread-safe que mantém um histórico circular e notifica assinantes da UI."""

    def __init__(self, maxlen: int = 1000) -> None:
        super().__init__(level=logging.DEBUG)
        self._lock = threading.Lock()
        self._records: deque[LogEntry] = deque(maxlen=max(50, int(maxlen)))
        self._subscribers: list[Callable[[LogEntry], None]] = []

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
        except Exception:
            msg = record.getMessage()
        entry = LogEntry(
            timestamp=datetime.fromtimestamp(record.created).strftime("%H:%M:%S"),
            levelno=int(record.levelno),
            levelname=str(record.levelname),
            logger_name=str(record.name),
            message=record.getMessage(),
            formatted=msg,
        )
        with self._lock:
            self._records.append(entry)
            subs = list(self._subscribers)
        for cb in subs:
            try:
                cb(entry)
            except Exception:
                # Nunca deixa erro em callback da UI quebrar o logging do worker
                continue

    def get_entries(self, *, limit: int = 300, min_level: int = logging.DEBUG, module_filter: str = "") -> list[LogEntry]:
        flt = (module_filter or "").strip().lower()
        with self._lock:
            items = list(self._records)
        out = [
            e for e in items
            if e.levelno >= min_level and (not flt or flt in e.logger_name.lower() or flt in e.message.lower())
        ]
        if limit > 0 and len(out) > limit:
            out = out[-limit:]
        return out

    def clear(self) -> None:
        with self._lock:
            self._records.clear()

    def subscribe(self, cb: Callable[[LogEntry], None]) -> None:
        with self._lock:
            if cb not in self._subscribers:
                self._subscribers.append(cb)

    def unsubscribe(self, cb: Callable[[LogEntry], None]) -> None:
        with self._lock:
            if cb in self._subscribers:
                self._subscribers.remove(cb)


_SETUP_LOCK = threading.Lock()
_MEMORY_HANDLER: UIMemoryLogHandler | None = None
_FILE_HANDLER: RotatingFileHandler | None = None
_LOG_FILE_PATH: Path = DEFAULT_LOG_DIR / DEFAULT_LOG_FILENAME


def get_memory_handler() -> UIMemoryLogHandler:
    global _MEMORY_HANDLER
    with _SETUP_LOCK:
        if _MEMORY_HANDLER is None:
            h = UIMemoryLogHandler(maxlen=1500)
            h.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT))
            _MEMORY_HANDLER = h
        return _MEMORY_HANDLER


def get_log_file_path() -> Path:
    return _LOG_FILE_PATH


def setup_logging(
    log_dir: str | Path | None = None,
    *,
    filename: str = DEFAULT_LOG_FILENAME,
    file_level: int = logging.DEBUG,
    max_bytes: int = 2 * 1024 * 1024,
    backup_count: int = 4,
    force_reconfigure: bool = False,
) -> Path:
    """Configura logging rotativo em arquivo + ring buffer em memória de forma idempotente."""
    global _FILE_HANDLER, _LOG_FILE_PATH

    target_dir = Path(log_dir) if log_dir is not None else DEFAULT_LOG_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    log_path = target_dir / filename

    root = logging.getLogger()
    mem = get_memory_handler()

    with _SETUP_LOCK:
        root.setLevel(logging.DEBUG)
        if mem not in root.handlers:
            root.addHandler(mem)

        if _FILE_HANDLER is not None and (force_reconfigure or _LOG_FILE_PATH != log_path):
            try:
                root.removeHandler(_FILE_HANDLER)
                _FILE_HANDLER.close()
            except Exception:
                pass
            _FILE_HANDLER = None

        if _FILE_HANDLER is None:
            fh = RotatingFileHandler(
                str(log_path),
                maxBytes=max(64 * 1024, int(max_bytes)),
                backupCount=max(1, int(backup_count)),
                encoding="utf-8",
            )
            fh.setLevel(file_level)
            fh.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT))
            root.addHandler(fh)
            _FILE_HANDLER = fh
            _LOG_FILE_PATH = log_path

        # Reduz ruído de bibliotecas externas verbosas
        for noisy in ("PIL", "urllib3", "asyncio", "playwright"):
            logging.getLogger(noisy).setLevel(logging.WARNING)

    return _LOG_FILE_PATH


def get_logger(name: str) -> logging.Logger:
    """Retorna logger de módulo já integrado ao buffer de memória."""
    root = logging.getLogger()
    mem = get_memory_handler()
    if mem not in root.handlers:
        with _SETUP_LOCK:
            if mem not in root.handlers:
                root.setLevel(logging.DEBUG)
                root.addHandler(mem)
    return logging.getLogger(name)


def get_recent_logs(
    *,
    limit: int = 300,
    min_level: int = logging.INFO,
    module_filter: str = "",
) -> list[LogEntry]:
    return get_memory_handler().get_entries(limit=limit, min_level=min_level, module_filter=module_filter)


def subscribe(cb: Callable[[LogEntry], None]) -> None:
    get_memory_handler().subscribe(cb)


def unsubscribe(cb: Callable[[LogEntry], None]) -> None:
    get_memory_handler().unsubscribe(cb)
