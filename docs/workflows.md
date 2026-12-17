# Workflows

`atmd-data-tools` exposes top-level helper functions (`atmd.search()`, `atmd.plan()`, `atmd.preview()`, `atmd.query()`, `atmd.export()`) backed by a lazily created `ATMDClient`, or you can instantiate `ATMDClient` directly when you want explicit lifecycle control (`with atmd.ATMDClient(...) as client:`) or custom client options.

## Catalog Discovery

Use the discovery helpers to inspect the manifest (`aqdx3_manifest.csv`) without downloading partition data:

- `list_programs()`
- `list_assets(include_unassigned=False)`
- `list_locations(asset=None, include_unassigned=False)`
- `list_parameters(asset=None, monitoring_location=None)`
- `search(...)` to filter partitions by `program`, `asset`, `monitoring_location`, `dataset_id`, `parameter_codes`, `start_date`, `end_date`, or `bbox` `(min_lon, min_lat, max_lon, max_lat)` in EPSG:4326.

## Planning & Guardrails

`plan(...)` returns a `QueryPlan` estimating matching partitions, files, rows, and full-file size (`estimated_mb`).

- Unfiltered `query()`, `query_relation()`, and `export()` calls are blocked by default (`ATMDQueryLimitError`); use `preview()` to inspect sample rows without filters.
- `max_mb` (default `500.0` MB) enforces a hard cap based on full-file sizes, while `max_mb_warning` (default `250.0` MB) emits a warning.
- Projecting fewer columns with `columns="core"`, `[*atmd.CORE_COLUMNS, ...]`, or a custom column list reduces actual bytes read from Parquet files.

## Querying & Exporting

- `query(..., as_type="pandas" | "arrow")` materializes a Pandas `DataFrame` or PyArrow `Table`.
- `query_relation(...)` returns a lazy `duckdb.DuckDBPyRelation` for further SQL/relational operations.
- `export(path, ...)` streams filtered results directly to a local `.parquet` or `.csv` file.
