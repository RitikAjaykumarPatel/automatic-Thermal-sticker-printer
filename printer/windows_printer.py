"""Windows printer driver fallback backend using Qt QPrinter/QPainter."""

from __future__ import annotations

import logging
from typing import Optional

from PySide6.QtCore import QMarginsF, QRectF, QSizeF
from PySide6.QtGui import QImage, QPageLayout, QPageSize, QPainter
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo

from models.colour import ColourResolution
from models.exceptions import PrinterError, PrinterNotFoundError
from models.layout import LayoutConfig, StickerLayoutPlan
from models.printer import PrintExecutionResult, PrinterConfig
from models.product import ProductRecord, StickerLine
from printer.base_printer import BasePrinter
from services.layout_service import LayoutService
from services.preview_service import PreviewService

logger = logging.getLogger("smartlabel.printer.windows")


class WindowsDriverPrinter(BasePrinter):
    """Renders exact StickerLayoutPlan image through standard Windows GDI/Qt printer drivers."""

    def __init__(self, preview_service: Optional[PreviewService] = None) -> None:
        self._preview = preview_service or PreviewService()

    @property
    def backend_name(self) -> str:
        return "Windows Driver"

    def print_sticker(
        self,
        plan: StickerLayoutPlan,
        quantity: int,
        config: PrinterConfig,
    ) -> PrintExecutionResult:
        if config.simulate_if_no_printer and not config.printer_name.strip():
            return PrintExecutionResult(
                success=True,
                printer_name="Simulated Windows Printer",
                backend_used=f"{self.backend_name} [Simulation]",
                quantity=quantity,
                message=f"Simulated {quantity} sticker(s) via Windows Driver for Plan '{plan.plan_no}'.",
            )

        target_name = config.printer_name.strip()
        if not target_name:
            raise PrinterNotFoundError("No printer selected. Configure a printer in Printer Settings.")

        printer_info = next(
            (p for p in QPrinterInfo.availablePrinters() if p.printerName() == target_name),
            None,
        )
        if printer_info is None:
            raise PrinterNotFoundError(f"Windows printer '{target_name}' was not found.")

        qprinter = QPrinter(printer_info, QPrinter.PrinterMode.HighResolution)
        page_size = QPageSize(
            QSizeF(config.label_width_mm, config.label_height_mm),
            QPageSize.Unit.Millimeter,
            "SmartLabel_100x60",
        )
        layout = QPageLayout(
            page_size,
            QPageLayout.Orientation.Landscape,
            QMarginsF(0, 0, 0, 0),
            QPageLayout.Unit.Millimeter,
        )
        qprinter.setPageLayout(layout)
        qprinter.setFullPage(True)
        qprinter.setCopyCount(quantity)
        qprinter.setDocName(f"SmartLabel-{plan.plan_no}")

        px_per_mm = max(8.0, float(config.dpi) / 25.4)
        mono_img = self._preview.render_sticker_image(
            plan=plan,
            px_per_mm=px_per_mm,
            show_guides=False,
            monochrome_mode=config.monochrome_mode,
        ).convert("RGB")

        qimg = QImage(
            mono_img.tobytes("raw", "RGB"),
            mono_img.width,
            mono_img.height,
            mono_img.width * 3,
            QImage.Format.Format_RGB888,
        ).copy()

        painter = QPainter()
        if not painter.begin(qprinter):
            raise PrinterError(
                f"Could not start print job on Windows driver '{target_name}'."
            )

        try:
            page_rect = qprinter.pageRect(QPrinter.Unit.DevicePixel)
            dpi_x = max(72, qprinter.logicalDpiX())
            dpi_y = max(72, qprinter.logicalDpiY())
            off_x_px = (config.offset_x_mm / 25.4) * dpi_x
            off_y_px = (config.offset_y_mm / 25.4) * dpi_y
            dest_rect = QRectF(
                page_rect.x() + off_x_px,
                page_rect.y() + off_y_px,
                page_rect.width(),
                page_rect.height(),
            )
            painter.drawImage(dest_rect, qimg)
        finally:
            painter.end()

        logger.info("Submitted %d copies via Windows Driver to '%s'.", quantity, target_name)
        return PrintExecutionResult(
            success=True,
            printer_name=target_name,
            backend_used=self.backend_name,
            quantity=quantity,
            message=f"Submitted {quantity} sticker(s) via Windows Driver to '{target_name}'.",
        )

    def test_print(self, config: PrinterConfig) -> PrintExecutionResult:
        test_product = ProductRecord(
            plan_no="TEST-WIN",
            product_name="Windows Driver 100x60 Test",
            sticker_code="04",
            raw_lines=["SMARTLABEL DRIVER TEST", "100 x 60 MM LANDSCAPE", None, None, None, None],
            populated_lines=[
                StickerLine(line_number=1, text="SMARTLABEL DRIVER TEST"),
                StickerLine(line_number=2, text="100 x 60 MM LANDSCAPE"),
            ],
            source_name="Diagnostic",
        )
        colour = ColourResolution(
            sticker_code="04",
            found=True,
            colour_name="Black",
            hex_code="#000000",
            contrast_text_hex="#FFFFFF",
        )
        plan = LayoutService().compute_layout(test_product, colour, LayoutConfig())
        return self.print_sticker(plan=plan, quantity=1, config=config)
