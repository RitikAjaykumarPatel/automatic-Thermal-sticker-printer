# SmartLabel — Thermal Sticker Printing Software (v2.1.0)

**SmartLabel** is an offline Windows desktop application built with Python 3 and PySide6 for designing, previewing, and printing **100 × 60 mm landscape** monochrome thermal product stickers through installed Windows printer drivers.

## Key Capabilities

- **Modern Top Navigation Bar**: Full-width top navigation bar containing Operator screens (`Print Stickers`, `Print History`) and a grouped `ADMINISTRATION` section protected by one lock/unlock icon button reflecting real session state.
- **Finalized Three-Part Operator Layout (`Print Stickers`)**:
  - **Left — Operator Section** (independently scrollable when needed): Product Search (Item No. or Product Name), Product Details, Sticker Text (Lines 1–6), and Barcode Status.
  - **Right — Upper Area:** Live 100 × 60 mm monochrome Sticker Preview, dynamically scaled to fit available window dimensions with no scrolling during normal operation.
  - **Right — Lower Area:** Print Controls with Windows printer selection, quantity input, and Print button — always visible simultaneously (never 50:50, never overlapped).
- **Global Light / Dark / Auto Themes**:
  - **Light**: White/light backgrounds with blue accents and high-contrast dark text.
  - **Dark**: Dark backgrounds with yellow accents and high-contrast light text.
  - **Auto**: Automatically follows Windows light/dark system appearance and updates live while running.
  - Theme changes never affect sticker print colours, layout, or dimensions.
- **UI Typography & Motion**: Uses **Segoe UI Variable** (fallback: **Segoe UI**) for the desktop interface, keeping sticker-printing font settings completely separate. Includes subtle fade transitions for navigation, dialogs, and theme switches.
- **Single-Worksheet Excel Structure (`Product Master`)**:
  - Read-only, lock-safe OpenPyXL snapshot reading — keep the workbook open in Excel while SmartLabel runs.
  - One worksheet containing all 9 columns in order: `Item No.`, `Product Name`, `Line 1`, `Line 2`, `Line 3`, `Line 4`, `Line 5`, `Line 6`, `Barcode No.` (no separate Barcode Master worksheet).
  - Preserves leading zeros and stores `Item No.` and `Barcode No.` strictly as text.
  - **Excel-Based Text Alignment**: When Auto Fit is enabled, reads actual Excel cell horizontal alignment (`left`, `center`, `right`, `justify`) independently per sticker line, falling back to configured alignment when unspecified.
- **Barcode & QR Support**:
  - **Code 128**, **Code 39**, **UPC-A** (strict 12-digit numeric + GS1 check-digit validation, undistorted guard bars & quiet zones, leading zeros preserved), and **QR Code**.
  - **Default Rotations by Symbology** (admins can manually override in Barcode Settings or Sticker Designer):
    - QR Code: `0°`
    - Code 128, Code 39, UPC-A: `90° anticlockwise`
  - Barcodes are never fabricated from `Item No.`, padded, or truncated.
- **Three-Zone Monochrome Sticker Layout Engine**:
  - **Zone 1 (Header)**: Full width, fixed height, white background, black ink, **Line 1 only**.
  - **Zone 2 (Body)**: Populated **Lines 2–6** in original order with dynamic width (expands to full width when Zone 3 is disabled or unavailable).
  - **Zone 3 (Barcode)**: Optional rotated barcode/QR with safe-fit validation.
  - Preview and printing share one rendering pipeline (`services/preview_service.py`).
- **Windows Printer-Driver Compatibility**:
  - Uses installed Windows printer drivers as the primary communication method for suitable pre-cut thermal label printers connected through Windows (not restricted to any single brand or model).
  - Operators can discover, view, and change the selected Windows printer directly from Print Controls. SmartLabel never silently switches printers.
  - Compatibility depends on the specific printer model, Windows driver, and supported label stock configuration.
  - Advanced printer settings (including optional TSPL2 RAW mode for compatible printers) remain restricted to Administration.
- **Security & Administration**:
  - Argon2id administrator password protection (no hardcoded default password) with role-based enforcement in `SmartLabelController` / `AuthService`.
  - Numeric-only **Admin Auto-Lock Timeout** input with fixed `minutes` label.
  - Secret-redacted SQLite audit log and diagnostic log viewer.
  - Print History with search, status filtering, and confirmed reprint loading.
  - Local SQLite database stored at `%LOCALAPPDATA%\SmartLabel\smartlabel.db`.

---

## Project Structure

```text
SmartLabel/
├── main.py
├── requirements.txt
├── README.md
├── GEMINI.md
├── config/
├── models/
├── database/
├── data_sources/
│   ├── base.py
│   └── excel_source.py
├── services/
│   ├── auth_service.py
│   ├── audit_service.py
│   ├── barcode_service.py
│   ├── layout_service.py
│   ├── preview_service.py
│   ├── print_history_service.py
│   ├── product_service.py
│   └── shortcut_service.py
├── printer/
│   ├── base_printer.py
│   ├── printer_manager.py
│   ├── windows_printer.py
│   └── tsc_printer.py
├── app/
│   ├── main_window.py
│   ├── state.py
│   ├── theme.py
│   ├── animations.py
│   ├── views/
│   └── widgets/
├── assets/
│   ├── icons/
│   ├── sample_products.xlsx
│   └── smartlabel.ico
├── docs/
├── scripts/
│   ├── generate_sample_workbook.py
│   ├── generate_app_icon.py
│   └── create_desktop_shortcut.py
└── build/
    ├── SmartLabel.spec
    └── build_exe.py
```

---

## Running in Development

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Optional: regenerate sample Excel workbook
python scripts/generate_sample_workbook.py

# 4. Launch SmartLabel
python main.py
```

---

## Building the Standalone Windows Executable

```powershell
python build/build_exe.py
```

This creates `dist/SmartLabel/SmartLabel.exe` with bundled assets, documentation, and `assets/smartlabel.ico`. Target Windows computers do not require Python installed.

Optional flags:
- `--icon path\to\custom.ico` — embed a custom icon.
- `--shortcut` — create a Windows Desktop shortcut pointing to `dist/SmartLabel/SmartLabel.exe`.

---

## Documentation Index

- [Project Structure Guide](docs/PROJECT_STRUCTURE.md)
- [Software Requirements Specification (SRS)](docs/01_SRS.md)
- [Software Design Document (SDD)](docs/02_SDD.md)
- [Architecture Diagram](docs/03_ARCHITECTURE_DIAGRAM.md)
- [Excel Workbook Guide](docs/04_EXCEL_WORKBOOK_GUIDE.md)
- [Barcode Mapping & Validation Guide](docs/05_BARCODE_MAPPING_GUIDE.md)
- [Sticker Designer Manual](docs/06_STICKER_DESIGNER_MANUAL.md)
- [Operator User Manual](docs/07_OPERATOR_USER_MANUAL.md)
- [Administrator User Manual](docs/08_ADMINISTRATOR_USER_MANUAL.md)
- [Printer Setup Guide](docs/09_PRINTER_SETUP_GUIDE.md)
