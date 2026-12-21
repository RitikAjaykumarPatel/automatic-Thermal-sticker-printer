# SmartLabel — Barcode Column Guide

## Core Principle
- **`Item No.`** is the internal product identifier.
- **`Barcode No.`** is the actual barcode number purchased/assigned by the company.
- **They are never interchangeable.** SmartLabel never generates a barcode from `Item No.`.

## One-row product and barcode data
Enter the assigned `Barcode No.` in the same row as its `Item No.`, `Product Name`, and sticker lines. Place/map the barcode column after the sticker-line columns (after `Line 6` in the default layout). SmartLabel reads the whole record from that row, so the item and product name do not need to be entered again on another worksheet.

## Supported Symbologies
| Format | Rules |
|---|---|
| **Code 128** (default) | Printable ASCII characters. Recommended for variable-length company barcodes. |
| **Code 39** | Uppercase `A–Z`, digits `0–9`, and `- . space $ / + %` only. |
| **EAN-13** | Exactly 13 numeric digits with valid GS1 check digit. Rejected automatically if invalid. |
| **QR Code** (optional) | Up to 500 characters, Error Correction M. |

## Missing Barcode Policy
Administrators choose in **Barcode Settings**:
1. **Warn operator & print without barcode** (default) — shows warning dialog; collapses Zone 3 so Zone 2 uses full width.
2. **Block printing when barcode is missing or invalid** — disables the Print button until the product's `Barcode No.` is corrected and Excel data is reloaded.

## Physical Scanability Guidelines (203 DPI)
- Minimum safe module width: `0.25 mm` (~2 dots on TSC TTP-244 Pro).
- Minimum quiet zone: `1.5 mm` (`2.5 mm` recommended default).
- Default orientation: **90° anticlockwise** (vertical bars spanning Zone 2 height).
- Always scan printed labels with a real handheld barcode scanner before production runs.
