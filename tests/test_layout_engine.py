"""Tests for the intelligent two-zone sticker layout engine and preview service."""

from __future__ import annotations

from database.sqlite_db import SQLiteDatabase
from models.layout import LayoutConfig, LineOffset, TextAlignment
from models.product import ProductRecord, StickerLine
from services.colour_service import ColourService
from services.layout_service import LayoutService
from services.preview_service import PreviewService


def _make_product(plan_no: str, lines: list[str], code: str = "01") -> ProductRecord:
    raw = [lines[i] if i < len(lines) else None for i in range(6)]
    pop = [StickerLine(line_number=i + 1, text=t) for i, t in enumerate(lines)]
    return ProductRecord(
        plan_no=plan_no,
        product_name="Test Product",
        sticker_code=code,
        raw_lines=raw,
        populated_lines=pop,
    )


def test_fixed_header_height_and_dynamic_body_scaling(temp_db: SQLiteDatabase) -> None:
    colour_svc = ColourService(temp_db)
    layout_svc = LayoutService()
    cfg = LayoutConfig(header_height_mm=16.0)

    p3 = _make_product("01291", ["PREMIUM COTTON", "SIZE XL", "NAVY BLUE"], code="01")
    p6 = _make_product(
        "01450",
        ["DENIM JEANS", "SIZE 32", "BLUE", "MRP 2199", "COLLECTION", "WASHED"],
        code="03",
    )

    plan3 = layout_svc.compute_layout(p3, colour_svc.resolve_colour("01"), cfg)
    plan6 = layout_svc.compute_layout(p6, colour_svc.resolve_colour("03"), cfg)

    # Zone A fixed header height invariant across different line counts
    assert plan3.header_height_mm == 16.0
    assert plan6.header_height_mm == 16.0
    assert plan3.body_top_mm == 16.0
    assert plan6.body_top_mm == 16.0

    # Zone B dynamic font sizing: 3-line product uses larger lower fonts than 6-line product
    body3 = [l for l in plan3.lines if l.zone == "body"]
    body6 = [l for l in plan6.lines if l.zone == "body"]
    assert len(body3) == 2
    assert len(body6) == 5
    assert body3[0].font_height_mm > body6[0].font_height_mm
    assert not plan3.has_overflow
    assert not plan6.has_overflow


def test_independent_width_scaling_for_long_line_1_and_lower_lines(temp_db: SQLiteDatabase) -> None:
    colour_svc = ColourService(temp_db)
    layout_svc = LayoutService()
    cfg = LayoutConfig()

    long_hdr = _make_product(
        "00712",
        ["EXPORT QUALITY STRETCH CHINO TROUSER SPECIAL EDITION", "SIZE 34", "KHAKI"],
        code="02",
    )
    plan = layout_svc.compute_layout(long_hdr, colour_svc.resolve_colour("02"), cfg)
    hdr_line = next(l for l in plan.lines if l.zone == "header")
    assert hdr_line.font_width_scale < 1.0
    assert hdr_line.measured_width_mm <= hdr_line.box_width_mm + 0.35


def test_overflow_detection_when_impossible_text_exceeds_minimums(temp_db: SQLiteDatabase) -> None:
    colour_svc = ColourService(temp_db)
    layout_svc = LayoutService()
    cfg = LayoutConfig()

    absurd = _make_product(
        "09000",
        ["SHORT HEADER", "A" * 160],
        code="01",
    )
    plan = layout_svc.compute_layout(absurd, colour_svc.resolve_colour("01"), cfg)
    assert plan.has_overflow
    assert len(plan.overflow_messages) >= 1


def test_manual_overrides_and_preview_rendering(temp_db: SQLiteDatabase) -> None:
    colour_svc = ColourService(temp_db)
    layout_svc = LayoutService()
    preview_svc = PreviewService()

    cfg = LayoutConfig(
        header_height_mm=18.0,
        manual_override_active=True,
        manual_header_font_mm=7.5,
        manual_header_width_scale=0.85,
        manual_body_font_mm=5.0,
        manual_body_width_scale=0.95,
        line_offsets={1: LineOffset(slot_index=1, dx_mm=2.5, dy_mm=1.0)},
    )
    p = _make_product("01291", ["PREMIUM COTTON", "SIZE XL", "NAVY BLUE"], code="01")
    plan = layout_svc.compute_layout(p, colour_svc.resolve_colour("01"), cfg)
    assert not plan.auto_fitted
    assert plan.header_height_mm == 18.0

    hdr = next(l for l in plan.lines if l.zone == "header")
    assert hdr.font_height_mm == 7.5
    assert hdr.font_width_scale == 0.85

    img = preview_svc.render_sticker_image(plan, px_per_mm=6.0)
    assert img.size == (600, 360)


def test_justified_alignment_uses_full_line_box_and_renders(temp_db: SQLiteDatabase) -> None:
    colour_svc = ColourService(temp_db)
    layout_svc = LayoutService()
    preview_svc = PreviewService()
    product = _make_product("JUSTIFY-1", ["PREMIUM COTTON", "SOFT WOVEN FABRIC"])
    config = LayoutConfig(body_alignment=TextAlignment.JUSTIFY)

    plan = layout_svc.compute_layout(product, colour_svc.resolve_colour("01"), config)
    body_line = next(line for line in plan.lines if line.zone == "body")

    assert body_line.alignment is TextAlignment.JUSTIFY
    assert body_line.text_x_mm == body_line.box_x_mm
    image = preview_svc.render_sticker_image(plan, px_per_mm=6.0)
    px_per_mm = 6.0
    text_top = max(0, round((body_line.text_y_mm - 1.0) * px_per_mm))
    text_bottom = round((body_line.text_y_mm + body_line.font_height_mm + 2.0) * px_per_mm)
    text_crop = image.crop(
        (
            round(body_line.box_x_mm * px_per_mm),
            text_top,
            round((body_line.box_x_mm + body_line.box_width_mm) * px_per_mm),
            text_bottom,
        )
    )
    ink = text_crop.convert("L").point(lambda pixel: 255 if pixel < 200 else 0)
    ink_bounds = ink.getbbox()
    assert ink_bounds is not None
    assert ink_bounds[2] >= text_crop.width - 3
