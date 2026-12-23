# SmartLabel — Future ERP Integration Notes

SmartLabel v2.1.0 operates offline using the single-worksheet **Product Master** Excel workbook (`data_sources/excel_source.py`).

The data source layer remains abstracted behind `data_sources/base.py` (`BaseDataSource`) so an external ERP adapter can be implemented in the future without modifying the UI, layout engine, preview renderer, or printer subsystem.

> **Status:** No live ERP integration is included or enabled in SmartLabel v2.1.0. Any future integration will require confirmed API endpoints, authentication flow, and field mapping matching SmartLabel's 9 logical fields (`item_no`, `product_name`, `line_1`–`line_6`, `barcode_no` stored as text). Credentials must always be protected with Windows DPAPI via `config/settings.py`.
