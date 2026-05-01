"""Compact Qt dialog for editing :class:`Settings`."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QSpinBox,
    QVBoxLayout,
)

from .config import Settings
from .ui.theme import ACCENTS


class SettingsDialog(QDialog):

    settings_saved = pyqtSignal(Settings)

    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self.setWindowTitle("Windows Island — Settings")
        self.setModal(True)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.monitor = QComboBox()
        for i, screen in enumerate(QGuiApplication.screens()):
            geo = screen.geometry()
            self.monitor.addItem(f"{i}: {screen.name()} — {geo.width()}×{geo.height()}", i)
        self.monitor.setCurrentIndex(min(settings.monitor_index, max(0, self.monitor.count() - 1)))
        form.addRow("Monitor", self.monitor)

        self.top_offset = QSpinBox(); self.top_offset.setRange(0, 200)
        self.top_offset.setValue(settings.top_offset)
        form.addRow("Top offset (px)", self.top_offset)

        self.width_scale = QDoubleSpinBox(); self.width_scale.setRange(0.5, 2.0)
        self.width_scale.setSingleStep(0.05); self.width_scale.setValue(settings.width_scale)
        form.addRow("Width scale", self.width_scale)

        self.click_through = QCheckBox("Click through when idle")
        self.click_through.setChecked(settings.click_through_when_idle)
        form.addRow("", self.click_through)

        self.pin_alert = QCheckBox("Pin expanded on important alerts")
        self.pin_alert.setChecked(settings.pin_expanded_on_alert)
        form.addRow("", self.pin_alert)

        self.notif_timeout = QSpinBox(); self.notif_timeout.setRange(500, 30000)
        self.notif_timeout.setSingleStep(500)
        self.notif_timeout.setValue(settings.notification_timeout_ms)
        form.addRow("Alert timeout (ms)", self.notif_timeout)

        self.anim_speed = QDoubleSpinBox(); self.anim_speed.setRange(0.25, 3.0)
        self.anim_speed.setSingleStep(0.05); self.anim_speed.setValue(settings.animation_speed)
        form.addRow("Animation speed", self.anim_speed)

        self.reduced_motion = QCheckBox("Reduced motion")
        self.reduced_motion.setChecked(settings.reduced_motion)
        form.addRow("", self.reduced_motion)

        self.sound = QCheckBox("Sound enabled")
        self.sound.setChecked(settings.sound_enabled)
        form.addRow("", self.sound)

        self.accent = QComboBox()
        for name in ACCENTS:
            self.accent.addItem(name)
        idx = self.accent.findText(settings.accent)
        if idx >= 0:
            self.accent.setCurrentIndex(idx)
        form.addRow("Accent", self.accent)

        self.provider = QComboBox()
        for name in ("demo", "file", "stdin"):
            self.provider.addItem(name)
        idx = self.provider.findText(settings.provider)
        if idx >= 0:
            self.provider.setCurrentIndex(idx)
        form.addRow("Primary provider", self.provider)

        self.startup = QCheckBox("Launch on system startup")
        self.startup.setChecked(settings.launch_on_startup)
        form.addRow("", self.startup)

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _accept(self) -> None:
        s = self._settings
        s.monitor_index = int(self.monitor.currentData() or 0)
        s.top_offset = self.top_offset.value()
        s.width_scale = self.width_scale.value()
        s.click_through_when_idle = self.click_through.isChecked()
        s.pin_expanded_on_alert = self.pin_alert.isChecked()
        s.notification_timeout_ms = self.notif_timeout.value()
        s.animation_speed = self.anim_speed.value()
        s.reduced_motion = self.reduced_motion.isChecked()
        s.sound_enabled = self.sound.isChecked()
        s.accent = self.accent.currentText()
        s.provider = self.provider.currentText()
        s.launch_on_startup = self.startup.isChecked()
        try:
            s.save()
        except OSError:
            pass
        self.settings_saved.emit(s)
        self.accept()
