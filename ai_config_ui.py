"""Aba ⚙ Config AI: catálogo unificado de modelos, seleção por tarefa, pré-flight e persona por modelo."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import gemini_helper
import model_catalog
import profiles
import ui_common


class _ExecBridge(QObject):
    execution_updated = Signal(object)


class AIConfigPage(QWidget):
    """Painel de configuração da IA com catálogo unificado por finalidade, pré-flight e badge de fallback."""

    config_saved = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.profile: profiles.ModelProfile | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setSpacing(12)

        # 1) Conexão Gemini API + Pré-flight + Indicador do modelo efetivo
        api_card, ac = ui_common.card("Conexão Gemini API & Pré-flight")
        api_row = QHBoxLayout()
        self.api_key_edit = QLineEdit()
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_edit.setPlaceholderText("Cole sua GEMINI_API_KEY aqui")
        self.api_key_edit.setText(gemini_helper.get_api_key())
        btn_save_key = QPushButton("Salvar chave")
        btn_save_key.clicked.connect(self._save_key)
        btn_preflight = QPushButton("Pré-flight")
        btn_preflight.setToolTip("Valida chave, endpoint HTTPS e disponibilidade do modelo sem gastar tokens")
        btn_preflight.clicked.connect(self._run_preflight)
        btn_test = QPushButton("Testar")
        btn_test.setToolTip("Executa pré-flight + ping real e mostra qual modelo respondeu")
        btn_test.clicked.connect(self._test_api)
        api_row.addWidget(self.api_key_edit, 1)
        api_row.addWidget(btn_save_key)
        api_row.addWidget(btn_preflight)
        api_row.addWidget(btn_test)
        ac.addLayout(api_row)

        self.model_combo = QComboBox()
        for spec in model_catalog.list_models(purpose=model_catalog.PURPOSE_COPY_REWRITE, provider="google_gemini"):
            self.model_combo.addItem(spec.display_label(), spec.id)
        cur_m = gemini_helper.get_model()
        idx_m = self.model_combo.findData(cur_m)
        if idx_m >= 0:
            self.model_combo.setCurrentIndex(idx_m)
        self.model_combo.currentIndexChanged.connect(
            lambda: gemini_helper.set_model(str(self.model_combo.currentData() or ""))
        )
        ac.addWidget(QLabel("Modelo Padrão Global (fallback quando o perfil não define override)"))
        ac.addWidget(self.model_combo)

        self.effective_model_lbl = QLabel("Última execução IA: nenhuma chamada registrada nesta sessão.")
        self.effective_model_lbl.setStyleSheet(
            "background: #12161F; border: 1px solid #2A2F3D; border-radius: 6px; "
            "color: #94A3B8; font-size: 8.8pt; padding: 6px 10px;"
        )
        self.effective_model_lbl.setWordWrap(True)
        ac.addWidget(self.effective_model_lbl)
        lay.addWidget(api_card)

        # 2) Seleção de Modelos por Tarefa (persistida por perfil)
        cat_card, cc = ui_common.card("Catálogo Unificado — Seleção por Tarefa (Perfil Ativo)")
        grid_m = QGridLayout()
        grid_m.setSpacing(8)

        self.fast_model_combo = QComboBox()
        self.fast_model_combo.addItem("Herdar padrão rápido global", "")
        for spec in model_catalog.list_models(purpose=model_catalog.PURPOSE_COPY_REWRITE, provider="google_gemini"):
            self.fast_model_combo.addItem(spec.display_label(), spec.id)

        self.strong_model_combo = QComboBox()
        self.strong_model_combo.addItem("Herdar padrão forte global", "")
        for spec in model_catalog.list_models(purpose=model_catalog.PURPOSE_COPY_REWRITE, provider="google_gemini"):
            self.strong_model_combo.addItem(spec.display_label(), spec.id)

        self.vision_model_combo = QComboBox()
        self.vision_model_combo.addItem("Herdar padrão Visão/OCR", "")
        for spec in model_catalog.list_models(purpose=model_catalog.PURPOSE_VISION_OCR):
            self.vision_model_combo.addItem(spec.display_label(), spec.id)

        self.flow_model_combo = QComboBox()
        self.flow_model_combo.addItem("Herdar padrão Flow (Nano Banana 3)", "")
        for spec in model_catalog.list_models(purpose=model_catalog.PURPOSE_IMAGE_FLOW):
            self.flow_model_combo.addItem(spec.display_label(), spec.id)

        grid_m.addWidget(QLabel("Lote Rápido (geração em massa):"), 0, 0)
        grid_m.addWidget(self.fast_model_combo, 0, 1)
        grid_m.addWidget(QLabel("Revisão / Gancho Forte:"), 1, 0)
        grid_m.addWidget(self.strong_model_combo, 1, 1)
        grid_m.addWidget(QLabel("Visão / OCR:"), 2, 0)
        grid_m.addWidget(self.vision_model_combo, 2, 1)
        grid_m.addWidget(QLabel("Imagem / Google Flow:"), 3, 0)
        grid_m.addWidget(self.flow_model_combo, 3, 1)
        grid_m.setColumnStretch(1, 1)
        cc.addLayout(grid_m)
        lay.addWidget(cat_card)

        self.lbl_model = QLabel("Configuração da IA da Modelo: (nenhum perfil)")
        self.lbl_model.setStyleSheet("font-size: 15px; font-weight: 700;")
        lay.addWidget(self.lbl_model)

        self._checks: dict[str, dict[str, QCheckBox]] = {}
        groups = [
            ("archetypes", "Arquétipo / Estilo da Modelo", profiles.ARCHETYPE_OPTIONS),
            ("tones", "Tom de Voz", profiles.TONE_OPTIONS),
            ("cta_styles", "Estratégia de CTA / Conversão", profiles.CTA_OPTIONS),
            ("caption_lengths", "Formato da Legenda", profiles.LENGTH_OPTIONS),
        ]
        for key, title, opts in groups:
            c, cl = ui_common.card(title)
            grid = QGridLayout()
            self._checks[key] = {}
            for idx, opt in enumerate(opts):
                cb = QCheckBox(opt)
                self._checks[key][opt] = cb
                grid.addWidget(cb, idx // 3, idx % 3)
            cl.addLayout(grid)
            lay.addWidget(c)

        txt_card, tc = ui_common.card("Diretrizes Livres da Modelo (Voice & Persona)")
        self.persona_edit = QTextEdit()
        self.persona_edit.setPlaceholderText("Como ela fala, gírias, personalidade…")
        self.persona_edit.setMaximumHeight(65)
        self.audience_edit = QLineEdit()
        self.audience_edit.setPlaceholderText("Público-alvo (ex.: homens 20-35 que curtem estética dark)")
        self.must_edit = QLineEdit()
        self.must_edit.setPlaceholderText("Palavras / gatilhos obrigatórios")
        self.avoid_edit = QLineEdit()
        self.avoid_edit.setPlaceholderText("Palavras ou abordagens a EVITAR")
        self.extra_edit = QTextEdit()
        self.extra_edit.setPlaceholderText("Instruções extras para Instagram / TikTok / Kwai…")
        self.extra_edit.setMaximumHeight(65)

        tc.addWidget(QLabel("Persona / Voz"))
        tc.addWidget(self.persona_edit)
        tc.addWidget(QLabel("Público-alvo"))
        tc.addWidget(self.audience_edit)
        tc.addWidget(QLabel("Incluir / Gatilhos"))
        tc.addWidget(self.must_edit)
        tc.addWidget(QLabel("Evitar"))
        tc.addWidget(self.avoid_edit)
        tc.addWidget(QLabel("Instruções extras"))
        tc.addWidget(self.extra_edit)
        lay.addWidget(txt_card)

        btn_save = QPushButton("Salvar configuração da IA da modelo")
        btn_save.setObjectName("primary")
        btn_save.clicked.connect(self._save_profile_ai)
        lay.addWidget(btn_save)
        lay.addStretch(1)

        scroll.setWidget(body)
        outer.addWidget(scroll)

        # Assinatura em tempo real do modelo que efetivamente respondeu (inclusive fallback)
        self._exec_bridge = _ExecBridge(self)
        self._exec_bridge.execution_updated.connect(self._on_execution_result)
        self._exec_cb = lambda res: self._exec_bridge.execution_updated.emit(res)
        gemini_helper.subscribe_execution(self._exec_cb)
        last = gemini_helper.get_last_execution()
        if last is not None:
            self._on_execution_result(last)

    def _set_combo_value(self, combo: QComboBox, value: str) -> None:
        idx = combo.findData((value or "").strip())
        combo.setCurrentIndex(idx if idx >= 0 else 0)

    def _on_execution_result(self, res: model_catalog.ModelExecutionResult) -> None:
        self.effective_model_lbl.setText(res.badge_text())
        if res.error:
            bg, bd, fg = "#2A1215", "#EF4444", "#FCA5A5"
        elif res.used_fallback:
            bg, bd, fg = "#2B210B", "#F59E0B", "#FDE68A"
        else:
            bg, bd, fg = "#0B291F", "#10B981", "#A7F3D0"
        self.effective_model_lbl.setStyleSheet(
            f"background: {bg}; border: 1px solid {bd}; border-radius: 6px; "
            f"color: {fg}; font-size: 8.8pt; font-weight: 600; padding: 6px 10px;"
        )

    def set_profile(self, prof: profiles.ModelProfile | None) -> None:
        self.profile = prof
        if prof is None:
            self.lbl_model.setText("Configuração da IA da Modelo: (nenhum perfil)")
            for cmb in (self.fast_model_combo, self.strong_model_combo, self.vision_model_combo, self.flow_model_combo):
                cmb.setCurrentIndex(0)
            return
        self.lbl_model.setText(f"Configuração da IA: {prof.name}")
        ai = prof.ai_config
        mapping = {
            "archetypes": ai.archetypes,
            "tones": ai.tones,
            "cta_styles": ai.cta_styles,
            "caption_lengths": ai.caption_lengths,
        }
        for key, selected in mapping.items():
            for opt, cb in self._checks[key].items():
                cb.setChecked(opt in selected)
        self.persona_edit.setPlainText(ai.persona_notes)
        self.audience_edit.setText(ai.target_audience)
        self.must_edit.setText(ai.must_include)
        self.avoid_edit.setText(ai.avoid_words)
        self.extra_edit.setPlainText(ai.extra_instructions)
        self._set_combo_value(self.fast_model_combo, ai.fast_model)
        self._set_combo_value(self.strong_model_combo, ai.strong_model)
        self._set_combo_value(self.vision_model_combo, ai.vision_model)
        self._set_combo_value(self.flow_model_combo, ai.flow_model)

    def _save_key(self) -> None:
        gemini_helper.set_api_key(self.api_key_edit.text())
        QMessageBox.information(self, "Gemini", "Chave salva localmente.")

    def _run_preflight(self) -> None:
        pf = gemini_helper.preflight_check(
            api_key=self.api_key_edit.text().strip(),
            model_id=str(self.model_combo.currentData() or ""),
            profile=self.profile,
        )
        if pf.ok:
            if pf.fallback_available:
                self.effective_model_lbl.setText(f"⚠ {pf.message}")
                self.effective_model_lbl.setStyleSheet(
                    "background: #2B210B; border: 1px solid #F59E0B; border-radius: 6px; "
                    "color: #FDE68A; font-size: 8.8pt; font-weight: 600; padding: 6px 10px;"
                )
            else:
                self.effective_model_lbl.setText(f"✓ {pf.message}")
                self.effective_model_lbl.setStyleSheet(
                    "background: #0B291F; border: 1px solid #10B981; border-radius: 6px; "
                    "color: #A7F3D0; font-size: 8.8pt; font-weight: 600; padding: 6px 10px;"
                )
            QMessageBox.information(self, "Pré-flight OK", pf.message)
        else:
            self.effective_model_lbl.setText(f"✗ {pf.message}")
            self.effective_model_lbl.setStyleSheet(
                "background: #2A1215; border: 1px solid #EF4444; border-radius: 6px; "
                "color: #FCA5A5; font-size: 8.8pt; font-weight: 600; padding: 6px 10px;"
            )
            QMessageBox.warning(self, "Pré-flight falhou", pf.message)

    def _test_api(self) -> None:
        try:
            res = gemini_helper.test_connection(
                self.api_key_edit.text().strip(),
                model_id=str(self.model_combo.currentData() or ""),
                profile=self.profile,
                run_preflight=True,
            )
            QMessageBox.information(self, "Gemini OK", f"Conexão funcionando!\n{res}")
        except Exception as e:
            QMessageBox.warning(self, "Erro Gemini", str(e))

    def _save_profile_ai(self) -> None:
        if not self.profile:
            QMessageBox.warning(self, "Sem perfil", "Selecione ou crie um perfil de modelo primeiro.")
            return
        ai = self.profile.ai_config
        ai.archetypes = [o for o, cb in self._checks["archetypes"].items() if cb.isChecked()]
        ai.tones = [o for o, cb in self._checks["tones"].items() if cb.isChecked()]
        ai.cta_styles = [o for o, cb in self._checks["cta_styles"].items() if cb.isChecked()]
        ai.caption_lengths = [o for o, cb in self._checks["caption_lengths"].items() if cb.isChecked()]
        ai.persona_notes = self.persona_edit.toPlainText().strip()
        ai.target_audience = self.audience_edit.text().strip()
        ai.must_include = self.must_edit.text().strip()
        ai.avoid_words = self.avoid_edit.text().strip()
        ai.extra_instructions = self.extra_edit.toPlainText().strip()
        ai.fast_model = str(self.fast_model_combo.currentData() or "")
        ai.strong_model = str(self.strong_model_combo.currentData() or "")
        ai.vision_model = str(self.vision_model_combo.currentData() or "")
        ai.flow_model = str(self.flow_model_combo.currentData() or "")
        profiles.save_profile(self.profile)
        self.config_saved.emit(self.profile)
        QMessageBox.information(self, "Salvo", f"Configuração de IA salva para {self.profile.name}.")

    def closeEvent(self, event) -> None:
        gemini_helper.unsubscribe_execution(self._exec_cb)
        super().closeEvent(event)
