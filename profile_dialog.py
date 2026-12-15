"""Tela inicial de seleção/criação de perfil de modelo e aba Perfil da Modelo."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import profiles
import ui_common


class ProfileDialog(QDialog):
    """Diálogo inicial ao abrir o software: entrar em um perfil existente ou criar novo."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Editor de Reels — Perfis de Modelos")
        self.resize(520, 420)
        self.selected_profile: profiles.ModelProfile | None = None

        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        title = QLabel("Escolha o perfil da modelo")
        title.setStyleSheet("font-size: 16px; font-weight: 700;")
        lay.addWidget(title)

        self.list_w = QListWidget()
        self.list_w.itemDoubleClicked.connect(self._enter_selected)
        lay.addWidget(self.list_w, 1)

        row_btns = QHBoxLayout()
        btn_enter = QPushButton("Entrar no perfil")
        btn_enter.setObjectName("primary")
        btn_enter.clicked.connect(self._enter_selected)
        btn_skip = QPushButton("Continuar sem perfil")
        btn_skip.clicked.connect(self.reject)
        row_btns.addWidget(btn_enter)
        row_btns.addWidget(btn_skip)
        lay.addLayout(row_btns)

        box, blay = ui_common.card("Criar novo perfil")
        self.new_name = QLineEdit()
        self.new_name.setPlaceholderText("Nome da modelo (ex.: Bianca)")
        self.new_style = QLineEdit()
        self.new_style.setPlaceholderText("Estilo / nicho (ex.: gótica, nerd, humor ácido)")
        btn_create = QPushButton("+ Criar e entrar")
        btn_create.setObjectName("primary")
        btn_create.clicked.connect(self._create_and_enter)
        blay.addWidget(self.new_name)
        blay.addWidget(self.new_style)
        blay.addWidget(btn_create)
        lay.addWidget(box)

        self._reload()

    def _reload(self) -> None:
        self.list_w.clear()
        for prof in profiles.list_profiles():
            label = f"{prof.name}  —  {prof.niche_style}" if prof.niche_style else prof.name
            it = QListWidgetItem(label)
            it.setData(Qt.ItemDataRole.UserRole, prof.id)
            self.list_w.addItem(it)
        if self.list_w.count() > 0:
            self.list_w.setCurrentRow(0)

    def _enter_selected(self) -> None:
        it = self.list_w.currentItem()
        if not it:
            return
        self.selected_profile = profiles.load_profile(it.data(Qt.ItemDataRole.UserRole))
        self.accept()

    def _create_and_enter(self) -> None:
        name = self.new_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Nome obrigatório", "Digite o nome da modelo.")
            return
        self.selected_profile = profiles.create_profile(name, self.new_style.text().strip())
        self.accept()


class ProfilePage(QWidget):
    """Aba 👤 Perfil da Modelo para gerenciar informações, fotos e áudios anexados."""

    profile_updated = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.profile: profiles.ModelProfile | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(10)

        hdr = QHBoxLayout()
        self.lbl_title = QLabel("Perfil da Modelo")
        self.lbl_title.setStyleSheet("font-size: 16px; font-weight: 700;")
        hdr.addWidget(self.lbl_title, 1)
        btn_switch = QPushButton("Trocar / Criar perfil…")
        btn_switch.clicked.connect(self._switch_profile)
        hdr.addWidget(btn_switch)
        lay.addLayout(hdr)

        info_card, ic = ui_common.card("Informações da Modelo")
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Nome da modelo")
        self.style_edit = QLineEdit()
        self.style_edit.setPlaceholderText("Estilo / nicho (ex.: gótica, nerd, fitness)")
        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText("Observações gerais da modelo…")
        self.notes_edit.setMaximumHeight(70)
        btn_save = QPushButton("Salvar perfil")
        btn_save.setObjectName("primary")
        btn_save.clicked.connect(self._save)
        ic.addWidget(QLabel("Nome"))
        ic.addWidget(self.name_edit)
        ic.addWidget(QLabel("Estilo / Nicho"))
        ic.addWidget(self.style_edit)
        ic.addWidget(QLabel("Notas"))
        ic.addWidget(self.notes_edit)
        ic.addWidget(btn_save)
        lay.addWidget(info_card)

        lists_row = QHBoxLayout()

        p_card, pc = ui_common.card("Fotos anexadas da modelo")
        self.photos_list = QListWidget()
        p_btns = QHBoxLayout()
        btn_add_p = QPushButton("+ Anexar fotos")
        btn_add_p.clicked.connect(self._add_photos)
        btn_del_p = QPushButton("Remover")
        btn_del_p.clicked.connect(self._remove_photo)
        p_btns.addWidget(btn_add_p)
        p_btns.addWidget(btn_del_p)
        pc.addWidget(self.photos_list, 1)
        pc.addLayout(p_btns)
        lists_row.addWidget(p_card, 1)

        a_card, ac = ui_common.card("Áudios da modelo")
        self.audios_list = QListWidget()
        a_btns = QHBoxLayout()
        btn_add_a = QPushButton("+ Anexar áudios")
        btn_add_a.clicked.connect(self._add_audios)
        btn_del_a = QPushButton("Remover")
        btn_del_a.clicked.connect(self._remove_audio)
        a_btns.addWidget(btn_add_a)
        a_btns.addWidget(btn_del_a)
        ac.addWidget(self.audios_list, 1)
        ac.addLayout(a_btns)
        lists_row.addWidget(a_card, 1)

        lay.addLayout(lists_row, 1)

    def set_profile(self, prof: profiles.ModelProfile | None) -> None:
        self.profile = prof
        if prof is None:
            self.lbl_title.setText("Nenhum perfil selecionado")
            self.name_edit.clear()
            self.style_edit.clear()
            self.notes_edit.clear()
            self.photos_list.clear()
            self.audios_list.clear()
            return
        self.lbl_title.setText(f"Perfil: {prof.name}")
        self.name_edit.setText(prof.name)
        self.style_edit.setText(prof.niche_style)
        self.notes_edit.setPlainText(prof.notes)
        self.photos_list.clear()
        for p in prof.photos:
            self.photos_list.addItem(Path(p).name)
        self.audios_list.clear()
        for a in prof.audios:
            self.audios_list.addItem(Path(a).name)

    def _switch_profile(self) -> None:
        dlg = ProfileDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_profile:
            self.set_profile(dlg.selected_profile)
            self.profile_updated.emit(dlg.selected_profile)

    def _save(self) -> None:
        if not self.profile:
            return
        self.profile.name = self.name_edit.text().strip() or self.profile.name
        self.profile.niche_style = self.style_edit.text().strip()
        self.profile.notes = self.notes_edit.toPlainText().strip()
        profiles.save_profile(self.profile)
        self.set_profile(self.profile)
        self.profile_updated.emit(self.profile)

    def _add_photos(self) -> None:
        if not self.profile:
            return
        files, _ = QFileDialog.getOpenFileNames(self, "Anexar fotos", "", "Imagens (*.jpg *.jpeg *.png *.webp *.bmp)")
        if files:
            profiles.attach_files(self.profile, files, "photos")
            self.set_profile(self.profile)
            self.profile_updated.emit(self.profile)

    def _remove_photo(self) -> None:
        if not self.profile:
            return
        row = self.photos_list.currentRow()
        if 0 <= row < len(self.profile.photos):
            self.profile.photos.pop(row)
            profiles.save_profile(self.profile)
            self.set_profile(self.profile)
            self.profile_updated.emit(self.profile)

    def _add_audios(self) -> None:
        if not self.profile:
            return
        files, _ = QFileDialog.getOpenFileNames(self, "Anexar áudios", "", "Áudios (*.mp3 *.wav *.m4a *.aac *.ogg *.flac)")
        if files:
            profiles.attach_files(self.profile, files, "audios")
            self.set_profile(self.profile)
            self.profile_updated.emit(self.profile)

    def _remove_audio(self) -> None:
        if not self.profile:
            return
        row = self.audios_list.currentRow()
        if 0 <= row < len(self.profile.audios):
            self.profile.audios.pop(row)
            profiles.save_profile(self.profile)
            self.set_profile(self.profile)
            self.profile_updated.emit(self.profile)
