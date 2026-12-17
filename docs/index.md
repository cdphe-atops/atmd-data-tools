# atmd-data-tools

Lightweight Python library for discovering and querying Colorado's Air Toxics Monitoring Data (ATMD) AQDx v3 data lake.

## Installation

Install from PyPI using `pip` or in a `pixi` workspace:

```bash
pip install atmd-data-tools
```

```bash
pixi add --pypi atmd-data-tools
```

## Quickstart

Working with air quality data in `atmd-data-tools` follows a quick, lightweight workflow: **browse what's available, peek at a few sample rows, check the download size, and pull only the slice you need.**

### 1. One-Time Setup

```python
import atmd_data_tools as atmd

atmd.configure()
```

### 2. Browse the Catalog

```python
import atmd_data_tools as atmd

print(atmd.list_assets())
print(atmd.list_locations(asset="coatts-metals"))

matches = atmd.search(asset="coatts-metals", monitoring_location="cnco")
```

### 3. Peek at Sample Rows with `preview()`

```python
sample = atmd.preview()
coatts_metals_sample = atmd.preview(asset="coatts-metals", monitoring_location="cnco", n=10)
```

### 4. Check Size, Then Download

```python
plan = atmd.plan(asset="coatts-metals", start_date="2025-01", end_date="2025-06")
print(plan)

df = atmd.query(plan=plan, columns="core")
```

For larger slices, stream directly to a `.csv` or `.parquet` file with `export()`:

```python
atmd.export(
    "coatts-metals_2025.csv",
    asset="coatts-metals",
    start_date="2025",
    end_date="2025",
    columns="core",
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
