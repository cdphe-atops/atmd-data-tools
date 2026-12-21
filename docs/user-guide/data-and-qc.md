# Data Schema & Quality Control

The ATMD data lake uses the **AQDx v3** standard format. Full field definitions, data types, and EPA AQS code lookup tables are maintained in the official [AQDx Documentation](https://cdphe-atops.github.io/aqdx-documentation/standard-format/field-dictionary/).

## Quick Links to AQDx Code Tables

- [Field Dictionary](https://cdphe-atops.github.io/aqdx-documentation/standard-format/field-dictionary/){ target="\_blank" rel="noopener" } — Exact definitions for all 20 standard columns
- [Parameter Codes](https://cdphe-atops.github.io/aqdx-documentation/code-lookup-tables/parameter-codes/){ target="\_blank" rel="noopener" } — 5-digit pollutant & variable codes (e.g., `44201` = Ozone)
- [Unit Codes](https://cdphe-atops.github.io/aqdx-documentation/code-lookup-tables/unit-codes/){ target="\_blank" rel="noopener" } — 3-digit unit codes (e.g., `008` = ppb)
- [Method Codes](https://cdphe-atops.github.io/aqdx-documentation/code-lookup-tables/method-codes/){ target="\_blank" rel="noopener" } — 3-digit measurement method codes
- [Qualifier Codes](https://cdphe-atops.github.io/aqdx-documentation/code-lookup-tables/qualifier-codes/){ target="\_blank" rel="noopener" } — Event and data-flag codes (e.g., `ND`, `IM`, `LJ`)

## Columns Returned by `atmd-data-tools`

`atmd-data-tools` returns the 20 standard AQDx v3 fields plus two catalog identifier columns (`asset` and `monitoring_location`), for **22 columns total** (`atmd.ALL_COLUMNS`):

- **`columns="core"` (9 columns, `atmd.CORE_COLUMNS`):** `asset`, `monitoring_location`, `sample_datetime`, `parameter_code`, `parameter_value`, `unit_code`, `latitude`, `longitude`, `dataset_id`.
- **`columns="all"` (22 columns, default):** Adds `method_code`, `sample_duration`, `aggregation_code`, `elevation`, `data_steward_name`, `device_id`, `measurement_technology_code`, `instrument_classification`, `validity_code`, `calibration_code`, `review_level_code`, `detection_limit`, and `qualifier_codes`.

<!-- prettier-ignore-start -->
!!! note "Missing `asset` or `monitoring_location` Values"
    For mobile or unassigned datasets, `asset` and `monitoring_location` are automatically normalized to `None`/`NaN` in query results. Partition helper columns (`year`, `month`) are omitted by default, though you can opt into them explicitly via `columns=[...]`.

!!! note "Timestamps & Timezone Handling (`sample_datetime`)"
    By default, `sample_datetime` is returned as timezone-aware `datetime64[us, America/Denver]` in `pandas` (and `timestamp[us, tz=America/Denver]` in PyArrow / exported `.parquet` files), with DST offsets (`-07:00` MST / `-06:00` MDT). CSV exports include the full ISO-8601 `±HH:MM` offset. In `atmd.search()`, `min_sample_datetime` and `max_sample_datetime` use the active timezone while `last_updated_utc` remains `datetime64[us, UTC]`. Pass `timezone="UTC"`, `timezone="Etc/GMT+7"` (fixed MST), or any valid IANA timezone name to override.
<!-- prettier-ignore-end -->

## Quality Control & Review Fields

Published datasets in the ATMD data lake are screened for public analytical use, so records are almost exclusively valid ambient measurements (`validity_code == 1`). When computing averages or plotting trends, include the AQDx quality and review columns so you can account for non-detects, detection limits, and review status:

- **`qualifier_codes` & `detection_limit`** — Flag conditions that affect summary statistics, such as non-detects (`"ND"`) or method-specific notes.
- **`review_level_code`** — Shows how far a dataset has progressed through QA/QC review (e.g., preliminary vs. finalized).
- **`validity_code` & `calibration_code`** — Confirm measurement validity and calibration status (useful as a quick sanity check before analysis).

```python
import atmd_data_tools as atmd

df = atmd.query(
    asset="coatts-metals",
    start_date="2025-01",
    end_date="2025-06",
    columns=[
        *atmd.CORE_COLUMNS,
        "validity_code",
        "review_level_code",
        "detection_limit",
        "qualifier_codes",
    ],
)

# Quick sanity check on validity and qualifier flags
print(df["validity_code"].value_counts(dropna=False))
print(df["qualifier_codes"].value_counts(dropna=False))

# Keep only validated ambient measurements (validity_code == 1)
valid_df = df[df["validity_code"] == 1].copy()
```

See the AQDx Field Dictionary for complete code definitions for [`validity_code`](https://cdphe-atops.github.io/aqdx-documentation/standard-format/field-dictionary/#validity_code), [`calibration_code`](https://cdphe-atops.github.io/aqdx-documentation/standard-format/field-dictionary/#calibration_code), [`review_level_code`](https://cdphe-atops.github.io/aqdx-documentation/standard-format/field-dictionary/#review_level_code), and [`detection_limit`](https://cdphe-atops.github.io/aqdx-documentation/standard-format/field-dictionary/#detection_limit).
