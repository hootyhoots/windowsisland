"""System tray icon and menu.

Built on QSystemTrayIcon. Falls back to None if the platform doesn't
support a tray (e.g. some bare desktop sessions).
"""

from __future__ import annotations

from typing import Callable

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QAction, QIcon, QPixmap
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon


def _make_icon() -> QIcon:
    # 32×32 charcoal pill on transparent background — a tiny "logo".
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QColor, QPainter
    pm = QPixmap(32, 32)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(20, 20, 22, 240))
    p.drawRoundedRect(2, 10, 28, 12, 6, 6)
    p.setBrush(QColor(64, 200, 220, 240))
    p.drawEllipse(6, 14, 4, 4)
    p.end()
    return QIcon(pm)


class TrayIcon(QObject):

    toggle_visible = pyqtSignal()
    open_settings = pyqtSignal()
    pause_notifications_toggled = pyqtSignal(bool)
    mute_toggled = pyqtSignal(bool)
    quit_requested = pyqtSignal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._available = QSystemTrayIcon.isSystemTrayAvailable()
        self._tray: QSystemTrayIcon | None = None
        if not self._available:
            return

        self._tray = QSystemTrayIcon(_make_icon(), self)
        self._tray.setToolTip("Windows Island — Claude Code companion")

        menu = QMenu()

        self.act_toggle = QAction("Show / hide island", menu)
        self.act_toggle.triggered.connect(self.toggle_visible)
        menu.addAction(self.act_toggle)

        self.act_settings = QAction("Settings…", menu)
        self.act_settings.triggered.connect(self.open_settings)
        menu.addAction(self.act_settings)

        menu.addSeparator()

        self.act_pause = QAction("Pause notifications", menu, checkable=True)
        self.act_pause.toggled.connect(self.pause_notifications_toggled)
        menu.addAction(self.act_pause)

        self.act_mute = QAction("Mute sounds", menu, checkable=True)
        self.act_mute.toggled.connect(self.mute_toggled)
        menu.addAction(self.act_mute)

        menu.addSeparator()

        self.act_quit = QAction("Quit", menu)
        self.act_quit.triggered.connect(self.quit_requested)
        menu.addAction(self.act_quit)

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_activated)
        self._tray.show()

    @property
    def available(self) -> bool:
        return self._available

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_visible.emit()

    def show_message(self, title: str, body: str) -> None:
        if self._tray is not None:
            self._tray.showMessage(title, body, _make_icon(), 3000)
