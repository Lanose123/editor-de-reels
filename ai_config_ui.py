"""Aba ⚙ Config AI: configuração de IA por modelo (opções marcáveis + textos livres + Gemini API Key)."""
from __future__ import annotations

from PySide6.QtCore import Signal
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
import profiles
import ui_common


class AIConfigPage(QWidget):
    """Painel de configuração da IA adaptado para cada perfil de modelo."""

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

        # Chave Gemini
        api_card, ac = ui_common.card("Conexão Gemini API")
        api_row = QHBoxLayout()
        self.api_key_edit = QLineEdit()
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_edit.setPlaceholderText("Cole sua GEMINI_API_KEY aqui")
        self.api_key_edit.setText(gemini_helper.get_api_key())
        btn_test = QPushButton("Testar")
        btn_test.clicked.connect(self._test_api)
        btn_save_key = QPushButton("Salvar chave")
        btn_save_key.clicked.connect(self._save_key)
        api_row.addWidget(self.api_key_edit, 1)
        api_row.addWidget(btn_save_key)
        api_row.addWidget(btn_test)
        ac.addLayout(api_row)

        self.model_combo = QComboBox()
        for label, mid in gemini_helper.AVAILABLE_MODELS:
            self.model_combo.addItem(label, mid)
        cur_m = gemini_helper.get_model()
        idx_m = self.model_combo.findData(cur_m)
        if idx_m >= 0:
            self.model_combo.setCurrentIndex(idx_m)
        self.model_combo.currentIndexChanged.connect(
            lambda: gemini_helper.set_model(self.model_combo.currentData())
        )
        ac.addWidget(QLabel("Modelo Gemini"))
        ac.addWidget(self.model_combo)
        lay.addWidget(api_card)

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

    def set_profile(self, prof: profiles.ModelProfile | None) -> None:
        self.profile = prof
        if prof is None:
            self.lbl_model.setText("Configuração da IA da Modelo: (nenhum perfil)")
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

    def _save_key(self) -> None:
        gemini_helper.set_api_key(self.api_key_edit.text())
        QMessageBox.information(self, "Gemini", "Chave salva localmente.")

    def _test_api(self) -> None:
        try:
            res = gemini_helper.test_connection(self.api_key_edit.text().strip())
            QMessageBox.information(self, "Gemini OK", f"Conexão funcionando! Resposta: {res}")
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
        profiles.save_profile(self.profile)
        self.config_saved.emit(self.profile)
        QMessageBox.information(self, "Salvo", f"Configuração de IA salva para {self.profile.name}.")
