"""Intelligent three-zone monochrome sticker layout engine (100 x 60 mm)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

from PIL import ImageFont

from models.layout import (
    BarcodeLayoutZone,
    BarcodePosition,
    LayoutConfig,
    LineOffset,
    RenderedLineLayout,
    StickerLayoutPlan,
    TextAlignment,
    VerticalAlignment,
)
from models.product import ProductRecord, StickerLine

# High-resolution measurement grid (12 px/mm ~= 304.8 DPI) for sub-0.1 mm accuracy
MEASURE_PX_PER_MM = 12.0

_FONT_FILE_CANDIDATES: dict[tuple[str, bool, bool], list[str]] = {
    ("arial", False, False): ["arial.ttf", "LiberationSans-Regular.ttf", "DejaVuSans.ttf"],
    ("arial", True, False): ["arialbd.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"],
    ("arial", False, True): ["ariali.ttf", "LiberationSans-Italic.ttf", "DejaVuSans-Oblique.ttf"],
    ("arial", True, True): ["arialbi.ttf", "LiberationSans-BoldItalic.ttf", "DejaVuSans-BoldOblique.ttf"],
    ("calibri", False, False): ["calibri.ttf", "arial.ttf"],
    ("calibri", True, False): ["calibrib.ttf", "arialbd.ttf"],
    ("calibri", False, True): ["calibrii.ttf", "ariali.ttf"],
    ("calibri", True, True): ["calibriz.ttf", "arialbi.ttf"],
    ("segoe ui", False, False): ["segoeui.ttf", "arial.ttf"],
    ("segoe ui", True, False): ["segoeuib.ttf", "arialbd.ttf"],
    ("segoe ui", False, True): ["segoeuii.ttf", "ariali.ttf"],
    ("segoe ui", True, True): ["segoeuiz.ttf", "arialbi.ttf"],
    ("tahoma", False, False): ["tahoma.ttf", "arial.ttf"],
    ("tahoma", True, False): ["tahomabd.ttf", "arialbd.ttf"],
    ("tahoma", False, True): ["ariali.ttf", "tahoma.ttf"],
    ("tahoma", True, True): ["arialbi.ttf", "tahomabd.ttf"],
    ("consolas", False, False): ["consola.ttf", "cour.ttf"],
    ("consolas", True, False): ["consolab.ttf", "courbd.ttf"],
    ("consolas", False, True): ["consolai.ttf", "couri.ttf"],
    ("consolas", True, True): ["consolaz.ttf", "courbi.ttf"],
    ("verdana", False, False): ["verdana.ttf", "arial.ttf"],
    ("verdana", True, False): ["verdanab.ttf", "arialbd.ttf"],
    ("verdana", False, True): ["verdanai.ttf", "ariali.ttf"],
    ("verdana", True, True): ["verdanaz.ttf", "arialbi.ttf"],
}


@lru_cache(maxsize=64)
def resolve_font_path(font_family: str, bold: bool, italic: bool = False) -> Optional[str]:
    """Locate a TrueType font file on Windows or standard font directories."""
    key = (font_family.strip().lower(), bold, italic)
    candidates = _FONT_FILE_CANDIDATES.get(key) or _FONT_FILE_CANDIDATES[("arial", bold, italic)]

    search_dirs: list[Path] = []
    if os.name == "nt":
        win_dir = os.environ.get("WINDIR", r"C:\Windows")
        search_dirs.append(Path(win_dir) / "Fonts")
        local_fonts = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"
        if local_fonts.exists():
            search_dirs.append(local_fonts)
    else:
        search_dirs.extend([Path("/usr/share/fonts"), Path("/usr/local/share/fonts")])

    for filename in candidates:
        for directory in search_dirs:
            direct = directory / filename
            if direct.is_file():
                return str(direct)
            if directory.exists():
                for found in directory.rglob(filename):
                    if found.is_file():
                        return str(found)
    return None


@lru_cache(maxsize=256)
def load_pil_font(
    font_family: str,
    bold: bool,
    size_px: int,
    italic: bool = False,
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load cached PIL TrueType font at exact pixel size."""
    clamped = max(6, size_px)
    path = resolve_font_path(font_family, bold, italic=italic)
    if path:
        try:
            return ImageFont.truetype(path, size=clamped)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=clamped)
    except TypeError:
        return ImageFont.load_default()


def measure_text_mm(
    text: str,
    font_family: str,
    bold: bool,
    font_height_mm: float,
    width_scale: float = 1.0,
    char_spacing_mm: float = 0.0,
    italic: bool = False,
) -> tuple[float, float, float]:
    """Return (width_mm, glyph_height_mm, line_advance_mm) using Pillow metrics."""
    if not text:
        return 0.0, font_height_mm * 0.72, font_height_mm

    size_px = max(6, round(font_height_mm * MEASURE_PX_PER_MM))
    font = load_pil_font(font_family, bold, size_px, italic=italic)

    if abs(char_spacing_mm) < 1e-4:
        bbox = font.getbbox(text)
        raw_width_px = max(float(bbox[2] - bbox[0]), float(font.getlength(text)))
    else:
        total_px = 0.0
        spacing_px = char_spacing_mm * MEASURE_PX_PER_MM
        for idx, ch in enumerate(text):
            total_px += float(font.getlength(ch))
            if idx < len(text) - 1:
                total_px += spacing_px
        raw_width_px = max(1.0, total_px)

    ref_bbox = font.getbbox(text)
    glyph_h_px = max(1.0, float(ref_bbox[3] - ref_bbox[1]))

    try:
        ascent, descent = font.getmetrics()
        line_advance_px = max(glyph_h_px, float(ascent + descent) * 0.92)
    except AttributeError:
        line_advance_px = glyph_h_px * 1.15

    width_mm = (raw_width_px / MEASURE_PX_PER_MM) * width_scale
    glyph_height_mm = glyph_h_px / MEASURE_PX_PER_MM
    line_advance_mm = line_advance_px / MEASURE_PX_PER_MM
    return width_mm, glyph_height_mm, line_advance_mm


class LayoutService:
    """Computes dynamic three-zone monochrome coordinates shared by Preview & Printing."""

    def compute_layout(
        self,
        product: ProductRecord,
        config: LayoutConfig,
    ) -> StickerLayoutPlan:
        """Compute Zone 1 (Header), Zone 2 (Body), and optional Zone 3 (Barcode)."""
        from services.barcode_service import assess_barcode_fit, validate_barcode_data

        lines_out: list[RenderedLineLayout] = []
        overflow_messages: list[str] = []
        warnings: list[str] = list(product.warnings)

        # Zone 1: Fixed header height regardless of populated body lines
        header_h = min(config.header_height_mm, config.sticker_height_mm - 12.0)
        header_w = config.sticker_width_mm
        body_top = header_h
        body_h = config.sticker_height_mm - header_h

        # Zone 3: Only occupies space when barcode printing is enabled AND valid barcode exists
        bc_cfg = config.barcode
        barcode_zone: Optional[BarcodeLayoutZone] = None
        barcode_data = (product.barcode_no or "").strip()
        barcode_active = False

        if bc_cfg.enabled:
            if barcode_data:
                valid_bc, bc_err = validate_barcode_data(barcode_data, bc_cfg.format)
                if valid_bc:
                    barcode_active = True
                else:
                    msg = f"Barcode '{barcode_data}' cannot be printed as {bc_cfg.format.value.upper()}: {bc_err}"
                    if msg not in warnings:
                        warnings.append(msg)
            else:
                msg = f"Barcode printing is enabled, but Item No. '{product.item_no}' has no assigned Barcode No."
                if msg not in warnings:
                    warnings.append(msg)

        if barcode_active:
            zone3_w = min(bc_cfg.zone_width_mm, config.sticker_width_mm * 0.48)
            gap = bc_cfg.gap_from_body_mm
            body_w = max(18.0, config.sticker_width_mm - zone3_w - gap)

            if bc_cfg.position == BarcodePosition.LEFT:
                zone3_x = 0.0
                body_x = zone3_w + gap
            else:
                body_x = 0.0
                zone3_x = config.sticker_width_mm - zone3_w

            fits_safely, eff_mod_mm, fit_warn = assess_barcode_fit(
                data=barcode_data,
                config=bc_cfg,
                zone_width_mm=zone3_w,
                zone_height_mm=body_h,
            )
            if fit_warn:
                if fit_warn not in warnings:
                    warnings.append(fit_warn)
                if not fits_safely:
                    overflow_messages.append(fit_warn)

            draw_x = zone3_x + bc_cfg.margin_side_mm
            draw_y = body_top + bc_cfg.margin_top_mm
            draw_w = max(4.0, zone3_w - 2.0 * bc_cfg.margin_side_mm)
            draw_h = max(4.0, body_h - bc_cfg.margin_top_mm - bc_cfg.margin_bottom_mm)

            barcode_zone = BarcodeLayoutZone(
                active=True,
                data=barcode_data,
                format=bc_cfg.format,
                rotation=bc_cfg.rotation,
                position=bc_cfg.position,
                zone_x_mm=round(zone3_x, 3),
                zone_y_mm=round(body_top, 3),
                zone_width_mm=round(zone3_w, 3),
                zone_height_mm=round(body_h, 3),
                draw_x_mm=round(draw_x, 3),
                draw_y_mm=round(draw_y, 3),
                draw_width_mm=round(draw_w, 3),
                draw_height_mm=round(draw_h, 3),
                quiet_zone_mm=bc_cfg.quiet_zone_mm,
                show_human_readable=bc_cfg.show_human_readable,
                module_width_mm=round(eff_mod_mm, 3),
                fits_safely=fits_safely,
                warning=fit_warn,
            )
        else:
            # Scenario A: Barcode disabled or unavailable -> Zone 2 uses complete available width
            body_x = 0.0
            body_w = config.sticker_width_mm

        # Strictly Line 1 in Zone 1, Lines 2-6 in Zone 2 (in original order, skipping blanks)
        header_line = product.header_line
        body_lines = product.body_lines

        if header_line is not None:
            header_layout = self._layout_header_line(
                line=header_line,
                header_w=header_w,
                header_h=header_h,
                config=config,
            )
            lines_out.append(header_layout)
            if header_layout.overflows and header_layout.overflow_reason:
                overflow_messages.append(header_layout.overflow_reason)

        if body_lines:
            body_layouts = self._layout_body_lines(
                lines=body_lines,
                body_x=body_x,
                body_w=body_w,
                body_top=body_top,
                body_h=body_h,
                config=config,
            )
            for item in body_layouts:
                lines_out.append(item)
                if item.overflows and item.overflow_reason:
                    overflow_messages.append(item.overflow_reason)

        return StickerLayoutPlan(
            item_no=product.item_no,
            product_name=product.product_name,
            barcode_no=barcode_data,
            sticker_width_mm=config.sticker_width_mm,
            sticker_height_mm=config.sticker_height_mm,
            header_x_mm=0.0,
            header_y_mm=0.0,
            header_width_mm=header_w,
            header_height_mm=header_h,
            body_x_mm=round(body_x, 3),
            body_top_mm=round(body_top, 3),
            body_width_mm=round(body_w, 3),
            body_height_mm=round(body_h, 3),
            barcode_zone=barcode_zone,
            barcode_enabled_in_config=bc_cfg.enabled,
            populated_count=product.populated_count,
            font_family=config.font_family,
            lines=lines_out,
            has_overflow=len(overflow_messages) > 0,
            overflow_messages=overflow_messages,
            warnings=warnings,
            auto_fitted=(not config.manual_override_active and config.header_auto_fit and config.body_auto_fit),
            is_locked=config.is_locked,
        )

    def _layout_header_line(
        self,
        line: StickerLine,
        header_w: float,
        header_h: float,
        config: LayoutConfig,
    ) -> RenderedLineLayout:
        font_fam = config.header_font_family or config.font_family
        avail_w = max(4.0, header_w - 2.0 * config.header_margin_x_mm)
        avail_h = max(3.0, header_h - 2.0 * config.header_margin_y_mm)
        offset = config.line_offsets.get(0, LineOffset(slot_index=0))
        eff_italic = bool(config.use_excel_formatting and line.italic)
        eff_underline = bool(config.use_excel_formatting and line.underline)

        use_manual = (config.manual_override_active or not config.header_auto_fit) and (
            offset.font_height_mm is not None or config.manual_header_font_mm is not None
        )
        if use_manual:
            font_h = offset.font_height_mm or config.manual_header_font_mm or config.max_header_font_mm
            width_scale = offset.font_width_scale or config.manual_header_width_scale or 1.0
            w_mm, g_h_mm, _ = measure_text_mm(
                line.text,
                font_fam,
                config.header_bold,
                font_h,
                width_scale=width_scale,
                char_spacing_mm=config.char_spacing_mm,
                italic=eff_italic,
            )
        else:
            font_h, width_scale, w_mm, g_h_mm = self._fit_single_line(
                text=line.text,
                font_family=font_fam,
                bold=config.header_bold,
                avail_w=avail_w,
                avail_h=avail_h,
                min_h=config.min_header_font_mm,
                max_h=min(config.max_header_font_mm, avail_h * 1.05),
                min_w_scale=config.min_width_scale,
                max_w_scale=config.max_width_scale,
                char_spacing_mm=config.char_spacing_mm,
                italic=eff_italic,
            )
            if offset.font_height_mm is not None:
                font_h = offset.font_height_mm
            if offset.font_width_scale is not None:
                width_scale = offset.font_width_scale
            if offset.font_height_mm is not None or offset.font_width_scale is not None:
                w_mm, g_h_mm, _ = measure_text_mm(
                    line.text,
                    font_fam,
                    config.header_bold,
                    font_h,
                    width_scale=width_scale,
                    char_spacing_mm=config.char_spacing_mm,
                    italic=eff_italic,
                )

        overflows = w_mm > avail_w + 0.35 or g_h_mm > avail_h + 0.35
        reason: Optional[str] = None
        if overflows:
            reason = (
                f"Header Line 1 ('{line.text[:24]}') exceeds Zone 1 bounds "
                f"({w_mm:.1f}×{g_h_mm:.1f} mm > {avail_w:.1f}×{avail_h:.1f} mm)."
            )

        box_x = config.header_margin_x_mm
        box_y = config.header_margin_y_mm
        eff_alignment = (
            line.alignment
            if (line.alignment is not None and (config.use_excel_formatting or config.header_auto_fit))
            else config.header_alignment
        )
        text_x = self._compute_aligned_x(box_x, avail_w, w_mm, eff_alignment) + offset.dx_mm
        if config.header_vertical_alignment == VerticalAlignment.TOP:
            text_y = box_y + offset.dy_mm
        elif config.header_vertical_alignment == VerticalAlignment.BOTTOM:
            text_y = box_y + max(0.0, avail_h - g_h_mm) + offset.dy_mm
        else:
            text_y = box_y + (avail_h - g_h_mm) / 2.0 + offset.dy_mm

        return RenderedLineLayout(
            zone="header",
            slot_index=0,
            source_line_number=line.line_number,
            text=line.text,
            font_family=font_fam,
            box_x_mm=round(box_x, 3),
            box_y_mm=round(box_y, 3),
            box_width_mm=round(avail_w, 3),
            box_height_mm=round(avail_h, 3),
            text_x_mm=round(text_x, 3),
            text_y_mm=round(text_y, 3),
            font_height_mm=round(font_h, 2),
            font_width_scale=round(width_scale, 3),
            char_spacing_mm=config.char_spacing_mm,
            measured_width_mm=round(w_mm, 2),
            measured_height_mm=round(g_h_mm, 2),
            alignment=eff_alignment,
            text_color_hex="#000000",
            bold=config.header_bold,
            italic=eff_italic,
            underline=eff_underline,
            overflows=overflows,
            overflow_reason=reason,
        )

    def _layout_body_lines(
        self,
        lines: list[StickerLine],
        body_x: float,
        body_w: float,
        body_top: float,
        body_h: float,
        config: LayoutConfig,
    ) -> list[RenderedLineLayout]:
        font_fam = config.body_font_family or config.font_family
        n = len(lines)
        avail_w = max(6.0, body_w - 2.0 * config.body_margin_x_mm)
        avail_h = max(6.0, body_h - config.body_margin_top_mm - config.body_margin_bottom_mm)

        # Dynamic line spacing when Auto-Fit is active
        use_manual = config.manual_override_active or not config.body_auto_fit
        if use_manual:
            spacing = config.line_spacing_mm
        else:
            if n <= 2:
                spacing = min(4.2, config.line_spacing_mm * 1.45)
            elif n == 3:
                spacing = config.line_spacing_mm * 1.15
            elif n == 4:
                spacing = config.line_spacing_mm * 0.95
            else:
                spacing = max(1.0, config.line_spacing_mm * 0.78)

        # Step 1: Uniform base vertical font height for populated Lines 2-6
        if use_manual and config.manual_body_font_mm is not None:
            base_font_h = config.manual_body_font_mm
        else:
            base_font_h = self._find_max_uniform_body_height(
                lines=lines,
                font_family=font_fam,
                avail_h=avail_h,
                spacing=spacing,
                config=config,
            )

        # Step 2: Fit each body line horizontally inside Zone 2 dynamic width
        line_metrics: list[tuple[float, float, float, float, float]] = []
        for idx, line in enumerate(lines, start=1):
            offset = config.line_offsets.get(idx, LineOffset(slot_index=idx))
            font_h = offset.font_height_mm or base_font_h
            eff_italic = bool(config.use_excel_formatting and line.italic)

            if use_manual and (
                offset.font_width_scale is not None or config.manual_body_width_scale is not None
            ):
                width_scale = offset.font_width_scale or config.manual_body_width_scale or 1.0
                w_mm, g_h_mm, adv_mm = measure_text_mm(
                    line.text,
                    font_fam,
                    config.body_bold,
                    font_h,
                    width_scale=width_scale,
                    char_spacing_mm=config.char_spacing_mm,
                    italic=eff_italic,
                )
            elif offset.font_width_scale is not None:
                width_scale = offset.font_width_scale
                w_mm, g_h_mm, adv_mm = measure_text_mm(
                    line.text,
                    font_fam,
                    config.body_bold,
                    font_h,
                    width_scale=width_scale,
                    char_spacing_mm=config.char_spacing_mm,
                    italic=eff_italic,
                )
            else:
                font_h, width_scale, w_mm, g_h_mm, adv_mm = self._fit_line_width(
                    text=line.text,
                    font_family=font_fam,
                    bold=config.body_bold,
                    start_h=font_h,
                    avail_w=avail_w,
                    min_h=config.min_body_font_mm,
                    min_w_scale=config.min_width_scale,
                    char_spacing_mm=config.char_spacing_mm,
                    italic=eff_italic,
                )
            line_metrics.append((font_h, width_scale, w_mm, g_h_mm, adv_mm))

        # Step 3: Vertical alignment inside Zone 2
        total_content_h = sum(m[3] for m in line_metrics) + max(0, n - 1) * spacing
        vertical_overflow = total_content_h > avail_h + 0.4

        top_origin = body_top + config.body_margin_top_mm
        if total_content_h <= avail_h:
            if config.body_vertical_alignment == VerticalAlignment.TOP:
                cursor_y = top_origin
            elif config.body_vertical_alignment == VerticalAlignment.BOTTOM:
                cursor_y = top_origin + (avail_h - total_content_h)
            else:
                cursor_y = top_origin + (avail_h - total_content_h) / 2.0
        else:
            cursor_y = top_origin

        rendered: list[RenderedLineLayout] = []
        box_x = body_x + config.body_margin_x_mm
        bottom_limit = config.sticker_height_mm - config.body_margin_bottom_mm

        for idx, (line, metrics) in enumerate(zip(lines, line_metrics), start=1):
            font_h, width_scale, w_mm, g_h_mm, _ = metrics
            offset = config.line_offsets.get(idx, LineOffset(slot_index=idx))
            eff_italic = bool(config.use_excel_formatting and line.italic)
            eff_underline = bool(config.use_excel_formatting and line.underline)
            eff_alignment = (
                line.alignment
                if (line.alignment is not None and (config.use_excel_formatting or config.body_auto_fit))
                else config.body_alignment
            )
            text_x = self._compute_aligned_x(box_x, avail_w, w_mm, eff_alignment) + offset.dx_mm
            text_y = cursor_y + offset.dy_mm

            horiz_overflow = w_mm > avail_w + 0.35
            line_bottom = text_y + g_h_mm
            vert_overflow = vertical_overflow or line_bottom > bottom_limit + 0.35 or text_y < body_top - 0.1
            overflows = horiz_overflow or vert_overflow

            reason: Optional[str] = None
            if horiz_overflow:
                reason = (
                    f"Line {line.line_number} ('{line.text[:22]}') exceeds Zone 2 width "
                    f"({w_mm:.1f} mm > {avail_w:.1f} mm)."
                )
            elif vert_overflow:
                reason = (
                    f"Zone 2 vertical overflow on Line {line.line_number} "
                    f"({total_content_h:.1f} mm > {avail_h:.1f} mm)."
                )

            rendered.append(
                RenderedLineLayout(
                    zone="body",
                    slot_index=idx,
                    source_line_number=line.line_number,
                    text=line.text,
                    font_family=font_fam,
                    box_x_mm=round(box_x, 3),
                    box_y_mm=round(cursor_y, 3),
                    box_width_mm=round(avail_w, 3),
                    box_height_mm=round(g_h_mm, 3),
                    text_x_mm=round(text_x, 3),
                    text_y_mm=round(text_y, 3),
                    font_height_mm=round(font_h, 2),
                    font_width_scale=round(width_scale, 3),
                    char_spacing_mm=config.char_spacing_mm,
                    measured_width_mm=round(w_mm, 2),
                    measured_height_mm=round(g_h_mm, 2),
                    alignment=eff_alignment,
                    text_color_hex="#000000",
                    bold=config.body_bold,
                    italic=eff_italic,
                    underline=eff_underline,
                    overflows=overflows,
                    overflow_reason=reason,
                )
            )
            cursor_y += g_h_mm + spacing

        return rendered

    def _find_max_uniform_body_height(
        self,
        lines: list[StickerLine],
        font_family: str,
        avail_h: float,
        spacing: float,
        config: LayoutConfig,
    ) -> float:
        n = len(lines)
        count_cap = {
            1: config.max_body_font_mm,
            2: config.max_body_font_mm * 0.92,
            3: config.max_body_font_mm * 0.80,
            4: config.max_body_font_mm * 0.68,
            5: config.max_body_font_mm * 0.58,
        }.get(n, config.max_body_font_mm * 0.55)
        upper = min(config.max_body_font_mm, max(config.min_body_font_mm, count_cap))

        candidate = upper
        while candidate >= config.min_body_font_mm:
            total_g_h = 0.0
            for line in lines:
                _, g_h_mm, _ = measure_text_mm(
                    line.text,
                    font_family,
                    config.body_bold,
                    candidate,
                    width_scale=1.0,
                    char_spacing_mm=config.char_spacing_mm,
                    italic=bool(config.use_excel_formatting and line.italic),
                )
                total_g_h += g_h_mm
            total_h = total_g_h + max(0, n - 1) * spacing
            if total_h <= avail_h:
                return candidate
            candidate -= 0.25
        return config.min_body_font_mm

    def _fit_single_line(
        self,
        text: str,
        font_family: str,
        bold: bool,
        avail_w: float,
        avail_h: float,
        min_h: float,
        max_h: float,
        min_w_scale: float,
        max_w_scale: float,
        char_spacing_mm: float,
        italic: bool = False,
    ) -> tuple[float, float, float, float]:
        h = max_h
        while h > min_h:
            _, g_h_mm, _ = measure_text_mm(text, font_family, bold, h, 1.0, char_spacing_mm, italic=italic)
            if g_h_mm <= avail_h:
                break
            h -= 0.25
        h = max(min_h, h)

        w_mm, g_h_mm, _ = measure_text_mm(text, font_family, bold, h, 1.0, char_spacing_mm, italic=italic)
        if w_mm <= avail_w:
            return h, min(1.0, max_w_scale), w_mm, g_h_mm

        needed_scale = avail_w / max(0.1, w_mm)
        if needed_scale >= min_w_scale:
            w_scaled, g_h_mm, _ = measure_text_mm(
                text, font_family, bold, h, needed_scale, char_spacing_mm, italic=italic
            )
            return h, needed_scale, w_scaled, g_h_mm

        curr_h = h - 0.25
        while curr_h >= min_h:
            w_base, g_h_mm, _ = measure_text_mm(
                text, font_family, bold, curr_h, 1.0, char_spacing_mm, italic=italic
            )
            if w_base <= avail_w:
                return curr_h, 1.0, w_base, g_h_mm
            scale = avail_w / max(0.1, w_base)
            if scale >= min_w_scale:
                w_scaled, g_h_mm, _ = measure_text_mm(
                    text, font_family, bold, curr_h, scale, char_spacing_mm, italic=italic
                )
                return curr_h, scale, w_scaled, g_h_mm
            curr_h -= 0.25

        w_min, g_h_min, _ = measure_text_mm(
            text, font_family, bold, min_h, min_w_scale, char_spacing_mm, italic=italic
        )
        return min_h, min_w_scale, w_min, g_h_min

    def _fit_line_width(
        self,
        text: str,
        font_family: str,
        bold: bool,
        start_h: float,
        avail_w: float,
        min_h: float,
        min_w_scale: float,
        char_spacing_mm: float,
        italic: bool = False,
    ) -> tuple[float, float, float, float, float]:
        w_mm, g_h_mm, adv_mm = measure_text_mm(
            text, font_family, bold, start_h, 1.0, char_spacing_mm, italic=italic
        )
        if w_mm <= avail_w:
            return start_h, 1.0, w_mm, g_h_mm, adv_mm

        needed_scale = avail_w / max(0.1, w_mm)
        if needed_scale >= min_w_scale:
            w_scaled, g_h_mm, adv_mm = measure_text_mm(
                text, font_family, bold, start_h, needed_scale, char_spacing_mm, italic=italic
            )
            return start_h, needed_scale, w_scaled, g_h_mm, adv_mm

        curr_h = start_h - 0.25
        while curr_h >= min_h:
            w_base, g_h_mm, adv_mm = measure_text_mm(
                text, font_family, bold, curr_h, 1.0, char_spacing_mm, italic=italic
            )
            if w_base <= avail_w:
                return curr_h, 1.0, w_base, g_h_mm, adv_mm
            scale = avail_w / max(0.1, w_base)
            if scale >= min_w_scale:
                w_scaled, g_h_mm, adv_mm = measure_text_mm(
                    text, font_family, bold, curr_h, scale, char_spacing_mm, italic=italic
                )
                return curr_h, scale, w_scaled, g_h_mm, adv_mm
            curr_h -= 0.25

        w_min, g_h_min, adv_min = measure_text_mm(
            text, font_family, bold, min_h, min_w_scale, char_spacing_mm, italic=italic
        )
        return min_h, min_w_scale, w_min, g_h_min, adv_min

    @staticmethod
    def _compute_aligned_x(
        box_x: float,
        box_w: float,
        text_w: float,
        alignment: TextAlignment,
    ) -> float:
        if alignment in (TextAlignment.LEFT, TextAlignment.JUSTIFY):
            return box_x
        if alignment == TextAlignment.RIGHT:
            return box_x + box_w - text_w
        return box_x + (box_w - text_w) / 2.0
