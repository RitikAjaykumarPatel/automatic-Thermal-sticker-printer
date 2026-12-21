"""Interactive 100 x 60 mm three-zone monochrome live sticker preview widget."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.widgets.status_badge import StatusBadge
from models.layout import BarcodeConfig, StickerLayoutPlan
from services.preview_service import PreviewService


class StickerPreviewWidget(QFrame):
    """Displays exact 100 x 60 mm landscape three-zone monochrome preview."""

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
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._preview_service = preview_service
        self._current_plan: Optional[StickerLayoutPlan] = None
        self._barcode_config: Optional[BarcodeConfig] = None
        self._zoom: float = 1.0
        self._show_guides: bool = default_show_guides

        self._build_ui(show_designer_controls, default_show_guides)

    def _build_ui(self, show_designer_controls: bool, default_show_guides: bool) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        top = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title = QLabel("Sticker Preview (100 × 60 mm)")
        title.setObjectName("SectionTitle")
        subtitle = QLabel("Exact print proportions • Monochrome black on white • 3-zone dynamic layout")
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
        self._zoom_combo.setMinimumWidth(92)
        for label, val in self._ZOOM_LEVELS:
            self._zoom_combo.addItem(label, val)
        self._zoom_combo.setCurrentIndex(1)
        self._zoom_combo.currentIndexChanged.connect(self._on_zoom_changed)
        top.addWidget(self._zoom_combo)
        root.addLayout(top)

        self._overflow_banner = QLabel("")
        self._overflow_banner.setWordWrap(True)
        self._overflow_banner.setVisible(False)
        self._overflow_banner.setStyleSheet(
            """
            QLabel {
                background-color: #FFDAD6;
                color: #93000A;
                border: 1px solid #FCA5A5;
                border-radius: 8px;
                padding: 8px 10px;
                font-size: 12px;
                font-weight: 600;
            }
            """
        )
        root.addWidget(self._overflow_banner)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._scroll.setStyleSheet(
            "QScrollArea { background-color: #EEF2F6; border-radius: 10px; border: 1px solid #CBD5E1; }"
        )

        canvas_container = QWidget()
        canvas_container.setObjectName("TransparentContainer")
        canvas_layout = QVBoxLayout(canvas_container)
        canvas_layout.setContentsMargins(20, 20, 20, 20)
        canvas_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._sticker_frame = QFrame()
        self._sticker_frame.setStyleSheet(
            "QFrame { background-color: #FFFFFF; border: 1.5px solid #1A1B23; border-radius: 2px; }"
        )
        frame_layout = QVBoxLayout(self._sticker_frame)
        frame_layout.setContentsMargins(0, 0, 0, 0)
        self._image_label = QLabel("Search an Item No. or Product Name to preview sticker")
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setFixedSize(500, 300)
        self._image_label.setStyleSheet("color: #475569; font-size: 13px; border: none; background: transparent;")
        frame_layout.addWidget(self._image_label)

        canvas_layout.addWidget(self._sticker_frame)
        self._scroll.setWidget(canvas_container)
        root.addWidget(self._scroll, stretch=1)

        self._metrics_label = QLabel("Ready • 100.0 × 60.0 mm Landscape")
        self._metrics_label.setObjectName("PageSubtitle")
        self._metrics_label.setWordWrap(True)
        root.addWidget(self._metrics_label)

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
            self._image_label.setPixmap(QPixmap())
            self._image_label.setText("Search an Item No. or Product Name to preview sticker")
            self._image_label.setFixedSize(500, 300)
            self._overflow_banner.setVisible(False)
            self._format_badge.set_status("Idle", "neutral")
            self._metrics_label.setText("Ready • 100.0 × 60.0 mm Landscape")
            return

        if plan.is_locked:
            self._format_badge.set_status("Locked", "warning")
        elif plan.auto_fitted:
            self._format_badge.set_status("Auto-Fit", "success")
        else:
            self._format_badge.set_status("Manual", "info")

        if plan.has_overflow:
            self._overflow_banner.setText("LAYOUT WARNING: " + " | ".join(plan.overflow_messages))
            self._overflow_banner.setVisible(True)
        else:
            self._overflow_banner.setVisible(False)

        parts = [
            f"Zone 1 Header: {plan.header_width_mm:g}×{plan.header_height_mm:g} mm",
            f"Zone 2 Body: {plan.body_width_mm:g}×{plan.body_height_mm:g} mm",
        ]
        if plan.barcode_zone and plan.barcode_zone.active:
            bz = plan.barcode_zone
            parts.append(
                f"Zone 3 Barcode: {bz.zone_width_mm:g}×{bz.zone_height_mm:g} mm "
                f"({bz.format.value.upper()}, {bz.rotation.value}°)"
            )
        else:
            parts.append("Zone 3: Off (full-width body)")
        self._metrics_label.setText("  •  ".join(parts))

        self._refresh_pixmap()

    def _refresh_pixmap(self) -> None:
        if self._current_plan is None:
            return
        px_per_mm = 5.4 * self._zoom
        pm = self._preview_service.render_qpixmap(
            self._current_plan,
            px_per_mm=px_per_mm,
            show_guides=self._show_guides,
            barcode_config=self._barcode_config,
        )
        self._image_label.setText("")
        self._image_label.setFixedSize(pm.size())
        self._image_label.setPixmap(pm)
