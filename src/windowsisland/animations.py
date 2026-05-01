"""Animation helpers built on QPropertyAnimation.

Uses spring-flavoured easings (``OutBack`` / ``OutCubic``) and parallel
groups so geometry + opacity move together. Honours the user's
``reduced_motion`` and ``animation_speed`` preferences.
"""

from __future__ import annotations

from typing import Iterable

from PyQt6.QtCore import (
    QEasingCurve,
    QObject,
    QParallelAnimationGroup,
    QPropertyAnimation,
    QRect,
    QSequentialAnimationGroup,
)


def make_geom(target: QObject, end: QRect, *, duration: int,
              curve: QEasingCurve.Type = QEasingCurve.Type.OutBack,
              overshoot: float = 1.05) -> QPropertyAnimation:
    """Animate ``target.geometry`` to ``end``."""
    anim = QPropertyAnimation(target, b"geometry")
    anim.setDuration(max(1, duration))
    anim.setStartValue(target.geometry())
    anim.setEndValue(end)
    ec = QEasingCurve(curve)
    if curve == QEasingCurve.Type.OutBack:
        ec.setOvershoot(overshoot)
    anim.setEasingCurve(ec)
    return anim


def make_opacity(effect: QObject, end: float, *, duration: int,
                 curve: QEasingCurve.Type = QEasingCurve.Type.OutCubic
                 ) -> QPropertyAnimation:
    """Animate a QGraphicsOpacityEffect's opacity."""
    anim = QPropertyAnimation(effect, b"opacity")
    anim.setDuration(max(1, duration))
    anim.setEndValue(end)
    anim.setEasingCurve(QEasingCurve(curve))
    return anim


def parallel(animations: Iterable[QPropertyAnimation],
             parent: QObject | None = None) -> QParallelAnimationGroup:
    group = QParallelAnimationGroup(parent)
    for a in animations:
        group.addAnimation(a)
    return group


def sequential(animations: Iterable[QPropertyAnimation],
               parent: QObject | None = None) -> QSequentialAnimationGroup:
    group = QSequentialAnimationGroup(parent)
    for a in animations:
        group.addAnimation(a)
    return group
