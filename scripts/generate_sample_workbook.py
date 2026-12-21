"""Generate the official SmartLabel v2 two-worksheet sample Excel workbook."""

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

BARCODE_HEADERS = [
    "Item No.",
    "Product Name",
    "Barcode No.",
]

# Product Master rows (Barcode No. populated via Excel XLOOKUP formula pointing to Barcode Master)
PRODUCT_ROWS = [
    ["01291", "Cotton Shirt", "PREMIUM COTTON", "SIZE XL", "NAVY BLUE", None, None, None],
    ["01399", "Formal Shirt", "FORMAL SHIRT", "SIZE L", "BLACK", "MRP 1899", "NEW ARRIVAL", None],
    ["01450", "Denim Jeans", "DENIM JEANS", "SIZE 32", "INDIGO BLUE", "MRP 2199", "CORE COLLECTION", "WASHED"],
    ["01310", "Polo T-Shirt", "PIQUE POLO", "SIZE M", "FOREST GREEN", "MRP 999", None, None],
    ["00540", "Wool Blazer", "EXECUTIVE BLAZER", None, "SIZE 40", None, "CHARCOAL", "DRY CLEAN ONLY"],
    [
        "00712",
        "Export Chino Trouser",
        "EXPORT QUALITY STRETCH CHINO TROUSER SPECIAL EDITION",
        "SIZE 34",
        "KHAKI",
        "MRP 2499",
        None,
        None,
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
    ],
    ["01500", "Linen Shirt", "PURE LINEN SHIRT", "SIZE M", "WHITE", "MRP 2299", None, None],
    # Deliberately missing barcode assignment for operator warning testing
    ["09999", "Prototype Garment", "SAMPLE RUN", "SIZE M", "TEST BATCH", None, None, None],
]

# Authoritative Barcode Master records (company-assigned barcode numbers, distinct from Item No.)
BARCODE_ROWS = [
    ["01291", "Cotton Shirt", "8901234501290"],
    ["01399", "Formal Shirt", "8901234501399"],
    ["01450", "Denim Jeans", "8901234501450"],
    ["01310", "Polo T-Shirt", "8901234501313"],
    ["00540", "Wool Blazer", "8901234500545"],
    ["00712", "Export Chino Trouser", "8901234500712"],
    ["00888", "Thermal Winter Jacket", "8901234500880"],
    ["01500", "Linen Shirt", "8901234501504"],
    ["00009", "Kids Hoodie", "8901234500095"],
]


def create_sample_workbook(target_path: Path) -> Path:
    """Create a realistic two-sheet SmartLabel v2 sample workbook."""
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
        # XLOOKUP formula preserved for Excel users; SmartLabel resolves authoritatively in app
        formula = f"=IFERROR(INDEX('Barcode Master'!$C:$C,MATCH(A{idx},'Barcode Master'!$A:$A,0)),\"\")"
        ws_prod.append([*row_data, formula])
        ws_prod.cell(row=idx, column=1).number_format = "@"

    # Add a numeric zero-padded Item No. row to verify Excel format preservation
    num_row = ws_prod.max_row + 1
    num_formula = f"=IFERROR(INDEX('Barcode Master'!$C:$C,MATCH(TEXT(A{num_row},\"00000\"),'Barcode Master'!$A:$A,0)),\"\")"
    ws_prod.append([9, "Kids Hoodie", "FLEECE HOODIE", "AGE 8-9 YRS", "CRIMSON", "MRP 1199", None, None, num_formula])
    ws_prod.cell(row=num_row, column=1).number_format = "00000"

    prod_widths = [14, 24, 34, 28, 28, 24, 18, 18, 20]
    for idx, w in enumerate(prod_widths, start=1):
        ws_prod.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w

    # Sheet 2: Barcode Master
    ws_bc = wb.create_sheet(title="Barcode Master")
    ws_bc.append(BARCODE_HEADERS)
    for col_idx in range(1, len(BARCODE_HEADERS) + 1):
        cell = ws_bc.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font

    for idx, row_data in enumerate(BARCODE_ROWS, start=2):
        ws_bc.append(row_data)
        ws_bc.cell(row=idx, column=1).number_format = "@"
        ws_bc.cell(row=idx, column=3).number_format = "@"

    bc_widths = [14, 26, 22]
    for idx, w in enumerate(bc_widths, start=1):
        ws_bc.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w

    wb.save(str(target_path))
    wb.close()
    return target_path


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "assets" / "sample_products.xlsx"
    created = create_sample_workbook(out)
    print(f"Created sample workbook at: {created}")
