# Configuration & Caching

## Credentials & `atmd.configure()`

`atmd.configure()` saves credentials to `~/.config/atmd/credentials.toml` (with `0600` permissions on POSIX systems) and verifies read access to the manifest. Pass `refresh=True` to re-enter credentials.

Credential resolution follows this order:

1. Explicit keyword arguments (`access_key`, `secret_key`, `session_token`, `region`)
2. Explicit AWS CLI `profile`
3. `ATMD_*` environment variables (`ATMD_ACCESS_KEY_ID`, `ATMD_SECRET_ACCESS_KEY`, `ATMD_SESSION_TOKEN`, `ATMD_REGION`)
4. Saved `credentials.toml`
5. Standard AWS environment variables (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`, `AWS_REGION` / `AWS_DEFAULT_REGION`)
6. Standard AWS shared credentials/config profile (`AWS_PROFILE` or `default`, including SSO/dynamic profiles via AWS CLI)
7. Anonymous fallback (for public HTTP/HTTPS or local backends)

## Storage & Cache Settings

- `ATMD_BUCKET` / `ATMD_REGION`: Override the default S3 bucket or region.
- `ATMD_CACHE_DIR`: Override the base cache directory (defaults to the platform user cache directory).
- `ATMD_DISK_CACHE`: Enable persistent `cache_httpfs` block caching (`1`, `true`, `yes`, `on`) or pass `enable_disk_cache=...` to `ATMDClient`.
- `ATMD_MAX_TEMP_SIZE`: Cap DuckDB spill directory size (defaults to `2GB`).
