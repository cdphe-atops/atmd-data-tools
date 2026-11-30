"""Opt-in live S3 integration tests (run with `pixi run test-integration`)."""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pytest

from atmd import ATMDClient
from atmd.auth import load_saved_config

pytestmark = pytest.mark.integration


def _has_live_bucket_config() -> bool:
    saved = load_saved_config()
    return bool(os.getenv("ATMD_BUCKET") or saved.get("bucket"))


@pytest.fixture
def live_client() -> ATMDClient:
    if not _has_live_bucket_config():
        pytest.skip("No S3 bucket configured. Run `atmd.configure()` or set ATMD_BUCKET.")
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

    plan = live_client.dry_run(dataset_id=target_dataset_id)
    assert plan.partition_count >= 1
    assert plan.file_count >= 1
    assert plan.estimated_rows > 0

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

    table = live_client.query(
        dataset_id=target_dataset_id,
        columns=["sample_datetime", "parameter_code", "parameter_value"],
        as_type="arrow",
    )
    assert isinstance(table, pa.Table)
    assert table.num_rows == len(df)

    out_parquet = live_client.export(
        tmp_path / "live_export.parquet",
        dataset_id=target_dataset_id,
        columns=["sample_datetime", "parameter_code", "parameter_value"],
    )
    assert out_parquet.is_file()
    assert len(pd.read_parquet(out_parquet)) == len(df)
