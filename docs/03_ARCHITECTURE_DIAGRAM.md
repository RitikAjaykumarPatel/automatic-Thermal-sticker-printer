# SmartLabel v2.0.0 — System Architecture Diagram

```mermaid
flowchart TD
    subgraph UI["app/ — PySide6 Desktop UI"]
        OP["Operator Views\n(Print Stickers, Print History)"]
        AD["Admin Views (RBAC Protected)\n(Excel & Data, Sticker Designer,\nBarcode Settings, Printer Settings,\nApp & Security)"]
        CTRL["SmartLabelController\n(app/state.py — Signal Hub & RBAC)"]
        OP --> CTRL
        AD --> CTRL
    end

    subgraph SVC["services/ — Business & Rendering Logic"]
        AUTH["AuthService\n(Argon2id + Auto-Lock)"]
        AUDIT["AuditService"]
        PROD["ProductService"]
        LAYOUT["LayoutService\n(3-Zone Engine)"]
        BC["BarcodeService\n(Code 128/39/EAN-13/QR)"]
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
        TSC["TSCPrinter (TSPL2 RAW)"]
        WIN["WindowsDriverPrinter (Qt GDI)"]
        PM --> TSC
        PM --> WIN
    end

    PROD --> EXCEL
    AUTH --> DB
    AUDIT --> DB
    HIST --> DB
    CTRL --> PM
    TSC --> PREV
    WIN --> PREV

    WB[("Excel Workbook (.xlsx/.xlsm)\nProduct worksheet: item + lines + barcode")]
    HW["TSC TTP-244 Pro\n(100 × 60 mm Thermal)"]

    EXCEL -. "Read-only" .-> WB
    TSC --> HW
    WIN -. "Fallback" .-> HW
```
