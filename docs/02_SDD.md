# SmartLabel v2.1.0 — Software Design Document (SDD)

## 1. Layered Architecture
Strict one-way dependency flow:
`app/ → services/ → data_sources/ | printer/ | database/ → models/` (with `config/` supplying constants, settings persistence, DPAPI helpers, and logging).

## 2. Key Modules
- `config/constants.py` — Version `2.1.0`, fixed `100 × 60 mm` landscape dimensions, single-sheet default headers (`Item No.`, `Product Name`, `Line 1`–`Line 6`, `Barcode No.`), and safe barcode limits.
- `models/` — Pydantic domain shapes only:
  - `settings.py` — `ThemeMode` (`light`, `dark`, `auto`), `ExcelConfig`, `AppSettings`.
  - `layout.py` — `BarcodeFormat` (`code128`, `code39`, `upca`, legacy `ean13`, `qr`), `default_rotation_for_format()`, `LayoutConfig`, `StickerLayoutPlan`.
  - `printer.py` — `PrinterConfig` (defaults to `PrinterBackend.WINDOWS_DRIVER`), `PrinterInfo`, `PrintExecutionResult`.
  - `product.py`, `print_job.py`, `auth.py`, `exceptions.py`.
- `database/sqlite_db.py` — SQLite WAL persistence in `%LOCALAPPDATA%\SmartLabel\smartlabel.db` (`app_settings`, `admin_auth`, `audit_log`, `print_history`).
- `data_sources/excel_source.py` — Win32 shared-handle snapshot reader loading `Product Master` read-only from memory, reading `Barcode No.` from the same row, preserving leading zeros, and reading cell/row/column horizontal alignments (`left`, `center`, `right`, `justify`).
- `services/auth_service.py` — Argon2id password hashing, setup, change password, inactivity auto-lock, `require_admin()` enforcement.
- `services/audit_service.py` — Secret-redacted SQLite audit log service.
- `services/barcode_service.py` — Validation and crisp pixel-aligned monochrome rendering for Code 128, Code 39, GS1 UPC-A (95-module encoder with extended guard bars, 9X quiet zones, and check-digit verification), legacy EAN-13, and QR Code.
- `services/layout_service.py` — Three-zone layout engine applying independent per-line Excel alignment when Auto Fit or Excel formatting is active, collapsing Zone 3 when disabled/missing.
- `services/preview_service.py` — Unified monochrome Pillow/Qt rendering pipeline shared by preview widgets and print backends.
- `printer/printer_manager.py`, `printer/windows_printer.py`, `printer/tsc_printer.py` — Windows printer discovery and status checking, default `WINDOWS_DRIVER` GDI/Qt backend, plus optional `TSPL2` RAW backend for compatible printers.
- `app/theme.py` & `app/animations.py` — Light (blue accent), Dark (yellow accent), and Auto (live Windows theme tracking via `winreg` + Qt `colorSchemeChanged`) theme engine using **Segoe UI Variable** / **Segoe UI**, plus subtle transitions.
- `app/main_window.py` — Full-width top navigation bar with single lock/unlock icon beside `ADMINISTRATION`, live theme switcher, and stacked screens.
- `app/views/dashboard_view.py` & `app/widgets/sticker_preview.py` — Finalized three-part Operator Print Stickers layout with dynamic resize calculations and viewport-fitted preview (no scrollbars during normal operation).

## 3. Data Safety Guarantees
1. Source Excel workbooks are read strictly read-only via in-memory byte snapshots.
2. Failed Excel reloads clear cached/active product data so stale records are never silently printed.
3. SmartLabel never silently switches away from a configured printer that becomes unavailable.
4. Failed print jobs are logged as `FAILED` and never automatically retried.
