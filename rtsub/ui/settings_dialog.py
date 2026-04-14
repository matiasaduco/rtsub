from __future__ import annotations

from PyQt6.QtCore import QRegularExpression
from PyQt6.QtGui import QRegularExpressionValidator
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QSpinBox,
)

from ..config import Settings


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.setWindowTitle("rtsub — configuración")
        self.settings = settings

        form = QFormLayout(self)

        self.source_cb = QComboBox()
        self.source_cb.addItems(["loopback", "discord"])
        self.source_cb.setCurrentText(settings.source)
        form.addRow("Fuente", self.source_cb)

        self.model_cb = QComboBox()
        self.model_cb.addItems(["auto", "tiny", "base", "small", "medium", "large-v3"])
        self.model_cb.setCurrentText(settings.model)
        form.addRow("Modelo Whisper", self.model_cb)

        self.lang_edit = QLineEdit(settings.language or "")
        self.lang_edit.setPlaceholderText("auto (vacío) o ej: es, en, fr")
        form.addRow("Idioma", self.lang_edit)

        self.token_edit = QLineEdit(settings.discord_token)
        self.token_edit.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Discord token", self.token_edit)

        self.channel_edit = QLineEdit(str(settings.discord_channel_id or ""))
        self.channel_edit.setPlaceholderText("ej: 123456789012345678")
        self.channel_edit.setValidator(
            QRegularExpressionValidator(QRegularExpression(r"\d{0,20}"))
        )
        form.addRow("Discord channel ID", self.channel_edit)

        self.font_spin = QSpinBox()
        self.font_spin.setRange(12, 96)
        self.font_spin.setValue(settings.overlay_font_size)
        form.addRow("Tamaño de fuente", self.font_spin)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def apply_to(self, s: Settings) -> None:
        s.source = self.source_cb.currentText()  # type: ignore[assignment]
        s.model = self.model_cb.currentText()  # type: ignore[assignment]
        s.language = self.lang_edit.text().strip() or None
        s.discord_token = self.token_edit.text().strip()
        s.discord_channel_id = int(self.channel_edit.text() or 0)
        s.overlay_font_size = self.font_spin.value()
