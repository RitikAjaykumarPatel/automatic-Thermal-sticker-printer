# SmartLabel v2.0.0 — Administrator User Manual

## First-Time Administrator Setup
On first access to any locked Administration screen (or clicking **Admin Login**):
1. SmartLabel prompts you to create an initial administrator password (minimum 8 characters).
2. There is **no hardcoded default password**.
3. The password is hashed locally using **Argon2id** and never stored or logged in plaintext.

## Administrator Sections
- **Excel & Data:**
  1. Click **Open Excel File** to edit and save the workbook in Microsoft Excel.
  2. Return to SmartLabel and click **Reload Excel Data**.
  3. Review the **Workbook Validation Report** for errors, warnings, duplicates, orphans, or missing barcodes.
  4. If reload fails, SmartLabel clears active product state so operators never print stale data.
- **Sticker Designer:** Configure Zone 1, Zone 2, Zone 3, and General layout settings with Live Preview and explicit `Save Changes` / `Cancel`.
- **Barcode Settings:** Manage symbology, rotation, position, Zone 3 width, quiet zone, module width, human-readable text, missing barcode policy, and preview/validate real barcodes.
- **Printer Settings:** Select thermal printer, sensor type (Gap / Black Mark / Continuous), speed, darkness, test print, calibration, and collapsible Advanced Settings (DPI, offsets, backend, TSPL diagnostics).
- **App & Security:** Configure default quantity, auto-lock inactivity timeout, operator Print History visibility, desktop shortcut, **Change Administrator Password**, **Audit Log**, and redacted diagnostic logs.

## Locking the Admin Area
Click **Lock Admin Area** at the bottom-left when finished. SmartLabel also auto-locks automatically after the configured inactivity timeout (default: 10 minutes), displaying a live countdown badge in the header bar.
