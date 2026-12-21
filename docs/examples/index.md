# Examples

End-to-end analysis walkthroughs using `atmd-data-tools` and `pandas`.

## Time-Series Plot with Quality Control Checks

<!-- prettier-ignore-start -->
!!! note "Plotting Dependency"
    This example uses `pandas`'s default plotting backend, which requires `matplotlib` (`pip install matplotlib` or `pixi add matplotlib`).
<!-- prettier-ignore-end -->

```python
import atmd_data_tools as atmd

# 1. Pull core columns plus quality-control metadata
df = atmd.query(
    asset="coatts-metals",
    monitoring_location="cnco",
    start_date="2025-11",
    end_date="2025-12",
    columns=[*atmd.CORE_COLUMNS, "validity_code", "qualifier_codes"],
)

# 2. Sanity-check quality flags and confirm only valid ambient records are included
print(df["validity_code"].value_counts(dropna=False))
print(df["qualifier_codes"].value_counts(dropna=False))
valid = df[df["validity_code"] == 1].copy()

# 3. Inspect available parameter codes and plot one pollutant
print(valid["parameter_code"].value_counts())

param = "85102"
series = (
    valid[valid["parameter_code"] == param]
    .sort_values("sample_datetime")
    .set_index("sample_datetime")["parameter_value"]
)
series.plot(
    title=f"Antimony - Cañon  City, Colorado (COATTS)", ylabel="Nanograms/cubic meter", xlabel=''
)
```

![Time-series plot of parameter 85102 at cnco](../assets/images/coatts-metals-cnco-timeseries.png)

_(Additional Jupyter notebook walkthroughs—including spatial bounding-box queries and multi-site comparisons—will be added here.)_
