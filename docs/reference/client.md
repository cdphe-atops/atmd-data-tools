# Client & QueryPlan

<!-- prettier-ignore-start -->
!!! note "Do I need `ATMDClient`?"
    Most users only need the [Top-Level Functions](functions.md) (`atmd.search()`, `atmd.plan()`, `atmd.query()`, `atmd.export()`).

    - **`QueryPlan`** is returned whenever you call [`atmd.plan()`](functions.md#atmd_data_tools.plan) so you can inspect `plan.estimated_rows` and `plan.estimated_mb` before downloading data.
    - **`ATMDClient`** is optional and intended for advanced workflows such as custom download size limits, persistent local disk caching across sessions, or summarizing large datasets before loading into `pandas`. See [Advanced Configuration & Caching](../user-guide/advanced.md).
<!-- prettier-ignore-end -->

::: atmd_data_tools.models.QueryPlan
    options:
      filters:
        - "!^_"
        - "!^file_urls$"
        - "!^preview_file_url$"
        - "!^is_filtered$"

::: atmd_data_tools.client.ATMDClient
    options:
      filters:
        - "!^_"
