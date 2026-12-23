# SmartLabel — Excel Workbook Format Guide

SmartLabel reads **one** `.xlsx` or `.xlsm` worksheet named **Product Master**. There is **no separate Barcode Master worksheet**. The workbook is opened strictly read-only and is never modified automatically.

## Required Column Order (Single `Product Master` Worksheet)

Use one row per product, with column headers in row 1:

| # | Column | Header | Type / Rules |
|---|---|---|---|
| 1 | A | `Item No.` | Text, unique product key. Format as Text to preserve leading zeros (e.g. `01291`). |
| 2 | B | `Product Name` | Text, used for partial-name search. Cannot be blank. |
| 3 | C | `Line 1` | Sticker Zone 1 header text (fixed height, white background, black text). |
| 4 | D | `Line 2` | Sticker Zone 2 body text (empty cells skipped while preserving order). |
| 5 | E | `Line 3` | Sticker Zone 2 body text. |
| 6 | F | `Line 4` | Sticker Zone 2 body text. |
| 7 | G | `Line 5` | Sticker Zone 2 body text. |
| 8 | H | `Line 6` | Sticker Zone 2 body text. |
| 9 | I | `Barcode No.` | Company-assigned barcode string for this item on the same row. Format as Text to preserve leading zeros. |

If your sheet uses custom header names or column positions, update the mapping under **Administration → Excel & Data → Worksheet & Column Mapping**.

## Excel-Based Text Alignment (Auto Fit)

When **Auto Fit** is enabled in Sticker Designer, SmartLabel reads the actual horizontal cell alignment (`left`, `center`, `right`, or `justify`) independently for each line (`Line 1`–`Line 6`). Unspecified cells use the fallback alignment configured in Sticker Designer.

## Barcode & Data Validation Rules

- `Item No.` and `Barcode No.` are always read and stored as strings (leading zeros preserved).
- SmartLabel never pads, truncates, modifies, or generates `Barcode No.` from `Item No.`.
- Duplicate `Item No.` values and duplicate `Barcode No.` values (when uniqueness is enabled) are flagged in the Workbook Validation Report.
- Barcode values are checked against the selected symbology (including exact 12-digit length and check digit for UPC-A).
- Excel formulas without cached values and Excel error literals (`#N/A`, `#REF!`, etc.) are reported.
- SmartLabel uses shared-read snapshots so the workbook can remain open in Microsoft Excel while SmartLabel reads it.
