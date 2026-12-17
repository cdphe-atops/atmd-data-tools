# API Reference

`atmd-data-tools` provides a concise top-level API for interactive exploration and scripting, backed by `ATMDClient` for advanced lifecycle and caching control.

## Discovery & Setup

| Function | Description |
| -------- | ----------- |
| [`atmd.configure()`](functions.md#atmd_data_tools.configure) | Save and verify access credentials. |
| [`atmd.list_programs()`](functions.md#atmd_data_tools.list_programs) | List available program codes. |
| [`atmd.list_assets()`](functions.md#atmd_data_tools.list_assets) | List available asset names. |
| [`atmd.list_locations()`](functions.md#atmd_data_tools.list_locations) | List monitoring location codes (optionally by asset). |
| [`atmd.list_parameters()`](functions.md#atmd_data_tools.list_parameters) | List AQDx parameter codes (optionally by asset/location). |
| [`atmd.search()`](functions.md#atmd_data_tools.search) | Filter catalog partitions and return a `DataFrame`. |

## Planning, Querying & Exporting

| Function / Class | Description |
| ---------------- | ----------- |
| [`atmd.preview()`](functions.md#atmd_data_tools.preview) | Read up to 100 sample rows from the smallest matching file. |
| [`atmd.plan()`](functions.md#atmd_data_tools.plan) | Build a reusable `QueryPlan` with row and size estimates. |
| [`atmd.query()`](client.md#atmd_data_tools.client.ATMDClient.query) | Execute a filtered query into a pandas `DataFrame` or PyArrow `Table`. |
| [`atmd.export()`](functions.md#atmd_data_tools.export) | Stream filtered query results directly to `.parquet` or `.csv`. |
| [`ATMDClient`](client.md#atmd_data_tools.client.ATMDClient) | Explicit client class (also exposes `query_relation()`). |
| [`QueryPlan`](client.md#atmd_data_tools.models.QueryPlan) | Immutable pre-flight estimate and execution plan. |

## Constants

- **Column presets:** `atmd.CORE_COLUMNS` (9 columns) and `atmd.ALL_COLUMNS` (22 columns) — see [Top-Level Functions](functions.md).

## Exceptions

All custom exceptions inherit from `ATMDError`:

| Exception | Inherits From | When It's Raised & What to Do |
| --------- | ------------- | ----------------------------- |
| `ATMDError` | `Exception` | Base class for all `atmd-data-tools` errors. |
| `ATMDAuthError` | `ATMDError` | Missing, invalid, or expired credentials. Run `atmd.configure(refresh=True)`. |
| `ATMDConfigError` | `ATMDError` | Invalid storage or client configuration. |
| `ATMDManifestError` | `ATMDError` | Catalog (`aqdx3_manifest.csv`) could not be fetched or parsed. |
| `ATMDQueryError` | `ATMDError` | Underlying query or export failure. |
| `ATMDQueryLimitError` | `ATMDQueryError` | Unfiltered query or estimated size exceeds `max_mb`. Add filters, use `preview()`, or pass `max_mb=...`. |
