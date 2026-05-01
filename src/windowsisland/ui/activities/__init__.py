"""Per-kind renderers.

Each renderer knows how to draw a single :class:`Activity` in two
sizes — *compact* (capsule-sized) and *expanded* (full card) — and
declares the size each form prefers. The IslandView picks the renderer
keyed by ``activity.kind``; the window animates from one set of
preferred sizes to the next.
"""

from __future__ import annotations

from typing import Type

from ...activity import Activity, ActivityKind
from ..theme import Theme
from .base import ActivityRenderer
from .battery import BatteryRenderer
from .call import CallRenderer
from .confirmation import ConfirmationRenderer
from .error import ErrorRenderer
from .generic import GenericRenderer
from .media import MediaRenderer
from .navigation import NavigationRenderer
from .recording import RecordingRenderer
from .timer import TimerRenderer
from .transfer import TransferRenderer

_RENDERERS: dict[ActivityKind, Type[ActivityRenderer]] = {
    ActivityKind.MEDIA: MediaRenderer,
    ActivityKind.TIMER: TimerRenderer,
    ActivityKind.TRANSFER: TransferRenderer,
    ActivityKind.RECORDING: RecordingRenderer,
    ActivityKind.CALL: CallRenderer,
    ActivityKind.NAVIGATION: NavigationRenderer,
    ActivityKind.BATTERY: BatteryRenderer,
    ActivityKind.CONFIRMATION: ConfirmationRenderer,
    ActivityKind.ERROR: ErrorRenderer,
    ActivityKind.ALERT: GenericRenderer,
    ActivityKind.GENERIC: GenericRenderer,
}


def renderer_for(activity: Activity, theme: Theme) -> ActivityRenderer:
    cls = _RENDERERS.get(activity.kind, GenericRenderer)
    return cls(activity, theme)


__all__ = ["ActivityRenderer", "renderer_for"]
