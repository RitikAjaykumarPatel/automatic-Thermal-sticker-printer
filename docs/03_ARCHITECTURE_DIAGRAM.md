# SmartLabel v2.1.0 — System Architecture Diagram

```mermaid
flowchart TD
    subgraph UI["app/ — PySide6 Desktop UI (Light / Dark / Auto)"]
        NAV["Top Navigation Bar\n(Operator items + ADMINISTRATION lock icon + Theme switcher)"]
        OP["Operator Views\n(Print Stickers 3-part layout, Print History)"]
        AD["Admin Views (RBAC Protected)\n(Excel & Data, Sticker Designer,\nBarcode Settings, Printer Settings,\nApp & Security)"]
        CTRL["SmartLabelController\n(app/state.py — Signal Hub, Theme & RBAC)"]
        NAV --> OP
        NAV --> AD
        OP --> CTRL
        AD --> CTRL
    end

    subgraph SVC["services/ — Business & Rendering Logic"]
        AUTH["AuthService\n(Argon2id + Auto-Lock)"]
        AUDIT["AuditService"]
        PROD["ProductService"]
        LAYOUT["LayoutService\n(3-Zone Engine + Excel Alignment)"]
        BC["BarcodeService\n(Code 128 / 39 / UPC-A / QR)"]
        PREV["PreviewService\n(Unified Monochrome Renderer)"]
        HIST["PrintHistoryService"]
    end

    CTRL --> AUTH
    CTRL --> AUDIT
    CTRL --> PROD
    CTRL --> LAYOUT
    CTRL --> PREV
    CTRL --> HIST
    LAYOUT --> BC
    PREV --> BC

    subgraph INFRA["Infrastructure Layer"]
        EXCEL["ExcelDataSource\n(Read-Only Shared Snapshot)"]
        DB["SQLiteDatabase\n(%LOCALAPPDATA%/SmartLabel)"]
        PM["PrinterManager"]
        WIN["WindowsDriverPrinter\n(Default Backend)"]
        TSC["TSCPrinter\n(Optional TSPL2 RAW)"]
        PM --> WIN
        PM --> TSC
    end

    PROD --> EXCEL
    AUTH --> DB
    AUDIT --> DB
    HIST --> DB
    CTRL --> PM
    WIN --> PREV
    TSC --> PREV

    WB[("Excel Workbook (.xlsx/.xlsm)\nSingle Product Master worksheet\n(9 columns incl. Barcode No.)")]
    HW["Compatible Windows Thermal Label Printer\n(100 × 60 mm Pre-Cut Stock)"]

    EXCEL -. "Read-only" .-> WB
    WIN --> HW
    TSC -. "Optional" .-> HW
```
