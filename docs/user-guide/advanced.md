# Advanced Configuration & Caching

Most users only need `atmd.configure()` and the top-level functions (`atmd.search()`, `atmd.query()`, etc.). This page covers explicit client management, environment variables, AWS credential chains, local caching, and lazy DuckDB relations.

## Using `ATMDClient` Directly

Top-level functions use a lazily created default `ATMDClient`. Instantiate `ATMDClient` directly when you want explicit connection lifecycle control, custom size guardrails, or a non-default storage backend:

```python
import atmd_data_tools as atmd

with atmd.ATMDClient(
    default_max_mb=1000.0,
    default_max_mb_warning=500.0,
    enable_disk_cache=True,
) as client:
    df = client.query(asset="coatts-metals", start_date="2025", columns="core")
```

## Lazy SQL & Aggregations (`query_relation`)

For large slices where you want to aggregate or filter further before loading into pandas, `ATMDClient.query_relation()` returns a lazy `duckdb.DuckDBPyRelation`:

```python
with atmd.ATMDClient() as client:
    rel = client.query_relation(
        asset="coatts-metals",
        start_date="2025",
        columns=["monitoring_location", "parameter_code", "parameter_value", "validity_code"],
    )
    summary = rel.filter("validity_code = 1").aggregate(
        "monitoring_location, parameter_code, AVG(parameter_value) AS mean_val, COUNT(*) AS n"
    ).df()
```

## Credential Resolution Order

When connecting to S3, credentials are resolved in the following order:

1. Explicit keyword arguments (`access_key`, `secret_key`, `session_token`, `region`)
2. Explicit AWS CLI `profile` passed to `ATMDClient(profile=...)`
3. `ATMD_*` environment variables (`ATMD_ACCESS_KEY_ID`, `ATMD_SECRET_ACCESS_KEY`, `ATMD_SESSION_TOKEN`, `ATMD_REGION`)
4. Saved `credentials.toml` (created by `atmd.configure()`, written with `0600` permissions on POSIX systems)
5. Standard AWS environment variables (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`, `AWS_REGION` / `AWS_DEFAULT_REGION`)
6. Standard AWS shared credentials/config profile (`AWS_PROFILE` or `default`, including SSO and dynamic profiles via the AWS CLI)
7. Anonymous fallback (for public HTTPS or local backends)

## Storage & Cache Environment Variables

| Variable             | Description                                                                       | Default                 |
| -------------------- | --------------------------------------------------------------------------------- | ----------------------- |
| `ATMD_BUCKET`        | Override the default S3 bucket name.                                              | Published CDPHE bucket  |
| `ATMD_REGION`        | Override the default AWS region.                                                  | `us-east-1`             |
| `ATMD_CACHE_DIR`     | Override the base cache directory for the manifest, spill files, and block cache. | Platform user cache dir |
| `ATMD_DISK_CACHE`    | Enable persistent `cache_httpfs` block caching (`1`, `true`, `yes`, `on`).        | Disabled (`false`)      |
| `ATMD_MAX_TEMP_SIZE` | Cap DuckDB remote-cache spill directory size.                                     | `2GB`                   |
