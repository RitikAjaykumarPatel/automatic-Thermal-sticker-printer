# SmartLabel v2.0.0 — Printer Setup and Calibration Guide

## Primary Validated Hardware
- **TSC TTP-244 Pro** (203 DPI / 8 dots per mm, USB thermal transfer/direct thermal).

## Label Stock Requirements
- Physical size: **100 mm × 60 mm (Landscape)**
- Stock: Plain white thermal labels (monochrome black text and barcode on white background).
- Standard die-cut gap: `2.0 mm` (configurable).

## Setup Steps
1. Connect the TSC TTP-244 Pro via USB and power on.
2. Install the official TSC Windows driver (or ensure Windows sees the USB printer queue).
3. Load 100 × 60 mm labels firmly centered against media guides.
4. In SmartLabel, unlock **Administration → Printer Settings**.
5. Click **Refresh** and select the TSC printer.
6. Set:
   - **Label Sensor Type:** `Gap Sensor (Standard Die-Cut Labels)`
   - **Print Speed:** `4` (reduce to `2–3` for ultra-crisp barcodes if needed)
   - **Print Darkness:** `10` (adjust `8–12` depending on ribbon/thermal paper)
7. Click **Save Printer Settings**.
8. Click **Calibrate Sensor** to issue TSPL `GAPDETECT` media sensing.
9. Click **Send Test Print** to print a 100 × 60 mm three-zone monochrome test label.
10. Verify margins and alignment physically; use **Advanced Settings → Print Offset X/Y** if shifted by 0.5–2 mm.
11. Scan the test barcode with your handheld barcode scanner before starting production.

## Compatibility Note
Other TSC TSPL/TSPL-EZ printers and Windows thermal printers using the **Windows Driver** fallback may work, but each model must be individually tested and calibrated on real hardware before production approval.
