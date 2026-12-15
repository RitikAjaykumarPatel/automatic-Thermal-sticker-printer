"""Intelligent two-zone sticker layout engine with Pillow text measurement."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

from PIL import ImageFont

from models.colour import ColourResolution
from models.layout import (
    LayoutConfig,
    LineOffset,
    RenderedLineLayout,
    StickerLayoutPlan,
    TextAlignment,
)
from models.product import ProductRecord, StickerLine

# High-resolution measurement grid (12 px/mm ~= 304.8 DPI) for sub-0.1 mm accuracy
MEASURE_PX_PER_MM = 12.0

_FONT_FILE_CANDIDATES: dict[tuple[str, bool], list[str]] = {
    ("arial", False): ["arial.ttf", "LiberationSans-Regular.ttf", "DejaVuSans.ttf"],
    ("arial", True): ["arialbd.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"],
    ("calibri", False): ["calibri.ttf", "arial.ttf"],
    ("calibri", True): ["calibrib.ttf", "arialbd.ttf"],
    ("segoe ui", False): ["segoeui.ttf", "arial.ttf"],
    ("segoe ui", True): ["segoeuib.ttf", "arialbd.ttf"],
    ("tahoma", False): ["tahoma.ttf", "arial.ttf"],
    ("tahoma", True): ["tahomabd.ttf", "arialbd.ttf"],
    ("consolas", False): ["consola.ttf", "cour.ttf"],
    ("consolas", True): ["consolab.ttf", "courbd.ttf"],
}


@lru_cache(maxsize=32)
def resolve_font_path(font_family: str, bold: bool) -> Optional[str]:
    """Locate a TrueType font file on Windows or standard font directories."""
    key = (font_family.strip().lower(), bold)
    candidates = _FONT_FILE_CANDIDATES.get(key) or _FONT_FILE_CANDIDATES[("arial", bold)]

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
def load_pil_font(font_family: str, bold: bool, size_px: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load cached PIL TrueType font at exact pixel size."""
    clamped = max(6, size_px)
    path = resolve_font_path(font_family, bold)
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
) -> tuple[float, float, float]:
    """Return (width_mm, glyph_height_mm, line_advance_mm) using Pillow metrics."""
    if not text:
        return 0.0, font_height_mm * 0.72, font_height_mm

    size_px = max(6, round(font_height_mm * MEASURE_PX_PER_MM))
    font = load_pil_font(font_family, bold, size_px)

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
    """Computes two-zone sticker coordinates shared by Preview and Physical Printing."""

    def compute_layout(
        self,
        product: ProductRecord,
        colour: ColourResolution,
        config: LayoutConfig,
    ) -> StickerLayoutPlan:
        """Calculate exact Zone A (header) and Zone B (body) coordinates for a product."""
        lines_out: list[RenderedLineLayout] = []
        overflow_messages: list[str] = []
        warnings: list[str] = list(product.warnings)
        if colour.warning_message and colour.warning_message not in warnings:
            warnings.append(colour.warning_message)

        header_h = min(config.header_height_mm, config.sticker_height_mm - 12.0)
        body_top = header_h
        body_h = config.sticker_height_mm - header_h

        populated = product.populated_lines
        line_1 = populated[0] if populated else None
        lower_lines = populated[1:] if len(populated) > 1 else []

        # Zone A: Line 1 Coloured Header (Fixed height regardless of line count)
        if line_1 is not None:
            header_layout = self._layout_header_line(
                line=line_1,
                header_h=header_h,
                text_color_hex=colour.contrast_text_hex,
                config=config,
            )
            lines_out.append(header_layout)
            if header_layout.overflows and header_layout.overflow_reason:
                overflow_messages.append(header_layout.overflow_reason)

        # Zone B: Remaining lines (Lines 2-6) dynamically sized inside remaining height
        if lower_lines:
            body_layouts = self._layout_body_lines(
                lines=lower_lines,
                body_top=body_top,
                body_h=body_h,
                config=config,
            )
            for item in body_layouts:
                lines_out.append(item)
                if item.overflows and item.overflow_reason:
                    overflow_messages.append(item.overflow_reason)

        return StickerLayoutPlan(
            plan_no=product.plan_no,
            product_name=product.product_name,
            sticker_code=product.sticker_code,
            header_bg_hex=colour.hex_code,
            header_colour_name=colour.colour_name,
            header_colour_known=colour.found,
            sticker_width_mm=config.sticker_width_mm,
            sticker_height_mm=config.sticker_height_mm,
            header_height_mm=header_h,
            body_top_mm=body_top,
            body_height_mm=body_h,
            populated_count=len(populated),
            font_family=config.font_family,
            lines=lines_out,
            has_overflow=len(overflow_messages) > 0,
            overflow_messages=overflow_messages,
            warnings=warnings,
            auto_fitted=not config.manual_override_active,
            is_locked=config.is_locked,
        )

    def _layout_header_line(
        self,
        line: StickerLine,
        header_h: float,
        text_color_hex: str,
        config: LayoutConfig,
    ) -> RenderedLineLayout:
        avail_w = max(4.0, config.sticker_width_mm - 2.0 * config.header_margin_x_mm)
        avail_h = max(3.0, header_h - 2.0 * config.header_margin_y_mm)
        offset = config.line_offsets.get(0, LineOffset(slot_index=0))

        if config.manual_override_active and (
            offset.font_height_mm is not None or config.manual_header_font_mm is not None
        ):
            font_h = offset.font_height_mm or config.manual_header_font_mm or config.max_header_font_mm
            width_scale = offset.font_width_scale or config.manual_header_width_scale or 1.0
            w_mm, g_h_mm, _ = measure_text_mm(
                line.text,
                config.font_family,
                config.header_bold,
                font_h,
                width_scale=width_scale,
                char_spacing_mm=config.char_spacing_mm,
            )
        else:
            font_h, width_scale, w_mm, g_h_mm = self._fit_single_line(
                text=line.text,
                font_family=config.font_family,
                bold=config.header_bold,
                avail_w=avail_w,
                avail_h=avail_h,
                min_h=config.min_header_font_mm,
                max_h=min(config.max_header_font_mm, avail_h * 1.05),
                min_w_scale=config.min_width_scale,
                max_w_scale=config.max_width_scale,
                char_spacing_mm=config.char_spacing_mm,
            )
            if offset.font_height_mm is not None:
                font_h = offset.font_height_mm
            if offset.font_width_scale is not None:
                width_scale = offset.font_width_scale
            if offset.font_height_mm is not None or offset.font_width_scale is not None:
                w_mm, g_h_mm, _ = measure_text_mm(
                    line.text,
                    config.font_family,
                    config.header_bold,
                    font_h,
                    width_scale=width_scale,
                    char_spacing_mm=config.char_spacing_mm,
                )

        overflows = w_mm > avail_w + 0.35 or g_h_mm > avail_h + 0.35
        reason: Optional[str] = None
        if overflows:
            reason = (
                f"Header Line 1 ('{line.text[:24]}') exceeds header bounds "
                f"({w_mm:.1f}×{g_h_mm:.1f} mm > {avail_w:.1f}×{avail_h:.1f} mm)."
            )

        box_x = config.header_margin_x_mm
        box_y = config.header_margin_y_mm
        text_x = self._compute_aligned_x(box_x, avail_w, w_mm, config.header_alignment) + offset.dx_mm
        text_y = box_y + (avail_h - g_h_mm) / 2.0 + offset.dy_mm

        return RenderedLineLayout(
            zone="header",
            slot_index=0,
            source_line_number=line.line_number,
            text=line.text,
            box_x_mm=box_x,
            box_y_mm=box_y,
            box_width_mm=avail_w,
            box_height_mm=avail_h,
            text_x_mm=text_x,
            text_y_mm=text_y,
            font_height_mm=round(font_h, 2),
            font_width_scale=round(width_scale, 3),
            char_spacing_mm=config.char_spacing_mm,
            measured_width_mm=round(w_mm, 2),
            measured_height_mm=round(g_h_mm, 2),
            alignment=config.header_alignment,
            text_color_hex=text_color_hex,
            bold=config.header_bold,
            overflows=overflows,
            overflow_reason=reason,
        )

    def _layout_body_lines(
        self,
        lines: list[StickerLine],
        body_top: float,
        body_h: float,
        config: LayoutConfig,
    ) -> list[RenderedLineLayout]:
        n = len(lines)
        avail_w = max(6.0, config.sticker_width_mm - 2.0 * config.body_margin_x_mm)
        avail_h = max(6.0, body_h - config.body_margin_top_mm - config.body_margin_bottom_mm)

        # Dynamic line spacing: more generous when fewer lines, tighter when 5 lower lines
        if config.manual_override_active:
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

        # Step 1: Determine base vertical font height for Zone B lines
        if config.manual_override_active and config.manual_body_font_mm is not None:
            base_font_h = config.manual_body_font_mm
        else:
            base_font_h = self._find_max_uniform_body_height(
                lines=lines,
                avail_h=avail_h,
                spacing=spacing,
                config=config,
            )

        # Step 2: Fit each lower line horizontally (independent width scale first, then height if needed)
        line_metrics: list[tuple[float, float, float, float, float]] = []
        for idx, line in enumerate(lines, start=1):
            offset = config.line_offsets.get(idx, LineOffset(slot_index=idx))
            font_h = offset.font_height_mm or base_font_h

            if config.manual_override_active and (
                offset.font_width_scale is not None or config.manual_body_width_scale is not None
            ):
                width_scale = offset.font_width_scale or config.manual_body_width_scale or 1.0
                w_mm, g_h_mm, adv_mm = measure_text_mm(
                    line.text,
                    config.font_family,
                    config.body_bold,
                    font_h,
                    width_scale=width_scale,
                    char_spacing_mm=config.char_spacing_mm,
                )
            elif offset.font_width_scale is not None:
                width_scale = offset.font_width_scale
                w_mm, g_h_mm, adv_mm = measure_text_mm(
                    line.text,
                    config.font_family,
                    config.body_bold,
                    font_h,
                    width_scale=width_scale,
                    char_spacing_mm=config.char_spacing_mm,
                )
            else:
                font_h, width_scale, w_mm, g_h_mm, adv_mm = self._fit_line_width(
                    text=line.text,
                    font_family=config.font_family,
                    bold=config.body_bold,
                    start_h=font_h,
                    avail_w=avail_w,
                    min_h=config.min_body_font_mm,
                    min_w_scale=config.min_width_scale,
                    char_spacing_mm=config.char_spacing_mm,
                )
            line_metrics.append((font_h, width_scale, w_mm, g_h_mm, adv_mm))

        # Step 3: Compute vertical placement centered in Zone B
        total_content_h = sum(m[3] for m in line_metrics) + max(0, n - 1) * spacing
        vertical_overflow = total_content_h > avail_h + 0.4

        if total_content_h <= avail_h:
            cursor_y = body_top + config.body_margin_top_mm + (avail_h - total_content_h) / 2.0
        else:
            cursor_y = body_top + config.body_margin_top_mm

        rendered: list[RenderedLineLayout] = []
        box_x = config.body_margin_x_mm
        bottom_limit = config.sticker_height_mm - config.body_margin_bottom_mm

        for idx, (line, metrics) in enumerate(zip(lines, line_metrics), start=1):
            font_h, width_scale, w_mm, g_h_mm, _ = metrics
            offset = config.line_offsets.get(idx, LineOffset(slot_index=idx))
            text_x = self._compute_aligned_x(box_x, avail_w, w_mm, config.body_alignment) + offset.dx_mm
            text_y = cursor_y + offset.dy_mm

            horiz_overflow = w_mm > avail_w + 0.35
            line_bottom = text_y + g_h_mm
            vert_overflow = vertical_overflow or line_bottom > bottom_limit + 0.35 or text_y < body_top - 0.1
            overflows = horiz_overflow or vert_overflow

            reason: Optional[str] = None
            if horiz_overflow:
                reason = (
                    f"Line {line.line_number} ('{line.text[:22]}') exceeds printable width "
                    f"({w_mm:.1f} mm > {avail_w:.1f} mm)."
                )
            elif vert_overflow:
                reason = (
                    f"Zone B vertical overflow on Line {line.line_number} "
                    f"({total_content_h:.1f} mm > {avail_h:.1f} mm)."
                )

            rendered.append(
                RenderedLineLayout(
                    zone="body",
                    slot_index=idx,
                    source_line_number=line.line_number,
                    text=line.text,
                    box_x_mm=box_x,
                    box_y_mm=cursor_y,
                    box_width_mm=avail_w,
                    box_height_mm=g_h_mm,
                    text_x_mm=text_x,
                    text_y_mm=text_y,
                    font_height_mm=round(font_h, 2),
                    font_width_scale=round(width_scale, 3),
                    char_spacing_mm=config.char_spacing_mm,
                    measured_width_mm=round(w_mm, 2),
                    measured_height_mm=round(g_h_mm, 2),
                    alignment=config.body_alignment,
                    text_color_hex="#111827",
                    bold=config.body_bold,
                    overflows=overflows,
                    overflow_reason=reason,
                )
            )
            cursor_y += g_h_mm + spacing

        return rendered

    def _find_max_uniform_body_height(
        self,
        lines: list[StickerLine],
        avail_h: float,
        spacing: float,
        config: LayoutConfig,
    ) -> float:
        n = len(lines)
        # Scale target ceiling gracefully with line count so 2 lines look bold and 5 lines stay clean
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
                    config.font_family,
                    config.body_bold,
                    candidate,
                    width_scale=1.0,
                    char_spacing_mm=config.char_spacing_mm,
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
    ) -> tuple[float, float, float, float]:
        # Step 1: Find largest font height whose visual glyph height fits inside avail_h
        h = max_h
        while h > min_h:
            _, g_h_mm, _ = measure_text_mm(text, font_family, bold, h, 1.0, char_spacing_mm)
            if g_h_mm <= avail_h:
                break
            h -= 0.25
        h = max(min_h, h)

        # Step 2: Measure width at 1.0 and adjust font width independently before shrinking height
        w_mm, g_h_mm, _ = measure_text_mm(text, font_family, bold, h, 1.0, char_spacing_mm)
        if w_mm <= avail_w:
            return h, min(1.0, max_w_scale), w_mm, g_h_mm

        needed_scale = avail_w / max(0.1, w_mm)
        if needed_scale >= min_w_scale:
            w_scaled, g_h_mm, _ = measure_text_mm(
                text, font_family, bold, h, needed_scale, char_spacing_mm
            )
            return h, needed_scale, w_scaled, g_h_mm

        # Step 3: Even at min_w_scale it's too wide, so step down font height toward min_h
        curr_h = h - 0.25
        while curr_h >= min_h:
            w_base, g_h_mm, _ = measure_text_mm(
                text, font_family, bold, curr_h, 1.0, char_spacing_mm
            )
            if w_base <= avail_w:
                return curr_h, 1.0, w_base, g_h_mm
            scale = avail_w / max(0.1, w_base)
            if scale >= min_w_scale:
                w_scaled, g_h_mm, _ = measure_text_mm(
                    text, font_family, bold, curr_h, scale, char_spacing_mm
                )
                return curr_h, scale, w_scaled, g_h_mm
            curr_h -= 0.25

        w_min, g_h_min, _ = measure_text_mm(
            text, font_family, bold, min_h, min_w_scale, char_spacing_mm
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
    ) -> tuple[float, float, float, float, float]:
        w_mm, g_h_mm, adv_mm = measure_text_mm(
            text, font_family, bold, start_h, 1.0, char_spacing_mm
        )
        if w_mm <= avail_w:
            return start_h, 1.0, w_mm, g_h_mm, adv_mm

        needed_scale = avail_w / max(0.1, w_mm)
        if needed_scale >= min_w_scale:
            w_scaled, g_h_mm, adv_mm = measure_text_mm(
                text, font_family, bold, start_h, needed_scale, char_spacing_mm
            )
            return start_h, needed_scale, w_scaled, g_h_mm, adv_mm

        curr_h = start_h - 0.25
        while curr_h >= min_h:
            w_base, g_h_mm, adv_mm = measure_text_mm(
                text, font_family, bold, curr_h, 1.0, char_spacing_mm
            )
            if w_base <= avail_w:
                return curr_h, 1.0, w_base, g_h_mm, adv_mm
            scale = avail_w / max(0.1, w_base)
            if scale >= min_w_scale:
                w_scaled, g_h_mm, adv_mm = measure_text_mm(
                    text, font_family, bold, curr_h, scale, char_spacing_mm
                )
                return curr_h, scale, w_scaled, g_h_mm, adv_mm
            curr_h -= 0.25

        w_min, g_h_min, adv_min = measure_text_mm(
            text, font_family, bold, min_h, min_w_scale, char_spacing_mm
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
