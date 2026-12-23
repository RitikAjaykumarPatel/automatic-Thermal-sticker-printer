# SmartLabel v2.1.0 — Operator User Manual

## Screen Layout (`Print Stickers`)
SmartLabel opens to the **Print Stickers** screen directly beneath the full-width top navigation bar, with two equal-width columns:
- **Left half — Operator Section** (independently scrollable if content exceeds height): **Product Search**, **Product Details**, **Barcode Status**, **Sticker Text** (Lines 1–6), and **Reload Mapping**.
- **Right half:** Live 100 × 60 mm monochrome **Sticker Preview** above **Print Controls**, which contains the Windows **Printer** selector (with Refresh and status badge), **Quantity** input, and **Print** button.

## Daily Printing Steps
1. **Search for a product:** Type an exact **Item No.** (preserving leading zeros, e.g., `01291`) or part of a **Product Name** in **Product Search**, then press **Enter** or click **Search**. Use **Browse Catalog** to view the read-only `Product Master` list.
2. **Verify product details & barcode status:** Check `Item No.`, `Product Name`, `Barcode No.` (`Ready`, `Missing`, `Duplicate`, `Invalid`, or `Disabled`), and populated sticker lines (`Header (L1)` and `Line 2`–`Line 6`).
3. **Refresh changed Excel data when needed:** After the configured workbook is updated externally, click **Reload Mapping** below **Product Details** to fetch the latest data. This does not change the workbook or column mapping.
4. **Verify the live sticker preview:** Confirm the 100 × 60 mm black-on-white preview matches the intended label. (Application Light/Dark/Auto theme never affects sticker printing colours or layout.)
5. **Select printer:** Verify the active Windows printer in **Print Controls**. To switch printers for subsequent jobs, pick an installed printer from the dropdown or click **Refresh**. SmartLabel never silently switches away if the selected printer goes offline.
6. **Enter quantity & print:** Enter the required number of copies in **Quantity** and click **`Print X Sticker(s)`**. Confirm the summary dialog if enabled. Failed jobs are logged as `FAILED` and are **never** reprinted automatically.

## Viewing Print History & Themes
- Click **Print History** in the top navigation bar (when enabled by your administrator) to search and filter past print jobs and load a confirmed reprint into **Print Stickers**.
- Click the theme button on the far right of the top navigation bar to switch between **Light** (blue accents), **Dark** (yellow accents), and **Auto** (follows Windows appearance).
