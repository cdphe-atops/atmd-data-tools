# Finding Data

All discovery functions inspect the lightweight ATMD catalog (`aqdx3_manifest.csv`) without downloading measurement files.

<!-- prettier-ignore-start -->
!!! tip "What do codes like `coatts-metals` and `cnco` mean?"
    Looking for plain-English descriptions of CDPHE monitoring networks, pollutants measured, and Colorado site locations? Browse **[Monitoring Sites & Assets](../catalog/explorer.md)**.
<!-- prettier-ignore-end -->

## Listing Available Values

```python
import atmd_data_tools as atmd

atmd.list_programs()
atmd.list_assets()
atmd.list_locations(asset="coatts-metals")
atmd.list_parameters(asset="coatts-metals", monitoring_location="cnco")
```

!!! note "Unassigned / Mobile Datasets"
Mobile monitoring campaigns do not always belong to a single fixed `asset` or `monitoring_location`. Pass `include_unassigned=True` to `list_assets()` or `list_locations()` if you want to see unassigned partitions in the catalog.

## Searching with Filters

Use `atmd.search(...)` to return a `DataFrame` of matching partitions. Every filter argument below works consistently across `search()`, `plan()`, `preview()`, `query()`, and `export()`:

| Argument              | Type                                      | Description                                                                         |
| --------------------- | ----------------------------------------- | ----------------------------------------------------------------------------------- |
| `program`             | `str \| Sequence[str]`                    | One or more program codes (e.g., `"SAT"`, `"MAT"`).                                 |
| `asset`               | `str \| Sequence[str]`                    | One or more asset names (e.g., `"coatts-metals"`, `"cat"`).                         |
| `monitoring_location` | `str \| Sequence[str]`                    | One or more monitoring site codes (e.g., `"chco"`, `"cnco"`).                       |
| `dataset_id`          | `str \| Sequence[str]`                    | One or more dataset IDs.                                                            |
| `parameter_codes`     | `str \| int \| Sequence[str \| int]`      | One or more 5-digit AQDx parameter codes (e.g., `"43201"` or `["45201", "45202"]`). |
| `start_date`          | `str \| date \| datetime \| pd.Timestamp` | Inclusive lower date/datetime bound (UTC if timezone-naive).                        |
| `end_date`            | `str \| date \| datetime \| pd.Timestamp` | Inclusive upper date/datetime bound (UTC if timezone-naive).                        |
| `bbox`                | `tuple[float, float, float, float]`       | Spatial bounding box `(min_lon, min_lat, max_lon, max_lat)` in WGS84 / EPSG:4326.   |

## Date Filtering Shorthand

Both `start_date` and `end_date` are **inclusive**. Timezone-naive strings and dates are interpreted as UTC, and partial dates passed as `end_date` automatically expand to the end of that period:

| Format                | Example                  | `start_date` resolves to  | `end_date` resolves to           |
| --------------------- | ------------------------ | ------------------------- | -------------------------------- |
| `YYYY`                | `"2025"`                 | `2025-01-01 00:00:00 UTC` | `2025-12-31 23:59:59.999999 UTC` |
| `YYYY-MM`             | `"2025-06"`              | `2025-06-01 00:00:00 UTC` | `2025-06-30 23:59:59.999999 UTC` |
| `YYYY-MM-DD`          | `"2025-06-15"`           | `2025-06-15 00:00:00 UTC` | `2025-06-15 23:59:59.999999 UTC` |
| ISO-8601 / `datetime` | `"2025-06-15T12:00:00Z"` | Exact timestamp           | Exact timestamp                  |

## Spatial Bounding Box (`bbox`)

To search or query by geographic area—especially useful for mobile (`MAT`) datasets—pass `(min_lon, min_lat, max_lon, max_lat)` in decimal degrees (WGS84 / EPSG:4326):

```python
matches = atmd.search(
    bbox=(-105.00, 39.80, -104.90, 39.90),
    start_date="2025-06",
    end_date="2025-06",
)
```

## Refreshing the Cached Catalog

The catalog is cached locally for 1 hour so repeated discovery calls are instant. Pass `refresh=True` to any `list_*()`, `search()`, or `plan()` call to fetch the latest catalog immediately.
