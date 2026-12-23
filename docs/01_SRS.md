# SmartLabel v2.1.0 — Software Requirements Specification (SRS)

## 1. Purpose
SmartLabel is an offline Windows desktop application for designing, previewing, and printing **100 × 60 mm landscape** monochrome thermal product stickers through installed Windows printer drivers. Compatibility depends on the specific thermal printer model, installed driver, and supported label configuration.

## 2. Scope
- Product lookup by exact **Item No.** (leading zeros preserved) or partial **Product Name**.
- Single-worksheet Excel workbook (`Product Master`) containing product details, sticker lines, and assigned `Barcode No.` in one row (read-only, never modified).
- Dynamic **three-zone monochrome sticker layout** (Zone 1 Header, Zone 2 Body, Zone 3 optional Barcode/QR).
- Company-assigned barcodes: **Code 128**, **Code 39**, **UPC-A** (strict 12-digit numeric + check digit), and **QR Code**.
- Modern full-width horizontally scrollable top navigation bar, 50/50 two-column Operator layout, and global **Light / Dark / Auto** themes.
- Role-based access control (Operator vs Administrator) with Argon2id password protection, inactivity auto-lock, and secret-redacted audit logging.
- SQLite print history persistence.

## 3. Functional Requirements
| ID | Requirement | Status |
|---|---|---|
| FR-01 | Exact `Item No.` search preserving leading zeros | Implemented |
| FR-02 | Partial case-insensitive `Product Name` search with multi-match picker | Implemented |
| FR-03 | Read-only lock-safe Excel reading from single `Product Master` worksheet (9 columns) | Implemented |
| FR-04 | Read assigned `Barcode No.` as text directly from the product row without fabricating, padding, or truncating | Implemented |
| FR-05 | Per-line Excel horizontal alignment (`left`, `center`, `right`, `justify`) respected during Auto Fit with configured fallback | Implemented |
| FR-06 | Excel validation report for duplicates, invalid formats/check digits, blanks, and formula errors | Implemented |
| FR-07 | Three-zone layout: Zone 1 fixed height Line 1; Zone 2 dynamic width Lines 2–6; Zone 3 optional rotated barcode/QR | Implemented |
| FR-08 | Unified single rendering pipeline for Preview and Printing (unaffected by app theme) | Implemented |
| FR-09 | Code 128, Code 39, UPC-A (12-digit GS1 check digit + guard bars + quiet zones), and QR Code (legacy EAN-13 preserved for existing configs) | Implemented |
| FR-10 | Default rotation by symbology (`QR: 0°`; `Code 128 / Code 39 / UPC-A: 90° CCW`) with manual admin override | Implemented |
| FR-11 | Full-width top navigation bar with single lock/unlock icon beside `ADMINISTRATION` heading | Implemented |
| FR-12 | Responsive Operator Print Stickers layout with equal-width Product Search/Details and Preview/Print Controls columns | Implemented |
| FR-13 | Light (white/blue), Dark (dark/yellow), and Auto (live Windows system sync) global themes | Implemented |
| FR-14 | Windows printer discovery and Operator printer selection (no silent switching; driver-based default backend) | Implemented |
| FR-15 | Argon2id admin setup, login, password change, numeric-only auto-lock timeout (`minutes`), logic-layer RBAC | Implemented |
| FR-16 | SQLite audit log and print history persistence with confirmed reprint loading | Implemented |
| FR-17 | Standalone Windows `.exe` distribution built with PyInstaller | Implemented |
| FR-18 | Operator can refresh product data from the already-configured Excel workbook without changing its source or column mapping | Implemented |

## 4. Non-Functional Requirements
- Offline operation with zero cloud dependencies.
- Python 3.11+ and PySide6 targeting Windows 10/11 (x64).
- UI font: **Segoe UI Variable** with **Segoe UI** fallback (sticker printing font settings remain independent).
- Clear text contrast across Light and Dark themes on every screen, dialog, table, badge, button, and status message.
- Subtle, non-blocking animations for page switches, dialogs, and theme changes.
