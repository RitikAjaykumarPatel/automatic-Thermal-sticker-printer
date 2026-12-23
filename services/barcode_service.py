"""Barcode validation, quiet-zone calculation, and crisp thermal image generation."""

from __future__ import annotations

import logging
import re
from typing import Optional

import barcode
from barcode.writer import ImageWriter
from PIL import Image, ImageDraw
import qrcode
from qrcode.constants import ERROR_CORRECT_M

from config.constants import MIN_SAFE_BARCODE_HEIGHT_MM, MIN_SAFE_MODULE_WIDTH_MM, MIN_SAFE_QUIET_ZONE_MM
from models.exceptions import BarcodeValidationError
from models.layout import BarcodeConfig, BarcodeFormat, BarcodeRotation

logger = logging.getLogger("smartlabel.barcode")

_CODE39_RE = re.compile(r"^[0-9A-Z\-\.\ \$\/\+\%]+$")
_DIGITS_RE = re.compile(r"^[0-9]+$")

# Standard GS1 UPC-A / EAN-13 digit encodings (7 modules each)
_UPCA_L_CODES = {
    "0": "0001101",
    "1": "0011001",
    "2": "0010011",
    "3": "0111101",
    "4": "0100011",
    "5": "0110001",
    "6": "0101111",
    "7": "0111011",
    "8": "0110111",
    "9": "0001011",
}
_UPCA_R_CODES = {
    "0": "1110010",
    "1": "1100110",
    "2": "1101100",
    "3": "1000010",
    "4": "1011100",
    "5": "1001110",
    "6": "1010000",
    "7": "1000100",
    "8": "1001000",
    "9": "1110100",
}


def compute_upca_checksum(first_11_digits: str) -> str:
    """Compute the standard GS1 UPC-A check digit for 11 numeric digits."""
    if len(first_11_digits) != 11 or not _DIGITS_RE.match(first_11_digits):
        raise BarcodeValidationError("UPC-A checksum requires exactly 11 digits.")
    odd_sum = sum(int(first_11_digits[i]) for i in range(0, 11, 2))
    even_sum = sum(int(first_11_digits[i]) for i in range(1, 11, 2))
    total = odd_sum * 3 + even_sum
    check = (10 - (total % 10)) % 10
    return str(check)


def encode_upca_pattern(digits_12: str) -> str:
    """Encode a validated 12-digit UPC-A string into its 95-module GS1 bar pattern."""
    if len(digits_12) != 12 or not _DIGITS_RE.match(digits_12):
        raise BarcodeValidationError("UPC-A encoding requires exactly 12 numeric digits.")
    left = "".join(_UPCA_L_CODES[ch] for ch in digits_12[:6])
    right = "".join(_UPCA_R_CODES[ch] for ch in digits_12[6:])
    return f"101{left}01010{right}101"


def compute_ean13_checksum(first_12_digits: str) -> str:
    """Compute the standard GS1 EAN-13 check digit for 12 numeric digits."""
    if len(first_12_digits) != 12 or not _DIGITS_RE.match(first_12_digits):
        raise BarcodeValidationError("EAN-13 checksum requires exactly 12 digits.")
    total = sum(
        int(ch) * (1 if idx % 2 == 0 else 3)
        for idx, ch in enumerate(first_12_digits)
    )
    check = (10 - (total % 10)) % 10
    return str(check)


def validate_barcode_data(data: str, fmt: BarcodeFormat) -> tuple[bool, Optional[str]]:
    """Validate assigned company Barcode No. without modifying or fabricating values."""
    cleaned = (data or "").strip()
    if not cleaned:
        return False, "Barcode No. is empty."

    if fmt == BarcodeFormat.CODE128:
        if any(ord(ch) < 32 or ord(ch) > 126 for ch in cleaned):
            return False, "Code 128 supports printable ASCII characters only."
        return True, None

    if fmt == BarcodeFormat.CODE39:
        upper = cleaned.upper()
        if cleaned != upper:
            return False, "Code 39 only supports uppercase A–Z, digits 0–9, and - . space $ / + %."
        if not _CODE39_RE.match(cleaned):
            return False, "Code 39 contains unsupported characters."
        return True, None

    if fmt == BarcodeFormat.UPCA:
        if not _DIGITS_RE.match(cleaned):
            return False, "UPC-A must contain numeric digits (0–9) only."
        if len(cleaned) != 12:
            return False, f"UPC-A requires exactly 12 digits (got {len(cleaned)}). Do not pad or truncate."
        expected = compute_upca_checksum(cleaned[:11])
        if cleaned[11] != expected:
            return (
                False,
                f"UPC-A check digit mismatch: expected '{expected}', got '{cleaned[11]}'.",
            )
        return True, None

    if fmt == BarcodeFormat.EAN13:
        if not _DIGITS_RE.match(cleaned):
            return False, "EAN-13 must contain digits only."
        if len(cleaned) != 13:
            return False, f"EAN-13 requires exactly 13 digits (got {len(cleaned)})."
        expected = compute_ean13_checksum(cleaned[:12])
        if cleaned[12] != expected:
            return (
                False,
                f"EAN-13 check digit mismatch: expected '{expected}', got '{cleaned[12]}'.",
            )
        return True, None

    if fmt == BarcodeFormat.QR:
        if len(cleaned) > 500:
            return False, "QR Code data exceeds safe label density limit (500 chars)."
        return True, None

    return False, f"Unsupported barcode format: {fmt.value}"


def estimate_linear_modules(data: str, fmt: BarcodeFormat) -> int:
    """Estimate total bar modules (excluding quiet zones) for safe-fit validation."""
    n = len(data)
    if fmt == BarcodeFormat.CODE128:
        # Start(11) + data(~11 per char, tighter for pure digits in Code128C) + check(11) + stop(13)
        if _DIGITS_RE.match(data) and n >= 4:
            pairs = (n + 1) // 2
            return 11 + pairs * 11 + 11 + 13
        return 11 + n * 11 + 11 + 13
    if fmt == BarcodeFormat.CODE39:
        # Start/Stop + each char ~= 16 narrow modules
        return (n + 2) * 16
    if fmt in (BarcodeFormat.UPCA, BarcodeFormat.EAN13):
        return 95
    if fmt == BarcodeFormat.QR:
        # Conservative Version 2-4 estimate depending on length
        if n <= 25:
            return 25
        if n <= 47:
            return 29
        return 33
    return max(40, n * 11)


def assess_barcode_fit(
    data: str,
    config: BarcodeConfig,
    zone_width_mm: float,
    zone_height_mm: float,
) -> tuple[bool, float, Optional[str]]:
    """Verify whether the barcode fits inside Zone 3 without falling below scannable limits.

    Returns (fits_safely, effective_module_width_mm, warning_message).
    """
    valid, err = validate_barcode_data(data, config.format)
    if not valid:
        return False, config.module_width_mm, err

    warnings: list[str] = []
    if config.quiet_zone_mm < MIN_SAFE_QUIET_ZONE_MM:
        warnings.append(
            f"Quiet zone ({config.quiet_zone_mm:.1f} mm) is below recommended minimum "
            f"({MIN_SAFE_QUIET_ZONE_MM:.1f} mm)."
        )

    avail_w = max(2.0, zone_width_mm - 2.0 * config.margin_side_mm)
    avail_h = max(2.0, zone_height_mm - config.margin_top_mm - config.margin_bottom_mm)

    if config.format == BarcodeFormat.QR:
        modules = estimate_linear_modules(data, config.format)
        max_side = min(avail_w, avail_h) - 2.0 * config.quiet_zone_mm
        if config.show_human_readable:
            max_side -= 3.2
        eff_mod = max_side / max(1, modules)
        if eff_mod < MIN_SAFE_MODULE_WIDTH_MM:
            warnings.append(
                f"QR Code module width ({eff_mod:.2f} mm) is below safe thermal limit "
                f"({MIN_SAFE_MODULE_WIDTH_MM:.2f} mm). Increase Zone 3 width or shorten data."
            )
            return False, max(0.1, eff_mod), " ".join(warnings)
        return len(warnings) == 0, eff_mod, (" ".join(warnings) if warnings else None)

    is_vertical = config.rotation in (BarcodeRotation.DEG_90_CCW, BarcodeRotation.DEG_90_CW)
    along_len_mm = avail_h if is_vertical else avail_w
    across_h_mm = avail_w if is_vertical else avail_h

    if config.barcode_length_mm is not None:
        along_len_mm = min(along_len_mm, config.barcode_length_mm)

    hri_reserve_mm = 3.2 if config.show_human_readable else 0.0
    bar_height_mm = across_h_mm - hri_reserve_mm
    if config.barcode_thickness_mm is not None:
        bar_height_mm = min(bar_height_mm, config.barcode_thickness_mm)

    usable_along_mm = along_len_mm - 2.0 * config.quiet_zone_mm
    modules = estimate_linear_modules(data, config.format)
    needed_min_len = modules * MIN_SAFE_MODULE_WIDTH_MM
    if config.format == BarcodeFormat.UPCA:
        # UPC-A requires 9X quiet zones on each side for reliable scanning
        min_qz_mm = max(config.quiet_zone_mm, 9.0 * MIN_SAFE_MODULE_WIDTH_MM)
        usable_along_mm = along_len_mm - 2.0 * min_qz_mm

    if usable_along_mm < needed_min_len:
        eff_mod = max(0.05, usable_along_mm / max(1, modules))
        warnings.append(
            f"Barcode '{data}' needs at least {needed_min_len + 2.0 * config.quiet_zone_mm:.1f} mm "
            f"length for reliable scanning at 203 DPI, but only {along_len_mm:.1f} mm is available."
        )
        return False, eff_mod, " ".join(warnings)

    if bar_height_mm < MIN_SAFE_BARCODE_HEIGHT_MM:
        warnings.append(
            f"Barcode bar height ({bar_height_mm:.1f} mm) is below safe minimum "
            f"({MIN_SAFE_BARCODE_HEIGHT_MM:.1f} mm). Increase Zone 3 width."
        )
        return False, min(config.module_width_mm, usable_along_mm / max(1, modules)), " ".join(warnings)

    eff_mod = min(config.module_width_mm, usable_along_mm / max(1, modules))
    return len(warnings) == 0, max(MIN_SAFE_MODULE_WIDTH_MM, eff_mod), (" ".join(warnings) if warnings else None)


class BarcodeService:
    """Renders monochrome, scannable barcodes into PIL images for Zone 3."""

    def render_barcode_image(
        self,
        data: str,
        config: BarcodeConfig,
        target_width_px: int,
        target_height_px: int,
        px_per_mm: float,
    ) -> Image.Image:
        """Render a crisp 1-bit-friendly monochrome barcode rotated per config."""
        valid, err = validate_barcode_data(data, config.format)
        if not valid:
            raise BarcodeValidationError(err or "Invalid barcode data.")

        is_vertical = config.rotation in (BarcodeRotation.DEG_90_CCW, BarcodeRotation.DEG_90_CW)
        if config.format == BarcodeFormat.QR:
            unrot_w = max(24, target_width_px)
            unrot_h = max(24, target_height_px)
            raw_img = self._render_qr(data, config, unrot_w, unrot_h, px_per_mm)
        else:
            unrot_w = max(32, target_height_px if is_vertical else target_width_px)
            unrot_h = max(24, target_width_px if is_vertical else target_height_px)
            raw_img = self._render_linear(data, config, unrot_w, unrot_h, px_per_mm)

        # Rotate strictly using nearest-neighbor / exact right angles to keep razor-sharp bar edges
        if config.rotation == BarcodeRotation.DEG_90_CCW:
            return raw_img.rotate(90, expand=True)
        if config.rotation == BarcodeRotation.DEG_180:
            return raw_img.rotate(180, expand=True)
        if config.rotation == BarcodeRotation.DEG_90_CW:
            return raw_img.rotate(270, expand=True)
        return raw_img

    def _render_linear(
        self,
        data: str,
        config: BarcodeConfig,
        width_px: int,
        height_px: int,
        px_per_mm: float,
    ) -> Image.Image:
        """Draw crisp pixel-aligned bars for Code 128, Code 39, UPC-A, or EAN-13."""
        if config.format == BarcodeFormat.UPCA:
            return self._render_upca(data, config, width_px, height_px, px_per_mm)

        sym_map = {
            BarcodeFormat.CODE128: "code128",
            BarcodeFormat.CODE39: "code39",
            BarcodeFormat.EAN13: "ean13",
        }
        barcode_cls = barcode.get_barcode_class(sym_map[config.format])
        # For EAN-13 python-barcode expects 12 digits or 13 digits; it preserves exact verified value.
        bc_input = data[:12] if config.format == BarcodeFormat.EAN13 else data
        bc_kwargs = {"add_checksum": False} if config.format == BarcodeFormat.CODE39 else {}
        bc = barcode_cls(bc_input, writer=ImageWriter(), **bc_kwargs)

        # Generate raw binary pattern strings directly from python-barcode so we control pixel snapping
        code_lines = bc.build()
        pattern = code_lines[0] if code_lines else ""
        if not pattern:
            raise BarcodeValidationError(f"Failed to encode '{data}' as {config.format.value}.")

        canvas = Image.new("RGB", (width_px, height_px), "#FFFFFF")
        draw = ImageDraw.Draw(canvas)

        quiet_px = max(4, round(config.quiet_zone_mm * px_per_mm))
        usable_w = max(len(pattern), width_px - 2 * quiet_px)
        bar_area_h = height_px
        hri_h = 0
        font = None
        if config.show_human_readable:
            from services.layout_service import load_pil_font

            hri_font_px = max(8, min(int(height_px * 0.24), round(2.7 * px_per_mm)))
            font = load_pil_font("Consolas", True, hri_font_px)
            hri_h = hri_font_px + max(2, round(0.5 * px_per_mm))
            bar_area_h = max(12, height_px - hri_h)

        # Integer module width when possible for crisp thermal printing without aliasing
        desired_mod_px = max(1.0, config.module_width_mm * px_per_mm)
        max_fit_mod_px = usable_w / max(1, len(pattern))
        if max_fit_mod_px >= 1.0:
            mod_px = max(1, min(int(max_fit_mod_px), max(1, round(desired_mod_px))))
            # Maximize readability inside safe bounds if desired fits comfortably
            if mod_px < 2 and max_fit_mod_px >= 2.0:
                mod_px = 2
            total_bars_w = len(pattern) * mod_px
            start_x = max(0, (width_px - total_bars_w) // 2)
            for idx, bit in enumerate(pattern):
                if bit == "1":
                    x0 = start_x + idx * mod_px
                    draw.rectangle([x0, 0, x0 + mod_px - 1, bar_area_h - 1], fill="#000000")
        else:
            # Below 1 px/module: still draw proportional bars (warning already raised by layout engine)
            scale = usable_w / max(1, len(pattern))
            start_x = quiet_px
            for idx, bit in enumerate(pattern):
                if bit == "1":
                    x0 = round(start_x + idx * scale)
                    x1 = max(x0, round(start_x + (idx + 1) * scale) - 1)
                    draw.rectangle([x0, 0, x1, bar_area_h - 1], fill="#000000")

        if config.show_human_readable and font is not None:
            bbox = font.getbbox(data)
            tw = max(1, bbox[2] - bbox[0])
            th = max(1, bbox[3] - bbox[1])
            tx = max(0, (width_px - tw) // 2 - bbox[0])
            ty = bar_area_h + max(0, (hri_h - th) // 2 - bbox[1])
            draw.text((tx, ty), data, font=font, fill="#000000")

        return canvas

    def _render_upca(
        self,
        data: str,
        config: BarcodeConfig,
        width_px: int,
        height_px: int,
        px_per_mm: float,
    ) -> Image.Image:
        """Render undistorted GS1 UPC-A with extended guard bars, quiet zones, and HRI digits."""
        pattern = encode_upca_pattern(data)  # Always 95 modules
        num_modules = len(pattern)
        canvas = Image.new("RGB", (width_px, height_px), "#FFFFFF")
        draw = ImageDraw.Draw(canvas)

        # UPC-A requires 9X quiet zones on each side; never distort module widths unevenly
        min_quiet_px = max(4, round(config.quiet_zone_mm * px_per_mm))
        usable_w = max(1, width_px - 2 * min_quiet_px)

        hri_h = 0
        font = None
        if config.show_human_readable:
            from services.layout_service import load_pil_font

            hri_font_px = max(8, min(int(height_px * 0.24), round(2.7 * px_per_mm)))
            font = load_pil_font("Consolas", True, hri_font_px)
            hri_h = hri_font_px + max(2, round(0.5 * px_per_mm))

        data_bar_h = max(12, height_px - hri_h)
        guard_extend_px = min(max(3, round(1.2 * px_per_mm)), max(0, hri_h // 2)) if hri_h else 0
        guard_bar_h = min(height_px - 1, data_bar_h + guard_extend_px)

        # Guard bar module index ranges:
        # start guard (0..2), left first digit (3..9), center guard (45..49),
        # right check digit (85..91), end guard (92..94)
        def is_guard_module(i: int) -> bool:
            return (0 <= i <= 9) or (45 <= i <= 49) or (85 <= i <= 94)

        # Choose uniform integer module width preserving authentic 1X proportions and quiet zones
        desired_mod_px = max(1.0, config.module_width_mm * px_per_mm)
        max_fit_with_9x = width_px // (num_modules + 18)  # 9X quiet zone on left and right
        max_fit_with_cfg = usable_w // num_modules
        max_fit_mod_px = max(1, min(max_fit_with_cfg, max_fit_with_9x)) if max_fit_with_9x >= 1 else max_fit_with_cfg

        if max_fit_mod_px >= 1:
            mod_px = max(1, min(int(max_fit_mod_px), max(1, round(desired_mod_px))))
            if mod_px < 2 and max_fit_mod_px >= 2:
                mod_px = 2
            total_bars_w = num_modules * mod_px
            start_x = max(0, (width_px - total_bars_w) // 2)
            for idx, bit in enumerate(pattern):
                if bit == "1":
                    x0 = start_x + idx * mod_px
                    bar_h = guard_bar_h if (config.show_human_readable and is_guard_module(idx)) else data_bar_h
                    draw.rectangle([x0, 0, x0 + mod_px - 1, bar_h - 1], fill="#000000")

            if config.show_human_readable and font is not None:
                left_grp = data[1:6]
                right_grp = data[6:11]
                first_d = data[0]
                check_d = data[11]
                text_y_base = data_bar_h + max(1, round(0.25 * px_per_mm))

                def _draw_centered(txt: str, cx: float) -> None:
                    bb = font.getbbox(txt)
                    tw = max(1, bb[2] - bb[0])
                    tx = max(0, min(width_px - tw, round(cx - tw / 2.0))) - bb[0]
                    ty = max(0, min(height_px - (bb[3] - bb[1]) - 1, text_y_base)) - bb[1]
                    draw.text((tx, ty), txt, font=font, fill="#000000")

                # Left/right groups sit strictly between guard bars (modules 10..44 and 50..84)
                left_cx = start_x + 27.5 * mod_px
                right_cx = start_x + 67.5 * mod_px
                _draw_centered(left_grp, left_cx)
                _draw_centered(right_grp, right_cx)

                # System & check digits sit in the outer quiet zones if space allows
                if start_x >= 6 * mod_px:
                    _draw_centered(first_d, max(4, start_x - 4.5 * mod_px))
                    _draw_centered(check_d, min(width_px - 4, start_x + total_bars_w + 4.5 * mod_px))
        else:
            # Extremely narrow target: still preserve uniform proportions without horizontal distortion
            scale = usable_w / float(num_modules)
            start_x = min_quiet_px
            for idx, bit in enumerate(pattern):
                if bit == "1":
                    x0 = round(start_x + idx * scale)
                    x1 = max(x0, round(start_x + (idx + 1) * scale) - 1)
                    draw.rectangle([x0, 0, x1, data_bar_h - 1], fill="#000000")
            if config.show_human_readable and font is not None:
                bb = font.getbbox(data)
                tw = max(1, bb[2] - bb[0])
                th = max(1, bb[3] - bb[1])
                tx = max(0, (width_px - tw) // 2 - bb[0])
                ty = data_bar_h + max(0, (hri_h - th) // 2 - bb[1])
                draw.text((tx, ty), data, font=font, fill="#000000")

        return canvas

    def _render_qr(
        self,
        data: str,
        config: BarcodeConfig,
        width_px: int,
        height_px: int,
        px_per_mm: float,
    ) -> Image.Image:
        """Render crisp monochrome QR code with quiet zone and optional caption."""
        canvas = Image.new("RGB", (width_px, height_px), "#FFFFFF")
        draw = ImageDraw.Draw(canvas)

        hri_h = 0
        font = None
        if config.show_human_readable:
            from services.layout_service import load_pil_font

            hri_font_px = max(8, min(int(height_px * 0.14), round(2.5 * px_per_mm)))
            font = load_pil_font("Consolas", True, hri_font_px)
            hri_h = hri_font_px + max(2, round(0.4 * px_per_mm))

        qr = qrcode.QRCode(
            version=None,
            error_correction=ERROR_CORRECT_M,
            box_size=1,
            border=0,
        )
        qr.add_data(data)
        qr.make(fit=True)
        matrix = qr.get_matrix()
        modules = len(matrix)

        quiet_px = max(4, round(config.quiet_zone_mm * px_per_mm))
        avail_w = max(modules, width_px - 2 * quiet_px)
        avail_h = max(modules, height_px - hri_h - 2 * quiet_px)
        side = min(avail_w, avail_h)
        mod_px = max(1, side // max(1, modules))
        qr_px = mod_px * modules
        start_x = (width_px - qr_px) // 2
        start_y = max(0, (height_px - hri_h - qr_px) // 2)

        for r_idx, row in enumerate(matrix):
            y0 = start_y + r_idx * mod_px
            for c_idx, cell in enumerate(row):
                if cell:
                    x0 = start_x + c_idx * mod_px
                    draw.rectangle([x0, y0, x0 + mod_px - 1, y0 + mod_px - 1], fill="#000000")

        if config.show_human_readable and font is not None:
            caption = data if len(data) <= 22 else data[:19] + "..."
            bbox = font.getbbox(caption)
            tw = max(1, bbox[2] - bbox[0])
            th = max(1, bbox[3] - bbox[1])
            tx = max(0, (width_px - tw) // 2 - bbox[0])
            ty = min(height_px - th - 1, start_y + qr_px + max(2, (hri_h - th) // 2) - bbox[1])
            draw.text((tx, max(0, ty)), caption, font=font, fill="#000000")

        return canvas
