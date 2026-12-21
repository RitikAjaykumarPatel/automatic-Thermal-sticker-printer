# SmartLabel v2.0.0 — Sticker Designer Manual

Access: **Administration → Sticker Designer** (requires Administrator login).

## Three-Zone Dynamic Layout (100 × 60 mm Landscape, Monochrome)
- **Zone 1 — Header Zone:** Full sticker width (`100 mm`), fixed configurable height (`15 mm` default), pure white background, black text, **Line 1 only**. Height never changes when body lines vary.
- **Zone 2 — Body Zone:** Directly below Zone 1 (`45 mm` remaining height by default), displays populated **Lines 2–6** in original order with empty lines skipped.
  - Barcode disabled / missing: full `100 mm` width.
  - Barcode enabled & valid: `100 mm - Zone 3 width - gap`.
- **Zone 3 — Barcode Zone:** Same vertical height as Zone 2, right side by default (left configurable), rotated 90° anticlockwise by default (`0°`, `90° CCW`, `180°`, `90° CW` supported).

## Tabs
1. **Header Zone:** Height, font family, bold, auto-fit, manual font size & width %, horizontal/vertical alignment, margins.
2. **Body Zone:** Font family, bold, auto-fit, min/max auto font size, manual override, line spacing, character spacing, horizontal/vertical alignment, margins, per-line dX/dY offsets.
3. **Barcode Zone:** Enable/disable, format, rotation, left/right position, zone width, gap, quiet zone, module width, human-readable text toggle, missing barcode policy.
4. **General:** Sticker width/height, preview scaling, format lock toggle.

## Workflow Controls
- **Sample selector:** Preview active product, 6-line full sample, or no-barcode full-width sample.
- **Zone Guides checkbox:** Shows dashed Zone 1/2/3 boundaries in Designer Preview only (never printed).
- **Auto Fit:** Clears manual overrides and re-enables dynamic sizing.
- **Reset to Default:** Restores factory defaults in the draft buffer.
- **Cancel:** Reverts all unsaved edits.
- **Save Changes:** Persists to SQLite, records audit log entry, and updates Operator Preview and Printing immediately.
- Navigating away or closing with unsaved changes prompts a confirmation warning.
