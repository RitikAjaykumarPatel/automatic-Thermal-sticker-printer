"""Unified three-zone monochrome sticker renderer for Preview and Printing."""

from __future__ import annotations

from typing import Optional

from PIL import Image, ImageDraw
from PySide6.QtGui import QImage, QPixmap

from models.layout import (
    BarcodeConfig,
    BarcodeLayoutZone,
    RenderedLineLayout,
    StickerLayoutPlan,
)
from services.barcode_service import BarcodeService


def _draw_text_with_spacing(
    draw: ImageDraw.ImageDraw,
    pos: tuple[float, float],
    text: str,
    font: object,
    fill: str,
    char_spacing_px: float,
) -> None:
    if abs(char_spacing_px) < 0.05:
        draw.text(pos, text, font=font, fill=fill)  # type: ignore[arg-type]
        return
    cursor_x, y = pos
    for ch in text:
        draw.text((cursor_x, y), ch, font=font, fill=fill)  # type: ignore[arg-type]
        cursor_x += float(font.getlength(ch)) + char_spacing_px  # type: ignore[attr-defined]


def _draw_justified_text(
    canvas: Image.Image,
    pos: tuple[int, int],
    text: str,
    font: object,
    fill: str,
    target_width_px: float,
    char_spacing_px: float,
    width_scale: float,
) -> bool:
    """Draw a multi-word line with expanded spaces; return False for single words."""
    words = text.split()
    if len(words) < 2:
        return False

    line_bbox = font.getbbox(text)  # type: ignore[attr-defined]
    line_offset_y = line_bbox[1]
    pad_y = 5
    line_h = max(1, (line_bbox[3] - line_bbox[1]) + pad_y * 2)

    word_images: list[Image.Image] = []
    for word in words:
        bbox = font.getbbox(word)  # type: ignore[attr-defined]
        raw_width = max(float(bbox[2] - bbox[0]), float(font.getlength(word)))  # type: ignore[attr-defined]
        raw_width += max(0, len(word) - 1) * char_spacing_px
        temp_h = max(line_h, (bbox[3] - line_offset_y) + pad_y * 2)
        temp = Image.new("RGBA", (max(1, int(raw_width + 10)), max(1, int(temp_h))))
        temp_draw = ImageDraw.Draw(temp)
        _draw_text_with_spacing(
            temp_draw,
            (5 - bbox[0], pad_y - line_offset_y),
            word,
            font,
            fill,
            char_spacing_px,
        )
        bounds = temp.getbbox()
        if bounds is None:
            continue
        word_img = temp.crop((bounds[0], 0, bounds[2], temp.height))
        scaled_width = max(1, round(word_img.width * width_scale))
        if scaled_width != word_img.width:
            word_img = word_img.resize((scaled_width, word_img.height), Image.Resampling.LANCZOS)
        word_images.append(word_img)

    if len(word_images) < 2:
        return False

    x, y = pos
    words_width = sum(word.width for word in word_images)
    base_space = max(0.0, float(font.getlength(" ")) * width_scale + char_spacing_px * width_scale)  # type: ignore[attr-defined]
    gap = max(base_space, (target_width_px - words_width) / (len(word_images) - 1))
    for index, word_img in enumerate(word_images):
        canvas.alpha_composite(word_img, (round(x), y - pad_y))
        x += word_img.width
        if index < len(word_images) - 1:
            x += gap
    return True


def _draw_dashed_rect(
    draw: ImageDraw.ImageDraw,
    rect: tuple[int, int, int, int],
    color: str,
    dash: int = 5,
    gap: int = 4,
    width: int = 1,
) -> None:
    x0, y0, x1, y1 = rect
    for x in range(x0, x1, dash + gap):
        draw.line([(x, y0), (min(x + dash, x1), y0)], fill=color, width=width)
        draw.line([(x, y1), (min(x + dash, x1), y1)], fill=color, width=width)
    for y in range(y0, y1, dash + gap):
        draw.line([(x0, y), (x0, min(y + dash, y1))], fill=color, width=width)
        draw.line([(x1, y), (x1, min(y + dash, y1))], fill=color, width=width)


class PreviewService:
    """Single rendering pipeline shared by Designer Preview, Operator Preview, and Printing."""

    def __init__(self, barcode_service: Optional[BarcodeService] = None) -> None:
        self._barcode_service = barcode_service or BarcodeService()

    def render_sticker_image(
        self,
        plan: StickerLayoutPlan,
        px_per_mm: float = 8.0,
        show_guides: bool = False,
        for_thermal_print: bool = False,
        barcode_config: Optional[BarcodeConfig] = None,
    ) -> Image.Image:
        """Render exact 100 x 60 mm monochrome white-background / black-ink sticker."""
        width_px = max(1, round(plan.sticker_width_mm * px_per_mm))
        height_px = max(1, round(plan.sticker_height_mm * px_per_mm))
        header_h_px = round(plan.header_height_mm * px_per_mm)

        # Pure white background across all 3 zones (strictly monochrome black text on white)
        img = Image.new("RGBA", (width_px, height_px), "#FFFFFF")
        draw = ImageDraw.Draw(img)

        # Optional subtle zone guides (NEVER drawn during physical printing)
        if show_guides and not for_thermal_print:
            _draw_dashed_rect(draw, (1, 1, width_px - 2, max(2, header_h_px - 2)), "#2563EB")
            b_x0 = round(plan.body_x_mm * px_per_mm) + 1
            b_y0 = round(plan.body_top_mm * px_per_mm) + 2
            b_x1 = round((plan.body_x_mm + plan.body_width_mm) * px_per_mm) - 2
            b_y1 = height_px - 2
            _draw_dashed_rect(draw, (b_x0, b_y0, b_x1, b_y1), "#64748B")
            if plan.barcode_zone and plan.barcode_zone.active:
                bz = plan.barcode_zone
                z_x0 = round(bz.zone_x_mm * px_per_mm) + 1
                z_y0 = round(bz.zone_y_mm * px_per_mm) + 2
                z_x1 = round((bz.zone_x_mm + bz.zone_width_mm) * px_per_mm) - 2
                z_y1 = round((bz.zone_y_mm + bz.zone_height_mm) * px_per_mm) - 2
                guide_col = "#1D4ED8" if bz.fits_safely else "#DC2626"
                _draw_dashed_rect(draw, (z_x0, z_y0, z_x1, z_y1), guide_col)

        # Subtle horizontal divider rule between Zone 1 and Zone 2 in preview mode only
        if show_guides and not for_thermal_print:
            draw.line([(0, header_h_px), (width_px, header_h_px)], fill="#94A3B8", width=1)

        # Render Zone 1 (Header) and Zone 2 (Body) text lines
        for line in plan.lines:
            self._render_line(
                canvas=img,
                draw=draw,
                plan=plan,
                line=line,
                px_per_mm=px_per_mm,
                show_guides=(show_guides and not for_thermal_print),
            )

        # Render Zone 3 (Barcode) ONLY if active
        if plan.barcode_zone and plan.barcode_zone.active:
            self._render_barcode_zone(
                canvas=img,
                zone=plan.barcode_zone,
                px_per_mm=px_per_mm,
                barcode_config=barcode_config,
            )

        if for_thermal_print:
            return img.convert("L")
        return img.convert("RGB")

    def _render_line(
        self,
        canvas: Image.Image,
        draw: ImageDraw.ImageDraw,
        plan: StickerLayoutPlan,
        line: RenderedLineLayout,
        px_per_mm: float,
        show_guides: bool,
    ) -> None:
        from services.layout_service import load_pil_font

        if show_guides:
            bx0 = round(line.box_x_mm * px_per_mm)
            by0 = round(line.box_y_mm * px_per_mm)
            bx1 = round((line.box_x_mm + line.box_width_mm) * px_per_mm)
            by1 = round((line.box_y_mm + line.box_height_mm) * px_per_mm)
            guide_col = "#EF4444" if line.overflows else "#CBD5E1"
            draw.rectangle([bx0, by0, bx1, by1], outline=guide_col, width=1)

        text_color = "#000000"
        size_px = max(6, round(line.font_height_mm * px_per_mm))
        font = load_pil_font(
            line.font_family or plan.font_family,
            line.bold,
            size_px,
            italic=line.italic,
        )
        char_spacing_px = line.char_spacing_mm * px_per_mm

        bbox = font.getbbox(line.text)
        glyph_offset_x = bbox[0]
        glyph_offset_y = bbox[1]
        raw_w = max(1, int(round(max(float(bbox[2] - bbox[0]), float(font.getlength(line.text))))))
        if abs(char_spacing_px) >= 0.05 and len(line.text) > 1:
            raw_w = max(
                1,
                int(
                    round(
                        sum(float(font.getlength(ch)) for ch in line.text)
                        + (len(line.text) - 1) * char_spacing_px
                    )
                ),
            )
        raw_h = max(1, int(round(bbox[3] - bbox[1])) + 4)

        dest_x = round(line.text_x_mm * px_per_mm)
        dest_y = round(line.text_y_mm * px_per_mm)

        justified_drawn = False
        if line.alignment.value == "justify" and len(line.text.split()) > 1:
            justified_drawn = _draw_justified_text(
                canvas,
                (dest_x, dest_y),
                line.text,
                font,
                text_color,
                line.box_width_mm * px_per_mm,
                char_spacing_px,
                line.font_width_scale,
            )

        if not justified_drawn:
            if abs(line.font_width_scale - 1.0) < 0.01:
                _draw_text_with_spacing(
                    draw,
                    (dest_x - glyph_offset_x, dest_y - glyph_offset_y),
                    line.text,
                    font,
                    text_color,
                    char_spacing_px,
                )
            else:
                pad = 6
                tmp = Image.new("RGBA", (raw_w + pad * 2, raw_h + pad * 2), (0, 0, 0, 0))
                tmp_draw = ImageDraw.Draw(tmp)
                _draw_text_with_spacing(
                    tmp_draw,
                    (pad - glyph_offset_x, pad - glyph_offset_y),
                    line.text,
                    font,
                    text_color,
                    char_spacing_px,
                )
                scaled_w = max(1, round(tmp.width * line.font_width_scale))
                scaled = tmp.resize((scaled_w, tmp.height), Image.Resampling.LANCZOS)
                offset_pad_x = round(pad * line.font_width_scale)
                canvas.alpha_composite(scaled, (dest_x - offset_pad_x, dest_y - pad))

        if line.underline:
            try:
                ascent, descent = font.getmetrics()
            except AttributeError:
                ascent = round(size_px * 0.8)
                descent = round(size_px * 0.2)
            baseline_y = dest_y - glyph_offset_y + ascent
            ul_offset = max(1, round(descent * 0.28)) if descent > 0 else max(1, round(size_px * 0.06))
            ul_y = baseline_y + ul_offset
            ul_thickness = max(1, round(size_px * 0.065))
            if justified_drawn:
                ul_w = max(1, round(line.box_width_mm * px_per_mm))
            else:
                ul_w = max(1, round(raw_w * line.font_width_scale))
            draw.rectangle(
                [dest_x, ul_y, dest_x + ul_w - 1, ul_y + ul_thickness - 1],
                fill=text_color,
            )

    def _render_barcode_zone(
        self,
        canvas: Image.Image,
        zone: BarcodeLayoutZone,
        px_per_mm: float,
        barcode_config: Optional[BarcodeConfig] = None,
    ) -> None:
        cfg = barcode_config or BarcodeConfig(
            enabled=True,
            format=zone.format,
            rotation=zone.rotation,
            position=zone.position,
            zone_width_mm=zone.zone_width_mm,
            quiet_zone_mm=zone.quiet_zone_mm,
            show_human_readable=zone.show_human_readable,
            module_width_mm=max(0.20, min(1.50, zone.module_width_mm)),
        )
        # Ensure we pass exact barcode rendering settings from zone
        effective_cfg = cfg.model_copy(
            update={
                "format": zone.format,
                "rotation": zone.rotation,
                "position": zone.position,
                "quiet_zone_mm": zone.quiet_zone_mm,
                "show_human_readable": zone.show_human_readable,
            }
        )
        target_w_px = max(16, round(zone.draw_width_mm * px_per_mm))
        target_h_px = max(16, round(zone.draw_height_mm * px_per_mm))
        bc_img = self._barcode_service.render_barcode_image(
            data=zone.data,
            config=effective_cfg,
            target_width_px=target_w_px,
            target_height_px=target_h_px,
            px_per_mm=px_per_mm,
        ).convert("RGBA")

        # Center precisely within draw box inside Zone 3
        paste_x = round(zone.draw_x_mm * px_per_mm) + max(0, (target_w_px - bc_img.width) // 2)
        paste_y = round(zone.draw_y_mm * px_per_mm) + max(0, (target_h_px - bc_img.height) // 2)
        canvas.alpha_composite(bc_img, (paste_x, paste_y))

    def render_qpixmap(
        self,
        plan: StickerLayoutPlan,
        px_per_mm: float = 8.0,
        show_guides: bool = False,
        barcode_config: Optional[BarcodeConfig] = None,
    ) -> QPixmap:
        """Convert rendered PIL RGB image into a crisp QPixmap for PySide6."""
        rgb = self.render_sticker_image(
            plan,
            px_per_mm=px_per_mm,
            show_guides=show_guides,
            for_thermal_print=False,
            barcode_config=barcode_config,
        )
        data = rgb.tobytes("raw", "RGB")
        qimg = QImage(data, rgb.width, rgb.height, rgb.width * 3, QImage.Format.Format_RGB888)
        return QPixmap.fromImage(qimg.copy())
