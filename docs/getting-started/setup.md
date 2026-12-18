# Setup & Credentials

Before querying the ATMD data lake, run `atmd.configure()` once in Python to save and verify your access credentials:

```python
import atmd_data_tools as atmd

atmd.configure()
```

You will be prompted for your ATMD Access Key ID and Secret Access Key. `atmd.configure()` verifies that your keys can read the catalog, then saves them securely to your user configuration directory (e.g., `~/.config/atmd/credentials.toml` on Linux/macOS).

## Updating or Rotating Credentials

If you run `atmd.configure()` again later, it verifies and reuses your saved credentials without prompting. To enter new keys, pass `refresh=True`:

```python
atmd.configure(refresh=True)
```

<!-- prettier-ignore-start -->
!!! tip "Automated Scripts & Cloud Environments"
    If you are running in CI, Docker, or a shared server where interactive prompts aren't practical, you can configure credentials via environment variables instead. See [Advanced Configuration & Caching](../user-guide/advanced.md).
<!-- prettier-ignore-end -->
