"""Opt-in live S3 integration tests (run with `pixi run test-integration`)."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pytest

from atmd_data_tools import DEFAULT_TIMEZONE, ATMDClient
from atmd_data_tools.auth import load_saved_config, resolve_credentials
from atmd_data_tools.config import DEFAULT_BUCKET

pytestmark = pytest.mark.integration


def _has_live_config() -> bool:
    saved = load_saved_config()
    has_bucket = bool(os.getenv("ATMD_BUCKET") or saved.get("bucket") or DEFAULT_BUCKET)
    has_creds = resolve_credentials().is_authenticated
    return has_bucket and has_creds


@pytest.fixture
def live_client() -> Iterator[ATMDClient]:
    if not _has_live_config():
        pytest.skip(
            "No S3 credentials or bucket configured. Run `atmd.configure()` or set ATMD_* env vars."
        )
    client = ATMDClient()
    try:
        yield client
    finally:
        client.close()


def test_live_manifest_discovery_and_query(live_client: ATMDClient, tmp_path: Path) -> None:
    manifest = live_client.catalog.load(refresh=True)
    assert not manifest.empty
    assert len(live_client.list_assets(include_unassigned=True)) >= 1
    assert len(live_client.list_parameters()) >= 1

    # Pick the smallest non-empty partition to keep the live test fast
    smallest = manifest.loc[manifest["record_count"] > 0].sort_values("total_size_bytes").iloc[0]
    target_dataset_id = str(smallest["dataset_id"])

    plan = live_client.plan(dataset_id=target_dataset_id)
    assert plan.partition_count >= 1
    assert plan.file_count >= 1
    assert plan.estimated_rows > 0
    assert plan.timezone == DEFAULT_TIMEZONE

    expected_pd_dtype = pd.DatetimeTZDtype(unit="us", tz=DEFAULT_TIMEZONE)
    expected_arrow_type = pa.timestamp("us", tz=DEFAULT_TIMEZONE)

    searched = live_client.search(dataset_id=target_dataset_id)
    assert not searched.empty
    assert searched["min_sample_datetime"].dtype == expected_pd_dtype
    assert searched["max_sample_datetime"].dtype == expected_pd_dtype

    df = live_client.query(
        dataset_id=target_dataset_id,
        columns=[
            "asset",
            "monitoring_location",
            "sample_datetime",
            "parameter_code",
            "parameter_value",
        ],
    )
    assert isinstance(df, pd.DataFrame)
    assert not df.empty
    assert df["sample_datetime"].dtype == expected_pd_dtype

    table = live_client.query(
        dataset_id=target_dataset_id,
        columns=["sample_datetime", "parameter_code", "parameter_value"],
        as_type="arrow",
    )
    assert isinstance(table, pa.Table)
    assert table.num_rows == len(df)
    assert table.schema.field("sample_datetime").type == expected_arrow_type

    out_parquet = live_client.export(
        tmp_path / "live_export.parquet",
        dataset_id=target_dataset_id,
        columns=["sample_datetime", "parameter_code", "parameter_value"],
    )
    assert out_parquet.is_file()
    exported_df = pd.read_parquet(out_parquet)
    assert len(exported_df) == len(df)
    assert exported_df["sample_datetime"].dtype == expected_pd_dtype

    df_utc = live_client.query(
        dataset_id=target_dataset_id,
        columns=["sample_datetime", "parameter_code", "parameter_value"],
        timezone="UTC",
    )
    assert df_utc["sample_datetime"].dtype == pd.DatetimeTZDtype(unit="us", tz="UTC")
    assert df_utc["sample_datetime"].dt.tz_convert(DEFAULT_TIMEZONE).equals(df["sample_datetime"])
