# atmd-data-tools

Lightweight Python library for discovering and querying Colorado's Air Toxics Monitoring Database (ATMD) AQDx v3 data lake, returning clean pandas DataFrames (or PyArrow Tables) with no cloud or database setup required.

## How It Works

Working with air quality data in `atmd-data-tools` follows a four-step workflow:

1. **Browse** available programs, assets, monitoring locations, and parameters instantly—no data downloaded.
2. **Preview** a few sample rows to inspect columns, units, and values.
3. **Plan** your slice to check estimated row counts and download size before pulling data.
4. **Query or Export** directly into a pandas `DataFrame` or a local `.csv` / `.parquet` file.

[Get Started](getting-started/installation.md){ .md-button .md-button--primary }
[Browse Sites & Assets](catalog/explorer.md){ .md-button }
[Quickstart](getting-started/quickstart.md){ .md-button }
[API Reference](reference/index.md){ .md-button }

## Quick Example

```python
import atmd_data_tools as atmd

# 1. One-time credential setup
atmd.configure()

# 2. Check what is available and estimate download size
plan = atmd.plan(asset="coatts-metals", start_date="2025-01", end_date="2025-06")
print(plan)

# 3. Pull the core columns into a pandas DataFrame
df = atmd.query(plan=plan, columns="core")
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
