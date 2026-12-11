# SmartLabel — ERP-Ready Intelligent Thermal Sticker Printing Software

**SmartLabel** is a modular Windows desktop application built with Python and PySide6 for generating and printing **100 × 60 mm landscape** product stickers on TSC thermal printers.

## Key Capabilities

- **Operator-First Workflow**: Enter `Plan No.` (preserving leading zeros, e.g. `01291`), verify the read-only `Product Name`, review the live 100 × 60 mm preview, enter sticker quantity, and confirm print.
- **Interchangeable Data Sources**:
  - **Excel Mode**: Read-only OpenPyXL integration with single-worksheet lookup, duplicate Plan No. detection, configurable column mapping, and automatic skipping of empty lines while preserving original order.
  - **eCCOUNT ERP Mode**: Independent HTTP/JSON adapter (`ERPDataSource`) ready for local office server integration once eCCOUNT API endpoints and authentication details are confirmed.
  - **Mock ERP Mode**: Built-in simulator (`MockERPDataSource`) for testing ERP mode switching without a live server.
- **Intelligent Two-Zone Sticker Layout Engine**:
  - **Zone A (Line 1 Coloured Header)**: Fixed, consistent header height across every product; automatic colour mapping from Sticker Code; independent font width adjustment before height reduction.
  - **Zone B (Lines 2–6)**: Dynamically sizes lower lines and spacing based on populated line count using Pillow font metrics, with overflow detection and manual overrides in **Sticker Designer**.
- **Colour Master & Thermal Honesty**: Editable SQLite-backed `Sticker Code → Colour` table (`01` Red, `02` Blue, `03` Green, `04` Black, `05` Yellow). Clearly distinguishes coloured preview/pre-printed label stock from monochrome thermal print-head output.
- **TSC & Windows Printing**: Modular `TSPL2` raw spooler backend (203/300 DPI, Gap/Black Mark/Continuous media sensor, speed, darkness, offsets, calibration, test print) plus standard Windows printer driver fallback.
- **SQLite Print History**: Full audit log of printed, failed, and cancelled jobs with search, filtering, and confirmed reprinting.

---

## Project Structure

```
SmartLabel/
├── main.py
├── requirements.txt
├── README.md
├── config/
├── models/
├── database/
├── data_sources/
│   ├── base.py
│   ├── excel_source.py
│   ├── erp_source.py
│   └── mock_erp_source.py
├── services/
│   ├── product_service.py
│   ├── colour_service.py
│   ├── layout_service.py
│   ├── preview_service.py
│   └── print_history_service.py
├── printer/
│   ├── base_printer.py
│   ├── tsc_printer.py
│   ├── windows_printer.py
│   └── printer_manager.py
├── app/
├── assets/
│   └── sample_products.xlsx
├── docs/
│   ├── PRINTER_SETUP_GUIDE.md
│   └── ERP_INTEGRATION_GUIDE.md
├── scripts/
│   └── generate_sample_workbook.py
├── build/
│   ├── SmartLabel.spec
│   └── build_exe.py
└── tests/
```

---

## Running in Development

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Generate sample Excel workbook (included at assets/sample_products.xlsx)
python scripts/generate_sample_workbook.py

# 4. Run tests
pytest -v

# 5. Launch SmartLabel
python main.py
```

---

## Building the Standalone Windows Distribution

```powershell
python build/build_exe.py
```

This packages SmartLabel via PyInstaller into `dist/SmartLabel/` (containing `SmartLabel.exe`, bundled assets, and guides) so target Windows computers do not require Python installed.

---

## Additional Documentation

- [Printer Setup Guide](docs/PRINTER_SETUP_GUIDE.md)
- [eCCOUNT ERP Integration Guide](docs/ERP_INTEGRATION_GUIDE.md)
