# SmartLabel — Windows Printer Driver Setup Guide

This guide summarizes printer setup for SmartLabel `v2.1.0`. See [09_PRINTER_SETUP_GUIDE.md](09_PRINTER_SETUP_GUIDE.md) for the complete calibration checklist.

## 1. Supported Communication Method
- **Default Backend:** **Windows Printer Driver** (`QPrinter` / GDI) — works with suitable pre-cut thermal label printers connected through Windows, without restricting SmartLabel to any single printer brand or model.
- **Optional Backends (Admin → Printer Settings → Advanced Settings):** `Auto` (TSPL2 for detected TSC queues with Windows driver fallback) and `TSPL2 Raw Spooler Commands` for compatible TSPL printers.

## 2. Label Configuration
- Physical label size: **100 × 60 mm (Landscape)**
- Output: **Monochrome black ink on white label stock** (independent of Light / Dark / Auto application theme).
- Configure the matching **100 × 60 mm** stock size inside the printer's Windows driver settings before printing.

## 3. Operator Selection Rules
- Operators see the currently selected printer in **Print Controls** on the **Print Stickers** screen and can change it for subsequent print jobs.
- SmartLabel never silently switches printers if the selected printer is disconnected or offline.
- Advanced printer settings (backend, DPI, offsets, darkness, speed, sensor type, diagnostics) remain restricted to **Administration → Printer Settings**.

## 4. Compatibility Note
Compatibility depends on the printer model, Windows driver, and supported label configuration. SmartLabel does not claim universal compatibility across all printers. Always verify physical alignment and barcode scanability on the actual printer before production runs.
