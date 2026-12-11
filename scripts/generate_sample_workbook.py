"""Generate the official SmartLabel sample Excel workbook for testing and demo."""

from __future__ import annotations

from pathlib import Path
import openpyxl
from openpyxl.styles import Font, PatternFill

HEADERS = [
    "Plan No.",
    "Product Name",
    "Sticker Code",
    "Line 1",
    "Line 2",
    "Line 3",
    "Line 4",
    "Line 5",
    "Line 6",
]

SAMPLE_ROWS = [
    # 3 populated lines, leading zero
    ["01291", "Cotton Shirt", "01", "PREMIUM COTTON", "SIZE XL", "NAVY BLUE", None, None, None],
    # 5 populated lines, leading zero
    ["01399", "Formal Shirt", "02", "FORMAL SHIRT", "SIZE L", "BLACK", "MRP 1899", "NEW", None],
    # 6 populated lines
    ["01450", "Denim Jeans", "03", "DENIM JEANS", "SIZE 32", "BLUE", "MRP 2199", "COLLECTION", "WASHED"],
    # 4 populated lines
    ["01310", "Polo T-Shirt", "03", "PIQUE POLO", "SIZE M", "FOREST GREEN", "MRP 999", None, None],
    # Empty cells between populated columns
    ["00540", "Wool Blazer", "04", "EXECUTIVE BLAZER", None, "SIZE 40", None, "CHARCOAL", "DRY CLEAN ONLY"],
    # Very long Line 1
    [
        "00712",
        "Export Chino Trouser",
        "02",
        "EXPORT QUALITY STRETCH CHINO TROUSER SPECIAL EDITION",
        "SIZE 34",
        "KHAKI",
        "MRP 2499",
        None,
        None,
    ],
    # Very long lower lines
    [
        "00888",
        "Thermal Winter Jacket",
        "05",
        "WINTER PRO JACKET",
        "WATER-RESISTANT QUILTED MICROFIBER SHELL WITH THERMAL LINING",
        "SIZE XXL • CHEST 46 INCHES • EXTRA INSULATED COLLAR",
        "MRP 4599 (INCL. OF ALL TAXES)",
        None,
        None,
    ],
    # Unknown Sticker Code
    ["09999", "Prototype Garment", "99", "SAMPLE RUN", "SIZE M", "TEST BATCH", None, None, None],
]


def create_sample_workbook(target_path: Path) -> Path:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Products"

    ws.append(HEADERS)
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    for col_idx in range(1, len(HEADERS) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font

    for row_data in SAMPLE_ROWS:
        ws.append(row_data)

    # Add a numeric zero-padded Plan No. row to verify Excel numeric formatting preservation
    ws.append([9, "Kids Hoodie", "01", "FLEECE HOODIE", "AGE 8-9 YRS", "CRIMSON RED", "MRP 1199", None, None])
    num_row = ws.max_row
    ws.cell(row=num_row, column=1).number_format = "00000"

    # Format text Plan No. and Sticker Code cells explicitly as text
    for r in range(2, ws.max_row):
        ws.cell(row=r, column=1).number_format = "@"
        ws.cell(row=r, column=3).number_format = "@"
    ws.cell(row=num_row, column=3).number_format = "@"

    widths = [14, 24, 14, 34, 28, 28, 22, 18, 18]
    for idx, w in enumerate(widths, start=1):
        col_letter = openpyxl.utils.get_column_letter(idx)
        ws.column_dimensions[col_letter].width = w

    wb.save(str(target_path))
    wb.close()
    return target_path


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "assets" / "sample_products.xlsx"
    created = create_sample_workbook(out)
    print(f"Created sample workbook at: {created}")
