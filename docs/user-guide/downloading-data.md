# Downloading & Exporting

Once you know what slice of data you need, `atmd-data-tools` gives you four ways to inspect or retrieve it: `preview()`, `plan()`, `query()`, and `export()`.

## Previewing Before You Download

`preview()` reads up to `n` rows (default `20`, maximum `100`) from the smallest matching file. It works with or without filters and always returns all 22 columns by default so you can inspect the full schema:

```python
import atmd_data_tools as atmd

sample = atmd.preview(asset="coatts-metals", n=10)
```

## Planning & Size Guardrails

`plan()` builds a reusable `QueryPlan` estimating matching partitions, files, rows, and full-file size (`estimated_mb`) without downloading any measurement data:

```python
plan = atmd.plan(asset="coatts-metals", start_date="2025-01", end_date="2025-06")
print(plan)
```

To prevent accidental multi-gigabyte downloads, `query()` and `export()` enforce two guardrails:

- **At least one filter is required.** Calling `query()` or `export()` without filters raises `ATMDQueryLimitError`. Use `preview()` for unfiltered exploration.
- **Size limits (`max_mb` and `max_mb_warning`).** By default, queries estimated above **250 MB** emit a warning and queries above **500 MB** raise `ATMDQueryLimitError`.

<!-- prettier-ignore-start -->
!!! tip "How to Handle Large Queries"
    `estimated_mb` reflects full-file sizes before column selection. Passing `columns="core"` or a custom column list substantially reduces actual bytes downloaded. If you genuinely need a larger slice, stream it to disk with `export(..., max_mb=1500)` or pass `max_mb=None` to disable the cap.
<!-- prettier-ignore-end -->

## Selecting Columns

Selecting only the columns you need makes downloads faster and uses less memory:

```python
# 1. Core 9 analytical columns
df = atmd.query(plan=plan, columns="core")

# 2. Core columns + extra QC fields
df = atmd.query(plan=plan, columns=[*atmd.CORE_COLUMNS, "validity_code", "qualifier_codes"])

# 3. Exact custom list
df = atmd.query(
    plan=plan,
    columns=["sample_datetime", "parameter_code", "parameter_value", "unit_code"],
)

# 4. All 22 columns (default when columns is omitted or "all")
df = atmd.query(plan=plan, columns="all")
```

## Output Formats: Pandas vs. PyArrow

`query()` returns a pandas `DataFrame` by default. Pass `as_type="arrow"` to return a `pyarrow.Table` (useful for zero-copy handoff to Polars or Arrow-based tools):

```python
table = atmd.query(plan=plan, columns="core", as_type="arrow")
```

## Streaming Directly to CSV or Parquet

For larger slices you want to save locally, use `export()`. It streams filtered results straight to `.parquet` or `.csv` without loading the entire dataset into a pandas DataFrame:

```python
atmd.export(
    "exports/coatts_metals_2025.parquet",
    plan=plan,
    columns="core",
)
```
