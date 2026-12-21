# Setup & Credentials

`atmd-data-tools` supports two ways to provide your ATMD access credentials:

- **Interactive setup (`atmd.configure()`)** — best for local analysis and notebooks.
- **Environment variables** — best for Docker, CI/CD, and automated scripts (no `atmd.configure()` or `ATMDClient` needed).

## Interactive Setup (Recommended for Local Use)

Run `atmd.configure()` once in Python to save and verify your access credentials:

```python
import atmd_data_tools as atmd

atmd.configure()
```

You will be prompted for your ATMD Access Key ID and Secret Access Key. `atmd.configure()` verifies that your keys can read the catalog, then saves them securely to your user configuration directory (e.g., `~/.config/atmd/credentials.toml` on Linux/macOS with `0600` permissions).

### Updating or Rotating Credentials

If you run `atmd.configure()` again later, it verifies and reuses your saved credentials without prompting. To enter new keys, pass `refresh=True`:

```python
atmd.configure(refresh=True)
```

## Environment Variables (Docker, CI & Scripts)

All top-level functions (`atmd.search()`, `atmd.plan()`, `atmd.preview()`, `atmd.query()`, `atmd.export()`, and `atmd.list_*()`) automatically read credentials from environment variables. You can skip `atmd.configure()` and call them directly.

<!-- prettier-ignore-start -->
=== "Shell / .env"

    ```bash
    export ATMD_ACCESS_KEY_ID="your-access-key-id"
    export ATMD_SECRET_ACCESS_KEY="your-secret-access-key"
    ```

=== "Docker"

    ```bash
    docker run --rm \
      -e ATMD_ACCESS_KEY_ID="your-access-key-id" \
      -e ATMD_SECRET_ACCESS_KEY="your-secret-access-key" \
      your-image python your_script.py
    ```
<!-- prettier-ignore-end -->

Then query data directly in Python:

```python
import atmd_data_tools as atmd

# Credentials are resolved automatically from environment variables
df = atmd.query(
    asset="coatts-metals",
    monitoring_location="cnco",
    start_date="2025",
    columns="core",
)
```

Standard AWS environment variables (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, and optional `AWS_SESSION_TOKEN`) are also supported. Prefer `ATMD_*` variables when moving between local development and Docker, because `ATMD_*` takes precedence over any saved `credentials.toml` on your machine while `AWS_*` does not.

<!-- prettier-ignore-start -->
!!! note "Loading `.env` Files at Runtime"
    Top-level functions cache resolved credentials after the first `atmd.*` call. If you load environment variables inside Python (for example, with `dotenv.load_dotenv()`), call it before your first `atmd.*` call.
<!-- prettier-ignore-end -->

For the full credential precedence order (including AWS CLI and SSO profiles), explicit `ATMDClient` options, and container cache environment variables (`ATMD_CACHE_DIR`, `ATMD_DISK_CACHE`), see [Advanced Configuration & Caching](../user-guide/advanced.md).
