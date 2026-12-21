# SmartLabel v2.0.0 — Software Design Document (SDD)

## 1. Layered Architecture
Strict one-way dependency flow:
`app/ → services/ → data_sources/ | printer/ | database/ → models/` (with `config/` supplying constants, DPAPI helpers, and logging).

## 2. Key Modules
- `config/constants.py` — Physical dimensions (100 × 60 mm), default sheet/column names, safe barcode limits, app version `2.0.0`.
- `models/` — Pydantic domain shapes only (no Qt, I/O, or business logic): `product.py`, `layout.py`, `printer.py`, `print_job.py`, `settings.py`, `auth.py`, `exceptions.py`.
- `database/sqlite_db.py` — SQLite WAL persistence in `%LOCALAPPDATA%\SmartLabel\smartlabel.db` (`app_settings`, `admin_auth`, `audit_log`, `print_history` with non-destructive v1→v2 `ALTER TABLE` migration).
- `data_sources/excel_source.py` — Win32 shared-handle snapshot reader loading both `data_only=True` and `data_only=False` from a single memory buffer. Performs authoritative `Barcode Master` lookup, preserves Excel formulas untouched, and generates `ExcelValidationReport`.
- `services/auth_service.py` — Argon2id (`time_cost=3, memory_cost=65536, parallelism=2`) password hashing, first-time setup, password change, inactivity auto-lock, `require_admin()` logic enforcement.
- `services/audit_service.py` — Secret-redacted SQLite audit logging.
- `services/barcode_service.py` — Format/checksum validation (Code 128, Code 39, EAN-13, QR), safe-fit assessment against 203 DPI dot density, and pixel-aligned monochrome image rendering with exact 0°/90°CCW/180°/90°CW rotation.
- `services/layout_service.py` — Dynamic three-zone layout engine returning `StickerLayoutPlan` (Zone 1 strictly Line 1; Zone 2 strictly populated Lines 2–6; Zone 3 collapsed when disabled or missing valid barcode data).
- `services/preview_service.py` — Single Pillow rendering pipeline powering Designer Preview, Operator Preview, `TSCPrinter`, and `WindowsDriverPrinter`.
- `printer/tsc_printer.py` & `printer/windows_printer.py` — TSPL2 RAW spooler (`BITMAP` raster for exact WYSIWYG barcode/text parity) and Qt `QPrinter` driver fallback.
- `app/state.py` — Central `SmartLabelController` coordinating signals, RBAC checks, auto-lock timer, and explicit Excel reload invalidation.
- `app/views/` — Modern minimal industrial light-theme views (`DashboardView`, `PrintHistoryView`, `DataSourceView`, `StickerDesignerView`, `BarcodeSettingsView`, `PrinterSettingsView`, `AppSettingsView`).

## 3. Data Safety Guarantees
1. Source Excel workbooks are opened strictly read-only via in-memory byte snapshots.
2. Failed Excel reloads clear the in-memory product cache and active operator product so stale data is never silently printed.
3. Failed print jobs are logged as `FAILED` and never automatically retried or reprinted.
