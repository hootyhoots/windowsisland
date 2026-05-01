"""BatteryProvider — surfaces battery / charging events as transient alerts.

Uses Win32 ``GetSystemPowerStatus`` directly via ctypes when on
Windows; falls back to ``psutil`` if that's importable; otherwise a
no-op (handy for dev/tests).
"""

from __future__ import annotations

import ctypes
import logging
import sys
from ctypes import wintypes
from dataclasses import dataclass
from typing import Optional

from PyQt6.QtCore import QObject, QTimer

from ..activity import battery
from .base import EventProvider

log = logging.getLogger(__name__)


@dataclass
class _PowerSample:
    percent: float
    charging: bool


class _Win32Power:
    """Thin wrapper around GetSystemPowerStatus."""

    class _SYSTEM_POWER_STATUS(ctypes.Structure):
        _fields_ = [
            ("ACLineStatus", wintypes.BYTE),
            ("BatteryFlag", wintypes.BYTE),
            ("BatteryLifePercent", wintypes.BYTE),
            ("SystemStatusFlag", wintypes.BYTE),
            ("BatteryLifeTime", wintypes.DWORD),
            ("BatteryFullLifeTime", wintypes.DWORD),
        ]

    def __init__(self) -> None:
        self._kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]

    def sample(self) -> Optional[_PowerSample]:
        st = self._SYSTEM_POWER_STATUS()
        if not self._kernel32.GetSystemPowerStatus(ctypes.byref(st)):
            return None
        if st.BatteryLifePercent == 255:
            return None  # unknown / desktop with no battery
        return _PowerSample(percent=float(st.BatteryLifePercent),
                            charging=(st.ACLineStatus == 1))


class _PsutilPower:
    def __init__(self) -> None:
        import psutil  # type: ignore
        self._psutil = psutil

    def sample(self) -> Optional[_PowerSample]:
        b = self._psutil.sensors_battery()
        if b is None:
            return None
        return _PowerSample(percent=float(b.percent),
                            charging=bool(b.power_plugged))


def _make_backend():
    if sys.platform.startswith("win"):
        try:
            return _Win32Power()
        except Exception:
            log.exception("win32 power backend failed; trying psutil")
    try:
        return _PsutilPower()
    except Exception:
        return None


class BatteryProvider(EventProvider):
    name = "battery"

    def __init__(self, *, poll_seconds: int = 30) -> None:
        super().__init__()
        self._poll_ms = max(2000, poll_seconds * 1000)
        self._backend = _make_backend()
        self._last: Optional[_PowerSample] = None
        self._timer: QTimer | None = None
        self._holder = QObject()  # parent for the timer

    def start(self) -> None:
        if self._started or self._backend is None:
            self._started = True
            return
        self._started = True
        self._timer = QTimer(self._holder)
        self._timer.setInterval(self._poll_ms)
        self._timer.timeout.connect(self._poll)
        self._timer.start()
        # Fire once immediately so initial state is visible.
        self._poll()

    def stop(self) -> None:
        self._started = False
        if self._timer is not None:
            self._timer.stop()
            self._timer = None

    def _poll(self) -> None:
        if self._backend is None:
            return
        try:
            sample = self._backend.sample()
        except Exception:
            log.exception("battery poll failed")
            return
        if sample is None:
            return
        prev = self._last
        self._last = sample

        # Charging-connected event
        if prev is not None and sample.charging and not prev.charging:
            self._emit_upsert(battery(percent=sample.percent, charging=True,
                                      source="Power"))
            return
        # Charging-disconnected event
        if prev is not None and not sample.charging and prev.charging:
            self._emit_upsert(battery(percent=sample.percent, charging=False,
                                      source="Power"))
            return
        # Crossing the 20 % threshold downward → low alert.
        if prev is not None and sample.percent <= 20 and prev.percent > 20 \
                and not sample.charging:
            self._emit_upsert(battery(percent=sample.percent, charging=False,
                                      low=True, source="Power"))
