"""Windows-specific helpers reached via ctypes.

Used for:
  * Acrylic / blur-behind on Windows 10/11.
  * Click-through (WS_EX_TRANSPARENT) when the island is idle.
  * Avoiding showing the window in the alt-tab list.

All helpers are no-ops on non-Windows platforms so the rest of the code
can call them unconditionally.
"""

from __future__ import annotations

import ctypes
import logging
import sys
from ctypes import wintypes
from typing import Any

log = logging.getLogger(__name__)
IS_WINDOWS = sys.platform.startswith("win")


# ---- Win32 constants -------------------------------------------------------
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080

# DWM accent / composition (undocumented but widely used).
ACCENT_DISABLED = 0
ACCENT_ENABLE_BLURBEHIND = 3
ACCENT_ENABLE_ACRYLICBLURBEHIND = 4
WCA_ACCENT_POLICY = 19


class _AccentPolicy(ctypes.Structure):
    _fields_ = [
        ("AccentState", ctypes.c_uint),
        ("AccentFlags", ctypes.c_uint),
        ("GradientColor", ctypes.c_uint),
        ("AnimationId", ctypes.c_uint),
    ]


class _WindowCompositionAttributeData(ctypes.Structure):
    _fields_ = [
        ("Attribute", ctypes.c_int),
        ("Data", ctypes.POINTER(_AccentPolicy)),
        ("SizeOfData", ctypes.c_size_t),
    ]


def _get_user32():
    if not IS_WINDOWS:
        return None
    try:
        return ctypes.windll.user32  # type: ignore[attr-defined]
    except Exception:
        log.exception("user32 load failed")
        return None


def enable_acrylic(hwnd: int, *, gradient_color: int = 0x66101010) -> bool:
    """Apply acrylic blur-behind. Returns True on success."""
    if not IS_WINDOWS:
        return False
    user32 = _get_user32()
    if user32 is None:
        return False
    try:
        SetWindowCompositionAttribute = user32.SetWindowCompositionAttribute
        SetWindowCompositionAttribute.argtypes = [
            wintypes.HWND, ctypes.POINTER(_WindowCompositionAttributeData),
        ]
        SetWindowCompositionAttribute.restype = wintypes.BOOL

        accent = _AccentPolicy(ACCENT_ENABLE_ACRYLICBLURBEHIND, 2,
                               gradient_color, 0)
        data = _WindowCompositionAttributeData(
            WCA_ACCENT_POLICY,
            ctypes.pointer(accent),
            ctypes.sizeof(accent),
        )
        return bool(SetWindowCompositionAttribute(wintypes.HWND(hwnd),
                                                  ctypes.byref(data)))
    except Exception:
        log.exception("acrylic enable failed")
        return False


def set_click_through(hwnd: int, click_through: bool) -> bool:
    """Toggle WS_EX_TRANSPARENT to make the window pass mouse events through."""
    if not IS_WINDOWS:
        return False
    user32 = _get_user32()
    if user32 is None:
        return False
    try:
        GetWindowLongW = user32.GetWindowLongW
        SetWindowLongW = user32.SetWindowLongW
        GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        GetWindowLongW.restype = ctypes.c_long
        SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
        SetWindowLongW.restype = ctypes.c_long

        ex = GetWindowLongW(wintypes.HWND(hwnd), GWL_EXSTYLE)
        if click_through:
            ex |= WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE
        else:
            ex &= ~WS_EX_TRANSPARENT
            ex |= WS_EX_LAYERED  # keep layered for translucency
        SetWindowLongW(wintypes.HWND(hwnd), GWL_EXSTYLE, ex)
        return True
    except Exception:
        log.exception("set_click_through failed")
        return False


def hide_from_taskbar(hwnd: int) -> bool:
    """Mark the window as a tool window so it doesn't appear in alt-tab."""
    if not IS_WINDOWS:
        return False
    user32 = _get_user32()
    if user32 is None:
        return False
    try:
        ex = user32.GetWindowLongW(wintypes.HWND(hwnd), GWL_EXSTYLE)
        ex |= WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        user32.SetWindowLongW(wintypes.HWND(hwnd), GWL_EXSTYLE, ex)
        return True
    except Exception:
        log.exception("hide_from_taskbar failed")
        return False


def apply_windows_chrome(hwnd: int, *, click_through: bool = False,
                         acrylic: bool = True) -> dict[str, Any]:
    """Convenience: apply all the Windows-specific tweaks at once."""
    return {
        "acrylic": enable_acrylic(hwnd) if acrylic else False,
        "click_through": set_click_through(hwnd, click_through),
        "tool_window": hide_from_taskbar(hwnd),
    }
