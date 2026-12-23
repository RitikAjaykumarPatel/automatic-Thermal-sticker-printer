# SmartLabel: Project Structure Guide (v2.1.0)

SmartLabel is an offline Windows desktop application written in Python 3 with PySide6 (Qt) that designs, previews, and prints **100 × 60 mm landscape** monochrome thermal product stickers through installed Windows printer drivers.

---

## 1. Layered Architecture

```text
   USER (Operator / Administrator)
        │
        ▼
   app/            Screens, top navigation bar, themes, animations
        │
        ▼
   services/       Auth, audit, barcode/QR, 3-zone layout, shared renderer, history, shortcuts
        │
   ┌────┼──────────────┬─────────────────┐
   ▼    ▼              ▼                 ▼
data_sources/     printer/          database/        models/
(Excel)           (Windows Driver   (SQLite)         (shared data shapes)
                   + opt. TSPL2)
```

- **`app/`** never imports from `printer/`, `database/`, or `data_sources/` directly; it communicates through `app/state.py` (`SmartLabelController`) and `services/`.
- **`services/`** holds business rules, layout math, barcode validation/encoding, authentication, and rendering.
- **`models/`** contains Pydantic data models and pure helpers only.

---

## 2. Folder by Folder

### Entry Point
- `main.py` — Configures logging, Windows AppUserModelID, applies persisted Light/Dark/Auto theme, and launches `SmartLabelMainWindow`.

### `app/` — PySide6 UI
| File | Purpose |
|---|---|
| `main_window.py` | Full-width top navigation bar (Operator tabs, grouped `ADMINISTRATION` section with single lock/unlock icon, live theme switcher, auto-lock countdown) and stacked screen host. |
| `state.py` | `SmartLabelController`: RBAC checks, auto-lock timer, theme persistence & signal, Excel reload invalidation, and printer switching. |
| `theme.py` | Global **Light** (blue accents), **Dark** (yellow accents), and **Auto** (live Windows appearance tracking) QSS/QPalette engine using **Segoe UI Variable** (fallback: **Segoe UI**). |
| `animations.py` | Subtle fade transitions for page switches, dialogs (`windowOpacity`), and theme switches. |
| `views/dashboard_view.py` | Finalized three-part Operator **Print Stickers** layout (left scrollable Operator section; right non-scrolling Preview + Print Controls split, dynamically calculated on resize). |
| `views/history_view.py` | Searchable Print History table with status filtering and confirmed reprint load. |
| `views/data_source_view.py` | Single `Product Master` Excel workbook connection, 9-column mapping, reload, and validation report. |
| `views/designer_view.py` | Three-zone Sticker Designer (Header, Body, Barcode, General) with draft state, Zone Guides, and live preview. |
| `views/barcode_settings_view.py` | Code 128, Code 39, UPC-A, and QR configuration with automatic default rotation on symbology change and manual override support. |
| `views/printer_settings_view.py` | Installed Windows printer selection, basic media options, test print, and collapsible Advanced Settings (backend, DPI, offsets, TSPL diagnostics). |
| `views/app_settings_view.py` | Theme selector cards (Light/Dark/Auto), numeric-only Admin Auto-Lock Timeout (`minutes`), workflow flags, Argon2id password change, Audit Log, desktop shortcut, and redacted logs. |
| `widgets/sticker_preview.py` | Unified 100 × 60 mm monochrome preview widget (viewport-fitted with no scrollbars in Operator mode; zoom & guides in Designer mode). |
| `widgets/status_badge.py` | Theme-aware semantic pill badge. |
| `widgets/icon_factory.py` | Programmatic vector icons (`QPainter`) including lock/unlock and sun/moon/auto theme icons. |
| `widgets/auth_dialogs.py` | First-time Argon2id setup, Admin login, and multi-match product selector dialogs. |
| `widgets/sheet_browser_dialog.py` | Read-only searchable browser for `Product Master`. |

### `services/` — Business & Rendering Logic
| File | Purpose |
|---|---|
| `product_service.py` | Exact `Item No.` and partial `Product Name` search through the active data source. |
| `barcode_service.py` | Validation and crisp monochrome rendering for Code 128, Code 39, GS1 UPC-A (strict 12 digits + check digit + extended guard bars + quiet zones), legacy EAN-13, and QR Code. |
| `layout_service.py` | Three-zone layout engine reading per-line Excel horizontal alignments independently during Auto Fit with configured fallback. |
| `preview_service.py` | Single PIL/Qt monochrome renderer shared by Preview and Printing (never affected by app theme). |
| `auth_service.py` | Argon2id password hashing, verification, password change, auto-lock timer, and `require_admin()` enforcement. |
| `audit_service.py` | Secret-redacted SQLite audit logging. |
| `print_history_service.py` | Print job persistence and querying. |
| `shortcut_service.py` | Windows Desktop `.lnk` creation, target resolution, and removal. |

### `data_sources/`
- `base.py` — Data source interface.
- `excel_source.py` — Read-only shared-snapshot reader for the single `Product Master` worksheet (`Item No.`, `Product Name`, `Line 1`–`Line 6`, `Barcode No.`).

### `printer/`
- `base_printer.py` — Print backend interface.
- `printer_manager.py` — Windows printer discovery, status decoding, validation, and backend selection.
- `windows_printer.py` — Default backend using installed Windows printer drivers (`QPrinter`/`QPainter`).
- `tsc_printer.py` — Optional TSPL2 RAW backend available under Administration → Printer Settings → Advanced Settings.

### `database/`, `models/`, `config/`
- `database/sqlite_db.py` — SQLite WAL persistence in `%LOCALAPPDATA%\SmartLabel\smartlabel.db`.
- `models/` — Pydantic schemas (`settings.py`, `layout.py`, `printer.py`, `product.py`, `print_job.py`, `auth.py`, `exceptions.py`).
- `config/` — `constants.py` (`v2.1.0`), `settings.py` (JSON + DPAPI helpers), `logging_config.py`.

### `scripts/` & `build/`
- `scripts/generate_sample_workbook.py` — Generates `assets/sample_products.xlsx` (`Product Master` 9-column format).
- `scripts/generate_app_icon.py` — Generates/installs `assets/smartlabel.ico`.
- `scripts/create_desktop_shortcut.py` — Creates/removes Windows Desktop shortcut.
- `build/SmartLabel.spec` & `build/build_exe.py` — PyInstaller build producing `dist/SmartLabel/SmartLabel.exe`.

---

## 3. Running & Building

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py                # launch from source
python build/build_exe.py     # build dist/SmartLabel/SmartLabel.exe
```
