# SmartLabel — TSC & Windows Printer Setup Guide

## 1. Label Dimensions & Media

SmartLabel is configured for **100 × 60 mm (Landscape)** labels by default:
- **Width**: `100 mm`
- **Height**: `60 mm`
- **Default Gap**: `2 mm` (die-cut gap sensor) or configurable Black Mark / Continuous sensor.

## 2. Monochrome Thermal Printing vs. Coloured Header Preview

Standard TSC thermal transfer and direct thermal printers print **monochrome (black/white)** only.

SmartLabel supports two physical stock workflows in **Printer Settings → Thermal Stock Mode**:
1. **Pre-Printed Coloured Header Stock (Recommended for colour-coded headers)**:
   - Load pre-coloured 100 × 60 mm label rolls matching the Sticker Code (`01` Red, `02` Blue, `03` Green, `04` Black, `05` Yellow).
   - SmartLabel prints dark thermal text inside Zone A and Zone B; the screen preview displays the configured header colour.
2. **Plain White Thermal Stock**:
   - Zone A prints as a solid black inverse banner (`#000000` fill with white reversed text) so the header remains visually distinct without pre-printed rolls.

## 3. Driver & Backend Selection

1. Install the official TSC Windows printer driver (USB, Ethernet, or Serial) so the printer appears in **Windows Printers & Scanners**.
2. Open SmartLabel → **Printer Settings** and click **Refresh Printers**.
3. Select the TSC printer and choose a backend:
   - **Auto (Recommended)**: Uses `TSPL2 Raw` when `"TSC"` is detected in the printer or driver name, and falls back to `Windows Driver` otherwise.
   - **TSPL2 Raw Spooler Commands**: Sends standard TSPL2 commands (`SIZE`, `GAP`/`BLINE`, `SPEED`, `DENSITY`, `DIRECTION`, `REFERENCE`, `BITMAP`, `PRINT`).
   - **Windows Driver**: Uses Windows GDI/Qt printing for non-TSPL printers or restricted spoolers.
4. Set **DPI** (`203` or `300`), **Print Speed**, **Darkness (Density)**, and **X/Y Offset (mm)**.
5. Click **Calibrate Media Sensor** (sends `GAPDETECT`) and **Send Test Print (100×60)** before starting production runs.

> **Note:** Physical hardware printing requires testing on the actual target TSC printer model installed on the workstation.
