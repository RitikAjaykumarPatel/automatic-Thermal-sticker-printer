"""Model-independent TSPL2 command generator and raw Windows spooler sender."""

from __future__ import annotations

import logging
from typing import Optional

from PIL import Image

from models.exceptions import PrinterError, PrinterNotFoundError
from models.layout import LayoutConfig, StickerLayoutPlan
from models.printer import MediaSensorType, PrintExecutionResult, PrinterConfig
from models.product import ProductRecord, StickerLine
from printer.base_printer import BasePrinter
from services.layout_service import LayoutService
from services.preview_service import PreviewService

logger = logging.getLogger("smartlabel.printer.tsc")


def _mm_to_dots(mm: float, dpi: int) -> int:
    dots_per_mm = 8.0 if dpi == 203 else (dpi / 25.4)
    return round(mm * dots_per_mm)


def _pack_tspl_bitmap(gray_img: Image.Image) -> tuple[int, int, bytes]:
    """Pack grayscale image into TSPL BITMAP bytes (0=black dot, 1=white/no dot)."""
    bw = gray_img.convert("L")
    width, height = bw.size
    width_bytes = (width + 7) // 8
    pixels = bw.tobytes()

    out = bytearray(width_bytes * height)
    for y in range(height):
        row_offset = y * width
        out_row = y * width_bytes
        for bx in range(width_bytes):
            byte_val = 0
            for bit in range(8):
                px_x = bx * 8 + bit
                if px_x >= width or pixels[row_offset + px_x] >= 160:
                    byte_val |= 1 << (7 - bit)
            out[out_row + bx] = byte_val
    return width_bytes, height, bytes(out)


class TSCPrinter(BasePrinter):
    """Generates TSPL2 commands from StickerLayoutPlan and sends raw data to Windows spooler."""

    def __init__(self, preview_service: Optional[PreviewService] = None) -> None:
        self._preview = preview_service or PreviewService()

    @property
    def backend_name(self) -> str:
        return "TSPL2 (RAW)"

    def build_setup_header(self, config: PrinterConfig) -> list[str]:
        """Build model-independent TSPL2 media, sensor, speed, density, and offset commands."""
        lines: list[str] = [
            f"SIZE {config.label_width_mm:g} mm,{config.label_height_mm:g} mm",
        ]
        if config.sensor_type == MediaSensorType.GAP:
            lines.append(f"GAP {config.gap_mm:g} mm,0 mm")
        elif config.sensor_type == MediaSensorType.BLACK_MARK:
            lines.append(f"BLINE {config.black_mark_mm:g} mm,0 mm")
        else:
            lines.append("GAP 0 mm,0 mm")

        offset_x_dots = _mm_to_dots(config.offset_x_mm, config.dpi)
        offset_y_dots = _mm_to_dots(config.offset_y_mm, config.dpi)

        lines.extend(
            [
                f"SPEED {config.speed}",
                f"DENSITY {config.darkness}",
                "DIRECTION 1,0",
                f"REFERENCE {offset_x_dots},{offset_y_dots}",
                "CLS",
            ]
        )
        return lines

    def build_tspl_payload(
        self,
        plan: StickerLayoutPlan,
        quantity: int,
        config: PrinterConfig,
    ) -> tuple[bytes, str]:
        """Return (raw_tspl_bytes, human_readable_tspl_summary) using exact shared rendering."""
        dots_per_mm = 8.0 if config.dpi == 203 else (config.dpi / 25.4)
        mono_img = self._preview.render_sticker_image(
            plan=plan,
            px_per_mm=dots_per_mm,
            show_guides=False,
            for_thermal_print=True,
        )
        width_bytes, height_px, bitmap_bytes = _pack_tspl_bitmap(mono_img)

        header_lines = self.build_setup_header(config)
        text_summary = "\n".join(
            [
                *header_lines,
                f"BITMAP 0,0,{width_bytes},{height_px},0,<{len(bitmap_bytes)} bytes>",
                f"PRINT {quantity},1",
            ]
        )

        prefix = ("\r\n".join(header_lines) + f"\r\nBITMAP 0,0,{width_bytes},{height_px},0,").encode(
            "ascii"
        )
        suffix = f"\r\nPRINT {quantity},1\r\n".encode("ascii")
        raw_payload = prefix + bitmap_bytes + suffix
        return raw_payload, text_summary

    def build_tspl_vector_preview(
        self,
        plan: StickerLayoutPlan,
        quantity: int,
        config: PrinterConfig,
    ) -> str:
        """Generate diagnostic TSPL summary showing exact coordinates of all 3 zones."""
        lines = self.build_setup_header(config)
        lines.append(
            f"; Zone 1 Header: x=0 y=0 w={plan.header_width_mm:g}mm h={plan.header_height_mm:g}mm"
        )
        lines.append(
            f"; Zone 2 Body: x={plan.body_x_mm:g}mm y={plan.body_top_mm:g}mm "
            f"w={plan.body_width_mm:g}mm h={plan.body_height_mm:g}mm"
        )
        if plan.barcode_zone and plan.barcode_zone.active:
            bz = plan.barcode_zone
            lines.append(
                f"; Zone 3 Barcode ({bz.format.value.upper()} {bz.rotation.value}deg): "
                f"x={bz.zone_x_mm:g}mm y={bz.zone_y_mm:g}mm w={bz.zone_width_mm:g}mm h={bz.zone_height_mm:g}mm "
                f"data='{bz.data}'"
            )

        for item in plan.lines:
            x_dots = max(0, _mm_to_dots(item.text_x_mm, config.dpi))
            y_dots = max(0, _mm_to_dots(item.text_y_mm, config.dpi))
            h_pts = max(8, round(item.font_height_mm * 2.83465))
            x_scale = max(1, round(item.font_width_scale, 2))
            safe_txt = item.text.replace('"', "'")
            lines.append(f'TEXT {x_dots},{y_dots},"0",0,{h_pts},{x_scale},"{safe_txt}"')
        if plan.barcode_zone and plan.barcode_zone.active:
            bz = plan.barcode_zone
            bx = max(0, _mm_to_dots(bz.draw_x_mm, config.dpi))
            by = max(0, _mm_to_dots(bz.draw_y_mm, config.dpi))
            lines.append(f"; Rendered via BITMAP for exact WYSIWYG parity at ({bx},{by}) dots")
        lines.append(f"PRINT {quantity},1")
        return "\n".join(lines)

    def build_calibration_payload(self, config: PrinterConfig) -> bytes:
        """Build TSPL media sensor auto-calibration command sequence."""
        cmds = [
            f"SIZE {config.label_width_mm:g} mm,{config.label_height_mm:g} mm",
        ]
        if config.sensor_type == MediaSensorType.BLACK_MARK:
            cmds.append(f"BLINE {config.black_mark_mm:g} mm,0 mm")
            cmds.append("GAPDETECT")
        else:
            cmds.append(f"GAP {config.gap_mm:g} mm,0 mm")
            cmds.append("GAPDETECT")
        return ("\r\n".join(cmds) + "\r\n").encode("ascii")

    def send_raw_bytes(self, printer_name: str, payload: bytes, doc_title: str = "SmartLabel Job") -> None:
        """Send raw TSPL bytes through the Windows print spooler."""
        if not printer_name.strip():
            raise PrinterNotFoundError("No printer selected. Configure a printer in Printer Settings.")

        try:
            import win32print  # type: ignore[import-untyped]
        except ImportError as exc:
            raise PrinterError(
                "Windows raw printing support (pywin32) is unavailable.",
                details=str(exc),
            ) from exc

        handle = None
        try:
            handle = win32print.OpenPrinter(printer_name)
        except Exception as exc:
            raise PrinterNotFoundError(
                f"Could not open printer '{printer_name}'. Verify it is installed and connected.",
                details=str(exc),
            ) from exc

        try:
            job_id = win32print.StartDocPrinter(handle, 1, (doc_title, None, "RAW"))
            try:
                win32print.StartPagePrinter(handle)
                win32print.WritePrinter(handle, payload)
                win32print.EndPagePrinter(handle)
            finally:
                win32print.EndDocPrinter(handle)
            logger.info("Sent %d TSPL bytes to '%s' (spool job %s).", len(payload), printer_name, job_id)
        except Exception as exc:
            raise PrinterError(
                f"Failed to send print data to '{printer_name}'.",
                details=str(exc),
            ) from exc
        finally:
            if handle is not None:
                try:
                    win32print.ClosePrinter(handle)
                except Exception:
                    pass

    def calibrate(self, config: PrinterConfig) -> PrintExecutionResult:
        payload = self.build_calibration_payload(config)
        self.send_raw_bytes(config.printer_name, payload, doc_title="SmartLabel Calibration")
        return PrintExecutionResult(
            success=True,
            printer_name=config.printer_name,
            backend_used=self.backend_name,
            quantity=1,
            message=f"Calibration command sent to '{config.printer_name}'.",
            tspl_preview=payload.decode("ascii", errors="replace"),
        )

    def print_sticker(
        self,
        plan: StickerLayoutPlan,
        quantity: int,
        config: PrinterConfig,
    ) -> PrintExecutionResult:
        payload, summary = self.build_tspl_payload(plan=plan, quantity=quantity, config=config)
        if config.simulate_if_no_printer and not config.printer_name.strip():
            return PrintExecutionResult(
                success=True,
                printer_name="Simulated Thermal Printer",
                backend_used=f"{self.backend_name} [Simulation]",
                quantity=quantity,
                message=f"Simulated {quantity} sticker(s) for Item No. '{plan.item_no}' (no hardware connected).",
                tspl_preview=summary,
            )

        self.send_raw_bytes(
            config.printer_name,
            payload,
            doc_title=f"SmartLabel-{plan.item_no}x{quantity}",
        )
        return PrintExecutionResult(
            success=True,
            printer_name=config.printer_name,
            backend_used=self.backend_name,
            quantity=quantity,
            message=f"Submitted {quantity} sticker(s) for Item No. '{plan.item_no}' to '{config.printer_name}'.",
            tspl_preview=summary,
        )

    def test_print(self, config: PrinterConfig) -> PrintExecutionResult:
        test_product = ProductRecord(
            item_no="TEST-000",
            product_name="TSC 100x60 Three-Zone Test Label",
            barcode_no="123456789012",
            barcode_from_master=True,
            barcode_status="valid",
            raw_lines=[
                "SMARTLABEL TEST PRINT",
                "100 x 60 MM LANDSCAPE",
                f"DPI {config.dpi} | SPD {config.speed} | DEN {config.darkness}",
                "THREE-ZONE MONOCHROME LAYOUT",
                None,
                None,
            ],
            populated_lines=[
                StickerLine(line_number=1, text="SMARTLABEL TEST PRINT"),
                StickerLine(line_number=2, text="100 x 60 MM LANDSCAPE"),
                StickerLine(line_number=3, text=f"DPI {config.dpi} | SPD {config.speed} | DEN {config.darkness}"),
                StickerLine(line_number=4, text="THREE-ZONE MONOCHROME LAYOUT"),
            ],
            source_name="Diagnostic",
        )
        plan = LayoutService().compute_layout(test_product, LayoutConfig())
        return self.print_sticker(plan=plan, quantity=1, config=config)
