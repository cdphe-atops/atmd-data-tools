# Advanced Configuration & Caching

Most users only need `atmd.configure()` (or environment variables) and the top-level functions (`atmd.search()`, `atmd.query()`, etc.). This page covers explicit client management, credential resolution, container configuration, local caching, and lazy DuckDB relations.

## Using `ATMDClient` Directly

Top-level functions use a lazily created default `ATMDClient`. Instantiate `ATMDClient` directly when you want explicit connection lifecycle control, custom size guardrails, a non-default timezone, or a non-default storage backend:

```python
import atmd_data_tools as atmd

with atmd.ATMDClient(
    default_timezone="America/Denver",  # override with e.g. "UTC" or "Etc/GMT+7"
    default_max_mb=1000.0,
    default_max_mb_warning=500.0,
    enable_disk_cache=True,
) as client:
    df = client.query(asset="coatts-metals", start_date="2025", columns="core")
```

Timezone precedence follows: per-call `timezone=` → `plan.timezone` (when a `QueryPlan` is passed) → `ATMDClient(default_timezone=...)` → `ATMD_TIMEZONE` → `"America/Denver"`.

## Lazy SQL & Aggregations (`query_relation`)

For large slices where you want to aggregate or filter further before loading into pandas, `ATMDClient.query_relation()` returns a lazy `duckdb.DuckDBPyRelation`:

```python
with atmd.ATMDClient() as client:
    rel = client.query_relation(
        asset="coatts-metals",
        start_date="2025",
        columns=["monitoring_location", "parameter_code", "parameter_value", "validity_code"],
    )
    summary = (
        rel.filter("validity_code = 1")
        .aggregate(
            "monitoring_location, parameter_code, AVG(parameter_value) AS mean_val, COUNT(*) AS n"
        )
        .df()
    )
```

## Credential Resolution Order

This resolution chain applies automatically to **all top-level functions** (`atmd.search()`, `atmd.plan()`, `atmd.preview()`, `atmd.query()`, `atmd.export()`, and `atmd.list_*()`) as well as explicit `ATMDClient` instances. When connecting to S3, credentials are resolved in the following order:

1. Explicit keyword arguments (`access_key`, `secret_key`, `session_token`, `region`)
2. Explicit AWS CLI `profile` passed to `ATMDClient(profile=...)`
3. `ATMD_*` environment variables (`ATMD_ACCESS_KEY_ID`, `ATMD_SECRET_ACCESS_KEY`, `ATMD_SESSION_TOKEN`, `ATMD_REGION`)
4. Saved `credentials.toml` (created by `atmd.configure()`, written with `0600` permissions on POSIX systems)
5. Standard AWS environment variables (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`, `AWS_REGION` / `AWS_DEFAULT_REGION`)
6. Standard AWS shared credentials/config profile (`AWS_PROFILE` or `default`, including SSO and dynamic profiles via the AWS CLI)
7. Anonymous fallback (for public HTTPS or local backends)

<!-- prettier-ignore-start -->
!!! note "Runtime Environment Changes & `.env` Loaders"
    Top-level functions cache the default `ATMDClient` (and its resolved credentials) on the first `atmd.*` call. If you load environment variables inside Python (such as with `dotenv.load_dotenv()`), do so before calling any `atmd.*` function. If environment variables change mid-process, call `atmd.reset_default_client()` so the next call re-resolves credentials.
<!-- prettier-ignore-end -->

## Storage, Cache & Timezone Environment Variables

| Variable             | Description                                                                                | Default                 |
| -------------------- | ------------------------------------------------------------------------------------------ | ----------------------- |
| `ATMD_BUCKET`        | Override the default S3 bucket name.                                                       | Published CDPHE bucket  |
| `ATMD_REGION`        | Override the default AWS region.                                                           | `us-east-1`             |
| `ATMD_TIMEZONE`      | Default IANA timezone for `sample_datetime`, manifest date bounds, and naive date filters. | `America/Denver`        |
| `ATMD_CACHE_DIR`     | Override the base cache directory for the manifest, spill files, and block cache.          | Platform user cache dir |
| `ATMD_DISK_CACHE`    | Enable persistent `cache_httpfs` block caching (`1`, `true`, `yes`, `on`).                 | Disabled (`false`)      |
| `ATMD_MAX_TEMP_SIZE` | Cap DuckDB remote-cache spill directory size.                                              | `2GB`                   |

## Docker & Container Tips

When running `atmd-data-tools` inside a container, pass credentials via environment variables (`ATMD_ACCESS_KEY_ID` / `ATMD_SECRET_ACCESS_KEY` or `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`) and skip `atmd.configure()` so secrets are never written to disk.

Two optional settings improve cold-start reliability and performance in containers:

- **Pre-install DuckDB's `httpfs` extension at build time** so containers do not need to download the extension on startup:

  ```dockerfile
  RUN python -c "import duckdb; duckdb.sql('INSTALL httpfs;')"
  ```

- **Point `ATMD_CACHE_DIR` to a writable temp directory** (for example, `ENV ATMD_CACHE_DIR=/tmp/atmd`) if your container runs as a non-root UID without a writable `$HOME`. This keeps the 1-hour manifest cache and DuckDB's spill directory active (both degrade gracefully if unwritable).
