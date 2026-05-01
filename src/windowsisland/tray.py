"""System tray icon, menu, and quick-timer launcher."""

from __future__ import annotations

from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QInputDialog, QMenu, QSystemTrayIcon


def _make_icon() -> QIcon:
    from PyQt6.QtGui import QColor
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
    start_timer_requested = pyqtSignal(str, int)  # label, seconds
    quit_requested = pyqtSignal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._available = QSystemTrayIcon.isSystemTrayAvailable()
        self._tray: QSystemTrayIcon | None = None
        if not self._available:
            return

        self._tray = QSystemTrayIcon(_make_icon(), self)
        self._tray.setToolTip("Windows Island")

        menu = QMenu()
        menu.addAction(self._action(menu, "Show / hide", self.toggle_visible))
        menu.addAction(self._action(menu, "Settings…", self.open_settings))
        menu.addSeparator()
        menu.addAction(self._action(menu, "Start 5-minute timer",
                                    lambda: self.start_timer_requested.emit("5 min", 5 * 60)))
        menu.addAction(self._action(menu, "Start 25-minute timer",
                                    lambda: self.start_timer_requested.emit("25 min", 25 * 60)))
        menu.addAction(self._action(menu, "Custom timer…",
                                    self._prompt_custom_timer))
        menu.addSeparator()

        self._pause_action = QAction("Pause activities", menu, checkable=True)
        self._pause_action.toggled.connect(self.pause_notifications_toggled)
        menu.addAction(self._pause_action)
        menu.addSeparator()

        menu.addAction(self._action(menu, "Quit", self.quit_requested))

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_activated)
        self._tray.show()

    @staticmethod
    def _action(parent_menu: QMenu, text: str, callback) -> QAction:
        a = QAction(text, parent_menu)
        if isinstance(callback, pyqtSignal):
            a.triggered.connect(callback)
        else:
            a.triggered.connect(lambda *_: callback())
        return a

    @property
    def available(self) -> bool:
        return self._available

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_visible.emit()

    def _prompt_custom_timer(self) -> None:
        # Use Qt's built-in prompt — minimal but adequate.
        secs, ok = QInputDialog.getInt(None, "Custom timer", "Seconds:",
                                       60, 1, 60 * 60 * 6, 30)
        if ok:
            self.start_timer_requested.emit(f"{secs}s", int(secs))
