# SmartLabel v2.1.0 — Sticker Designer Manual

Access: Click **Sticker Designer** inside the **ADMINISTRATION** section of the top navigation bar (requires Administrator unlock).

## Three-Zone Dynamic Layout (100 × 60 mm Landscape, Monochrome)
- **Zone 1 — Header Zone:** Full sticker width (`100 mm`), fixed configurable height (`15 mm` default), pure white background, black ink, **Line 1 only**.
- **Zone 2 — Body Zone:** Directly below Zone 1 (`45 mm` remaining height by default), displays populated **Lines 2–6** in original order with empty lines skipped.
  - Barcode disabled / missing: full `100 mm` width.
  - Barcode enabled & valid: `100 mm - Zone 3 width - gap`.
- **Zone 3 — Barcode Zone:** Same vertical height as Zone 2, right side by default (left configurable). Supports **Code 128**, **Code 39**, **UPC-A**, and **QR Code**.

## Excel-Based Horizontal Alignment
When **Auto Fit** is enabled (or Excel cell formatting is enabled), SmartLabel reads actual horizontal cell alignment (`left`, `center`, `right`, `justify`) independently for each line from `Product Master`. Lines without an explicit Excel alignment use the fallback alignment configured in Sticker Designer.

## Tabs
1. **Header Zone:** Fixed height, font family (independent of app UI font), bold, auto-fit, manual font size & width %, fallback horizontal/vertical alignment, margins.
2. **Body Zone:** Font family, bold, auto-fit, min/max auto font size, manual override, line spacing, character spacing, fallback horizontal/vertical alignment, margins, per-line dX/dY offsets.
3. **Barcode Zone:** Enable/disable, symbology (`Code 128`, `Code 39`, `UPC-A`, `QR Code`), rotation (automatically defaults to `0°` for QR and `90° CCW` for linear barcodes on symbology change, with manual override retained), position, Zone 3 width, gap, quiet zone, module width, human-readable text toggle, missing barcode policy.
4. **General:** Sticker width/height, preview scaling, Excel formatting toggle, format lock toggle.

## Controls & Theme Independence
- **Sample selector:** Preview active product, 6-line full sample, or no-barcode full-width sample.
- **Zone Guides:** Dashed Zone 1/2/3 guides shown in Designer Preview only (never printed).
- **Auto Fit / Reset to Default / Cancel / Save Changes** with unsaved-changes confirmation dialog.
- Switching between **Light**, **Dark**, and **Auto** application themes never alters sticker print colours, fonts, layout, or dimensions.
