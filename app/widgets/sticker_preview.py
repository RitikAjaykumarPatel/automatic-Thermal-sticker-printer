"""Interactive 100 x 60 mm live sticker preview widget with zoom & guides."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPixmap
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
from models.layout import StickerLayoutPlan
from models.printer import MonochromePrintMode
from services.preview_service import PreviewService


class StickerPreviewWidget(QFrame):
    """Displays an accurate 100 x 60 mm landscape preview powered by PreviewService."""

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
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._preview_service = preview_service
        self._current_plan: Optional[StickerLayoutPlan] = None
        self._zoom: float = 1.0
        self._show_guides: bool = show_designer_controls
        self._monochrome_preview: bool = False

        self._build_ui(show_designer_controls)

    def _build_ui(self, show_designer_controls: bool) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # Toolbar header
        top = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title = QLabel("Live Sticker Preview")
        title.setObjectName("SectionTitle")
        subtitle = QLabel("100 × 60 mm • Landscape • Exact Print Coordinates")
        subtitle.setObjectName("PageSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        top.addLayout(title_box)
        top.addStretch(1)

        self._format_badge = StatusBadge("Auto-Fit", "info")
        top.addWidget(self._format_badge)

        self._thermal_check = QCheckBox("Thermal B/W Sim")
        self._thermal_check.setToolTip(
            "Simulates monochrome thermal output (standard TSC printers print black/white onto pre-coloured stock)."
        )
        self._thermal_check.toggled.connect(self._on_thermal_toggled)
        top.addWidget(self._thermal_check)

        if show_designer_controls:
            self._guides_check = QCheckBox("Guides")
            self._guides_check.setChecked(True)
            self._guides_check.toggled.connect(self._on_guides_toggled)
            top.addWidget(self._guides_check)

        zoom_label = QLabel("Zoom:")
        zoom_label.setObjectName("FieldLabel")
        top.addWidget(zoom_label)
        self._zoom_combo = QComboBox()
        for label, val in self._ZOOM_LEVELS:
            self._zoom_combo.addItem(label, val)
        self._zoom_combo.setCurrentIndex(1)  # 100%
        self._zoom_combo.currentIndexChanged.connect(self._on_zoom_changed)
        top.addWidget(self._zoom_combo)
        root.addLayout(top)

        # Overflow warning banner (hidden when no overflow)
        self._overflow_banner = QLabel("")
        self._overflow_banner.setWordWrap(True)
        self._overflow_banner.setVisible(False)
        self._overflow_banner.setStyleSheet(
            """
            QLabel {
                background-color: #FEE2E2;
                color: #991B1B;
                border: 1px solid #FCA5A5;
                border-radius: 7px;
                padding: 8px 10px;
                font-size: 12px;
                font-weight: 600;
            }
            """
        )
        root.addWidget(self._overflow_banner)

        # Scrollable canvas area
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._scroll.setStyleSheet(
            "QScrollArea { background-color: #E2E8F0; border-radius: 8px; border: 1px solid #CBD5E1; }"
        )

        canvas_container = QWidget()
        canvas_container.setStyleSheet("background-color: transparent;")
        canvas_layout = QVBoxLayout(canvas_container)
        canvas_layout.setContentsMargins(20, 20, 20, 20)
        canvas_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._sticker_frame = QFrame()
        self._sticker_frame.setStyleSheet(
            "QFrame { background-color: #FFFFFF; border: 1px solid #94A3B8; border-radius: 4px; }"
        )
        frame_layout = QVBoxLayout(self._sticker_frame)
        frame_layout.setContentsMargins(0, 0, 0, 0)
        self._image_label = QLabel("Enter a Plan No. to preview sticker")
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setMinimumSize(460, 276)
        self._image_label.setStyleSheet("color: #64748B; font-size: 13px; border: none;")
        frame_layout.addWidget(self._image_label)

        canvas_layout.addWidget(self._sticker_frame)
        self._scroll.setWidget(canvas_container)
        root.addWidget(self._scroll, stretch=1)

        # Footer metrics bar
        self._metrics_label = QLabel("Ready • Waiting for product lookup")
        self._metrics_label.setObjectName("PageSubtitle")
        self._metrics_label.setWordWrap(True)
        root.addWidget(self._metrics_label)

    def _on_zoom_changed(self) -> None:
        self._zoom = float(self._zoom_combo.currentData() or 1.0)
        self._refresh_pixmap()

    def _on_guides_toggled(self, checked: bool) -> None:
        self._show_guides = checked
        self._refresh_pixmap()

    def _on_thermal_toggled(self, checked: bool) -> None:
        self._monochrome_preview = checked
        self._refresh_pixmap()

    def set_plan(self, plan: Optional[StickerLayoutPlan]) -> None:
        """Update preview from a computed StickerLayoutPlan (or clear if None)."""
        self._current_plan = plan
        if plan is None:
            self._image_label.setPixmap(QPixmap())
            self._image_label.setText("Enter a Plan No. to preview sticker")
            self._image_label.setFixedSize(460, 276)
            self._overflow_banner.setVisible(False)
            self._format_badge.set_status("Idle", "neutral")
            self._metrics_label.setText("Ready • Waiting for product lookup")
            return

        if plan.is_locked:
            self._format_badge.set_status("Locked", "warning")
        elif plan.auto_fitted:
            self._format_badge.set_status("Auto-Fit", "success")
        else:
            self._format_badge.set_status("Manual Override", "info")

        if plan.has_overflow:
            self._overflow_banner.setText("OVERFLOW WARNING: " + " | ".join(plan.overflow_messages))
            self._overflow_banner.setVisible(True)
        else:
            self._overflow_banner.setVisible(False)

        header_info = next((l for l in plan.lines if l.zone == "header"), None)
        body_lines = [l for l in plan.lines if l.zone == "body"]
        parts = [f"Header: {plan.header_height_mm:g} mm ({plan.header_colour_name})"]
        if header_info:
            parts.append(
                f"L1: {header_info.font_height_mm:g}mm × {int(round(header_info.font_width_scale * 100))}%w"
            )
        if body_lines:
            sizes = ", ".join(
                f"L{l.source_line_number}:{l.font_height_mm:g}mm" for l in body_lines
            )
            parts.append(f"Body ({len(body_lines)}): {sizes}")
        self._metrics_label.setText("  •  ".join(parts))

        self._refresh_pixmap()

    def _refresh_pixmap(self) -> None:
        if self._current_plan is None:
            return
        # 5.2 px/mm at 100% zoom -> 520 x 312 px crisp landscape card
        px_per_mm = 5.2 * self._zoom
        if self._monochrome_preview:
            mono = self._preview_service.render_sticker_image(
                self._current_plan,
                px_per_mm=px_per_mm,
                show_guides=self._show_guides,
                monochrome_mode=MonochromePrintMode.PREPRINTED_HEADER,
            ).convert("RGB")
            qimg = QImage(
                mono.tobytes("raw", "RGB"),
                mono.width,
                mono.height,
                mono.width * 3,
                QImage.Format.Format_RGB888,
            ).copy()
            pm = QPixmap.fromImage(qimg)
        else:
            pm = self._preview_service.render_qpixmap(
                self._current_plan,
                px_per_mm=px_per_mm,
                show_guides=self._show_guides,
            )

        self._image_label.setText("")
        self._image_label.setFixedSize(pm.size())
        self._image_label.setPixmap(pm)
