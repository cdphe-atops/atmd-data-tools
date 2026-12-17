# Data Schema & Quality Control

The ATMD data lake uses the **AQDx v3** standard format. Full field definitions, data types, and EPA AQS code lookup tables are maintained in the official [AQDx Documentation](https://cdphe-atops.github.io/aqdx-documentation/standard-format/field-dictionary/).

## Quick Links to AQDx Code Tables

- [Field Dictionary](https://cdphe-atops.github.io/aqdx-documentation/standard-format/field-dictionary/) — Exact definitions for all 20 standard columns
- [Parameter Codes](https://cdphe-atops.github.io/aqdx-documentation/code-lookup-tables/parameter-codes/) — 5-digit pollutant & variable codes (e.g., `44201` = Ozone)
- [Unit Codes](https://cdphe-atops.github.io/aqdx-documentation/code-lookup-tables/unit-codes/) — 3-digit unit codes (e.g., `008` = ppb)
- [Method Codes](https://cdphe-atops.github.io/aqdx-documentation/code-lookup-tables/method-codes/) — 3-digit measurement method codes
- [Qualifier Codes](https://cdphe-atops.github.io/aqdx-documentation/code-lookup-tables/qualifier-codes/) — Event and data-flag codes (e.g., `ND`, `IM`, `LJ`)

## Columns Returned by `atmd-data-tools`

`atmd-data-tools` returns the 20 standard AQDx v3 fields plus two catalog identifier columns (`asset` and `monitoring_location`), for **22 columns total** (`atmd.ALL_COLUMNS`):

- **`columns="core"` (9 columns, `atmd.CORE_COLUMNS`):** `asset`, `monitoring_location`, `sample_datetime`, `parameter_code`, `parameter_value`, `unit_code`, `latitude`, `longitude`, `dataset_id`.
- **`columns="all"` (22 columns, default):** Adds `method_code`, `sample_duration`, `aggregation_code`, `elevation`, `data_steward_name`, `device_id`, `measurement_technology_code`, `instrument_classification`, `validity_code`, `calibration_code`, `review_level_code`, `detection_limit`, and `qualifier_codes`.

!!! note "Missing `asset` or `monitoring_location` Values"
For mobile or unassigned datasets, `asset` and `monitoring_location` are automatically normalized to `None`/`NaN` in query results. Partition helper columns (`year`, `month`) are omitted by default, though you can opt into them explicitly via `columns=[...]`.

## Before You Plot: Checking Quality Control Flags

Datasets in the lake may contain raw, unvalidated, or calibration measurements. Always inspect [`validity_code`](https://cdphe-atops.github.io/aqdx-documentation/standard-format/field-dictionary/#validity_code) before computing averages or plotting trends:

| `validity_code` | Meaning                  | Analytical Guidance                                                           |
| :-------------: | ------------------------ | ----------------------------------------------------------------------------- |
|       `0`       | Validation not performed | Raw device stream; no QC checks applied yet.                                  |
|       `1`       | **Valid**                | Passed all QC checks (check `qualifier_codes` for `"ND"` non-detects).        |
|       `3`       | **Estimated**            | Valid, mathematically derived or interpolated value.                          |
|       `5`       | Suspect                  | Anomalous behavior; use with caution.                                         |
|       `8`       | **QA/QC data**           | Zero/span checks or calibration audits — **exclude from ambient statistics**. |
|       `9`       | **Invalid or Missing**   | Outages, malfunctions, or failed checks — **exclude from analysis**.          |

For typical ambient air analysis, filter to valid (and optionally estimated) measurements:

```python
import atmd_data_tools as atmd

df = atmd.query(
    asset="coatts-metals",
    start_date="2025-01",
    end_date="2025-06",
    columns=[*atmd.CORE_COLUMNS, "validity_code", "review_level_code", "qualifier_codes"],
)

# Keep only validated ambient measurements
valid_df = df[df["validity_code"].isin([1, 3])].copy()
```

See the AQDx Field Dictionary for details on [`calibration_code`](https://cdphe-atops.github.io/aqdx-documentation/standard-format/field-dictionary/#calibration_code), [`review_level_code`](https://cdphe-atops.github.io/aqdx-documentation/standard-format/field-dictionary/#review_level_code), and handling [`detection_limit`](https://cdphe-atops.github.io/aqdx-documentation/standard-format/field-dictionary/#detection_limit).
