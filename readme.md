# atmd-data-tools

Lightweight Python library for discovering and querying Colorado's Air Toxics Monitoring Data (ATMD) AQDx v3 data lake.

**Documentation:** [cdphe-atops.github.io/atmd-data-tools](https://cdphe-atops.github.io/atmd-data-tools/)

## Installation

Install from PyPI:

### With pip

```bash
pip install atmd-data-tools
```

### Or in a Pixi project

```bash
pixi add --pypi atmd-data-tools
```

## Quickstart

Working with air quality data in `atmd-data-tools` follows a quick, lightweight workflow: **browse what's available, peek at a few sample rows, check the download size, and pull only the slice you need.**

### 1. One-Time Setup

Run `atmd.configure()` once in Python to save and verify your ATMD access credentials:

```python
import atmd_data_tools as atmd

atmd.configure()
```

### 2. Browse the Catalog (Instant, No Data Downloaded)

Start by exploring what assets, monitoring locations, and parameters are available. These calls read only a small catalog file, so they run almost instantly:

```python
import atmd_data_tools as atmd

print(atmd.list_assets())
print(atmd.list_locations(asset="coatts-metals"))

# See which datasets match your criteria
matches = atmd.search(asset="coatts-metals", monitoring_location="cnco")
```

### 3. Peek at Sample Rows with `preview()`

Before downloading a full dataset, use `preview()` to inspect column names, units, and sample values. It grabs just a handful of rows (default `20`, up to `100`) from a single small file and returns all 22 columns by default (`columns="all"`), so it is fast and safe to run anytime:

```python
# Quick look at the table structure and sample values (no filters required)
sample = atmd.preview()

# Or peek at a specific asset or location
coatts_metals_sample = atmd.preview(asset="coatts-metals", monitoring_location="cnco", n=10)
```

### 4. Check Size, Then Download

Once you know which filters and columns you want, run `plan()` to see the estimated row count and full-file download size before pulling the data:

```python
plan = atmd.plan(asset="coatts-metals", start_date="2025-01", end_date="2025-06")
print(plan)
```

When the size looks right, pass the `plan` straight into `query()`. Projecting only the columns you need substantially reduces actual download bytes—pass `columns="core"` for the 9 core analytical columns, unpack `atmd.CORE_COLUMNS` to add extra fields, or pass a custom list (omitting `columns` or passing `"all"` returns all 22 columns):

```python
# Core 9 analytical columns (fastest, smallest download)
df = atmd.query(plan=plan, columns="core")

# Core columns plus extra fields
df = atmd.query(plan=plan, columns=[*atmd.CORE_COLUMNS, "validity_code"])

# Or pick exact columns
df = atmd.query(
    plan=plan,
    columns=["monitoring_location", "sample_datetime", "parameter_code", "parameter_value"],
)
```

For larger slices you want to save locally, stream the results directly to a `.csv` or `.parquet` file with `export()` (which also accepts `columns="core"` or a column list):

```python
atmd.export(
    "coatts-metals_2025.csv",
    asset="coatts-metals",
    start_date="2025",
    end_date="2025",
    columns="core",
)
```

### Filter & Query Arguments

The following filter arguments are supported across `search()`, `plan()`, `preview()`, `query()`, and `export()` (at least one filter is required for `query()` and `export()`):

| Argument              | Type                                      | Description                                                                                                                            |
| --------------------- | ----------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| `program`             | `str \| Sequence[str]`                    | One or more program codes (e.g., `"SAT"`, `"MAT"`).                                                                                    |
| `asset`               | `str \| Sequence[str]`                    | One or more asset names (e.g., `"coatts-metals"`, `"cat"`).                                                                            |
| `monitoring_location` | `str \| Sequence[str]`                    | One or more monitoring site codes (e.g., `"chco"`, `"cnco"`).                                                                          |
| `dataset_id`          | `str \| Sequence[str]`                    | One or more dataset UUIDs.                                                                                                             |
| `parameter_codes`     | `str \| int \| Sequence[str \| int]`      | One or more AQDx parameter codes (e.g., `"43201"` or `["45201", "45202"]`).                                                            |
| `start_date`          | `str \| date \| datetime \| pd.Timestamp` | Inclusive lower date/datetime bound (uses the active `timezone`, default `America/Denver`, if timezone-naive).                         |
| `end_date`            | `str \| date \| datetime \| pd.Timestamp` | Inclusive upper date/datetime bound (uses the active `timezone`, default `America/Denver`, if timezone-naive).                         |
| `bbox`                | `tuple[float, float, float, float]`       | Spatial bounding box `(min_lon, min_lat, max_lon, max_lat)` in EPSG:4326.                                                              |
| `timezone`            | `str \| None`                             | IANA timezone for `sample_datetime`, manifest date bounds, and naive date filters (defaults to `ATMD_TIMEZONE` or `"America/Denver"`). |

Example spatial query using `bbox`:

```python
# (min_lon, min_lat, max_lon, max_lat) in EPSG:4326
df = atmd.query(
    bbox=(-105.00, 39.80, -104.90, 39.90),
    start_date="2025-06",
    end_date="2025-06",
    columns="core",
)
```

### Date Filtering

`start_date` and `end_date` work across `search()`, `preview()`, `plan()`, `query()`, and `export()`. Both bounds are **inclusive** and default to **`America/Denver`** (`-07:00` MST / `-06:00` MDT) when timezone-naive. Partial dates passed as `end_date` automatically expand to the end of that local calendar period (`23:59:59.999999`), and explicitly offset timestamps always preserve their exact instant:

| Format                | Example                  | `start_date` resolves to          | `end_date` resolves to                   |
| --------------------- | ------------------------ | --------------------------------- | ---------------------------------------- |
| `YYYY`                | `"2025"`                 | `2025-01-01 00:00:00-07:00` (MST) | `2025-12-31 23:59:59.999999-07:00` (MST) |
| `YYYY-MM`             | `"2025-06"`              | `2025-06-01 00:00:00-06:00` (MDT) | `2025-06-30 23:59:59.999999-06:00` (MDT) |
| `YYYY-MM-DD`          | `"2025-06-15"`           | `2025-06-15 00:00:00-06:00` (MDT) | `2025-06-15 23:59:59.999999-06:00` (MDT) |
| ISO-8601 / `datetime` | `"2025-06-15T12:00:00Z"` | Exact instant                     | Exact instant                            |

Pass `timezone=...` with any valid IANA timezone name to override the default (e.g., `"UTC"` or `"Etc/GMT+7"` for fixed year-round MST):

```python
# Return sample_datetime in UTC
df_utc = atmd.query(asset="coatts-metals", start_date="2025-06", columns="core", timezone="UTC")

# Return sample_datetime in fixed MST (no DST shift)
df_mst = atmd.query(
    asset="coatts-metals", start_date="2025-06", columns="core", timezone="Etc/GMT+7"
)
```

## Disclaimer

This software and the datasets accessed through it are provided by the Colorado
Department of Public Health and Environment (CDPHE), Air Pollution Control
Division (APCD) on an "AS IS" basis for public informational and research
purposes.

Datasets in the ATMD AQDx v3 data lake may include preliminary, near-real-time,
or unvalidated measurements subject to ongoing quality assurance, revision, or
removal. Users should inspect quality and review fields (such as
`validity_code`, `review_level_code`, `calibration_code`, and `qualifier_codes`)
before drawing analytical conclusions. Data retrieved via this tool does not
constitute an official regulatory or compliance determination unless explicitly
designated as such by CDPHE. CDPHE assumes no liability for errors, omissions,
or third-party interpretations of this data or software.

---
