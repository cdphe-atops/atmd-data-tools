# API Reference

`atmd-data-tools` provides top-level Python functions for browsing and downloading air monitoring data directly into `pandas` DataFrames, with no cloud or database setup required.

## Setup & Discovery

Discovery functions read a lightweight catalog index and run almost instantly without downloading measurement files. See [Finding Data](../user-guide/finding-data.md) for date-shorthand and bounding-box examples.

| Function | Description |
| -------- | ----------- |
| [`atmd.configure()`](functions.md#atmd_data_tools.configure) | Save and verify your ATMD access credentials (one-time setup). |
| [`atmd.list_programs()`](functions.md#atmd_data_tools.list_programs) | List available monitoring program codes (e.g., `"SAT"`, `"MAT"`). |
| [`atmd.list_assets()`](functions.md#atmd_data_tools.list_assets) | List available monitoring asset or network names (e.g., `"coatts-metals"`). |
| [`atmd.list_locations()`](functions.md#atmd_data_tools.list_locations) | List monitoring site codes, optionally filtered by asset. |
| [`atmd.list_parameters()`](functions.md#atmd_data_tools.list_parameters) | List 5-digit AQDx/AQS parameter codes, optionally filtered by asset or site. |
| [`atmd.search()`](functions.md#atmd_data_tools.search) | Find available datasets matching your filters and return a summary `DataFrame`. |

## Previewing, Planning, Querying & Exporting

| Function / Class | Description |
| ---------------- | ----------- |
| [`atmd.preview()`](functions.md#atmd_data_tools.preview) | Fetch up to 100 sample rows from a single small file to inspect columns and values. |
| [`atmd.plan()`](functions.md#atmd_data_tools.plan) | Estimate row counts and full-file download size (`QueryPlan`) before downloading. |
| [`atmd.query()`](functions.md#atmd_data_tools.query) | Download filtered measurements into a `pandas.DataFrame` (or `pyarrow.Table`). |
| [`atmd.export()`](functions.md#atmd_data_tools.export) | Stream filtered measurements directly to a local `.csv` or `.parquet` file. |
| [`QueryPlan`](client.md#atmd_data_tools.models.QueryPlan) | Pre-download row and size summary returned by `atmd.plan()`. |
| [`ATMDClient`](client.md#atmd_data_tools.client.ATMDClient) | Optional client class for custom size caps, local disk caching, or lazy aggregations. |

## Constants & Column Presets

Pass `columns="core"`, `columns="all"` (default), or a custom list of column names to `preview()`, `query()`, or `export()`. See [Data Schema & Quality Control](../user-guide/data-and-qc.md) for field definitions and AQDx code lookup tables.

- **[`atmd.CORE_COLUMNS`](functions.md#atmd_data_tools.CORE_COLUMNS) (9 columns, selected by `columns="core"`):**
  `asset`, `monitoring_location`, `sample_datetime`, `parameter_code`, `parameter_value`, `unit_code`, `latitude`, `longitude`, `dataset_id`
- **[`atmd.ALL_COLUMNS`](functions.md#atmd_data_tools.ALL_COLUMNS) (22 columns, selected by `columns="all"` or `columns=None`):**
  All 9 `CORE_COLUMNS` plus `method_code`, `sample_duration`, `aggregation_code`, `elevation`, `data_steward_name`, `device_id`, `measurement_technology_code`, `instrument_classification`, `validity_code`, `calibration_code`, `review_level_code`, `detection_limit`, `qualifier_codes`
- **[`atmd.DEFAULT_TIMEZONE`](functions.md#atmd_data_tools.DEFAULT_TIMEZONE) (`"America/Denver"`):**
  Default IANA timezone applied to `sample_datetime`, `search()` date bounds, and timezone-naive `start_date` / `end_date` filters when not overridden by `timezone=...` or `ATMD_TIMEZONE`.

## Exceptions

All custom errors inherit from `ATMDError`:

| Exception | Inherits From | When It's Raised & What to Do |
| --------- | ------------- | ----------------------------- |
| `ATMDError` | `Exception` | Base class for all `atmd-data-tools` errors. |
| `ATMDAuthError` | `ATMDError` | Missing, invalid, or expired credentials. Run `atmd.configure()` or `atmd.configure(refresh=True)`. |
| `ATMDConfigError` | `ATMDError` | Invalid storage or client configuration. |
| `ATMDManifestError` | `ATMDError` | The data catalog index could not be fetched or read. Check your network connection and retry. |
| `ATMDQueryError` | `ATMDError` | A query failed or `export()` matched zero records. Check your filter values with `atmd.search()`. |
| `ATMDQueryLimitError` | `ATMDQueryError` | `query()`/`export()` was called with no filters, or estimated full-file size exceeds `max_mb` (500 MB default). Narrow your filters, use `preview()`, or pass `max_mb=...`. |
