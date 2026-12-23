"""Interactive 100 x 60 mm three-zone monochrome live sticker preview widget."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QResizeEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.theme import get_alert_colors
from app.widgets.status_badge import StatusBadge
from models.layout import BarcodeConfig, StickerLayoutPlan
from services.preview_service import PreviewService


class StickerPreviewWidget(QFrame):
    """Displays exact 100 x 60 mm landscape three-zone monochrome preview.

    In Operator mode (auto_fit_viewport=True), the sticker scales dynamically to fill
    the available preview area with zero scrollbars during normal operation.
    In Designer mode (show_designer_controls=True), zoom & guide controls remain available.
    """

    _ZOOM_LEVELS = [
        ("75%", 0.75),
        ("100%", 1.0),
        ("125%", 1.25),
        ("150%", 1.5),
        ("200%", 2.0),
    ]

    def __init__(
        self,
        preview_service: PreviewService,
        show_designer_controls: bool = False,
        default_show_guides: bool = False,
        auto_fit_viewport: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._preview_service = preview_service
        self._current_plan: Optional[StickerLayoutPlan] = None
        self._barcode_config: Optional[BarcodeConfig] = None
        self._zoom: float = 1.0
        self._show_guides: bool = default_show_guides
        self._auto_fit_viewport: bool = auto_fit_viewport and not show_designer_controls
        self._rendered_pixmap: Optional[QPixmap] = None
        self._has_overflow: bool = False

        self._build_ui(show_designer_controls, default_show_guides)

    def _build_ui(self, show_designer_controls: bool, default_show_guides: bool) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(8)

        top = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title = QLabel("Sticker Preview")
        title.setObjectName("SectionTitle")
        subtitle = QLabel("100 × 60 mm • Monochrome print output (unaffected by app theme)")
        subtitle.setObjectName("PageSubtitle")
        subtitle.setWordWrap(True)
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        top.addLayout(title_box, stretch=1)

        self._format_badge = StatusBadge("Idle", "neutral")
        top.addWidget(self._format_badge)

        if show_designer_controls:
            self._guides_check = QCheckBox("Zone Guides")
            self._guides_check.setChecked(default_show_guides)
            self._guides_check.toggled.connect(self._on_guides_toggled)
            top.addWidget(self._guides_check)

            zoom_label = QLabel("Zoom:")
            zoom_label.setObjectName("FieldLabel")
            top.addWidget(zoom_label)
            self._zoom_combo = QComboBox()
            self._zoom_combo.setMinimumWidth(88)
            for label, val in self._ZOOM_LEVELS:
                self._zoom_combo.addItem(label, val)
            self._zoom_combo.setCurrentIndex(1)
            self._zoom_combo.currentIndexChanged.connect(self._on_zoom_changed)
            top.addWidget(self._zoom_combo)
        root.addLayout(top)

        self._overflow_banner = QLabel("")
        self._overflow_banner.setWordWrap(True)
        self._overflow_banner.setVisible(False)
        self._apply_overflow_style()
        root.addWidget(self._overflow_banner)

        # Preview well (white sticker always renders cleanly inside theme-aware well)
        self._sticker_frame = QFrame()
        self._sticker_frame.setObjectName("StickerCanvasFrame")
        frame_layout = QVBoxLayout(self._sticker_frame)
        frame_layout.setContentsMargins(0, 0, 0, 0)

        self._image_label = QLabel("Search an Item No. or Product Name to preview sticker")
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setWordWrap(True)
        self._image_label.setStyleSheet(
            "color: #475569; font-size: 13px; border: none; background-color: #FFFFFF; padding: 14px;"
        )
        frame_layout.addWidget(self._image_label)

        if self._auto_fit_viewport:
            self._preview_well = QFrame()
            self._preview_well.setObjectName("PreviewWell")
            self._preview_well.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            self._preview_well.setMinimumHeight(180)
            well_layout = QVBoxLayout(self._preview_well)
            well_layout.setContentsMargins(16, 14, 16, 14)
            well_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            well_layout.addWidget(self._sticker_frame, alignment=Qt.AlignmentFlag.AlignCenter)
            root.addWidget(self._preview_well, stretch=1)
        else:
            self._scroll = QScrollArea()
            self._scroll.setWidgetResizable(True)
            self._scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._scroll.setObjectName("PreviewWell")
            canvas_container = QWidget()
            canvas_container.setObjectName("TransparentContainer")
            canvas_layout = QVBoxLayout(canvas_container)
            canvas_layout.setContentsMargins(20, 20, 20, 20)
            canvas_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._image_label.setFixedSize(500, 300)
            canvas_layout.addWidget(self._sticker_frame)
            self._scroll.setWidget(canvas_container)
            root.addWidget(self._scroll, stretch=1)

        self._metrics_label = QLabel("Ready • 100.0 × 60.0 mm Landscape")
        self._metrics_label.setObjectName("PageSubtitle")
        self._metrics_label.setWordWrap(True)
        root.addWidget(self._metrics_label)

    def _apply_overflow_style(self) -> None:
        bg, fg, border = get_alert_colors("error")
        self._overflow_banner.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {border}; "
            "border-radius: 8px; padding: 6px 10px; font-size: 12px; font-weight: 600;"
        )

    def refresh_theme_styles(self) -> None:
        self._apply_overflow_style()
        self._format_badge.refresh_theme()

    def _on_zoom_changed(self) -> None:
        self._zoom = float(self._zoom_combo.currentData() or 1.0)
        self._refresh_pixmap()

    def _on_guides_toggled(self, checked: bool) -> None:
        self._show_guides = checked
        self._refresh_pixmap()

    def set_zoom_scale(self, scale: float) -> None:
        self._zoom = max(0.5, min(2.5, scale))
        self._refresh_pixmap()

    def set_plan(
        self,
        plan: Optional[StickerLayoutPlan],
        barcode_config: Optional[BarcodeConfig] = None,
    ) -> None:
        """Update preview from a computed StickerLayoutPlan (or clear if None)."""
        self._current_plan = plan
        self._barcode_config = barcode_config
        if plan is None:
            self._rendered_pixmap = None
            self._image_label.setPixmap(QPixmap())
            self._image_label.setText("Search an Item No. or Product Name to preview sticker")
            self._overflow_banner.setVisible(False)
            self._has_overflow = False
            self._format_badge.set_status("Idle", "neutral")
            self._metrics_label.setText("Ready • 100.0 × 60.0 mm Landscape")
            if self._auto_fit_viewport:
                self._fit_canvas_to_viewport()
            else:
                self._image_label.setFixedSize(500, 300)
            return

        if plan.is_locked:
            self._format_badge.set_status("Locked", "warning")
        elif plan.auto_fitted:
            self._format_badge.set_status("Auto-Fit", "success")
        else:
            self._format_badge.set_status("Manual", "info")

        self._has_overflow = plan.has_overflow
        if plan.has_overflow:
            self._overflow_banner.setText("LAYOUT WARNING: " + " | ".join(plan.overflow_messages))
            self._overflow_banner.setVisible(True)
        else:
            self._overflow_banner.setVisible(False)

        parts = [
            f"Header: {plan.header_width_mm:g}×{plan.header_height_mm:g} mm",
            f"Body: {plan.body_width_mm:g}×{plan.body_height_mm:g} mm",
        ]
        if plan.barcode_zone and plan.barcode_zone.active:
            bz = plan.barcode_zone
            parts.append(
                f"Barcode: {bz.zone_width_mm:g}×{bz.zone_height_mm:g} mm "
                f"({bz.format.value.upper()}, {bz.rotation.value}°)"
            )
        else:
            parts.append("Barcode: Off (full-width body)")
        self._metrics_label.setText("  •  ".join(parts))

        self._refresh_pixmap()

    def _compute_fit_size(self) -> tuple[int, int]:
        """Compute largest 100:60 (or configured aspect) rectangle fitting inside preview well."""
        aspect = 100.0 / 60.0
        if self._current_plan is not None and self._current_plan.sticker_height_mm > 0:
            aspect = self._current_plan.sticker_width_mm / self._current_plan.sticker_height_mm

        avail_w = max(200, self._preview_well.width() - 36)
        avail_h = max(120, self._preview_well.height() - 32)
        if avail_w / avail_h > aspect:
            target_h = avail_h
            target_w = round(target_h * aspect)
        else:
            target_w = avail_w
            target_h = round(target_w / aspect)
        return max(180, target_w), max(108, target_h)

    def _fit_canvas_to_viewport(self) -> None:
        target_w, target_h = self._compute_fit_size()
        self._image_label.setFixedSize(target_w, target_h)
        self._sticker_frame.setFixedSize(target_w + 2, target_h + 2)
        if self._rendered_pixmap is not None and not self._rendered_pixmap.isNull():
            scaled = self._rendered_pixmap.scaled(
                target_w,
                target_h,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._image_label.setPixmap(scaled)

    def _refresh_pixmap(self) -> None:
        if self._current_plan is None:
            return
        if self._auto_fit_viewport:
            # Render once at high resolution (8 px/mm ~= 203 DPI) then smoothly fit viewport
            pm = self._preview_service.render_qpixmap(
                self._current_plan,
                px_per_mm=8.0,
                show_guides=self._show_guides,
                barcode_config=self._barcode_config,
            )
            self._rendered_pixmap = pm
            self._image_label.setText("")
            self._fit_canvas_to_viewport()
        else:
            px_per_mm = 5.4 * self._zoom
            pm = self._preview_service.render_qpixmap(
                self._current_plan,
                px_per_mm=px_per_mm,
                show_guides=self._show_guides,
                barcode_config=self._barcode_config,
            )
            self._rendered_pixmap = pm
            self._image_label.setText("")
            self._image_label.setFixedSize(pm.size())
            self._sticker_frame.setFixedSize(pm.width() + 2, pm.height() + 2)
            self._image_label.setPixmap(pm)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if self._auto_fit_viewport:
            self._fit_canvas_to_viewport()
