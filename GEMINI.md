# GEMINI.md: Context for AI assistants working on SmartLabel

Read this before modifying the repository.

---

## What this project is

SmartLabel (`v2.1.0`) is an offline Windows desktop app (Python 3, PySide6) that prints **100 × 60 mm landscape** monochrome product stickers using installed Windows printer drivers (with optional TSPL2 RAW support under Administration for compatible printers). Operators search by `Item No.` or `Product Name`, verify the live preview, select a Windows printer, enter quantity, and print. Each print job is logged to SQLite.

---

## Architecture rules

Layered one-way dependency flow:

```text
app/  →  services/  →  data_sources/ | printer/ | database/
                  ↘  models/  (shared by all layers)
config/ supplies constants and settings to any layer
```

1. **`app/` (UI) must not import from `printer/`, `database/`, or `data_sources/` directly.** Go through `services/` or `app/state.py` (`SmartLabelController`).
2. **`models/` contains data shapes and pure helpers only.** No business I/O or Qt code.
3. **Data sources implement `data_sources/base.py`.** Currently Excel (`ExcelDataSource`) reads one `Product Master` worksheet with 9 columns (`Item No.`, `Product Name`, `Line 1`–`Line 6`, `Barcode No.`).
4. **Print backends implement `printer/base_printer.py`.** `WindowsDriverPrinter` is the default backend; `TSCPrinter` remains available optionally under Admin → Printer Settings → Advanced Settings.
5. **Preview and print must share one renderer** (`services/preview_service.py`).
6. **The Excel workbook is read-only and lock-safe.** Never write to it; read via in-memory shared snapshots.
7. **Secrets are protected with Argon2id (admin password) and Windows DPAPI** (`config/settings.py`).

---

## Important files

| File | Why it matters |
|---|---|
| `main.py` | Entry point. Applies persisted theme mode before showing the window. |
| `app/state.py` | Central `SmartLabelController`: RBAC enforcement, auto-lock timer, theme state, Excel reload, signal hub. |
| `app/main_window.py` | Full-width top navigation bar with single lock/unlock icon beside `ADMINISTRATION`, live Windows theme tracking, and 7 stacked screens. |
| `app/theme.py` | Light (blue accents), Dark (yellow accents), and Auto (Windows system) theme engine using Segoe UI Variable / Segoe UI. |
| `app/animations.py` | Subtle fade transitions for navigation, dialogs, and theme switches. |
| `app/views/dashboard_view.py` | Operator Print Stickers 50/50 horizontal split (scrollable Product Search/Details/Reload Mapping on the left; Preview + Print Controls on the right). |
| `app/views/barcode_settings_view.py` | Code 128, Code 39, UPC-A, and QR configuration with automatic rotation defaults and manual overrides. |
| `app/views/app_settings_view.py` | Theme selector cards, numeric-only auto-lock timeout (`minutes`), password change, audit log, desktop shortcut, diagnostic logs. |
| `services/barcode_service.py` | Validation & rendering for Code 128, Code 39, GS1 UPC-A (12 digits + check digit + guard bars), EAN-13 (legacy), and QR Code. |
| `services/layout_service.py` | Three-zone layout engine with per-line Excel horizontal alignment during Auto Fit. |
| `services/preview_service.py` | Shared monochrome PIL/Qt sticker renderer (unaffected by app theme). |
| `printer/printer_manager.py` | Windows printer discovery, status checking, and backend routing (default: `WINDOWS_DRIVER`). |
| `database/sqlite_db.py` | Schema and safe non-destructive migrations (`%LOCALAPPDATA%\SmartLabel\smartlabel.db`). |
| `config/constants.py` | App version (`2.1.0`), sticker size (`100 × 60 mm`), single-worksheet default headers. |

---

## Conventions

- **Python:** `from __future__ import annotations` at top of modules, typed public signatures.
- **Logging:** `logging.getLogger("smartlabel.<area>")`.
- **Errors:** Use custom exceptions in `models/exceptions.py`.
- **`Item No.` and `Barcode No.` are strings.** Never convert to numbers, pad, truncate, or substitute one for the other.
- **No separate Barcode Master worksheet.** All product and barcode data live in one `Product Master` worksheet.
- **App theme never alters sticker output.** Sticker rendering stays strictly black ink on white stock.
- **Do not hand-edit:** `assets/sample_products.xlsx` (use `scripts/generate_sample_workbook.py`), `assets/smartlabel.ico` (use `scripts/generate_app_icon.py`), `dist/`, `build/pyinstaller_work/`, `__pycache__/`, `.venv/`.
