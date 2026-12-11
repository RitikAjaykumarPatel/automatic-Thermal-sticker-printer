# SmartLabel — eCCOUNT ERP Integration Guide

SmartLabel separates data retrieval (`BaseDataSource`) from the UI, layout engine, preview renderer, and printer subsystem. Switching from **Excel Mode** to **eCCOUNT ERP Mode** requires zero code changes in the UI or printing engine.

## 1. Architecture Overview

- `data_sources/base.py`: `BaseDataSource` contract (`test_connection()`, `lookup_plan(plan_no)`).
- `data_sources/excel_source.py`: Read-only Excel implementation.
- `data_sources/mock_erp_source.py`: Offline simulator (`MockERPDataSource`) for testing ERP mode switching.
- `data_sources/erp_source.py`: Configurable read-only HTTP/JSON adapter (`ERPDataSource`) for **eCCOUNT** on the local office server.

## 2. What Is Required Once eCCOUNT API Details Are Confirmed

Open **Data Source → eCCOUNT ERP Integration** and configure:

1. **Server URL**: Base URL on the local office network (e.g. `http://<server-ip>:<port>`).
2. **Health Endpoint**: Read-only `GET` endpoint used by **Test ERP Connection**.
3. **Plan Lookup Endpoint**: Read-only `GET` endpoint returning a single product JSON object (or 1-element list) for a Plan No.
   - Use `{plan_no}` for path parameters (e.g. `/api/.../{plan_no}`), or omit `{plan_no}` to pass it as a query parameter.
4. **Authentication**: `None`, `API Key Header`, `Bearer Token`, or `Basic Auth`. Credentials are stored using Windows DPAPI encryption and automatically redacted from diagnostic logs.
5. **Timeout & TLS**: Configurable request timeout (seconds) and TLS verification toggle.
6. **JSON Field Mapping**: Map eCCOUNT's response keys (supports nested dot-paths such as `data.product_name`) to SmartLabel's 9 logical fields:
   - `plan_no` (exact string preserving leading zeros)
   - `product_name`
   - `sticker_code`
   - `line_1` .. `line_6`

## 3. Testing Before Go-Live

1. Use **Mock ERP Mode** in **Data Source** or **Application Settings** to verify the complete operator workflow without a live server.
2. Once eCCOUNT endpoints are ready, click **Test ERP Connection** to verify connectivity and authentication before activating **eCCOUNT ERP Mode**.
