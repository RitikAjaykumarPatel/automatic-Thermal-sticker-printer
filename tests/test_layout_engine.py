"""Tests for the dynamic three-zone monochrome sticker layout engine and barcodes."""

from __future__ import annotations

import pytest

from models.layout import (
    BarcodeConfig,
    BarcodeFormat,
    BarcodePosition,
    BarcodeRotation,
    LayoutConfig,
    TextAlignment,
)
from models.product import ProductRecord, StickerLine
from services.barcode_service import BarcodeService, compute_ean13_checksum, validate_barcode_data
from services.layout_service import LayoutService
from services.preview_service import PreviewService


def _make_product(item_no: str, lines: list[str | None], barcode_no: str = "8901234501290") -> ProductRecord:
    raw = [lines[i] if i < len(lines) else None for i in range(6)]
    pop = [StickerLine(line_number=i + 1, text=t) for i, t in enumerate(raw) if t]
    return ProductRecord(
        item_no=item_no,
        product_name="Test Product",
        barcode_no=barcode_no,
        barcode_from_master=bool(barcode_no),
        barcode_status="valid" if barcode_no else "missing",
        raw_lines=raw,
        populated_lines=pop,
    )


def test_fixed_header_height_and_dynamic_body_scaling() -> None:
    svc = LayoutService()
    cfg = LayoutConfig(header_height_mm=15.0)
    p3 = _make_product("01291", ["PREMIUM COTTON", "SIZE XL", "NAVY BLUE"])
    p6 = _make_product("01450", ["DENIM JEANS", "SIZE 32", "BLUE", "MRP 2199", "COLLECTION", "WASHED"])

    plan3 = svc.compute_layout(p3, cfg)
    plan6 = svc.compute_layout(p6, cfg)

    assert plan3.header_height_mm == 15.0
    assert plan6.header_height_mm == 15.0
    assert plan3.header_width_mm == 100.0
    assert plan6.header_width_mm == 100.0
    assert plan3.body_top_mm == 15.0
    assert plan6.body_top_mm == 15.0

    body3 = [l for l in plan3.lines if l.zone == "body"]
    body6 = [l for l in plan6.lines if l.zone == "body"]
    assert body3[0].font_height_mm > body6[0].font_height_mm
    assert not plan3.has_overflow


def test_zone1_strictly_displays_line1_only() -> None:
    svc = LayoutService()
    p = _make_product("01292", [None, "SIZE XL", "NAVY BLUE"])
    plan = svc.compute_layout(p, LayoutConfig())
    hdr_lines = [l for l in plan.lines if l.zone == "header"]
    body_lines = [l for l in plan.lines if l.zone == "body"]
    assert len(hdr_lines) == 0
    assert [l.source_line_number for l in body_lines] == [2, 3]


def test_dynamic_width_barcode_disabled_vs_enabled() -> None:
    svc = LayoutService()
    p = _make_product("01291", ["OXFORD", "SIZE L", "SKY BLUE", "MRP 1899"], barcode_no="8901234501290")

    cfg_off = LayoutConfig(barcode=BarcodeConfig(enabled=False))
    plan_off = svc.compute_layout(p, cfg_off)
    assert plan_off.barcode_zone is None
    assert plan_off.body_width_mm == 100.0
    assert plan_off.body_x_mm == 0.0

    cfg_on = LayoutConfig(
        barcode=BarcodeConfig(enabled=True, zone_width_mm=22.0, gap_from_body_mm=2.0, position=BarcodePosition.RIGHT)
    )
    plan_on = svc.compute_layout(p, cfg_on)
    assert plan_on.barcode_zone is not None and plan_on.barcode_zone.active
    assert plan_on.body_width_mm == pytest.approx(76.0)
    assert plan_on.barcode_zone.zone_x_mm == pytest.approx(78.0)
    assert plan_on.barcode_zone.zone_y_mm == plan_on.body_top_mm
    assert plan_on.barcode_zone.zone_height_mm == plan_on.body_height_mm

    # Left position flips cleanly without overlap
    cfg_left = LayoutConfig(
        barcode=BarcodeConfig(enabled=True, zone_width_mm=20.0, gap_from_body_mm=3.0, position=BarcodePosition.LEFT)
    )
    plan_left = svc.compute_layout(p, cfg_left)
    assert plan_left.barcode_zone is not None
    assert plan_left.barcode_zone.zone_x_mm == 0.0
    assert plan_left.body_x_mm == pytest.approx(23.0)
    assert plan_left.body_width_mm == pytest.approx(77.0)


def test_missing_barcode_collapses_zone3_to_full_width_and_warns() -> None:
    svc = LayoutService()
    p = _make_product("09999", ["SAMPLE", "SIZE M"], barcode_no="")
    plan = svc.compute_layout(p, LayoutConfig(barcode=BarcodeConfig(enabled=True)))
    assert plan.barcode_zone is None
    assert plan.body_width_mm == 100.0
    assert any("no assigned Barcode No" in w for w in plan.warnings)


def test_barcode_rotations_and_formats_render_monochrome() -> None:
    preview = PreviewService()
    svc = LayoutService()
    p = _make_product("01291", ["SHIRT", "SIZE L", "WHITE"], barcode_no="8901234501290")

    for rot in (
        BarcodeRotation.DEG_0,
        BarcodeRotation.DEG_90_CCW,
        BarcodeRotation.DEG_180,
        BarcodeRotation.DEG_90_CW,
    ):
        cfg = LayoutConfig(barcode=BarcodeConfig(enabled=True, format=BarcodeFormat.CODE128, rotation=rot))
        plan = svc.compute_layout(p, cfg)
        img = preview.render_sticker_image(plan, px_per_mm=6.0)
        assert img.size == (600, 360)
        # Verify white background in Zone 1 corner (never inverted black header!)
        assert img.getpixel((5, 5)) == (255, 255, 255)

    # QR code optional support
    qr_cfg = LayoutConfig(barcode=BarcodeConfig(enabled=True, format=BarcodeFormat.QR, rotation=BarcodeRotation.DEG_0))
    qr_plan = svc.compute_layout(p, qr_cfg)
    assert qr_plan.barcode_zone is not None and qr_plan.barcode_zone.active
    qr_img = preview.render_sticker_image(qr_plan, px_per_mm=6.0)
    assert qr_img.size == (600, 360)


def test_barcode_validation_rules_and_ean13_checksum() -> None:
    assert compute_ean13_checksum("890123450129") == "0"
    assert validate_barcode_data("8901234501290", BarcodeFormat.EAN13) == (True, None)
    ok, err = validate_barcode_data("8901234501299", BarcodeFormat.EAN13)
    assert not ok and "check digit" in (err or "").lower()

    assert validate_barcode_data("ABC-123", BarcodeFormat.CODE39) == (True, None)
    assert not validate_barcode_data("abc-123", BarcodeFormat.CODE39)[0]

    assert validate_barcode_data("01291-A", BarcodeFormat.CODE128) == (True, None)
    assert not validate_barcode_data("", BarcodeFormat.CODE128)[0]


def test_long_text_overflow_and_justified_baseline() -> None:
    svc = LayoutService()
    preview = PreviewService()

    absurd = _make_product("09000", ["A" * 160, "B" * 160])
    plan = svc.compute_layout(absurd, LayoutConfig())
    assert plan.has_overflow

    # Justified alignment keeps mixed-case words on same baseline
    p_just = _make_product("J-1", ["HEADER", "ace XL"], barcode_no="")
    j_plan = svc.compute_layout(p_just, LayoutConfig(body_alignment=TextAlignment.JUSTIFY, barcode=BarcodeConfig(enabled=False)))
    body_line = next(l for l in j_plan.lines if l.zone == "body")
    image = preview.render_sticker_image(j_plan, px_per_mm=8.0)
    px = 8.0
    left_box = image.crop((
        round(body_line.box_x_mm * px),
        round((body_line.text_y_mm - 1.0) * px),
        round((body_line.box_x_mm + body_line.box_width_mm * 0.4) * px),
        round((body_line.text_y_mm + body_line.font_height_mm + 2.0) * px),
    ))
    right_box = image.crop((
        round((body_line.box_x_mm + body_line.box_width_mm * 0.6) * px),
        round((body_line.text_y_mm - 1.0) * px),
        round((body_line.box_x_mm + body_line.box_width_mm) * px),
        round((body_line.text_y_mm + body_line.font_height_mm + 2.0) * px),
    ))
    left_ink = left_box.convert("L").point(lambda v: 255 if v < 200 else 0).getbbox()
    right_ink = right_box.convert("L").point(lambda v: 255 if v < 200 else 0).getbbox()
    assert left_ink is not None and right_ink is not None
    assert abs(left_ink[3] - right_ink[3]) <= 3
    assert left_ink[1] > right_ink[1]


def test_barcode_service_rejects_invalid_data() -> None:
    bs = BarcodeService()
    with pytest.raises(Exception):
        bs.render_barcode_image("bad_ean", BarcodeConfig(format=BarcodeFormat.EAN13), 120, 200, 8.0)


def test_excel_cell_alignment_per_line_in_auto_fit(tmp_path: Path) -> None:
    import openpyxl
    from openpyxl.styles import Alignment

    from data_sources.excel_source import ExcelDataSource
    from models.layout import TextAlignment
    from models.settings import ExcelConfig

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Product Master"
    ws.append(["Item No.", "Product Name", "Line 1", "Line 2", "Line 3", "Line 4", "Line 5", "Line 6"])
    ws.append(["01001", "Aligned Item", "HEADER", "LEFT LINE", "RIGHT LINE", "CENTER LINE", "FALLBACK LINE", ""])

    ws["C2"].alignment = Alignment(horizontal="right")
    ws.column_dimensions["D"].alignment = Alignment(horizontal="left")
    ws["E2"].alignment = Alignment(horizontal="right")
    ws["F2"].alignment = Alignment(horizontal="center")
    # G2 has no explicit alignment -> should use fallback body_alignment

    wb_path = tmp_path / "aligned.xlsx"
    wb.save(wb_path)

    src = ExcelDataSource(ExcelConfig(workbook_path=str(wb_path)))
    report = src.reload_and_validate()
    assert report.ok
    res = src.search("01001")
    assert res.found and res.product is not None

    cfg = LayoutConfig(
        header_auto_fit=True,
        body_auto_fit=True,
        header_alignment=TextAlignment.CENTER,
        body_alignment=TextAlignment.LEFT,
    )
    plan = LayoutService().compute_layout(res.product, cfg)
    by_line = {line.source_line_number: line for line in plan.lines}

    assert by_line[1].alignment == TextAlignment.RIGHT
    assert by_line[2].alignment == TextAlignment.LEFT
    assert by_line[3].alignment == TextAlignment.RIGHT
    assert by_line[4].alignment == TextAlignment.CENTER
    assert by_line[5].alignment == TextAlignment.LEFT  # fallback

    # Verify x positions reflect left vs right vs center
    assert by_line[2].text_x_mm < by_line[4].text_x_mm < by_line[3].text_x_mm


def test_excel_italic_underline_and_alignment_option(tmp_path: Path) -> None:
    import openpyxl
    from openpyxl.styles import Alignment, Font

    from data_sources.excel_source import ExcelDataSource
    from models.layout import TextAlignment
    from models.settings import ExcelConfig
    from services.preview_service import PreviewService

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Product Master"
    ws.append(["Item No.", "Product Name", "Line 1", "Line 2", "Line 3", "Line 4", "Line 5", "Line 6"])
    ws.append(["01002", "Styled Item", "HEADER", "ITALIC LINE", "UNDERLINED LINE", "BOTH STYLES", "PLAIN LINE", ""])

    ws["C2"].font = Font(italic=True, underline="single")
    ws["C2"].alignment = Alignment(horizontal="left")
    ws["D2"].font = Font(italic=True)
    ws.column_dimensions["E"].font = Font(underline="single")
    ws["E2"].alignment = Alignment(horizontal="right")
    ws["F2"].font = Font(italic=True, underline="double")
    ws["F2"].alignment = Alignment(horizontal="justify")
    ws["G2"].font = Font(italic=False, underline="none")

    wb_path = tmp_path / "styled.xlsx"
    wb.save(wb_path)

    src = ExcelDataSource(ExcelConfig(workbook_path=str(wb_path)))
    report = src.reload_and_validate()
    assert report.ok
    res = src.search("01002")
    assert res.found and res.product is not None

    # 1) With use_excel_formatting=True (default): styles & alignment from Excel are preserved
    cfg_on = LayoutConfig(
        use_excel_formatting=True,
        header_alignment=TextAlignment.CENTER,
        body_alignment=TextAlignment.CENTER,
    )
    plan_on = LayoutService().compute_layout(res.product, cfg_on)
    by_line_on = {line.source_line_number: line for line in plan_on.lines}

    assert by_line_on[1].italic is True
    assert by_line_on[1].underline is True
    assert by_line_on[1].alignment == TextAlignment.LEFT

    assert by_line_on[2].italic is True
    assert by_line_on[2].underline is False

    assert by_line_on[3].italic is False
    assert by_line_on[3].underline is True
    assert by_line_on[3].alignment == TextAlignment.RIGHT

    assert by_line_on[4].italic is True
    assert by_line_on[4].underline is True
    assert by_line_on[4].alignment == TextAlignment.JUSTIFY

    assert by_line_on[5].italic is False
    assert by_line_on[5].underline is False
    assert by_line_on[5].alignment == TextAlignment.CENTER

    # Render both with and without underline on a single line and verify underline adds dark pixels
    ul_plan = LayoutService().compute_layout(
        res.product.model_copy(
            update={
                "populated_lines": [res.product.populated_lines[2]]  # UNDERLINED LINE only
            }
        ),
        cfg_on,
    )
    plain_plan = LayoutService().compute_layout(
        res.product.model_copy(
            update={
                "populated_lines": [
                    res.product.populated_lines[2].model_copy(update={"underline": False})
                ]
            }
        ),
        cfg_on,
    )
    preview = PreviewService()
    img_ul = preview.render_sticker_image(ul_plan, px_per_mm=8.0, for_thermal_print=True)
    img_plain = preview.render_sticker_image(plain_plan, px_per_mm=8.0, for_thermal_print=True)
    dark_ul = sum(1 for px in img_ul.getdata() if px < 128)
    dark_plain = sum(1 for px in img_plain.getdata() if px < 128)
    assert dark_ul > dark_plain

    # 2) With use_excel_formatting=False: Excel italic, underline, and alignment are ignored
    cfg_off = LayoutConfig(
        use_excel_formatting=False,
        header_alignment=TextAlignment.CENTER,
        body_alignment=TextAlignment.LEFT,
    )
    plan_off = LayoutService().compute_layout(res.product, cfg_off)
    for line in plan_off.lines:
        assert line.italic is False
        assert line.underline is False
    by_line_off = {line.source_line_number: line for line in plan_off.lines}
    assert by_line_off[1].alignment == TextAlignment.CENTER
    assert by_line_off[3].alignment == TextAlignment.LEFT
    assert by_line_off[4].alignment == TextAlignment.LEFT
