"""Unified sticker rendering service shared by Live Preview and Thermal Printing."""

from __future__ import annotations

from typing import Optional

from PIL import Image, ImageDraw
from PySide6.QtGui import QImage, QPixmap

from models.layout import RenderedLineLayout, StickerLayoutPlan
from models.printer import MonochromePrintMode
from services.layout_service import load_pil_font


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


class PreviewService:
    """Renders StickerLayoutPlan into exact-proportion PIL images and Qt pixmaps."""

    def render_sticker_image(
        self,
        plan: StickerLayoutPlan,
        px_per_mm: float = 8.0,
        show_guides: bool = False,
        monochrome_mode: Optional[MonochromePrintMode] = None,
    ) -> Image.Image:
        """Render the 100x60 mm sticker using exact coordinates from StickerLayoutPlan."""
        width_px = max(1, round(plan.sticker_width_mm * px_per_mm))
        height_px = max(1, round(plan.sticker_height_mm * px_per_mm))
        header_h_px = round(plan.header_height_mm * px_per_mm)

        img = Image.new("RGBA", (width_px, height_px), "#FFFFFF")
        draw = ImageDraw.Draw(img)

        # Zone A background
        if monochrome_mode is None:
            header_fill = plan.header_bg_hex
        elif monochrome_mode == MonochromePrintMode.FULL_THERMAL_WITH_BANNER:
            header_fill = "#000000"
        else:
            # Pre-printed coloured stock: background is already coloured on physical label
            header_fill = "#FFFFFF"

        draw.rectangle([0, 0, width_px - 1, max(0, header_h_px - 1)], fill=header_fill)

        if show_guides:
            # Subtle zone separator and safe-margin guides for Sticker Designer mode
            draw.line([(0, header_h_px), (width_px, header_h_px)], fill="#94A3B8", width=1)

        for line in plan.lines:
            self._render_line(
                canvas=img,
                draw=draw,
                plan=plan,
                line=line,
                px_per_mm=px_per_mm,
                show_guides=show_guides,
                monochrome_mode=monochrome_mode,
            )

        if monochrome_mode is not None:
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
        monochrome_mode: Optional[MonochromePrintMode],
    ) -> None:
        if show_guides:
            bx0 = round(line.box_x_mm * px_per_mm)
            by0 = round(line.box_y_mm * px_per_mm)
            bx1 = round((line.box_x_mm + line.box_width_mm) * px_per_mm)
            by1 = round((line.box_y_mm + line.box_height_mm) * px_per_mm)
            guide_col = "#EF4444" if line.overflows else "#CBD5E1"
            draw.rectangle([bx0, by0, bx1, by1], outline=guide_col, width=1)

        if monochrome_mode is None:
            text_color = line.text_color_hex
        elif line.zone == "header":
            text_color = (
                "#FFFFFF"
                if monochrome_mode == MonochromePrintMode.FULL_THERMAL_WITH_BANNER
                else "#000000"
            )
        else:
            text_color = "#000000"

        size_px = max(6, round(line.font_height_mm * px_per_mm))
        font = load_pil_font(plan.font_family, line.bold, size_px)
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

    def render_qpixmap(
        self,
        plan: StickerLayoutPlan,
        px_per_mm: float = 8.0,
        show_guides: bool = False,
    ) -> QPixmap:
        """Convert rendered PIL RGB image into a crisp QPixmap for PySide6."""
        rgb = self.render_sticker_image(plan, px_per_mm=px_per_mm, show_guides=show_guides)
        data = rgb.tobytes("raw", "RGB")
        qimg = QImage(data, rgb.width, rgb.height, rgb.width * 3, QImage.Format.Format_RGB888)
        return QPixmap.fromImage(qimg.copy())
