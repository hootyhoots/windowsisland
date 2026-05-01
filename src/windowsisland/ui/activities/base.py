"""Renderer base class.

Subclasses build the compact + expanded widgets for one Activity kind.
Sizes are *content* sizes — the surrounding window adds shadow padding.
"""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from ...activity import Activity
from ..theme import Theme


# ---------------------------------------------------------------------------
# Small helpers shared by every renderer
# ---------------------------------------------------------------------------


def label(text: str, *, color: QColor, size: int = 12, weight: int = 500,
          letter: float = 0.0, parent: Optional[QWidget] = None) -> QLabel:
    lbl = QLabel(text, parent)
    lbl.setStyleSheet(
        f"QLabel {{ color: rgba({color.red()},{color.green()},{color.blue()},"
        f"{color.alpha()}); font-size: {size}px; font-weight: {weight}; "
        f"letter-spacing: {letter:.2f}px; background: transparent; }}"
    )
    return lbl


def hms(seconds: float, *, force_hours: bool = False) -> str:
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h or force_hours:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def fmt_bytes(n: int) -> str:
    n = max(0, int(n))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024  # type: ignore[assignment]
    return f"{n:.1f} TB"


# ---------------------------------------------------------------------------
# Renderer
# ---------------------------------------------------------------------------


class ActivityRenderer:
    """One per Activity kind. Stateless w.r.t. Qt — builds widgets on demand."""

    # Override in subclasses — these are *content* sizes (the window adds
    # SHADOW_PAD on top).
    compact_size: QSize = QSize(220, 40)
    expanded_size: QSize = QSize(420, 130)
    # When this kind is the *secondary* slot in a dual layout, what does
    # its mini-orb look like? Square pill by default.
    orb_size: QSize = QSize(64, 40)

    def __init__(self, activity: Activity, theme: Theme) -> None:
        self.activity = activity
        self.theme = theme

    # ------------------------------------------------------------------ widgets
    def build_compact(self, parent: Optional[QWidget] = None) -> QWidget:
        raise NotImplementedError

    def build_expanded(self, parent: Optional[QWidget] = None) -> QWidget:
        # Default expanded view is title + subtitle + source. Subclasses
        # are encouraged to override with controls.
        return _SimpleExpanded(self.activity, self.theme, parent=parent)

    def build_orb(self, parent: Optional[QWidget] = None) -> QWidget:
        """Mini-bubble used for the secondary slot in DUAL_COMPACT."""
        return _Orb(self.activity, self.theme, parent=parent)

    # ------------------------------------------------------------------ accent
    def accent(self) -> QColor:
        """Colour used for the dot, accent ring, progress bar, ..."""
        return self.theme.palette.active


# ---------------------------------------------------------------------------
# Default expanded card
# ---------------------------------------------------------------------------


class _SimpleExpanded(QWidget):
    def __init__(self, activity: Activity, theme: Theme,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(4)

        if activity.source:
            layout.addWidget(label(activity.source.upper(),
                                   color=QColor(theme.text_dim),
                                   size=10, weight=600, letter=1.0))
        layout.addWidget(label(activity.title or "—",
                               color=QColor(theme.text_primary),
                               size=15, weight=600))
        if activity.subtitle:
            layout.addWidget(label(activity.subtitle,
                                   color=QColor(theme.text_secondary),
                                   size=12))
        layout.addStretch(1)


# ---------------------------------------------------------------------------
# Default orb (used for secondary slot)
# ---------------------------------------------------------------------------


class _Orb(QWidget):
    """Tiny detached bubble showing a single accent dot or short label."""

    def __init__(self, activity: Activity, theme: Theme,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._activity = activity
        self._theme = theme
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(64, 40)

    def paintEvent(self, event):  # noqa: N802
        from PyQt6.QtGui import QPainterPath, QPen
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        radius = rect.height() / 2
        path = QPainterPath()
        path.addRoundedRect(rect.toRectF(), radius, radius)
        painter.fillPath(path, QColor(self._theme.background))
        # edge highlight
        edge_path = QPainterPath()
        edge_path.addRoundedRect(rect.toRectF().adjusted(0.5, 0.5, -0.5, -0.5),
                                 radius - 0.5, radius - 0.5)
        pen = QPen(self._theme.edge_highlight)
        pen.setWidthF(1.0)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(edge_path)
        # accent glyph: small dot in renderer accent colour
        from . import renderer_for
        accent = renderer_for(self._activity, self._theme).accent()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(accent)
        cx, cy = rect.width() / 2, rect.height() / 2
        painter.drawEllipse(int(cx - 4), int(cy - 4), 8, 8)
