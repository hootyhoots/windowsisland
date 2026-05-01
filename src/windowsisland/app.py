"""Application bootstrap and Controller.

Glues together:

  * one or more :class:`EventProvider` instances,
  * a single :class:`ActivityManager` (the truth),
  * the :class:`IslandWindow` (the view),
  * tray icon, settings dialog, global shortcuts.

The Controller stays small — almost everything is in dedicated modules.
"""

from __future__ import annotations

import argparse
import logging
import signal
import sys
from pathlib import Path

from PyQt6.QtCore import QObject, Qt, QTimer
from PyQt6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PyQt6.QtWidgets import QApplication

from . import autostart
from .activity import alert
from .activity_manager import ActivityManager, IslandStatus
from .config import Settings
from .providers import build_provider
from .providers.base import EventProvider
from .providers.battery import BatteryProvider
from .providers.timer import TimerProvider
from .settings_panel import SettingsDialog
from .tray import TrayIcon
from .ui.theme import Theme
from .window import IslandWindow

log = logging.getLogger(__name__)


class Controller(QObject):

    def __init__(self, qt_app: QApplication, settings: Settings,
                 provider_override: str | None = None) -> None:
        super().__init__()
        self._qt = qt_app
        self._settings = settings
        self._theme = Theme(accent_name=settings.accent)
        self._manager = ActivityManager()
        self._paused = False

        self._window = IslandWindow(self._theme, settings)
        self._window.view.clicked_primary.connect(self._on_click_primary)
        self._window.view.clicked_secondary.connect(self._on_click_secondary)
        self._window.view.dismissed.connect(self._on_dismiss)
        self._window.view.call_answered.connect(self._on_call_answered)
        self._window.view.call_declined.connect(self._on_call_declined)
        self._window.view.call_muted.connect(self._on_call_muted)
        self._window.view.call_ended.connect(self._on_call_ended)

        self._tray = TrayIcon(self)
        self._tray.toggle_visible.connect(self._on_toggle_window)
        self._tray.open_settings.connect(self._open_settings)
        self._tray.pause_notifications_toggled.connect(self._set_paused)
        self._tray.start_timer_requested.connect(self._on_tray_start_timer)
        self._tray.quit_requested.connect(self._quit)

        # ActivityManager → UI bridge.
        self._manager.subscribe(self._on_status_change)

        # Periodic tick for expiring transient alerts and progressing
        # in-progress activities (their providers can't fire 60fps).
        self._tick = QTimer(self)
        self._tick.setInterval(500)
        self._tick.timeout.connect(self._manager.tick)
        self._tick.start()

        # ---- providers -----------------------------------------------------
        self._providers: list[EventProvider] = []
        provider_name = provider_override or settings.provider
        try:
            kwargs = {}
            if provider_name in ("file", "file_watcher", "filewatcher") and settings.provider_path:
                kwargs["path"] = settings.provider_path
            primary = build_provider(provider_name, **kwargs)
            self._providers.append(primary)
        except Exception:
            log.exception("primary provider build failed; falling back to demo")
            self._providers.append(build_provider("demo"))

        # Always run battery + timer providers in the background; they're cheap.
        self._battery = BatteryProvider()
        self._timer_provider = TimerProvider()
        self._providers.extend([self._battery, self._timer_provider])

        for prov in self._providers:
            prov.on_upsert(self._on_provider_upsert)
            prov.on_remove(self._on_provider_remove)

        self._install_shortcuts()

    # ------------------------------------------------------------------ lifecycle
    def start(self) -> None:
        self._window.show_initial()
        for prov in self._providers:
            try:
                prov.start()
            except Exception:
                log.exception("provider start failed: %s", prov.name)
        # Force an initial layout so the IslandView has a primary widget.
        self._window.apply_status(self._manager.status)
        # Keep the autostart registry entry in sync with user preference.
        try:
            autostart.set_enabled(self._settings.launch_on_startup)
        except Exception:
            log.exception("autostart sync failed")

    def quit(self) -> None:
        self._quit()

    def _quit(self) -> None:
        for prov in self._providers:
            try:
                prov.stop()
            except Exception:
                log.exception("provider stop failed: %s", prov.name)
        self._qt.quit()

    # ------------------------------------------------------------------ provider events
    def _on_provider_upsert(self, activity) -> None:
        if self._paused and not activity.is_transient:
            # Honour pause for normal live activities; let urgent transients through.
            return
        self._manager.upsert(activity)

    def _on_provider_remove(self, activity_id: str) -> None:
        self._manager.remove(activity_id)

    # ------------------------------------------------------------------ status -> UI
    def _on_status_change(self, old: IslandStatus, new: IslandStatus) -> None:
        self._window.apply_status(new)

    # ------------------------------------------------------------------ user input
    def _on_click_primary(self) -> None:
        # Toggle expand. If two activities exist and primary is already
        # focused & expanded, collapse instead.
        if self._manager.status.expanded and self._manager.status.focus == "primary":
            self._manager.set_expanded(False)
        else:
            self._manager.set_focus("primary")
            self._manager.set_expanded(True)

    def _on_click_secondary(self) -> None:
        # Click on the orb swaps focus and expands.
        self._manager.set_focus("secondary")
        self._manager.set_expanded(True)

    def _on_dismiss(self) -> None:
        # ESC: collapse, otherwise dismiss the focused activity if pinned.
        if self._manager.status.expanded:
            self._manager.set_expanded(False)
            return
        focused = self._manager.status.focused_activity
        if focused is not None and focused.pinned:
            self._manager.remove(focused.activity_id)

    def _toggle_focus(self) -> None:
        if self._manager.status.secondary is not None:
            self._manager.toggle_focus()

    # ---- call widget signals ---
    def _on_call_answered(self, activity_id: str) -> None:
        self._dispatch_user_action(activity_id, "answer")
        # Optimistically reflect the state change locally.
        self._manager.update(activity_id,
                             data={"state": "ongoing", "elapsed_s": 0})

    def _on_call_declined(self, activity_id: str) -> None:
        self._dispatch_user_action(activity_id, "decline")
        self._manager.remove(activity_id)

    def _on_call_muted(self, activity_id: str, muted: bool) -> None:
        self._dispatch_user_action(activity_id, "mute" if muted else "unmute")
        self._manager.update(activity_id, data={"muted": muted})

    def _on_call_ended(self, activity_id: str) -> None:
        self._dispatch_user_action(activity_id, "end")
        self._manager.remove(activity_id)

    def _dispatch_user_action(self, activity_id: str, action: str, **kwargs) -> None:
        for prov in self._providers:
            try:
                prov.submit_user_action(activity_id, action, **kwargs)
            except Exception:
                log.exception("submit_user_action failed on %s", prov.name)

    # ------------------------------------------------------------------ tray
    def _on_toggle_window(self) -> None:
        if self._window.isVisible():
            self._window.hide()
        else:
            self._window.show()
            self._window.recenter(animate=False)

    def _on_tray_start_timer(self, label: str, seconds: int) -> None:
        self._timer_provider.start_timer(label=label, seconds=seconds)

    def _set_paused(self, value: bool) -> None:
        self._paused = bool(value)

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self._settings)
        dlg.settings_saved.connect(self._apply_new_settings)
        dlg.exec()

    def _apply_new_settings(self, settings: Settings) -> None:
        self._settings = settings
        self._theme = Theme(accent_name=settings.accent)
        self._window.set_theme(self._theme)
        self._window.set_settings(settings)
        self._window.recenter()
        self._window.apply_status(self._manager.status)
        # Reflect the launch-on-startup preference into the registry.
        try:
            autostart.set_enabled(settings.launch_on_startup)
        except Exception:
            log.exception("autostart sync failed")

    # ------------------------------------------------------------------ shortcuts
    def _install_shortcuts(self) -> None:
        QShortcut(QKeySequence(self._settings.shortcut_toggle_expanded),
                  self._window, activated=self._on_click_primary)
        QShortcut(QKeySequence(self._settings.shortcut_switch_focus),
                  self._window, activated=self._toggle_focus)
        QShortcut(QKeySequence("Escape"), self._window,
                  activated=self._on_dismiss)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def _parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="windowsisland",
        description="Dynamic-Island-style live activities overlay for Windows.",
    )
    p.add_argument("--provider", choices=["demo", "file", "stdin"],
                   help="Override the primary provider from settings")
    p.add_argument("--config", type=Path, help="Path to settings.json")
    p.add_argument("--reset-config", action="store_true",
                   help="Ignore on-disk settings; use defaults")
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


def run(argv: list[str] | None = None) -> int:
    args = _parse_args(list(sys.argv[1:] if argv is None else argv))
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    # Detect first launch *before* loading — Settings.load happily returns
    # defaults if the file is missing.
    from .config import default_config_dir
    settings_path = (args.config or (default_config_dir() / "settings.json"))
    is_first_run = not settings_path.exists()

    settings = (Settings() if args.reset_config
                else Settings.load(args.config))
    if is_first_run:
        # Persist defaults so subsequent launches don't re-trigger first-run UX.
        try:
            settings.save(args.config)
        except OSError:
            pass

    qt_app = QApplication.instance() or QApplication(sys.argv)
    qt_app.setQuitOnLastWindowClosed(False)
    qt_app.setApplicationName("WindowsIsland")
    qt_app.setOrganizationName("WindowsIsland")

    controller = Controller(qt_app, settings, provider_override=args.provider)
    controller.start()

    if is_first_run:
        # Welcome alert: a brief, friendly transient that fades on its own.
        QTimer.singleShot(800, lambda: controller._manager.push_alert(alert(
            message="Welcome — click the island to expand",
            source="Windows Island",
            duration_s=5.0,
        )))

    signal.signal(signal.SIGINT, lambda *_: controller.quit())
    keep_alive = QTimer()
    keep_alive.start(250)
    keep_alive.timeout.connect(lambda: None)

    return qt_app.exec()


if __name__ == "__main__":
    raise SystemExit(run())
