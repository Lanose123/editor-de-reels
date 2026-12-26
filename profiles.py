"""Perfis de modelos e configuração de IA por modelo.

Cada modelo tem sua pasta em `perfis/<slug>/` com `perfil.json`, fotos anexadas
e áudios favoritos, além do `AIConfig` (opções marcáveis + textos livres + voice).
"""
from __future__ import annotations

import json
import re
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
PERFIS_DIR = RAIZ / "perfis"

ARCHETYPE_OPTIONS = [
    "Gótica", "Nerd / Gamer", "Fitness", "Patricinha", "Alternativa",
    "Luxo / Sugar", "Caseira / Natural", "Cosplay", "E-girl", "Milf / Madura",
]
TONE_OPTIONS = [
    "Provocante", "Misterioso", "Fofo / Meigo", "Humor ácido",
    "Direto / Confiante", "Storytelling", "Desabafo / Íntimo", "Curiosidade",
]
CTA_OPTIONS = [
    "Link na bio", "Comentar palavra-chave", "Chamar na DM",
    "Salvar o vídeo", "Seguir para parte 2", "Sem CTA explícito",
]
LENGTH_OPTIONS = [
    "Curta (impacto 1 linha)", "Média (2-3 linhas)", "Pergunta aberta",
]


def _slugify(name: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.strip().lower()).strip("-")
    return s or "modelo"


@dataclass
class AIConfig:
    archetypes: list[str] = field(default_factory=list)
    tones: list[str] = field(default_factory=list)
    cta_styles: list[str] = field(default_factory=list)
    caption_lengths: list[str] = field(default_factory=lambda: ["Curta (impacto 1 linha)"])
    persona_notes: str = ""
    target_audience: str = ""
    must_include: str = ""
    avoid_words: str = ""
    extra_instructions: str = ""
    # Seleção de modelos por finalidade/tarefa (vazio = herda padrão global/catálogo)
    fast_model: str = ""
    strong_model: str = ""
    vision_model: str = ""
    flow_model: str = ""


@dataclass
class ModelProfile:
    id: str
    name: str
    niche_style: str = ""
    notes: str = ""
    photos: list[str] = field(default_factory=list)
    audios: list[str] = field(default_factory=list)
    ai_config: AIConfig = field(default_factory=AIConfig)
    default_text_style: dict = field(default_factory=dict)
    sheet_photo: str = ""
    portrait_3x4: str = ""
    identity_prompt: str = ""

    @property
    def folder(self) -> Path:
        return PERFIS_DIR / self.id

    def get_ig_accounts_dir(self, base_dir: Path = PERFIS_DIR) -> Path:
        return base_dir / self.id / "ig_accounts"

    def get_account_session_dir(self, account_id: str, base_dir: Path = PERFIS_DIR) -> Path:
        safe_id = _slugify(account_id) or "principal"
        return self.get_ig_accounts_dir(base_dir=base_dir) / safe_id

    def get_flow_session_dir(self, base_dir: Path = PERFIS_DIR) -> Path:
        return base_dir / self.id / "flow_browser"

    def get_flow_failures_path(self, base_dir: Path = PERFIS_DIR) -> Path:
        return base_dir / self.id / "flow_falhas.json"


def list_profiles(base_dir: Path = PERFIS_DIR) -> list[ModelProfile]:
    if not base_dir.exists():
        return []
    out: list[ModelProfile] = []
    for p in sorted(base_dir.iterdir()):
        cfg = p / "perfil.json"
        if p.is_dir() and cfg.exists():
            try:
                out.append(load_profile(p.name, base_dir=base_dir))
            except Exception:
                continue
    return out


def create_profile(name: str, niche_style: str = "", base_dir: Path = PERFIS_DIR) -> ModelProfile:
    base_dir.mkdir(parents=True, exist_ok=True)
    slug = _slugify(name)
    cand = slug
    i = 2
    while (base_dir / cand).exists():
        cand = f"{slug}-{i}"
        i += 1
    prof = ModelProfile(id=cand, name=name.strip() or cand, niche_style=niche_style.strip())
    (base_dir / cand / "fotos").mkdir(parents=True, exist_ok=True)
    (base_dir / cand / "audios").mkdir(parents=True, exist_ok=True)
    save_profile(prof, base_dir=base_dir)
    return prof


def load_profile(profile_id: str, base_dir: Path = PERFIS_DIR) -> ModelProfile:
    cfg = base_dir / profile_id / "perfil.json"
    data = json.loads(cfg.read_text(encoding="utf-8"))
    ai_raw = data.get("ai_config") or {}
    ai = AIConfig(**{k: v for k, v in ai_raw.items() if k in AIConfig.__dataclass_fields__})
    return ModelProfile(
        id=data.get("id", profile_id),
        name=data.get("name", profile_id),
        niche_style=data.get("niche_style", ""),
        notes=data.get("notes", ""),
        photos=list(data.get("photos", [])),
        audios=list(data.get("audios", [])),
        ai_config=ai,
        default_text_style=dict(data.get("default_text_style", {})),
        sheet_photo=str(data.get("sheet_photo", "")),
        portrait_3x4=str(data.get("portrait_3x4", "")),
        identity_prompt=str(data.get("identity_prompt", "")),
    )


def save_profile(profile: ModelProfile, base_dir: Path = PERFIS_DIR) -> None:
    import os

    folder = base_dir / profile.id
    folder.mkdir(parents=True, exist_ok=True)
    data = asdict(profile)
    target = folder / "perfil.json"
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, target)


def set_identity_photo(
    profile: ModelProfile,
    src_path: str | Path,
    kind: str,
    base_dir: Path = PERFIS_DIR,
) -> str:
    """Copia a imagem folha (`sheet`) ou 3x4 (`3x4`) para `identidade/` do perfil e salva."""
    if kind not in ("sheet", "3x4"):
        raise ValueError(f"Tipo de foto de identidade inválido: {kind}")
    src = Path(src_path)
    if not src.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {src}")
    dest_dir = base_dir / profile.id / "identidade"
    dest_dir.mkdir(parents=True, exist_ok=True)
    prefix = "folha" if kind == "sheet" else "foto_3x4"
    dst = dest_dir / f"{prefix}{src.suffix.lower() or '.png'}"
    if dst.resolve() != src.resolve():
        shutil.copy2(src, dst)
    dst_s = str(dst)
    if kind == "sheet":
        profile.sheet_photo = dst_s
    else:
        profile.portrait_3x4 = dst_s
    save_profile(profile, base_dir=base_dir)
    return dst_s


def delete_profile(profile_id: str, base_dir: Path = PERFIS_DIR) -> None:
    folder = base_dir / profile_id
    if folder.exists():
        shutil.rmtree(folder)


def attach_files(profile: ModelProfile, paths: list[str], kind: str, base_dir: Path = PERFIS_DIR) -> list[str]:
    """Copia fotos ou áudios para a pasta do perfil e atualiza o perfil.json."""
    sub = "fotos" if kind == "photos" else "audios"
    dest_dir = base_dir / profile.id / sub
    dest_dir.mkdir(parents=True, exist_ok=True)
    target_list = profile.photos if kind == "photos" else profile.audios
    added: list[str] = []
    for src_str in paths:
        src = Path(src_str)
        if not src.exists():
            continue
        dst = dest_dir / src.name
        if dst.resolve() != src.resolve():
            shutil.copy2(src, dst)
        dst_s = str(dst)
        if dst_s not in target_list:
            target_list.append(dst_s)
            added.append(dst_s)
    save_profile(profile, base_dir=base_dir)
    return added


def accounts_file(profile_id: str, base_dir: Path = PERFIS_DIR) -> Path:
    return base_dir / profile_id / "accounts.json"


def ig_account_session_dir(profile_id: str, account_id: str, base_dir: Path = PERFIS_DIR) -> Path:
    safe_id = _slugify(account_id) or "principal"
    d = base_dir / profile_id / "ig_accounts" / safe_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def migrate_legacy_ig_browser(
    profile: ModelProfile,
    account_id: str = "principal",
    base_dir: Path = PERFIS_DIR,
) -> Path:
    """Migra `perfis/<modelo>/ig_browser/` legado para `ig_accounts/<account_id>/` sem perder sessão."""
    prof_dir = base_dir / profile.id
    legacy_dir = prof_dir / "ig_browser"
    target_dir = prof_dir / "ig_accounts" / (_slugify(account_id) or "principal")
    if legacy_dir.exists() and any(legacy_dir.iterdir()):
        if not target_dir.exists() or not any(target_dir.iterdir()):
            target_dir.parent.mkdir(parents=True, exist_ok=True)
            if target_dir.exists():
                shutil.rmtree(target_dir)
            shutil.move(str(legacy_dir), str(target_dir))
    target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir
