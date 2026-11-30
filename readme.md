# atmd-data-tools

Lightweight Python library for discovering and querying Colorado's Air Toxics Monitoring Data (ATMD) AQDx v3 data lake.

## Installation

```bash
pip install atmd-data-tools

```

Optional extras:

```bash
pip install "atmd-data-tools[polars]"  # Polars support for atmd.query(..., as_type="polars")

```

## Quickstart

First-time setup (saves your AWS access key locally):

```python
import atmd

atmd.configure()

```

Discover datasets, estimate download size, and query into a Pandas DataFrame:

```python
import atmd

# 1. Inspect available partitions from the manifest
partitions = atmd.search(asset="Methane", monitoring_location="CHCO")

# 2. Check estimated size before downloading
plan = atmd.dry_run(asset="Methane", start_date="2025-01-01", end_date="2025-06-30")
print(plan)

# 3. Query into a Pandas DataFrame
df = atmd.query(
    asset="Methane",
    monitoring_location="CHCO",
    start_date="2025-01-01",
    end_date="2025-06-30",
)

```

````

---

### Verify Phase 2 Locally

Once those files are in place, run:

```bash
pip install -e ".[dev]"
pytest
ruff check .
````
