# atmd-data-tools

Lightweight Python library for discovering and querying Colorado's Air Toxics Monitoring Data (ATMD) AQDx v3 data lake.

> **Internal Pre-Release (`v0.1.1`):** Currently distributed via GitHub for internal testing before public PyPI and `conda-forge` release.

## Installation

Install the pinned `v0.1.1` release directly from GitHub:

```bash
# With pip
pip install "atmd-data-tools @ git+[https://github.com/cdphe-atops/atmd-data-tools.git@v0.1.1](https://github.com/cdphe-atops/atmd-data-tools.git@v0.1.1)"

# Or in a Pixi project
pixi add --pypi "atmd-data-tools @ git+[https://github.com/cdphe-atops/atmd-data-tools.git@v0.1.1](https://github.com/cdphe-atops/atmd-data-tools.git@v0.1.1)"
```

## Quickstart

### 1. One-Time Credential Setup

Run `atmd.configure()` in Python to save your AWS access key, secret key, and S3 bucket name locally (with `0600` permissions) and verify read access:

```python
import atmd

atmd.configure()

```

\_(Developers can also use standard `ATMD\__`/`AWS\__`environment variables or`ATMDClient(profile="...")`.)\_

### 2. Discover & Estimate Before Downloading

```python
import atmd

# Browse available metadata from aqdx3_manifest.csv
print(atmd.list_assets())
print(atmd.list_locations(asset="Methane"))

# Inspect matching partitions
partitions = atmd.search(asset="Methane", monitoring_location="CHCO")

# Estimate row count and download size without reading Parquet files
plan = atmd.dry_run(asset="Methane", start_date="2025-01-01", end_date="2025-06-30")
print(plan)

```

### 3. Query or Export

```python
# Materialize into a Pandas DataFrame (or pass as_type="arrow" for a PyArrow Table)
df = atmd.query(
    asset="Methane",
    monitoring_location="CHCO",
    start_date="2025-01-01",
    end_date="2025-06-30",
)

# Stream larger slices straight to disk (.parquet or .csv)
atmd.export(
    "methane_2025.parquet",
    asset="Methane",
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

---

### 5. `.gitignore` & Tagging `v0.1.1`

Ensure `.gitignore` includes:

```gitignore
.pixi/
__pycache__/
*.py[cod]
.pytest_cache/
.ruff_cache/
dist/
build/
*.egg-info/

```

Then run the final local checks, verify against your live test bucket, and cut the `v0.1.1` tag:

```bash
pixi run lint
pixi run test
pixi run test-integration

git add -A
git commit -m "Release v0.1.1 for internal testing"
git tag -a v0.1.1 -m "v0.1.1 internal release"
git push origin main --follow-tags

```

```

```
