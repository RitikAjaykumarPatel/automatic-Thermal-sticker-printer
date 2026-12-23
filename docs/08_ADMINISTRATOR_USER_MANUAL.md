# SmartLabel v2.1.0 — Administrator User Manual

## Locking & Unlocking Administration
The **ADMINISTRATION** group in the top navigation bar has **one lock/unlock icon button** beside the heading:
- Locked icon: click it (or any Admin menu item) to unlock with the administrator password.
- Unlocked icon: click it to immediately lock the Administration area.

On first-time setup, SmartLabel prompts you to create an initial administrator password (minimum 8 characters, stored locally using **Argon2id**). There is **no hardcoded default password**.

Role-based authorization is enforced inside `SmartLabelController` / `AuthService`, not only in the UI.

## Administrator Sections
- **Excel & Data:** Configure the single `Product Master` worksheet path and 9-column mapping (`Item No.`, `Product Name`, `Line 1`–`Line 6`, `Barcode No.`). Use **Open Excel File** to edit externally, then **Reload Excel Data** to validate and refresh. Failed reloads clear active product data so operators cannot print stale records.
- **Sticker Designer:** Configure Zone 1 (Header), Zone 2 (Body), Zone 3 (Barcode), and General layout rules with live preview, Zone Guides, `Auto Fit`, `Reset to Default`, `Cancel`, and `Save Changes`.
- **Barcode Settings:** Enable/disable Zone 3, choose **Code 128**, **Code 39**, **UPC-A**, or **QR Code**, adjust quiet zone/module width/margins/policy, and preview real barcodes. Changing symbology sets the default rotation (`QR: 0°`; `Code 128 / Code 39 / UPC-A: 90° CCW`), which admins can manually override without losing saved custom settings.
- **Printer Settings:** Select an installed Windows thermal label printer driver, configure media sensor/speed/darkness/confirmation/simulation, run test prints, and open **Advanced Settings** for DPI, offsets, backend selection (`Windows Printer Driver` default, `Auto`, or optional `TSPL2 Raw`), and TSPL diagnostics.
- **App & Security:**
  - **Appearance:** Choose **Light** (white/blue), **Dark** (dark/yellow), or **Auto** (follows Windows system appearance live).
  - **Admin Auto-Lock Timeout:** Numeric-only input (`1`–`120`) with fixed `minutes` label.
  - Workflow checkboxes (duplicate warning, auto-focus search, clear after print, allow Operator Print History).
  - **Administrator Password Management** (Argon2id).
  - **Administrator Audit Log** (secrets redacted).
  - **Desktop Shortcut & Quick Launch** and **Diagnostic Logs**.

*(Note: The obsolete Default Print Quantity setting has been removed from App & Security. Operators set the desired copy count directly in Print Controls.)*
