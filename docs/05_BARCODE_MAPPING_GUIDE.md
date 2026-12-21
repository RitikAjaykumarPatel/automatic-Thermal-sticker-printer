# SmartLabel v2.0.0 — Barcode Mapping Guide

## Core Principle
- **`Item No.`** is the internal product identifier.
- **`Barcode No.`** is the actual barcode number purchased/assigned by the company.
- **They are never interchangeable.** SmartLabel never generates a barcode from `Item No.`.

## Lookup Relationship
```
Product Master.Item No.  →  Barcode Master.Item No.  →  Barcode Master.Barcode No.
```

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
2. **Block printing when barcode is missing or invalid** — disables the Print button until `Barcode Master` is corrected and reloaded.

## Physical Scanability Guidelines (203 DPI)
- Minimum safe module width: `0.25 mm` (~2 dots on TSC TTP-244 Pro).
- Minimum quiet zone: `1.5 mm` (`2.5 mm` recommended default).
- Default orientation: **90° anticlockwise** (vertical bars spanning Zone 2 height).
- Always scan printed labels with a real handheld barcode scanner before production runs.
