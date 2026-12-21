# SmartLabel v2.0.0 — Excel Workbook Format Guide

SmartLabel expects a `.xlsx` or `.xlsm` workbook containing **two worksheets**. The workbook is never modified by SmartLabel.

## Worksheet 1: `Product Master`
One row per product. Required headers (row 1):

| Column | Header | Type / Rules |
|---|---|---|
| A | `Item No.` | Text (`@`), unique primary key, leading zeros preserved (e.g. `01291`). |
| B | `Product Name` | Text, secondary partial-match search key. Cannot be blank. |
| C | `Line 1` | Sticker **Zone 1 (Header)** text. Always placed in Zone 1. |
| D–H | `Line 2` – `Line 6` | Sticker **Zone 2 (Body)** text. Empty cells are skipped with zero gaps. |
| I | `Barcode No.` | Formula (e.g. `=XLOOKUP(...)` or `=IFERROR(INDEX(...MATCH(...)),"")`) pulling from `Barcode Master`. Preserved untouched by SmartLabel. |

## Worksheet 2: `Barcode Master` (Authoritative Source)
One row per product-to-barcode assignment.

| Column | Header | Type / Rules |
|---|---|---|
| A | `Item No.` | Text (`@`), matches `Product Master.Item No.` |
| B | `Product Name` | Text, cross-checked against `Product Master` for mismatches. |
| C | `Barcode No.` | Text (`@`), actual company-assigned barcode number (leading zeros preserved). |

## Formula Preservation
SmartLabel reads formulas and cached values safely in memory without executing Excel. You may use `=XLOOKUP(A2,'Barcode Master'!A:A,'Barcode Master'!C:C,"")` or `=IFERROR(INDEX('Barcode Master'!$C:$C,MATCH(A2,'Barcode Master'!$A:$A,0)),"")`. Even if cached values are missing, SmartLabel resolves the barcode directly from `Barcode Master`.

## Validation Rules Checked on Reload
- Missing barcode mapping for a product
- Orphan `Item No.` in `Barcode Master` not present in `Product Master`
- Duplicate `Item No.` in either worksheet
- Duplicate `Barcode No.` across distinct items (configurable)
- `Product Name` mismatch between worksheets
- Blank `Product Name`, blank `Barcode No.`, or all empty lines
- Invalid barcode format / EAN-13 check-digit error
- Unresolved Excel formulas or error literals (`#N/A`, `#REF!`, etc.)
- Locked or inaccessible workbook
