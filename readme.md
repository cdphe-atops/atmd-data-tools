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

Run `atmd.configure()` in Python to save your AWS access key, secret key, and S3 bucket name locally (with `0600` permissions) and verify read access:

```python
import atmd

atmd.configure()
```

### 2. Discover & Estimate Before Downloading

#### Import and set up

```python
import atmd
atmd.configure()
```

#### Browse available metadata from aqdx3_manifest.csv

```python
print(atmd.list_assets())
print(atmd.list_locations(asset="Metals"))
```

#### Inspect matching partitions

```python
partitions = atmd.search(asset="Metals", monitoring_location="CNCO")
```

#### Estimate row count and download size without reading Parquet files

```python
plan = atmd.dry_run(asset="Metals", start_date="2025-01-01", end_date="2025-06-30")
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

#### Stream larger slices straight to disk (.parquet or .csv)

```python
atmd.export(
    "Metals_2025.csv",
    asset="Metals",
    start_date="2025-01-01",
    end_date="2025-12-31",
)
```

## Development

This repository uses [Pixi](https://pixi.sh) to manage development environments:

```bash
pixi install -e dev
pixi run lint
pixi run test

# Opt-in live S3 test (requires configured credentials + bucket)
pixi run test-integration

```
