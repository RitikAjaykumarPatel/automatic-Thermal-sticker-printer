"""Subtle, non-blocking Qt animations and transitions for SmartLabel UI."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation
from PySide6.QtWidgets import QGraphicsOpacityEffect, QStackedWidget, QWidget


def fade_in_widget(
    widget: QWidget,
    duration_ms: int = 160,
    start_opacity: float = 0.0,
) -> None:
    """Apply a crisp opacity fade-in and clean up the graphics effect when finished."""
    if not widget.isVisible() or duration_ms <= 0:
        return
    # Avoid stacking overlapping animations on the same widget
    existing = getattr(widget, "_sl_fade_anim", None)
    if isinstance(existing, QPropertyAnimation):
        existing.stop()

    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(start_opacity)
    widget.setGraphicsEffect(effect)

    anim = QPropertyAnimation(effect, b"opacity", widget)
    anim.setDuration(duration_ms)
    anim.setStartValue(start_opacity)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _cleanup() -> None:
        if widget.graphicsEffect() is effect:
            widget.setGraphicsEffect(None)

    anim.finished.connect(_cleanup)
    widget._sl_fade_anim = anim  # type: ignore[attr-defined]
    anim.start()


def transition_stacked_widget(stack: QStackedWidget, index: int, duration_ms: int = 150) -> None:
    """Switch active QStackedWidget page with a subtle fade-in transition."""
    if stack.currentIndex() == index:
        return
    stack.setCurrentIndex(index)
    target = stack.currentWidget()
    if target is not None:
        fade_in_widget(target, duration_ms=duration_ms, start_opacity=0.25)


def animate_theme_settle(widget: QWidget, duration_ms: int = 150) -> None:
    """Subtle visual settle when switching global Light/Dark/Auto theme."""
    fade_in_widget(widget, duration_ms=duration_ms, start_opacity=0.82)


def animate_dialog_open(dialog: QWidget, duration_ms: int = 140) -> None:
    """Subtle native windowOpacity fade-in for dialogs (safe on Windows DWM)."""
    if duration_ms <= 0:
        return
    existing = getattr(dialog, "_sl_dlg_anim", None)
    if isinstance(existing, QPropertyAnimation):
        existing.stop()
    dialog.setWindowOpacity(0.0)
    anim = QPropertyAnimation(dialog, b"windowOpacity", dialog)
    anim.setDuration(duration_ms)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    dialog._sl_dlg_anim = anim  # type: ignore[attr-defined]
    anim.start()
