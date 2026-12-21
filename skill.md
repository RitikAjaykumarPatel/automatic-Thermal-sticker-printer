# SmartLabel: Project Structure Guide

SmartLabel is a Windows desktop app, written in Python with PySide6 (Qt), that prints 100 × 60 mm product stickers on TSC thermal printers.

An operator types a **Plan No.**, the app finds the product, shows a live preview of the sticker, and sends the print job to the printer. Every print is logged in a local database.

---

## 1. The big picture

The code is split into layers. Each layer has one job.

```
   USER (operator)
        │
        ▼
   app/            Screens and buttons (what you see)
        │
        ▼
   services/       Business logic (layout, colours, lookups, history)
        │
   ┌────┼──────────────┬─────────────────┐
   ▼    ▼              ▼                 ▼
data_sources/     printer/          database/        models/
(Excel / ERP)     (TSC / Windows)   (SQLite)         (shared data shapes)
```

- **app/** never talks to Excel, the printer, or the database directly. It asks `services/`.
- **services/** does the thinking. It uses `data_sources/`, `printer/`, and `database/`.
- **models/** defines the shared data shapes (a product, a print job, a layout) that every layer uses.

---

## 2. Start here: the entry point

| File | What it does |
|---|---|
| `main.py` | Starts the program. It sets up logging, the window icon, and the Windows taskbar identity, then opens the main window. |

If you only read one file, read `main.py`, then `app/main_window.py`.

---

## 3. Folder by folder

### `app/`: the screens
The visible part of the app.

| File | Purpose |
|---|---|
| `main_window.py` | The main window with a left sidebar. It holds the 7 screens and switches between them. |
| `state.py` | `SmartLabelController`. The central hub that holds the current product, colour, and layout, and tells screens when something changes. |
| `theme.py` | Colours, fonts, and the overall stylesheet. |
| `views/dashboard_view.py` | Main operator screen: enter Plan No., see preview, print. |
| `views/data_source_view.py` | Choose the Excel workbook or configure the ERP connection. |
| `views/designer_view.py` | Sticker Designer: adjust layout rules and line overrides. |
| `views/colour_master_view.py` | Edit the Sticker Code → colour table. |
| `views/printer_settings_view.py` | Pick the printer, set TSPL options, run test and calibration prints. |
| `views/history_view.py` | Search and filter past prints, and reprint. |
| `views/app_settings_view.py` | Workflow preferences, mode switch, logs, desktop shortcut. |
| `widgets/` | Small reusable UI parts: the sticker preview, status badges, icons. |

### `services/`: the logic
Each file handles one job. Screens call these, never the lower layers directly.

| File | Purpose |
|---|---|
| `product_service.py` | Looks up a product by Plan No. through whichever data source is active. |
| `layout_service.py` | The two-zone layout engine. It measures text and decides font sizes and spacing so each sticker fits. |
| `preview_service.py` | Draws the sticker as an image. The same drawing is used for the screen preview and the printed label. |
| `colour_service.py` | Maps a Sticker Code (for example `01`) to a colour name and hex value. |
| `print_history_service.py` | Saves and reads print jobs in the database. |
| `shortcut_service.py` | Creates or removes the Windows desktop shortcut. |

### `data_sources/`: where product data comes from
The app can read products from more than one place. All sources follow the same rules defined in `base.py`.

| File | Purpose |
|---|---|
| `base.py` | The contract every data source must follow (lookup, connection test). |
| `excel_source.py` | Reads the product workbook. It is read-only and never changes the file. |
| `erp_source.py` | Talks to the eCCOUNT ERP server over HTTP/JSON. Not yet connected to live endpoints. |
| `mock_erp_source.py` | A fake ERP for testing without a server. |
| `__init__.py` | `create_data_source()` picks the right one based on settings. |

### `printer/`: sending labels to the printer

| File | Purpose |
|---|---|
| `base_printer.py` | The contract every print backend must follow. |
| `tsc_printer.py` | Builds TSPL2 commands (the TSC printer language) and sends them to the printer. |
| `windows_printer.py` | Fallback: prints through a normal Windows printer driver. |
| `printer_manager.py` | Finds printers, checks their status, and chooses the backend. |

### `database/`: local storage

| File | Purpose |
|---|---|
| `sqlite_db.py` | Creates the SQLite database and its tables. Stores settings, colour mappings, and print history. |

The database lives in the user's app data folder: `%LOCALAPPDATA%\SmartLabel`.

### `models/`: shared data shapes
Plain definitions of what a product, colour, layout, printer, settings object, or error looks like. These files have no logic. They are imported by almost everything else.

### `config/`: settings and constants

| File | Purpose |
|---|---|
| `constants.py` | Fixed values: app name, version, sticker size (100 × 60 mm), default column names. |
| `settings.py` | Loads and saves settings. Protects secrets with Windows DPAPI when possible. |
| `logging_config.py` | Sets up log files. |

### `docs/`: user guides

| File | Purpose |
|---|---|
| `PRINTER_SETUP_GUIDE.md` | How to install and calibrate the TSC printer. |
| `ERP_INTEGRATION_GUIDE.md` | What is needed to connect the eCCOUNT ERP. |

### `assets/`
Static files: `sample_products.xlsx` (sample workbook) and `smartlabel.ico` (app icon).

### `scripts/`
One-off helper tools, run by hand:
- `generate_sample_workbook.py` creates the sample Excel file.
- `generate_app_icon.py` creates the default icon.
- `create_desktop_shortcut.py` adds or removes the desktop shortcut.

### `tests/`
Automated tests, run with `pytest`. Each file checks one area: layout, colours, Excel reading, ERP adapter, printer and history, and the GUI workflow.

---

## 4. Root files

| File | Purpose |
|---|---|
| `README.md` | Project overview, setup steps, and build instructions. |
| `requirements.txt` | Python packages the app needs. |
| `.gitignore` | Files Git should not track (build output, caches, virtual environments). |
| `.gitattributes` | Git line-ending rules. |

---

## 5. How one print happens (step by step)

1. The operator types a **Plan No.** on the Dashboard.
2. `product_service` asks the active data source (Excel, ERP, or mock) for that product.
3. `colour_service` converts the Sticker Code into a header colour.
4. `layout_service` measures the text and works out the sizes and spacing.
5. `preview_service` draws the sticker. The operator sees it on screen.
6. The operator confirms and sets the quantity.
7. `printer_manager` picks a backend. `tsc_printer` builds the TSPL2 commands and sends them.
8. `print_history_service` records the result (printed, failed, or cancelled).

---

## 6. Running the project

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/generate_sample_workbook.py   # optional, sample already included
pytest -v                                    # run tests
python main.py                               # start the app
```

To build a standalone Windows `.exe`, see the README. The build script lives in a `build/` folder that the README describes but that is not in this repository copy.

---

## 7. Where to start for common tasks

| I want to... | Look in |
|---|---|
| Change what the screen looks like | `app/views/` and `app/theme.py` |
| Change how text fits on the sticker | `services/layout_service.py` and `services/preview_service.py` |
| Add a new data source | `data_sources/` (copy `base.py`'s contract) |
| Change printer commands | `printer/tsc_printer.py` |
| Change colour codes | `services/colour_service.py` and the Colour Master screen |
| Change stored settings | `config/settings.py` and `models/settings.py` |
| Add a test | `tests/` |
