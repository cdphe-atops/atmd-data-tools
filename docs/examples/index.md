# Examples

End-to-end analysis walkthroughs using `atmd-data-tools` and `pandas`.

## Time-Series Plot with Quality Control Filtering

```python
import atmd_data_tools as atmd

# 1. Pull data with core columns plus validity_code
df = atmd.query(
    asset="coatts-metals",
    monitoring_location="cnco",
    start_date="2025-01",
    end_date="2025-06",
    columns=[*atmd.CORE_COLUMNS, "validity_code"],
)

# 2. Exclude QA/QC (8) and invalid/missing (9) records
valid = df[df["validity_code"].isin([1, 3])].copy()

# 3. Inspect available parameter codes and plot one pollutant
print(valid["parameter_code"].value_counts())

param = valid["parameter_code"].iloc[0]
series = (
    valid[valid["parameter_code"] == param]
    .sort_values("sample_datetime")
    .set_index("sample_datetime")["parameter_value"]
)
series.plot(title=f"Parameter {param} at cnco", ylabel="Concentration")
```

_(Additional Jupyter notebook walkthroughs—including spatial bounding-box queries and multi-site comparisons—will be added here.)_
