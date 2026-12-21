# Quickstart

This 5-minute walkthrough covers the standard workflow: **browse → preview → plan → query**.

## 1. Browse the Catalog

Catalog calls read a small index file and run almost instantly without downloading measurement data:

```python
import atmd_data_tools as atmd

print(atmd.list_assets())
print(atmd.list_locations(asset="coatts-metals"))

# Inspect matching datasets as a pandas DataFrame
matches = atmd.search(asset="coatts-metals", monitoring_location="cnco")
matches.head()
```

<!-- prettier-ignore-start -->
!!! tip "What do codes like coatts-metals and cnco mean?"
    Looking for plain-English descriptions of CDPHE monitoring networks, pollutants measured, and Colorado site locations? Browse **[Monitoring Sites & Assets](../catalog/explorer.md)**.
<!-- prettier-ignore-end -->

## 2. Peek at Sample Rows

Use `preview()` to inspect column names, units, and sample values before downloading a full slice. It reads at most 20 rows (configurable up to 100) from a single small file and returns all 22 columns by default:

```python
# Quick look at table structure (no filters required)
sample = atmd.preview()

# Peek at a specific asset and site
metals_sample = atmd.preview(asset="coatts-metals", monitoring_location="cnco", n=10)
```

## 3. Check Size with `plan()`

Before pulling data into memory, run `plan()` to see the estimated row count and full-file size:

```python
plan = atmd.plan(
    asset="coatts-metals",
    start_date="2025-01",
    end_date="2025-06",
)
print(plan)
```

## 4. Download into Pandas (or Export to Disk)

Pass your `plan` straight into `query()`. Choosing `columns="core"` fetches the 9 core analytical columns and substantially reduces download size:

```python
# Core 9 analytical columns (fastest)
df = atmd.query(plan=plan, columns="core")

# Core columns plus quality-control flags
df = atmd.query(plan=plan, columns=[*atmd.CORE_COLUMNS, "validity_code", "qualifier_codes"])
```

For larger slices you want to save locally without holding everything in memory, stream straight to `.csv` or `.parquet` with `export()`:

```python
atmd.export(
    "coatts-metals_2025.csv",
    asset="coatts-metals",
    start_date="2025",
    end_date="2025",
    columns="core",
)
```

## Next Steps

- Learn all filter and date-shorthand options in [Finding Data](../user-guide/finding-data.md).
- Review quality-control flags before plotting in [Data Schema & Quality Control](../user-guide/data-and-qc.md).
