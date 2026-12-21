"""Generate the official SmartLabel single-worksheet sample Excel workbook."""

from __future__ import annotations

from pathlib import Path
import openpyxl
from openpyxl.styles import Font, PatternFill

PRODUCT_HEADERS = [
    "Item No.",
    "Product Name",
    "Line 1",
    "Line 2",
    "Line 3",
    "Line 4",
    "Line 5",
    "Line 6",
    "Barcode No.",
]

# Product rows include the company-assigned Barcode No. in the last column.
PRODUCT_ROWS = [
    ["01291", "Cotton Shirt", "PREMIUM COTTON", "SIZE XL", "NAVY BLUE", None, None, None, "8901234501290"],
    ["01399", "Formal Shirt", "FORMAL SHIRT", "SIZE L", "BLACK", "MRP 1899", "NEW ARRIVAL", None, "8901234501399"],
    ["01450", "Denim Jeans", "DENIM JEANS", "SIZE 32", "INDIGO BLUE", "MRP 2199", "CORE COLLECTION", "WASHED", "8901234501450"],
    ["01310", "Polo T-Shirt", "PIQUE POLO", "SIZE M", "FOREST GREEN", "MRP 999", None, None, "8901234501313"],
    ["00540", "Wool Blazer", "EXECUTIVE BLAZER", None, "SIZE 40", None, "CHARCOAL", "DRY CLEAN ONLY", "8901234500545"],
    [
        "00712",
        "Export Chino Trouser",
        "EXPORT QUALITY STRETCH CHINO TROUSER SPECIAL EDITION",
        "SIZE 34",
        "KHAKI",
        "MRP 2499",
        None,
        None,
        "8901234500712",
    ],
    [
        "00888",
        "Thermal Winter Jacket",
        "WINTER PRO JACKET",
        "WATER-RESISTANT QUILTED MICROFIBER SHELL WITH THERMAL LINING",
        "SIZE XXL - CHEST 46 INCHES - INSULATED COLLAR",
        "MRP 4599 (INCL. OF ALL TAXES)",
        None,
        None,
        "8901234500880",
    ],
    ["01500", "Linen Shirt", "PURE LINEN SHIRT", "SIZE M", "WHITE", "MRP 2299", None, None, "8901234501504"],
    # Deliberately missing barcode assignment for operator warning testing
    ["09999", "Prototype Garment", "SAMPLE RUN", "SIZE M", "TEST BATCH", None, None, None, None],
]

def create_sample_workbook(target_path: Path) -> Path:
    """Create a realistic single-sheet SmartLabel sample workbook."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()

    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")

    # Sheet 1: Product Master
    ws_prod = wb.active
    ws_prod.title = "Product Master"
    ws_prod.append(PRODUCT_HEADERS)
    for col_idx in range(1, len(PRODUCT_HEADERS) + 1):
        cell = ws_prod.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font

    for idx, row_data in enumerate(PRODUCT_ROWS, start=2):
        ws_prod.append(row_data)
        ws_prod.cell(row=idx, column=1).number_format = "@"
        ws_prod.cell(row=idx, column=9).number_format = "@"

    # Add a numeric zero-padded Item No. row to verify Excel format preservation
    num_row = ws_prod.max_row + 1
    ws_prod.append([9, "Kids Hoodie", "FLEECE HOODIE", "AGE 8-9 YRS", "CRIMSON", "MRP 1199", None, None, "8901234500095"])
    ws_prod.cell(row=num_row, column=1).number_format = "00000"

    prod_widths = [14, 24, 34, 28, 28, 24, 18, 18, 20]
    for idx, w in enumerate(prod_widths, start=1):
        ws_prod.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w

    wb.save(str(target_path))
    wb.close()
    return target_path


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "assets" / "sample_products.xlsx"
    created = create_sample_workbook(out)
    print(f"Created sample workbook at: {created}")
