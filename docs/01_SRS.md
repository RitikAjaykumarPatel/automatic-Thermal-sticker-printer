# SmartLabel v2.0.0 — Software Requirements Specification (SRS)

## 1. Purpose
SmartLabel is an offline Windows desktop application for thermal product sticker printing (100 × 60 mm landscape, monochrome black ink on white stock), primarily validated for the TSC TTP-244 Pro.

## 2. Scope
- Product lookup by exact **Item No.** (leading zeros preserved) or partial **Product Name**.
- Single-worksheet Excel workbook input with product details, sticker lines, and assigned barcode in the same row (read-only, never modified).
- Dynamic **three-zone monochrome sticker layout** (Header, Body, optional Barcode).
- Company-assigned barcode printing (Code 128, Code 39, EAN-13, optional QR Code).
- Role-based access control (Operator vs Administrator) with Argon2id password protection and audit logging.
- SQLite print history with safe migration of legacy v1 records.
- Out of scope: eCCOUNT ERP integration, Sticker Code / coloured header printing, cloud services.

## 3. Functional Requirements
| ID | Requirement | Status |
|---|---|---|
| FR-01 | Exact `Item No.` search preserving leading zeros | Implemented |
| FR-02 | Partial case-insensitive `Product Name` search with multi-match picker | Implemented |
| FR-03 | Read-only lock-safe Excel reading of product and barcode columns from one worksheet | Implemented |
| FR-04 | Read the assigned `Barcode No.` directly from its product row without generating values | Implemented |
| FR-05 | Excel validation report for duplicate items/barcodes, invalid formats, and blanks | Implemented |
| FR-06 | Three-zone layout: Zone 1 fixed height white/black Line 1; Zone 2 dynamic width Lines 2–6; Zone 3 optional rotated barcode | Implemented |
| FR-07 | Unified single rendering pipeline for Designer Preview, Operator Preview, and Printing | Implemented |
| FR-08 | Barcode formats: Code 128, Code 39, EAN-13 (checksum verified), optional QR Code | Implemented |
| FR-09 | Explicit Designer `Save Changes`, `Cancel`, `Auto Fit`, `Reset to Default`, dirty prompt | Implemented |
| FR-10 | Argon2id admin setup, login, password change, inactivity auto-lock, logic-layer RBAC | Implemented |
| FR-11 | Administrator audit log (redacting secrets) | Implemented |
| FR-12 | Explicit `Open Excel File` → `Reload Excel Data` workflow (no stale fallback on failure) | Implemented |
| FR-13 | TSC TSPL2 RAW printing + Windows Driver fallback, calibration, test print | Implemented |
| FR-14 | SQLite print history persistence + v1→v2 non-destructive migration | Implemented |
| FR-15 | Portable Windows `.exe` distribution + SHA-256 release checksum | Implemented |

## 4. Non-Functional Requirements
- Offline operation (zero cloud dependencies).
- Python 3.11+, PySide6 desktop GUI targeting Windows 10/11 (x64).
- Clear light-theme industrial UI usable by operators within 30 seconds.
- Secrets protected via Argon2id (passwords) and Windows DPAPI helper; secret redaction in logs and audit records.
