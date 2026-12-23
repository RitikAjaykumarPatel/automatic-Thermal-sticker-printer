# SmartLabel v2.1.0 — Printer Setup Guide

## Communication Method & Compatibility
SmartLabel communicates through **installed Windows printer drivers** by default (`Windows Printer Driver` backend). It is **not** restricted to a single brand or model (such as TSC or TSC TTP-244 Pro).

Suitable pre-cut thermal label printers connected to Windows (USB, Ethernet, or shared queue) can be used when:
- A compatible Windows printer driver is installed and ready.
- The driver paper/label size is configured to **100 × 60 mm (Landscape)** pre-cut stock.
- The printer supports monochrome thermal output matching your label media and barcode resolution requirements.

> **Compatibility Disclaimer:** Compatibility is not universal — actual output quality, margins, and sensor alignment depend on the printer model, installed driver, and supported label stock configuration. Always verify print alignment and scan printed barcodes on the target printer before production use.

## Setup Steps
1. Connect the thermal label printer and install the manufacturer's Windows driver so it appears in **Windows Printers & Scanners**.
2. In the Windows driver's Printing Preferences, define/select a **100 × 60 mm** label size with `0 mm` margins.
3. Load pre-cut **100 × 60 mm** monochrome white thermal labels firmly against the media guides.
4. In SmartLabel, unlock **ADMINISTRATION → Printer Settings**, click **Refresh**, and select the printer.
5. Configure **Label Sensor Type**, **Print Speed**, **Print Darkness**, and **Require explicit operator confirmation before printing**.
6. Click **Save Printer Settings** and **Send Test Print** to inspect alignment on real stock.
7. If needed, open **Advanced Settings** to adjust X/Y offsets (mm), DPI (`203` / `300`), or optional backend mode (`Auto` / `TSPL2 Raw` for compatible TSPL printers).

## Operator Printer Selection
Operators can view the currently selected printer and switch between available Windows printers directly inside **Print Controls** on the **Print Stickers** screen for subsequent print jobs. SmartLabel never silently switches printers when a selected printer becomes unavailable or offline.
