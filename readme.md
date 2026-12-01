# atmd-data-tools

Lightweight Python library for discovering and querying Colorado's Air Toxics Monitoring Data (ATMD) AQDx v3 data lake.

> **Internal Pre-Release (`v0.1.2`):** Currently distributed via GitHub for internal testing before public PyPI and `conda-forge` release.

## Installation

Install the pinned `v0.1.2` release directly from GitHub:

### With pip

```bash
pip install "atmd-data-tools @ git+https://github.com/cdphe-atops/atmd-data-tools.git@v0.1.2"
```

### Or in a Pixi project

```bash
pixi add --pypi "atmd-data-tools @ git+https://github.com/cdphe-atops/atmd-data-tools.git@v0.1.2"
```

## Quickstart

### 1. One-Time Credential Setup

Run `atmd.configure()` in Python to save your AWS access key, secret key, and verify read access:

```python
import atmd

atmd.configure()

```

### 2. Discover & Estimate Before Downloading

#### Browse available metadata from `aqdx3_manifest.csv`

```python
import atmd

print(atmd.list_assets())
print(atmd.list_locations(asset="Metals"))

```

#### Inspect matching partitions

```python
partitions = atmd.search(asset="Metals", monitoring_location="CNCO")

```

#### Estimate row count and download size without reading Parquet files

```python
plan = atmd.dry_run(asset="Metals", start_date="2025-01", end_date="2025-06")
print(plan)

```

### 3. Query or Export

```python
# Materialize into a Pandas DataFrame (or pass as_type="arrow" for a PyArrow Table)
df = atmd.query(
    asset="Metals",
    monitoring_location="CNCO",
    start_date="2025-01-01",
    end_date="2025-06-30",
)

```

#### Stream larger slices straight to disk (`.parquet` or `.csv`)

```python
atmd.export(
    "Metals_2025.csv",
    asset="Metals",
    start_date="2025",
    end_date="2025",
)

```

### Date Filtering

`start_date` and `end_date` work across `search()`, `dry_run()`, `query()`, and `export()`. Both bounds are **inclusive** (UTC if timezone-naive), and partial dates passed as `end_date` automatically expand to the end of that period (`23:59:59.999999 UTC`):

| Format                | Example                  | `start_date` resolves to  | `end_date` resolves to           |
| --------------------- | ------------------------ | ------------------------- | -------------------------------- |
| `YYYY`                | `"2025"`                 | `2025-01-01 00:00:00 UTC` | `2025-12-31 23:59:59.999999 UTC` |
| `YYYY-MM`             | `"2025-06"`              | `2025-06-01 00:00:00 UTC` | `2025-06-30 23:59:59.999999 UTC` |
| `YYYY-MM-DD`          | `"2025-06-15"`           | `2025-06-15 00:00:00 UTC` | `2025-06-15 23:59:59.999999 UTC` |
| ISO-8601 / `datetime` | `"2025-06-15T12:00:00Z"` | Exact timestamp           | Exact timestamp                  |

## Development

This repository uses [Pixi](https://pixi.sh) to manage development environments:

```bash
pixi install -e dev
pixi run lint
pixi run test

# Opt-in live S3 test (requires configured credentials + bucket)
pixi run test-integration

```
