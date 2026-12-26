"""Catálogo unificado de músicas e áudios com hash, rotação anti-repetição e normalização (Fase 3.2).

Reaproveita faixas de `assets/audios/`, `reels-a-serem-utilizados/`, `reels-a-serem-usados/`
e arquivos anexados aos perfis de modelos:
- Deduplicação por hash SHA-256 rápido (conteúdo + tamanho)
- Probing incremental de duração (cache persistido em JSON atômico `.tmp` + `os.replace`)
- Cooldown configurável por modelo/conta (padrão: 7 dias / 168 h) para evitar repetição na semana/lote
- Filtro FFmpeg de normalização de loudness (`loudnorm`) + `afade` de entrada/saída (sem corte seco)
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable

import app_logging

logger = app_logging.get_logger(__name__)

RAIZ = Path(__file__).resolve().parent
DEFAULT_CATALOG_PATH = RAIZ / "edicoes" / "audio_catalog.json"
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".opus"}
VIDEO_AUDIO_EXTS = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def fast_file_hash(path: str | Path) -> str:
    """Calcula hash SHA-256 determinístico (16 hex) lendo até 1 MiB (início+fim) + tamanho."""
    p = Path(path)
    st = p.stat()
    h = hashlib.sha256()
    h.update(str(st.st_size).encode("ascii"))
    chunk = 524288  # 512 KiB
    with p.open("rb") as fh:
        head = fh.read(chunk)
        h.update(head)
        if st.st_size > chunk * 2:
            fh.seek(max(0, st.st_size - chunk))
            h.update(fh.read(chunk))
        elif st.st_size > chunk:
            h.update(fh.read())
    return h.hexdigest()[:16]


def probe_audio_duration(path: str | Path, *, ffprobe_bin: str = "") -> float:
    """Consulta a duração da faixa de áudio/vídeo via `ffprobe` (retorna 0.0 se indisponível)."""
    bin_p = ffprobe_bin or shutil.which("ffprobe") or "ffprobe"
    cmd = [
        bin_p,
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=10, creationflags=NO_WINDOW)
        if res.returncode == 0 and res.stdout.strip():
            val = float(res.stdout.strip().splitlines()[0])
            return round(max(0.0, val), 3)
    except Exception as exc:
        logger.debug("Falha ao sondar duração de áudio %s: %s", path, exc)
    return 0.0


def build_audio_norm_filter(
    target_duration: float | None = None,
    *,
    fade_in_s: float = 0.03,
    fade_out_s: float = 0.25,
    target_lufs: float = -14.0,
    true_peak: float = -1.5,
    lra: float = 11.0,
) -> str:
    """Gera cadeia de filtros FFmpeg com `loudnorm` + `afade` (evita cortes secos no final)."""
    parts: list[str] = []
    dur = float(target_duration) if (target_duration is not None and float(target_duration) > 0.1) else None
    if dur is not None:
        parts.append(f"atrim=start=0:end={dur:.3f}")
        parts.append("asetpts=PTS-STARTPTS")
    parts.append(f"loudnorm=I={target_lufs:.1f}:TP={true_peak:.1f}:LRA={lra:.1f}")
    fi = max(0.0, min(0.5, float(fade_in_s)))
    if fi > 0.005:
        if dur is None or dur > fi * 2.0:
            parts.append(f"afade=t=in:st=0:d={fi:.3f}")
    fo = max(0.0, min(1.5, float(fade_out_s)))
    if dur is not None and fo > 0.01 and dur > fo + 0.05:
        st_out = max(0.0, dur - fo)
        parts.append(f"afade=t=out:st={st_out:.3f}:d={fo:.3f}")
    return ",".join(parts)


@dataclass
class AudioTrack:
    track_id: str
    path: str
    name: str
    origin: str = "externo"
    rel_path: str = ""
    duration: float = 0.0
    size_bytes: int = 0
    mtime: float = 0.0
    use_count: int = 0
    usage_history: list[dict] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: dict) -> "AudioTrack":
        return cls(
            track_id=str(d.get("track_id", "")),
            path=str(d.get("path", "")),
            name=str(d.get("name", "")),
            origin=str(d.get("origin", "externo")),
            rel_path=str(d.get("rel_path", "")),
            duration=float(d.get("duration", 0.0) or 0.0),
            size_bytes=int(d.get("size_bytes", 0) or 0),
            mtime=float(d.get("mtime", 0.0) or 0.0),
            use_count=int(d.get("use_count", 0) or 0),
            usage_history=list(d.get("usage_history") or []),
        )

    def last_used_at(self, scope: str = "") -> datetime | None:
        best: datetime | None = None
        for entry in self.usage_history:
            if scope and scope != "*" and str(entry.get("scope", "")) != scope:
                continue
            raw = str(entry.get("used_at", "")).strip()
            if not raw:
                continue
            try:
                dt = datetime.fromisoformat(raw)
                if best is None or dt > best:
                    best = dt
            except ValueError:
                continue
        return best

    def scope_use_count(self, scope: str = "") -> int:
        if not scope or scope == "*":
            return int(self.use_count)
        return sum(1 for e in self.usage_history if str(e.get("scope", "")) == scope)


def _classify_origin(path: Path, root: Path) -> str:
    low = str(path).lower().replace("\\", "/")
    if "/assets/audios" in low:
        return "assets/audios"
    if "reels-a-serem-utilizados" in low or "reels-a-serem-usados" in low:
        return "reels-a-serem-usados"
    if "/perfis/" in low:
        return "perfil"
    try:
        path.resolve().relative_to(root.resolve())
        return "projeto"
    except Exception:
        return "externo"


class AudioCatalog:
    """Índice unificado de faixas com rotação anti-repetição, cooldown por escopo e persistência atômica."""

    def __init__(self, catalog_path: str | Path = DEFAULT_CATALOG_PATH, *, root_dir: str | Path = RAIZ) -> None:
        self._lock = threading.RLock()
        self.catalog_path = Path(catalog_path)
        self.root_dir = Path(root_dir).resolve()
        self.tracks: dict[str, AudioTrack] = {}
        self.load()

    def load(self) -> None:
        with self._lock:
            self.tracks.clear()
            if not self.catalog_path.exists():
                return
            try:
                data = json.loads(self.catalog_path.read_text(encoding="utf-8"))
                for raw in data.get("tracks", []):
                    if isinstance(raw, dict) and raw.get("track_id"):
                        tr = AudioTrack.from_dict(raw)
                        # Resolve rel_path contra root_dir se o path absoluto não existir nesta máquina
                        if tr.rel_path and (not tr.path or not Path(tr.path).exists()):
                            cand = (self.root_dir / tr.rel_path).resolve()
                            if cand.exists():
                                tr.path = str(cand)
                        self.tracks[tr.track_id] = tr
            except Exception as exc:
                logger.warning("Falha ao carregar audio_catalog.json (%s): %s", self.catalog_path, exc)

    def save(self) -> Path:
        with self._lock:
            self.catalog_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "formato": "editor-de-reels/audio-catalog",
                "versao": 1,
                "updated_at": datetime.now().isoformat(timespec="seconds"),
                "tracks": [asdict(tr) for tr in self.tracks.values()],
            }
            tmp = self.catalog_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self.catalog_path)
            return self.catalog_path

    def default_source_dirs(self) -> list[Path]:
        return [
            self.root_dir / "assets" / "audios",
            self.root_dir / "reels-a-serem-utilizados",
            self.root_dir / "reels-a-serem-usados",
        ]

    def _rel_if_inside(self, p: Path) -> str:
        try:
            return str(p.resolve().relative_to(self.root_dir)).replace("\\", "/")
        except Exception:
            return ""

    def index_file(self, path: str | Path, *, probe: bool = True, origin: str = "") -> AudioTrack | None:
        p = Path(path)
        if not p.is_file():
            return None
        ext = p.suffix.lower()
        if ext not in AUDIO_EXTS and ext not in VIDEO_AUDIO_EXTS:
            return None
        try:
            st = p.stat()
            tid = fast_file_hash(p)
        except OSError as exc:
            logger.debug("Ignorando faixa ilegível %s: %s", p, exc)
            return None

        resolved = str(p.resolve())
        rel = self._rel_if_inside(p)
        eff_origin = origin or _classify_origin(p, self.root_dir)

        with self._lock:
            existing = self.tracks.get(tid)
            if existing is not None:
                needs_probe = probe and (existing.duration <= 0.0 or existing.mtime != st.st_mtime or existing.size_bytes != st.st_size)
                existing.path = resolved
                if rel:
                    existing.rel_path = rel
                existing.name = p.name
                if existing.origin == "externo" and eff_origin != "externo":
                    existing.origin = eff_origin
                existing.size_bytes = st.st_size
                existing.mtime = st.st_mtime
                if needs_probe:
                    existing.duration = probe_audio_duration(p)
                return existing

            dur = probe_audio_duration(p) if probe else 0.0
            tr = AudioTrack(
                track_id=tid,
                path=resolved,
                name=p.name,
                origin=eff_origin,
                rel_path=rel,
                duration=dur,
                size_bytes=st.st_size,
                mtime=st.st_mtime,
            )
            self.tracks[tid] = tr
            return tr

    def scan_sources(
        self,
        *,
        extra_dirs: Iterable[str | Path] = (),
        extra_files: Iterable[str | Path] = (),
        probe_durations: bool = True,
        save_after: bool = True,
    ) -> list[AudioTrack]:
        dirs = list(self.default_source_dirs()) + [Path(d) for d in extra_dirs if d]
        found: list[AudioTrack] = []
        seen_ids: set[str] = set()

        for d in dirs:
            if not d.exists() or not d.is_dir():
                continue
            for f in sorted(d.rglob("*")):
                if not f.is_file():
                    continue
                tr = self.index_file(f, probe=probe_durations)
                if tr is not None and tr.track_id not in seen_ids:
                    seen_ids.add(tr.track_id)
                    found.append(tr)

        for ef in extra_files:
            if not ef:
                continue
            tr = self.index_file(ef, probe=probe_durations)
            if tr is not None and tr.track_id not in seen_ids:
                seen_ids.add(tr.track_id)
                found.append(tr)

        if save_after:
            self.save()
        return found

    def get_by_path(self, path: str | Path) -> AudioTrack | None:
        if not path:
            return None
        p = Path(path)
        target_res = str(p.resolve()) if p.exists() else str(p)
        with self._lock:
            for tr in self.tracks.values():
                if tr.path == target_res or (tr.path and Path(tr.path).name == p.name and str(tr.path) == str(p)):
                    return tr
        if p.is_file():
            return self.index_file(p, probe=False)
        return None

    def is_in_cooldown(
        self,
        track: AudioTrack,
        *,
        scope: str = "default",
        cooldown_hours: float = 168.0,
        now: datetime | None = None,
    ) -> bool:
        if cooldown_hours <= 0:
            return False
        last = track.last_used_at(scope=scope)
        if last is None:
            return False
        ref = now or datetime.now()
        return (ref - last) < timedelta(hours=float(cooldown_hours))

    def mark_used(
        self,
        path_or_id: str | Path,
        *,
        scope: str = "default",
        batch_tag: str = "",
        now: datetime | None = None,
        save_after: bool = True,
    ) -> AudioTrack | None:
        ref = now or datetime.now()
        with self._lock:
            tr = self.tracks.get(str(path_or_id))
            if tr is None:
                tr = self.get_by_path(path_or_id)
            if tr is None:
                return None
            tr.use_count += 1
            tr.usage_history.append(
                {
                    "scope": str(scope or "default"),
                    "used_at": ref.isoformat(timespec="seconds"),
                    "batch_tag": str(batch_tag or ""),
                }
            )
            # Mantém histórico enxuto (últimos 50 usos por faixa)
            if len(tr.usage_history) > 50:
                tr.usage_history = tr.usage_history[-50:]
            if save_after:
                self.save()
            return tr

    def select_tracks(
        self,
        count: int,
        *,
        scope: str = "default",
        cooldown_hours: float = 168.0,
        candidates: Iterable[str | Path] | None = None,
        allow_fallback: bool = True,
        now: datetime | None = None,
    ) -> list[AudioTrack]:
        """Seleciona até `count` faixas priorizando fora de cooldown e menor contagem de uso."""
        ref = now or datetime.now()
        with self._lock:
            if candidates is not None:
                pool: list[AudioTrack] = []
                seen: set[str] = set()
                for c in candidates:
                    tr = self.get_by_path(c)
                    if tr is not None and tr.track_id not in seen and Path(tr.path).exists():
                        seen.add(tr.track_id)
                        pool.append(tr)
            else:
                pool = [tr for tr in self.tracks.values() if tr.path and Path(tr.path).exists()]

            def _sort_key(tr: AudioTrack) -> tuple[int, int, str, str]:
                last = tr.last_used_at(scope=scope)
                last_s = last.isoformat() if last is not None else ""
                return (tr.scope_use_count(scope), int(tr.use_count), last_s, tr.name.lower())

            fresh = sorted(
                [tr for tr in pool if not self.is_in_cooldown(tr, scope=scope, cooldown_hours=cooldown_hours, now=ref)],
                key=_sort_key,
            )
            selected = list(fresh[: max(0, int(count))])
            if len(selected) < count and allow_fallback:
                used_ids = {t.track_id for t in selected}
                cooling = sorted([tr for tr in pool if tr.track_id not in used_ids], key=_sort_key)
                selected.extend(cooling[: count - len(selected)])
            return selected

    def list_valid_tracks(self) -> list[AudioTrack]:
        with self._lock:
            return sorted(
                [tr for tr in self.tracks.values() if tr.path and Path(tr.path).exists()],
                key=lambda t: (t.origin, t.name.lower()),
            )


_CATALOG: AudioCatalog | None = None
_CATALOG_LOCK = threading.Lock()


def get_catalog() -> AudioCatalog:
    global _CATALOG
    with _CATALOG_LOCK:
        if _CATALOG is None:
            _CATALOG = AudioCatalog()
        return _CATALOG
