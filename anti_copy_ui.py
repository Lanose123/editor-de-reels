"""Componente PySide6 reutilizável para o botão 🛡 Anti-Cópia em todas as ferramentas.

Mantém configuração compartilhada e sincronizada entre:
- Trocar Foto (`app.py`)
- Criar em Lote (`batch_ui.py`)
- Separador de Cena (`scene_splitter_ui.py`)
- Trocar Vídeo (`swap_video_ui.py`)

Também oferece execução avulsa em lote sobre vídeos `.mp4` já prontos via diálogo `⚙`.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThreadPool, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

import anti_copy
import ui_common

RAIZ = Path(__file__).resolve().parent
CONFIG_FILE = RAIZ / "anti_copy_config.json"


class _AntiCopyStore(QObject):
    changed = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self._cfg = self._load()

    def _load(self) -> anti_copy.AntiCopyConfig:
        if not CONFIG_FILE.exists():
            return anti_copy.AntiCopyConfig(enabled=False)
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return anti_copy.AntiCopyConfig.from_dict(data)
        except Exception:
            pass
        return anti_copy.AntiCopyConfig(enabled=False)

    def _save(self) -> None:
        try:
            tmp = CONFIG_FILE.with_suffix(".json.tmp")
            tmp.write_text(
                json.dumps(self._cfg.to_dict(), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            os.replace(tmp, CONFIG_FILE)
        except OSError:
            pass

    def get(self) -> anti_copy.AntiCopyConfig:
        return anti_copy.AntiCopyConfig.from_dict(self._cfg.to_dict())

    def update(self, cfg: anti_copy.AntiCopyConfig) -> None:
        self._cfg = anti_copy.AntiCopyConfig.from_dict(cfg.to_dict())
        self._save()
        self.changed.emit(self.get())

    def set_live_preview(self, cfg: anti_copy.AntiCopyConfig) -> None:
        """Atualiza em memória e notifica previews em tempo real sem gravar em disco a cada arraste."""
        self._cfg = anti_copy.AntiCopyConfig.from_dict(cfg.to_dict())
        self.changed.emit(self.get())

    def set_enabled(self, enabled: bool) -> None:
        self._cfg.enabled = bool(enabled)
        self._save()
        self.changed.emit(self.get())


_STORE: _AntiCopyStore | None = None


def get_store() -> _AntiCopyStore:
    global _STORE
    if _STORE is None:
        _STORE = _AntiCopyStore()
    return _STORE


class AntiCopyDialog(QDialog):
    """Diálogo de configuração detalhada do Anti-Cópia com prévia ao vivo + execução avulsa em vídeos prontos."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("🛡 Modo Anti-Cópia (Uniquify)")
        self.setMinimumWidth(440)
        self.setStyleSheet(
            "QDialog { background: #0B0E14; color: #E2E8F0; }"
            "QLabel { color: #CBD5E1; }"
            "QCheckBox { color: #E2E8F0; spacing: 8px; padding: 3px 0; }"
        )
        self.pool = QThreadPool.globalInstance()
        self._active_workers: list[ui_common.Worker] = []
        self._cancelled = False
        self._loading = False
        self._saved = False
        self._initial_cfg = get_store().get()
        self._build_ui()
        self._load_from_store()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)

        hdr = QLabel("Proteção Anti-Cópia (alterações refletem na prévia em tempo real):")
        hdr.setStyleSheet("font-weight: 700; font-size: 10pt; color: #F8FAFC;")
        hdr.setWordWrap(True)
        lay.addWidget(hdr)

        self.cb_enabled = QCheckBox("Ativar Anti-Cópia automaticamente ao exportar")
        self.cb_enabled.setStyleSheet("font-weight: 700; color: #34D399;")
        self.cb_enabled.toggled.connect(self._emit_live)
        lay.addWidget(self.cb_enabled)

        self.cb_hsl = QCheckBox("Alterar HSL aleatoriamente (matiz, saturação, brilho e contraste)")
        self.cb_mirror = QCheckBox("Espelhar vídeo horizontalmente (pula automático se houver texto na tela)")
        self.cb_crop_noise = QCheckBox("Crop leve (5–10%) + ruído temporal sutil")
        self.cb_cuts = QCheckBox("Micro-cortes em silêncios reais (≥0.30s, recuo 0.10s + fade 25ms)")
        self.cb_pitch = QCheckBox("Variação sutil de pitch no áudio (1.03–1.07x com atempo)")
        self.cb_overlay = QCheckBox("Sobreposição translúcida regerada por render (piso ≥18%)")
        self.cb_gate = QCheckBox("Validar KPI Anti-Cópia (pHash ≥14 / áudio <0.85, até 3 tentativas)")
        self.cb_meta = QCheckBox("Limpar metadados (FFmpeg + header MP4 + ExifTool)")

        for cb in (
            self.cb_hsl,
            self.cb_mirror,
            self.cb_crop_noise,
            self.cb_cuts,
            self.cb_pitch,
            self.cb_overlay,
            self.cb_gate,
            self.cb_meta,
        ):
            cb.toggled.connect(self._emit_live)
            lay.addWidget(cb)

        ov_row = QHBoxLayout()
        ov_row.addWidget(QLabel("Texto da marca leve (opcional):"))
        self.overlay_edit = QLineEdit()
        self.overlay_edit.setPlaceholderText("Ex.: @modelo (vazio = vinheta/marca geométrica sutil)")
        self.overlay_edit.textChanged.connect(self._emit_live)
        ov_row.addWidget(self.overlay_edit, 1)
        lay.addLayout(ov_row)

        op_row = QHBoxLayout()
        op_row.addWidget(QLabel("Opacidade da marca:"))
        self.op_slider = QSlider(Qt.Orientation.Horizontal)
        self.op_slider.setRange(18, 34)
        self.op_slider.setValue(18)
        self.op_lbl = QLabel("18%")
        self.op_lbl.setFixedWidth(38)
        self.op_slider.valueChanged.connect(self._on_op_changed)
        op_row.addWidget(self.op_slider, 1)
        op_row.addWidget(self.op_lbl)
        lay.addLayout(op_row)

        # Ação direta para processar vídeos já exportados
        sep = QLabel("Ou aplique o Anti-Cópia diretamente em vídeos prontos (.mp4):")
        sep.setStyleSheet("color: #94A3B8; font-size: 8.6pt; padding-top: 6px;")
        lay.addWidget(sep)

        run_row = QHBoxLayout()
        self.btn_run_now = QPushButton("⚡ Aplicar em vídeos prontos agora…")
        self.btn_run_now.clicked.connect(self._run_standalone_batch)
        self.btn_cancel_now = QPushButton("Cancelar")
        self.btn_cancel_now.setEnabled(False)
        self.btn_cancel_now.clicked.connect(self._cancel_standalone)
        run_row.addWidget(self.btn_run_now, 1)
        run_row.addWidget(self.btn_cancel_now)
        lay.addLayout(run_row)

        self.prog = QProgressBar()
        self.prog.setVisible(False)
        lay.addWidget(self.prog)

        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet("color: #93C5FD; font-size: 8.5pt;")
        self.status_lbl.setWordWrap(True)
        lay.addWidget(self.status_lbl)

        btns = QHBoxLayout()
        btns.addStretch(1)
        b_close = QPushButton("Fechar")
        b_close.clicked.connect(self.reject)
        b_save = QPushButton("Salvar")
        b_save.setObjectName("primary")
        b_save.clicked.connect(self._save_and_close)
        btns.addWidget(b_close)
        btns.addWidget(b_save)
        lay.addLayout(btns)

    def _on_op_changed(self, v: int) -> None:
        self.op_lbl.setText(f"{v}%")
        self._emit_live()

    def _emit_live(self, *_args) -> None:
        if self._loading:
            return
        get_store().set_live_preview(self._collect_cfg())

    def _load_from_store(self) -> None:
        self._loading = True
        try:
            cfg = get_store().get()
            self.cb_enabled.setChecked(cfg.enabled)
            self.cb_hsl.setChecked(cfg.hsl_shift)
            self.cb_mirror.setChecked(cfg.mirror_base)
            self.cb_crop_noise.setChecked(cfg.crop_zoom or cfg.temporal_noise)
            self.cb_cuts.setChecked(cfg.micro_cuts_silences)
            self.cb_pitch.setChecked(cfg.audio_pitch_shift)
            self.cb_overlay.setChecked(cfg.light_overlay)
            self.cb_gate.setChecked(cfg.enable_kpi_gate)
            self.cb_meta.setChecked(cfg.clean_metadata)
            self.overlay_edit.setText(cfg.overlay_text)
            pct = max(18, min(34, int(round(cfg.overlay_opacity * 100))))
            self.op_slider.setValue(pct)
            self.op_lbl.setText(f"{pct}%")
        finally:
            self._loading = False

    def _collect_cfg(self, force_enabled: bool | None = None) -> anti_copy.AntiCopyConfig:
        base = self._initial_cfg
        crop_noise = self.cb_crop_noise.isChecked()
        return anti_copy.AntiCopyConfig(
            enabled=self.cb_enabled.isChecked() if force_enabled is None else force_enabled,
            hsl_shift=self.cb_hsl.isChecked(),
            mirror_base=self.cb_mirror.isChecked(),
            flip_mode="conditional_global",
            random_unmirror_flips=False,
            has_sensitive_text=base.has_sensitive_text,
            micro_cuts_silences=self.cb_cuts.isChecked(),
            silence_min_duration=base.silence_min_duration,
            speech_pad_s=base.speech_pad_s,
            audio_pitch_shift=self.cb_pitch.isChecked(),
            audio_fade_ms=base.audio_fade_ms,
            crop_zoom=crop_noise,
            temporal_noise=crop_noise,
            light_overlay=self.cb_overlay.isChecked(),
            overlay_text=self.overlay_edit.text().strip(),
            overlay_opacity=round(self.op_slider.value() / 100.0, 2),
            clean_metadata=self.cb_meta.isChecked(),
            enable_kpi_gate=self.cb_gate.isChecked(),
            min_phash_distance=base.min_phash_distance,
            max_audio_corr=base.max_audio_corr,
            max_gate_attempts=base.max_gate_attempts,
        )

    def _save_and_close(self) -> None:
        self._saved = True
        get_store().update(self._collect_cfg())
        self.accept()

    def reject(self) -> None:
        if not self._saved:
            get_store().set_live_preview(self._initial_cfg)
        super().reject()

    def _cancel_standalone(self) -> None:
        self._cancelled = True
        self.status_lbl.setText("Cancelando…")

    def _run_standalone_batch(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Selecionar vídeos para Anti-Cópia",
            str(RAIZ / "edicoes"),
            "Vídeos (*.mp4 *.mov *.m4v *.mkv *.webm)",
        )
        if not files:
            return
        out_dir = QFileDialog.getExistingDirectory(
            self,
            "Pasta de saída dos vídeos Anti-Cópia",
            str(Path(files[0]).parent),
        )
        if not out_dir:
            return

        cfg = self._collect_cfg(force_enabled=True)
        get_store().update(self._collect_cfg())
        self._cancelled = False
        self.btn_run_now.setEnabled(False)
        self.btn_cancel_now.setEnabled(True)
        self.prog.setVisible(True)
        self.prog.setRange(0, len(files))
        self.prog.setValue(0)
        self.status_lbl.setText(f"Processando 0/{len(files)}…")

        w: ui_common.Worker | None = None

        def _work() -> tuple[int, int]:
            ok = 0
            failed = 0
            for idx, fp in enumerate(files, 1):
                if self._cancelled:
                    break
                src = Path(fp)
                dst = Path(out_dir) / f"{src.stem}_anticopia.mp4"
                try:
                    anti_copy.apply_anti_copy(
                        src,
                        dst,
                        cfg=cfg,
                        cancel_cb=lambda: self._cancelled,
                    )
                    ok += 1
                except Exception:
                    failed += 1
                if w is not None:
                    w.signals.progress.emit(float(idx))
            return ok, failed

        w = ui_common.Worker(_work)
        self._active_workers.append(w)

        def _cleanup() -> None:
            if w in self._active_workers:
                self._active_workers.remove(w)
            self.btn_run_now.setEnabled(True)
            self.btn_cancel_now.setEnabled(False)

        def _prog(val: float) -> None:
            done = int(val)
            self.prog.setValue(done)
            self.status_lbl.setText(f"Processando {done}/{len(files)}…")

        def _done(res: tuple[int, int]) -> None:
            _cleanup()
            ok, failed = res
            self.status_lbl.setText(f"✓ Concluído: {ok} vídeo(s) protegidos, {failed} falha(s) em {out_dir}")

        def _fail(err: str) -> None:
            _cleanup()
            self.status_lbl.setText(f"✗ Erro: {err}")
            QMessageBox.warning(self, "Anti-Cópia", err)

        w.signals.progress.connect(_prog)
        w.signals.done.connect(_done)
        w.signals.failed.connect(_fail)
        self.pool.start(w)


class AntiCopyControl(QWidget):
    """Botão compacto `🛡 Anti-Cópia` + `⚙` pronto para encaixar em qualquer ferramenta."""

    def __init__(self, parent: QWidget | None = None, *, compact: bool = False) -> None:
        super().__init__(parent)
        self._syncing = False
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        self.btn_toggle = QPushButton()
        self.btn_toggle.setCheckable(True)
        self.btn_toggle.setMinimumHeight(32 if compact else 34)
        self.btn_toggle.setToolTip(
            "Modo Anti-Cópia (Uniquify) — aplicado em passe único ao exportar:\n"
            "• HSL + crop leve (5–10%) + ruído temporal sutil\n"
            "• Flip horizontal global condicional (pula se houver texto na tela)\n"
            "• Pitch sutil (atempo) + micro-cortes em silêncios reais com fade 25ms\n"
            "• Sobreposição translúcida regerada por render (≥18%)\n"
            "• Gate de KPI (pHash ≥14 / áudio <0.85) + limpeza completa de metadados"
        )
        self.btn_toggle.toggled.connect(self._on_toggled)

        self.btn_cfg = QPushButton("⚙")
        self.btn_cfg.setFixedWidth(32)
        self.btn_cfg.setMinimumHeight(32 if compact else 34)
        self.btn_cfg.setToolTip("Configurar Anti-Cópia ou aplicar diretamente em vídeos prontos")
        self.btn_cfg.clicked.connect(self._open_dialog)

        lay.addWidget(self.btn_toggle, 1)
        lay.addWidget(self.btn_cfg)

        get_store().changed.connect(self._sync_from_store)
        self._sync_from_store()

    def _sync_from_store(self, cfg=None) -> None:
        self._syncing = True
        try:
            cfg = cfg if cfg is not None else get_store().get()
            self.btn_toggle.setChecked(cfg.enabled)
            if cfg.enabled:
                self.btn_toggle.setText("🛡 Anti-Cópia: ON")
                self.btn_toggle.setStyleSheet(
                    "QPushButton { background: #065F46; color: #ECFDF5; "
                    "border: 1px solid #10B981; border-radius: 6px; font-weight: 700; padding: 4px 10px; }"
                    "QPushButton:hover { background: #047857; }"
                )
            else:
                self.btn_toggle.setText("🛡 Anti-Cópia: OFF")
                self.btn_toggle.setStyleSheet(
                    "QPushButton { background: #1E2433; color: #CBD5E1; "
                    "border: 1px solid #334155; border-radius: 6px; font-weight: 600; padding: 4px 10px; }"
                    "QPushButton:hover { background: #262E40; }"
                )
        finally:
            self._syncing = False

    def _on_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        get_store().set_enabled(checked)

    def _open_dialog(self) -> None:
        dlg = AntiCopyDialog(self)
        dlg.exec()

    def get_config(self) -> anti_copy.AntiCopyConfig:
        return get_store().get()
