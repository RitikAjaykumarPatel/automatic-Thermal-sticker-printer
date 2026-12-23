# SmartLabel — Barcode & QR Guide

## Core Principles
- **`Item No.`** is the internal product identifier.
- **`Barcode No.`** is the company-assigned barcode supplied on the same `Product Master` row (column I by default).
- SmartLabel stores barcode values strictly as strings, preserves leading zeros, never pads or truncates values, and **never substitutes `Item No.` for `Barcode No.`**.
- There is **no separate Barcode Master worksheet**.

## Supported Symbologies & Default Rotations

| Symbology | Validation Rules | Default Rotation |
|---|---|---|
| **Code 128** | Printable ASCII characters | `90° anticlockwise` |
| **Code 39** | Uppercase `A–Z`, digits `0–9`, and `- . space $ / + %` only | `90° anticlockwise` |
| **UPC-A** | Strictly **12 numeric digits** including valid GS1 check digit; leading zeros preserved; no padding or truncation | `90° anticlockwise` |
| **QR Code** | Up to 500 characters (Error Correction M) | `0°` |

> **Note:** Default rotations apply automatically when an administrator changes the symbology dropdown in **Barcode Settings** or **Sticker Designer**. Administrators may manually override rotation at any time, and saved custom overrides are preserved across reloads. Legacy `EAN-13` configurations remain readable if already saved in an existing database.

## UPC-A Check-Digit & Proportion Rules
- Companies must supply complete 12-digit UPC-A strings including the check digit.
- SmartLabel validates: digits only, length strictly equal to 12, and GS1 Mod-10 check digit accuracy.
- UPC-A rendering preserves uniform 1X module proportions, extended start/center/end guard bars, and quiet zones without distorting bars to fill Zone 3.

## Missing Barcode Policy
Administrators configure behavior in **Barcode Settings**:
1. **Warn operator & print without barcode** — displays a warning confirmation; collapses Zone 3 so Zone 2 spans full width.
2. **Block printing when barcode is missing or invalid** — disables the Print button until the workbook is corrected and reloaded.

## Physical Scanability Guidelines (203 DPI)
- Minimum safe module width: `0.25 mm` (~2 dots at 203 DPI).
- Minimum quiet zone: `1.5 mm` (`2.5 mm` recommended; UPC-A enforces 9X quiet-zone budgeting).
- Always verify printed labels with a real barcode scanner before production runs.
