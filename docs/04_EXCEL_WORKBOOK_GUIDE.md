# SmartLabel — Excel Workbook Format Guide

SmartLabel reads one `.xlsx` or `.xlsm` worksheet containing product and barcode data. The workbook is read-only and is never modified by SmartLabel.

## Product worksheet

Use one row per product, with the column headers in row 1:

| Column | Header | Type / Rules |
|---|---|---|
| A | `Item No.` | Text, unique product key. Keep leading zeros (e.g. `01291`). |
| B | `Product Name` | Text, used for partial-name search. Cannot be blank. |
| C | `Line 1` | Sticker Zone 1 header text. |
| D–H | `Line 2` – `Line 6` | Sticker Zone 2 body text. Empty cells are skipped while preserving line order. |
| I | `Barcode No.` | The company's assigned barcode for this item, entered directly on the same row. Keep leading zeros and format as text. |

Map column I as `Barcode No.` in **Excel & Data → Worksheet & Column Mapping**. If your worksheet uses different column names or positions, change its column mapping there. Item No., product name, sticker text, and barcode are loaded from one matching row; no separate barcode worksheet or duplicate item entry is required.

## Barcode validation

The selected barcode format is checked when the workbook is reloaded:

- Missing barcode values generate a warning and follow the configured Missing Barcode Policy.
- Duplicate barcodes across different items are errors when unique barcodes are required; otherwise they are warnings.
- Barcode values that do not match the selected symbology are reported.
- Excel formulas without a cached value are not evaluated. Enter the assigned barcode directly in the `Barcode No.` cell.
- Excel errors such as `#N/A` and `#REF!` are reported.

SmartLabel preserves Item No. and barcode values as text where possible and never generates a barcode from Item No. The workbook can remain open in Excel while SmartLabel reads it.
