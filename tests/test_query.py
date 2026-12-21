"""End-to-end offline tests for QueryEngine and ATMDClient using local Parquet fixtures."""

from __future__ import annotations

import dataclasses
import json
import warnings
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from atmd_data_tools import ALL_COLUMNS, CORE_COLUMNS, DEFAULT_TIMEZONE, ATMDClient
from atmd_data_tools.exceptions import ATMDQueryError, ATMDQueryLimitError
from atmd_data_tools.models import HIVE_DEFAULT_PARTITION, MANIFEST_COLUMNS, PUBLIC_COLUMNS


def _make_public_df(rows: list[dict[str, object]]) -> pd.DataFrame:
    """Build a DataFrame conforming to Redshift UNLOAD AQDx v3 Parquet output.

    Redshift UNLOAD writes TIMESTAMPTZ columns as timezone-naive UTC microseconds
    (``datetime64[us]``).
    """
    records: list[dict[str, object]] = []
    for row in rows:
        base: dict[str, object] = {
            "sample_datetime": pd.Timestamp("2025-06-15T12:00:00"),
            "parameter_code": "43201",
            "parameter_value": 1.5,
            "unit_code": "007",
            "method_code": "100",
            "sample_duration": "1",
            "aggregation_code": "AVG",
            "latitude": 39.53449,
            "longitude": -105.07036,
            "elevation": 1650.0,
            "data_steward_name": "CDPHE",
            "device_id": "dev-1",
            "measurement_technology_code": "GC",
            "instrument_classification": "fixed",
            "dataset_id": "ds-1",
            "validity_code": "V",
            "calibration_code": "OK",
            "review_level_code": "L2",
            "detection_limit": 0.05,
            "qualifier_codes": "",
        }
        base.update(row)
        records.append(base)
    df = pd.DataFrame(records, columns=list(PUBLIC_COLUMNS))
    df["sample_datetime"] = pd.to_datetime(df["sample_datetime"]).dt.as_unit("us")
    return df


@pytest.fixture
def local_lake(tmp_path: Path) -> Path:
    """Create a realistic local AQDx v3 lake with 2 Hive partitions + aqdx3_manifest.csv."""
    p1_prefix = "aqdx3/asset=Methane/monitoring_location=CHCO/year=2025/month=06/dataset_id=ds-1/"
    p1_dir = tmp_path / p1_prefix
    p1_dir.mkdir(parents=True)
    df1 = _make_public_df(
        [
            {
                # 2025-06-05 10:00:00 UTC -> 2025-06-05 04:00:00-06:00 (MDT)
                "sample_datetime": pd.Timestamp("2025-06-05T10:00:00"),
                "parameter_code": "43201",
                "parameter_value": 2.1,
                "latitude": 39.53449,
                "longitude": -105.07036,
                "dataset_id": "ds-1",
            },
            {
                # 2025-06-20 14:00:00 UTC -> 2025-06-20 08:00:00-06:00 (MDT)
                "sample_datetime": pd.Timestamp("2025-06-20T14:00:00"),
                "parameter_code": "45201",
                "parameter_value": 0.8,
                "latitude": 39.53449,
                "longitude": -105.07036,
                "dataset_id": "ds-1",
            },
        ]
    )
    p1_file = p1_dir / "000.parquet"
    pq.write_table(pa.Table.from_pandas(df1, preserve_index=False), p1_file)

    p2_prefix = (
        f"aqdx3/asset={HIVE_DEFAULT_PARTITION}/"
        f"monitoring_location={HIVE_DEFAULT_PARTITION}/"
        "year=2025/month=09/dataset_id=ds-2/"
    )
    p2_dir = tmp_path / p2_prefix
    p2_dir.mkdir(parents=True)
    df2 = _make_public_df(
        [
            {
                # 2025-09-10 08:00:00 UTC -> 2025-09-10 02:00:00-06:00 (MDT)
                "sample_datetime": pd.Timestamp("2025-09-10T08:00:00"),
                "parameter_code": "45201",
                "parameter_value": 4.2,
                "latitude": 39.85,
                "longitude": -104.95,
                "dataset_id": "ds-2",
            },
            {
                # 2025-09-12 18:00:00 UTC -> 2025-09-12 12:00:00-06:00 (MDT)
                "sample_datetime": pd.Timestamp("2025-09-12T18:00:00"),
                "parameter_code": "42101",
                "parameter_value": 1.1,
                "latitude": 40.05,
                "longitude": -104.85,
                "dataset_id": "ds-2",
            },
        ]
    )
    p2_file = p2_dir / "000.parquet"
    pq.write_table(pa.Table.from_pandas(df2, preserve_index=False), p2_file)

    manifest_rows = [
        {
            "program": "SAT",
            "asset": "Methane",
            "monitoring_location": "CHCO",
            "year": 2025,
            "month": 6,
            "min_sample_datetime": "2025-06-05T10:00:00+00:00",
            "max_sample_datetime": "2025-06-20T14:00:00+00:00",
            "parameter_codes": "43201|45201",
            "min_latitude": 39.53449,
            "max_latitude": 39.53449,
            "min_longitude": -105.07036,
            "max_longitude": -105.07036,
            "record_count": 2,
            "file_count": 1,
            "total_size_bytes": p1_file.stat().st_size,
            "path_prefix": p1_prefix,
            "file_names": "000.parquet",
            "last_updated_utc": "2025-06-21T00:00:00+00:00",
            "dataset_id": "ds-1",
        },
        {
            "program": "MAT",
            "asset": HIVE_DEFAULT_PARTITION,
            "monitoring_location": HIVE_DEFAULT_PARTITION,
            "year": 2025,
            "month": 9,
            "min_sample_datetime": "2025-09-10T08:00:00+00:00",
            "max_sample_datetime": "2025-09-12T18:00:00+00:00",
            "parameter_codes": "42101|45201",
            "min_latitude": 39.85,
            "max_latitude": 40.05,
            "min_longitude": -104.95,
            "max_longitude": -104.85,
            "record_count": 2,
            "file_count": 1,
            "total_size_bytes": p2_file.stat().st_size,
            "path_prefix": p2_prefix,
            "file_names": "000.parquet",
            "last_updated_utc": "2025-09-13T00:00:00+00:00",
            "dataset_id": "ds-2",
        },
    ]
    pd.DataFrame(manifest_rows, columns=list(MANIFEST_COLUMNS)).to_csv(
        tmp_path / "aqdx3_manifest.csv", index=False
    )
    return tmp_path


def test_plan_and_query_pandas_and_arrow(local_lake: Path) -> None:
    with ATMDClient(local_root=local_lake) as client:
        plan = client.plan(parameter_codes="45201")
        assert plan.partition_count == 2
        assert plan.file_count == 2
        assert plan.estimated_rows == 4
        assert plan.estimated_bytes > 0
        assert plan.is_filtered
        assert plan.timezone == DEFAULT_TIMEZONE

        df = client.query(
            parameter_codes="45201",
            columns=["asset", "monitoring_location", "parameter_code", "parameter_value"],
        )
        assert len(df) == 2
        assert set(df["parameter_code"]) == {"45201"}
        # __HIVE_DEFAULT_PARTITION__ should be normalized to None/NaN
        assert df["asset"].isna().sum() == 1
        assert df["monitoring_location"].isna().sum() == 1

        table = client.query(
            asset="Methane",
            columns=["sample_datetime", "parameter_code", "parameter_value"],
            as_type="arrow",
        )
        assert isinstance(table, pa.Table)
        assert table.num_rows == 2
        assert table.schema.field("sample_datetime").type == pa.timestamp("us", tz="Etc/GMT+7")


def test_column_presets_and_composition(local_lake: Path, tmp_path: Path) -> None:
    with ATMDClient(local_root=local_lake) as client:
        # Default (columns=None) and columns="all" both return all 22 columns
        df_default = client.query(asset="Methane")
        assert list(df_default.columns) == list(ALL_COLUMNS)

        df_all = client.query(asset="Methane", columns="all")
        assert list(df_all.columns) == list(ALL_COLUMNS)

        # preview() defaults to all 22 columns for schema discovery
        preview_default = client.preview(asset="Methane")
        assert list(preview_default.columns) == list(ALL_COLUMNS)

        # columns="core" projects the 9 core columns across all execution paths
        df_core = client.query(parameter_codes="45201", columns="core")
        assert list(df_core.columns) == list(CORE_COLUMNS)
        assert len(df_core) == 2
        # Hive sentinel normalization still applies under columns="core"
        assert df_core["asset"].isna().sum() == 1
        assert df_core["monitoring_location"].isna().sum() == 1

        table_core = client.query(asset="Methane", columns="core", as_type="arrow")
        assert isinstance(table_core, pa.Table)
        assert table_core.column_names == list(CORE_COLUMNS)

        rel_core = client.query_relation(asset="Methane", columns="core")
        assert rel_core.columns == list(CORE_COLUMNS)

        preview_core = client.preview(asset="Methane", columns="core")
        assert list(preview_core.columns) == list(CORE_COLUMNS)

        out_pq = client.export(
            tmp_path / "core.parquet",
            asset="Methane",
            columns="core",
        )
        assert list(pd.read_parquet(out_pq).columns) == list(CORE_COLUMNS)

        # Unpacking CORE_COLUMNS to add extra columns (and deduplicating overlaps)
        df_extended = client.query(
            asset="Methane",
            columns=[*CORE_COLUMNS, "validity_code", "asset"],
        )
        assert list(df_extended.columns) == [*CORE_COLUMNS, "validity_code"]


def test_query_row_level_date_and_bbox_pushdown(local_lake: Path) -> None:
    with ATMDClient(local_root=local_lake) as client:
        # Within ds-1, only the June 20 row falls after June 10
        df = client.query(start_date="2025-06-10", end_date="2025-06-30")
        assert len(df) == 1
        assert df.iloc[0]["parameter_code"] == "45201"

        # Within mobile ds-2, bbox narrows down to only the 39.85 / -104.95 point
        spatial = client.query(bbox=(-105.00, 39.80, -104.90, 39.90))
        assert len(spatial) == 1
        assert spatial.iloc[0]["parameter_code"] == "45201"


def test_query_empty_match_returns_empty_frame(local_lake: Path) -> None:
    denver_dtype = pd.DatetimeTZDtype(unit="us", tz="Etc/GMT+7")
    with ATMDClient(local_root=local_lake) as client:
        df = client.query(asset="DoesNotExist", columns=["sample_datetime", "parameter_code"])
        assert df.empty
        assert list(df.columns) == ["sample_datetime", "parameter_code"]
        assert df["sample_datetime"].dtype == denver_dtype

        df_core = client.query(asset="DoesNotExist", columns="core")
        assert df_core.empty
        assert list(df_core.columns) == list(CORE_COLUMNS)
        assert df_core["sample_datetime"].dtype == denver_dtype

        table = client.query(asset="DoesNotExist", as_type="arrow")
        assert isinstance(table, pa.Table)
        assert table.num_rows == 0
        assert table.schema.field("sample_datetime").type == pa.timestamp("us", tz="Etc/GMT+7")


def test_query_size_warning_guardrail(local_lake: Path) -> None:
    with (
        ATMDClient(local_root=local_lake) as client,
        pytest.warns(UserWarning, match="max_mb_warning") as record,
    ):
        client.query(asset="Methane", max_mb_warning=0.0)

    msg = str(record[0].message)
    assert "full-file" in msg
    assert "columns='core'" in msg
    assert "columns=[...]" in msg


def test_query_relation_lazy_execution(local_lake: Path) -> None:
    with ATMDClient(local_root=local_lake) as client:
        rel = client.query_relation(parameter_codes="45201")
        agg = rel.aggregate("COUNT(*) AS n, MAX(parameter_value) AS max_val").df()
        assert agg.iloc[0]["n"] == 2
        assert agg.iloc[0]["max_val"] == pytest.approx(4.2)

        rel_df = client.query_relation(asset="Methane", columns="core").df()
        assert rel_df["sample_datetime"].dtype == pd.DatetimeTZDtype(unit="us", tz="Etc/GMT+7")


def test_export_parquet_and_csv(local_lake: Path, tmp_path: Path) -> None:
    with ATMDClient(local_root=local_lake) as client:
        out_parquet = client.export(
            tmp_path / "exports" / "benzene.parquet",
            parameter_codes="45201",
            columns=["asset", "sample_datetime", "parameter_code", "parameter_value"],
        )
        assert out_parquet.is_file()
        exported_pq = pd.read_parquet(out_parquet)
        assert len(exported_pq) == 2
        assert exported_pq["sample_datetime"].dtype == pd.DatetimeTZDtype(unit="us", tz="Etc/GMT+7")

        out_csv = client.export(
            tmp_path / "exports" / "methane.csv",
            asset="Methane",
            columns=["sample_datetime", "parameter_code", "parameter_value"],
        )
        assert out_csv.is_file()
        csv_text = out_csv.read_text(encoding="utf-8")
        assert "-07:00" in csv_text
        exported_csv = pd.read_csv(out_csv)
        assert len(exported_csv) == 2

        with pytest.raises(ATMDQueryError, match="nothing to export"):
            client.export(tmp_path / "empty.parquet", asset="DoesNotExist")

        with pytest.raises(ValueError, match="Unsupported export extension"):
            client.export(tmp_path / "bad.xlsx", asset="Methane")


def test_invalid_column_raises_value_error(local_lake: Path) -> None:
    with ATMDClient(local_root=local_lake) as client:
        with pytest.raises(ValueError, match="Unknown column"):
            client.query(asset="Methane", columns=["not_a_real_column"])

        with pytest.raises(ValueError, match="Unknown column preset"):
            client.query(asset="Methane", columns="invalid")  # type: ignore[arg-type]

        # A bare valid column name string must be rejected rather than iterated char-by-char
        with pytest.raises(ValueError, match="Unknown column preset"):
            client.query(asset="Methane", columns="parameter_value")  # type: ignore[arg-type]

        with pytest.raises(ValueError, match="at least one column name"):
            client.query(asset="Methane", columns=[])


def test_execute_from_plan_preserves_row_level_filters(local_lake: Path, tmp_path: Path) -> None:
    with ATMDClient(local_root=local_lake) as client:
        # Date pushdown: partition has 2 rows, but only June 20 falls in range
        date_plan = client.plan(start_date="2025-06-10", end_date="2025-06-30")
        assert date_plan.estimated_rows == 2
        df_date = client.query(plan=date_plan)
        assert len(df_date) == 1
        assert df_date.iloc[0]["parameter_code"] == "45201"

        # Spatial bbox pushdown
        bbox_plan = client.plan(bbox=(-105.00, 39.80, -104.90, 39.90))
        df_bbox = client.query(plan=bbox_plan)
        assert len(df_bbox) == 1
        assert df_bbox.iloc[0]["parameter_code"] == "45201"

        # Parameter pushdown across query (Arrow), query_relation, and export
        param_plan = client.plan(parameter_codes=45201)
        table = client.query(
            plan=param_plan,
            columns=["parameter_code", "parameter_value"],
            as_type="arrow",
        )
        assert isinstance(table, pa.Table)
        assert table.num_rows == 2

        rel = client.query_relation(plan=param_plan)
        assert len(rel.df()) == 2

        out_path = client.export(
            tmp_path / "from_plan.parquet",
            plan=param_plan,
            columns=["parameter_code", "parameter_value"],
        )
        assert len(pd.read_parquet(out_path)) == 2


def test_empty_plan_execution(local_lake: Path, tmp_path: Path) -> None:
    with ATMDClient(local_root=local_lake) as client:
        empty_plan = client.plan(asset="DoesNotExist")
        assert empty_plan.file_count == 0
        assert empty_plan.is_filtered

        df = client.query(plan=empty_plan, columns=["sample_datetime", "parameter_code"])
        assert df.empty
        assert list(df.columns) == ["sample_datetime", "parameter_code"]
        assert df["sample_datetime"].dtype == pd.DatetimeTZDtype(unit="us", tz="Etc/GMT+7")

        table = client.query(plan=empty_plan, as_type="arrow")
        assert isinstance(table, pa.Table)
        assert table.num_rows == 0

        with pytest.raises(ATMDQueryError, match="nothing to export"):
            client.export(tmp_path / "empty.parquet", plan=empty_plan)


def test_plan_validation_and_size_warning(local_lake: Path, tmp_path: Path) -> None:
    with ATMDClient(local_root=local_lake) as client:
        plan = client.plan(asset="Methane")

        with pytest.raises(ValueError, match="Cannot combine `plan` with filter"):
            client.query(plan=plan, asset="Methane")

        with pytest.raises(ValueError, match="Cannot combine `plan` with filter"):
            client.export(tmp_path / "bad.parquet", plan=plan, start_date="2025-06-01")

        with pytest.raises(TypeError, match="must be a QueryPlan"):
            client.query(plan="not-a-plan")  # type: ignore[arg-type]

        with pytest.warns(UserWarning, match="max_mb_warning"):
            client.query(plan=plan, max_mb_warning=0.0)


def test_query_plan_is_json_serializable(local_lake: Path) -> None:
    with ATMDClient(local_root=local_lake) as client:
        plan = client.plan(
            parameter_codes=45201,
            start_date=date(2025, 6, 1),
            end_date=pd.Timestamp("2025-06-30"),
            bbox=(-105.10, 39.50, -104.90, 40.00),
        )
        assert plan.parameter_codes == ("45201",)
        assert isinstance(plan.start_date, str)
        assert isinstance(plan.end_date, str)
        assert plan.timezone == "Etc/GMT+7"
        assert plan.is_filtered is True
        serialized = json.dumps(dataclasses.asdict(plan))
        assert "45201" in serialized


def test_unfiltered_queries_are_blocked(local_lake: Path, tmp_path: Path) -> None:
    with ATMDClient(local_root=local_lake) as client:
        # plan() without filters is allowed for manifest-only inspection
        unfiltered_plan = client.plan()
        assert unfiltered_plan.is_filtered is False
        assert unfiltered_plan.file_count == 2

        for fn in (
            lambda: client.query(),
            lambda: client.query(plan=unfiltered_plan),
            lambda: client.query_relation(),
            lambda: client.query_relation(plan=unfiltered_plan),
            lambda: client.export(tmp_path / "all.parquet"),
            lambda: client.export(tmp_path / "all.parquet", plan=unfiltered_plan),
        ):
            with pytest.raises(
                ATMDQueryLimitError, match="Unfiltered queries are not allowed"
            ) as exc_info:
                fn()
            assert "preview()" in str(exc_info.value)


def test_max_mb_hard_cap_and_override(local_lake: Path, tmp_path: Path) -> None:
    with ATMDClient(local_root=local_lake) as client:
        with pytest.raises(ATMDQueryLimitError, match="exceeds max_mb=0.0 MB") as exc_info:
            client.query(asset="Methane", max_mb=0.0)
        assert "preview()" in str(exc_info.value)
        assert "columns='core'" in str(exc_info.value)

        with pytest.raises(ATMDQueryLimitError, match="exceeds max_mb=0.0 MB") as exc_info:
            client.query_relation(asset="Methane", max_mb=0.0)
        assert "preview()" in str(exc_info.value)

        with pytest.raises(ATMDQueryLimitError, match="exceeds max_mb=0.0 MB") as exc_info:
            client.export(tmp_path / "blocked.parquet", asset="Methane", max_mb=0.0)
        assert "preview()" in str(exc_info.value)

        with pytest.raises(ValueError, match="must be >= 0"):
            client.query(asset="Methane", max_mb=-1.0)

        # Escape hatch disables the hard cap
        df = client.query(asset="Methane", max_mb=None, max_mb_warning=None)
        assert len(df) == 2


def test_client_default_limits_and_per_call_override(local_lake: Path) -> None:
    with pytest.raises(ValueError, match="default_max_mb"):
        ATMDClient(local_root=local_lake, default_max_mb=-5.0)

    with ATMDClient(
        local_root=local_lake,
        default_max_mb=0.0,
        default_max_mb_warning=0.0,
    ) as client:
        with pytest.raises(ATMDQueryLimitError, match="exceeds max_mb=0.0 MB"):
            client.query(asset="Methane")

        # Per-call max_mb=None overrides client default_max_mb=0.0,
        # while still respecting client default_max_mb_warning=0.0
        with pytest.warns(UserWarning, match="max_mb_warning"):
            df = client.query(asset="Methane", max_mb=None)
        assert len(df) == 2


def test_preview_unfiltered_picks_smallest_partition_and_limits_rows(tmp_path: Path) -> None:
    """preview() allows unfiltered calls, picks the smallest partition, and applies LIMIT."""
    large_prefix = "aqdx3/asset=VOCs/monitoring_location=CNCO/year=2025/month=06/dataset_id=ds-big/"
    large_dir = tmp_path / large_prefix
    large_dir.mkdir(parents=True)
    large_df = _make_public_df(
        [{"dataset_id": "ds-big", "parameter_value": float(i)} for i in range(50)]
    )
    large_file = large_dir / "000.parquet"
    pq.write_table(pa.Table.from_pandas(large_df, preserve_index=False), large_file)

    small_prefix = (
        "aqdx3/asset=Methane/monitoring_location=CHCO/year=2025/month=06/dataset_id=ds-small/"
    )
    small_dir = tmp_path / small_prefix
    small_dir.mkdir(parents=True)
    small_df = _make_public_df(
        [{"dataset_id": "ds-small", "parameter_value": float(i)} for i in range(5)]
    )
    small_file = small_dir / "000.parquet"
    pq.write_table(pa.Table.from_pandas(small_df, preserve_index=False), small_file)

    manifest_rows = [
        {
            "program": "SAT",
            "asset": "VOCs",
            "monitoring_location": "CNCO",
            "year": 2025,
            "month": 6,
            "min_sample_datetime": "2025-06-15T12:00:00+00:00",
            "max_sample_datetime": "2025-06-15T12:00:00+00:00",
            "parameter_codes": "43201",
            "min_latitude": 39.53449,
            "max_latitude": 39.53449,
            "min_longitude": -105.07036,
            "max_longitude": -105.07036,
            "record_count": 50,
            "file_count": 1,
            "total_size_bytes": large_file.stat().st_size,
            "path_prefix": large_prefix,
            "file_names": "000.parquet",
            "last_updated_utc": "2025-06-21T00:00:00+00:00",
            "dataset_id": "ds-big",
        },
        {
            "program": "SAT",
            "asset": "Methane",
            "monitoring_location": "CHCO",
            "year": 2025,
            "month": 6,
            "min_sample_datetime": "2025-06-15T12:00:00+00:00",
            "max_sample_datetime": "2025-06-15T12:00:00+00:00",
            "parameter_codes": "43201",
            "min_latitude": 39.53449,
            "max_latitude": 39.53449,
            "min_longitude": -105.07036,
            "max_longitude": -105.07036,
            "record_count": 5,
            "file_count": 1,
            "total_size_bytes": small_file.stat().st_size,
            "path_prefix": small_prefix,
            "file_names": "000.parquet",
            "last_updated_utc": "2025-06-21T00:00:00+00:00",
            "dataset_id": "ds-small",
        },
    ]
    pd.DataFrame(manifest_rows, columns=list(MANIFEST_COLUMNS)).to_csv(
        tmp_path / "aqdx3_manifest.csv", index=False
    )

    with ATMDClient(
        local_root=tmp_path,
        default_max_mb=0.0,
        default_max_mb_warning=0.0,
    ) as client:
        # Bypasses unfiltered block, max_mb cap, and max_mb_warning
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            df = client.preview(n=3)
        assert not caught
        assert len(df) == 3
        assert set(df["dataset_id"]) == {"ds-small"}
        assert df["sample_datetime"].dtype == pd.DatetimeTZDtype(unit="us", tz="Etc/GMT+7")

        # Also works when passed an unfiltered QueryPlan
        unfiltered_plan = client.plan()
        assert unfiltered_plan.preview_file_url is not None
        assert "ds-small" in unfiltered_plan.preview_file_url
        df_from_plan = client.preview(plan=unfiltered_plan, n=2)
        assert len(df_from_plan) == 2
        assert set(df_from_plan["dataset_id"]) == {"ds-small"}


def test_preview_filters_columns_arrow_and_empty(local_lake: Path) -> None:
    with ATMDClient(local_root=local_lake) as client:
        table = client.preview(
            asset="Methane",
            parameter_codes="45201",
            columns=["asset", "sample_datetime", "parameter_code", "parameter_value"],
            as_type="arrow",
        )
        assert isinstance(table, pa.Table)
        assert table.num_rows == 1
        assert table.column_names == [
            "asset",
            "sample_datetime",
            "parameter_code",
            "parameter_value",
        ]
        assert table.schema.field("sample_datetime").type == pa.timestamp("us", tz="Etc/GMT+7")

        empty_df = client.preview(
            asset="DoesNotExist", columns=["sample_datetime", "parameter_code"]
        )
        assert empty_df.empty
        assert list(empty_df.columns) == ["sample_datetime", "parameter_code"]
        assert empty_df["sample_datetime"].dtype == pd.DatetimeTZDtype(unit="us", tz="Etc/GMT+7")

        empty_table = client.preview(asset="DoesNotExist", as_type="arrow")
        assert isinstance(empty_table, pa.Table)
        assert empty_table.num_rows == 0


def test_preview_validation(local_lake: Path) -> None:
    with ATMDClient(local_root=local_lake) as client:
        for bad_n in (0, -1, 101, True):
            with pytest.raises(ValueError, match="`n` must be"):
                client.preview(n=bad_n)  # type: ignore[arg-type]

        plan = client.plan(asset="Methane")
        with pytest.raises(ValueError, match="Cannot combine `plan` with filter"):
            client.preview(plan=plan, asset="Methane")

        with pytest.raises(TypeError, match="must be a QueryPlan"):
            client.preview(plan="not-a-plan")  # type: ignore[arg-type]


def test_client_wires_cache_dir_and_spill_directory(
    monkeypatch: pytest.MonkeyPatch, local_lake: Path, tmp_path: Path
) -> None:
    env_cache = tmp_path / "env_atmd_cache"
    monkeypatch.setenv("ATMD_CACHE_DIR", str(env_cache))
    with ATMDClient(local_root=local_lake) as client:
        assert client.cache_dir == env_cache
        assert client.catalog.cache_dir == env_cache
        assert client.engine.temp_directory == env_cache / "duckdb_spill"

    explicit_cache = tmp_path / "explicit_atmd_cache"
    with ATMDClient(local_root=local_lake, cache_dir=explicit_cache) as client:
        assert client.cache_dir == explicit_cache
        assert client.catalog.cache_dir == explicit_cache
        assert client.engine.temp_directory == explicit_cache / "duckdb_spill"


def test_client_wires_cache_dirs_disk_cache_and_shared_connection(
    monkeypatch: pytest.MonkeyPatch, local_lake: Path, tmp_path: Path
) -> None:
    env_cache = tmp_path / "env_atmd_cache"
    monkeypatch.setenv("ATMD_CACHE_DIR", str(env_cache))
    monkeypatch.setenv("ATMD_DISK_CACHE", "1")
    with ATMDClient(local_root=local_lake) as client:
        assert client.cache_dir == env_cache
        assert client.enable_disk_cache is True
        assert client.catalog.cache_dir == env_cache
        assert client.catalog._connection_factory == client.engine.get_connection
        assert client.engine.enable_disk_cache is True
        assert client.engine.disk_cache_directory == env_cache / "http_blocks"
        assert client.engine.temp_directory == env_cache / "duckdb_spill"

    explicit_cache = tmp_path / "explicit_atmd_cache"
    with ATMDClient(
        local_root=local_lake,
        cache_dir=explicit_cache,
        enable_disk_cache=False,
    ) as client:
        assert client.cache_dir == explicit_cache
        assert client.enable_disk_cache is False
        assert client.catalog.cache_dir == explicit_cache
        assert client.engine.enable_disk_cache is False
        assert client.engine.disk_cache_directory == explicit_cache / "http_blocks"
        assert client.engine.temp_directory == explicit_cache / "duckdb_spill"


def test_year_and_month_omitted_by_default_and_opt_in(local_lake: Path, tmp_path: Path) -> None:
    with ATMDClient(local_root=local_lake) as client:
        # Omitted across all data-reading methods by default / columns="all"
        df_default = client.query(asset="Methane")
        assert "year" not in df_default.columns
        assert "month" not in df_default.columns
        assert {"asset", "monitoring_location"}.issubset(df_default.columns)

        arrow_default = client.query(asset="Methane", as_type="arrow")
        assert "year" not in arrow_default.column_names
        assert "month" not in arrow_default.column_names

        rel_default = client.query_relation(asset="Methane")
        assert "year" not in rel_default.columns
        assert "month" not in rel_default.columns

        preview_default = client.preview(asset="Methane")
        assert "year" not in preview_default.columns
        assert "month" not in preview_default.columns

        out_default = client.export(tmp_path / "default.parquet", asset="Methane")
        exported_cols = set(pd.read_parquet(out_default).columns)
        assert "year" not in exported_cols
        assert "month" not in exported_cols

        # Explicit opt-in still works across all data-reading methods
        opt_in_cols = ["asset", "monitoring_location", "year", "month", "parameter_value"]
        df_opt_in = client.query(asset="Methane", columns=opt_in_cols)
        assert list(df_opt_in.columns) == opt_in_cols
        assert set(df_opt_in["year"]) == {2025}
        assert set(df_opt_in["month"]) == {"06"}

        arrow_opt_in = client.query(asset="Methane", columns=opt_in_cols, as_type="arrow")
        assert arrow_opt_in.column_names == opt_in_cols

        preview_opt_in = client.preview(asset="Methane", columns=opt_in_cols)
        assert list(preview_opt_in.columns) == opt_in_cols

        rel_opt_in = client.query_relation(asset="Methane", columns=opt_in_cols)
        assert rel_opt_in.columns == opt_in_cols

        out_opt_in = client.export(
            tmp_path / "opt_in.parquet", asset="Methane", columns=opt_in_cols
        )
        assert list(pd.read_parquet(out_opt_in).columns) == opt_in_cols


def test_timezone_dst_offsets_overrides_and_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify fixed MST (Etc/GMT+7) default, DST overrides, plan propagation, and env var."""
    prefix = "aqdx3/asset=Methane/monitoring_location=CHCO/year=2025/month=06/dataset_id=ds-dst/"
    part_dir = tmp_path / prefix
    part_dir.mkdir(parents=True)

    df_src = _make_public_df(
        [
            # Summer UTC -> 05:00-07:00 in Etc/GMT+7 (MST), 06:00-06:00 in America/Denver (MDT)
            {"sample_datetime": pd.Timestamp("2025-06-15T12:00:00"), "dataset_id": "ds-dst"},
            # Winter UTC -> 05:00-07:00 in both Etc/GMT+7 and America/Denver (MST)
            {"sample_datetime": pd.Timestamp("2025-12-15T12:00:00"), "dataset_id": "ds-dst"},
        ]
    )
    pq_file = part_dir / "000.parquet"
    pq.write_table(pa.Table.from_pandas(df_src, preserve_index=False), pq_file)

    manifest = pd.DataFrame(
        [
            {
                "program": "SAT",
                "asset": "Methane",
                "monitoring_location": "CHCO",
                "year": 2025,
                "month": 6,
                "min_sample_datetime": "2025-06-15T12:00:00+00:00",
                "max_sample_datetime": "2025-12-15T12:00:00+00:00",
                "parameter_codes": "43201",
                "min_latitude": 39.53449,
                "max_latitude": 39.53449,
                "min_longitude": -105.07036,
                "max_longitude": -105.07036,
                "record_count": 2,
                "file_count": 1,
                "total_size_bytes": pq_file.stat().st_size,
                "path_prefix": prefix,
                "file_names": "000.parquet",
                "last_updated_utc": "2025-12-16T00:00:00+00:00",
                "dataset_id": "ds-dst",
            }
        ],
        columns=list(MANIFEST_COLUMNS),
    )
    manifest.to_csv(tmp_path / "aqdx3_manifest.csv", index=False)

    with ATMDClient(local_root=tmp_path) as client:
        # Default: Etc/GMT+7 (fixed -07:00 year-round, no DST shift)
        df = client.query(asset="Methane", columns="core").sort_values("sample_datetime")
        assert df["sample_datetime"].dtype == pd.DatetimeTZDtype(unit="us", tz="Etc/GMT+7")
        assert df.iloc[0]["sample_datetime"].hour == 5
        assert df.iloc[0]["sample_datetime"].utcoffset() == timedelta(hours=-7)
        assert df.iloc[1]["sample_datetime"].hour == 5
        assert df.iloc[1]["sample_datetime"].utcoffset() == timedelta(hours=-7)

        # Arrow -> pandas round-trip preserves exact datetime64[us, Etc/GMT+7]
        tbl = client.query(asset="Methane", columns="core", as_type="arrow")
        assert isinstance(tbl, pa.Table)
        assert tbl.schema.field("sample_datetime").type == pa.timestamp("us", tz="Etc/GMT+7")
        assert tbl.to_pandas()["sample_datetime"].dtype == pd.DatetimeTZDtype(
            unit="us", tz="Etc/GMT+7"
        )

        # Default CSV export uses fixed -07:00 for both summer and winter rows
        csv_out = client.export(tmp_path / "mst.csv", asset="Methane", columns="core")
        csv_text = csv_out.read_text(encoding="utf-8")
        assert "-07:00" in csv_text
        assert "-06:00" not in csv_text

        # Per-call override to UTC and DST-aware America/Denver (-06:00 MDT / -07:00 MST)
        df_utc = client.query(asset="Methane", columns="core", timezone="UTC")
        assert df_utc["sample_datetime"].dtype == pd.DatetimeTZDtype(unit="us", tz="UTC")
        assert list(df_utc["sample_datetime"].dt.hour) == [12, 12]

        df_denver = client.query(
            asset="Methane", columns="core", timezone="America/Denver"
        ).sort_values("sample_datetime")
        assert df_denver["sample_datetime"].dtype == pd.DatetimeTZDtype(
            unit="us", tz="America/Denver"
        )
        assert df_denver.iloc[0]["sample_datetime"].hour == 6
        assert df_denver.iloc[0]["sample_datetime"].utcoffset() == timedelta(hours=-6)
        assert df_denver.iloc[1]["sample_datetime"].hour == 5
        assert df_denver.iloc[1]["sample_datetime"].utcoffset() == timedelta(hours=-7)

        csv_dst = client.export(
            tmp_path / "dst.csv", asset="Methane", columns="core", timezone="America/Denver"
        )
        csv_dst_text = csv_dst.read_text(encoding="utf-8")
        assert "-06:00" in csv_dst_text
        assert "-07:00" in csv_dst_text

        # Plan timezone carries forward unless overridden at query time
        plan_ny = client.plan(asset="Methane", timezone="America/New_York")
        df_ny = client.query(plan=plan_ny, columns="core").sort_values("sample_datetime")
        assert df_ny["sample_datetime"].dtype == pd.DatetimeTZDtype(
            unit="us", tz="America/New_York"
        )
        assert list(df_ny["sample_datetime"].dt.hour) == [8, 7]

        df_override = client.query(plan=plan_ny, columns="core", timezone="UTC")
        assert df_override["sample_datetime"].dtype == pd.DatetimeTZDtype(unit="us", tz="UTC")

        with pytest.raises(ValueError, match="Unknown IANA timezone"):
            client.query(asset="Methane", timezone="Mars/Olympus_Mons")

    # Client default_timezone and ATMD_TIMEZONE env var
    monkeypatch.setenv("ATMD_TIMEZONE", "UTC")
    with ATMDClient(local_root=tmp_path) as env_client:
        assert env_client.default_timezone == "UTC"
        df_env = env_client.preview(asset="Methane", columns="core")
        assert df_env["sample_datetime"].dtype == pd.DatetimeTZDtype(unit="us", tz="UTC")

    with ATMDClient(local_root=tmp_path, default_timezone="America/Chicago") as custom_client:
        assert custom_client.default_timezone == "America/Chicago"
        df_chi = custom_client.preview(asset="Methane", columns="core")
        assert df_chi["sample_datetime"].dtype == pd.DatetimeTZDtype(
            unit="us", tz="America/Chicago"
        )
