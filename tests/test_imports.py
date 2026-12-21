"""Smoke tests verifying package imports, schema constants, and StorageBackend resolution."""

from pathlib import Path

import pytest

import atmd_data_tools as atmd
from atmd_data_tools.config import StorageBackend
from atmd_data_tools.exceptions import ATMDConfigError
from atmd_data_tools.models import (
    HIVE_PARTITION_COLUMNS,
    MANIFEST_COLUMNS,
    PUBLIC_COLUMNS,
    QueryPlan,
    StorageConfig,
)


def test_public_exports() -> None:
    assert hasattr(atmd, "ATMDClient")
    assert hasattr(atmd, "ATMDQueryLimitError")
    assert issubclass(atmd.ATMDQueryLimitError, atmd.ATMDQueryError)
    assert hasattr(atmd, "configure")
    assert hasattr(atmd, "search")
    assert hasattr(atmd, "plan")
    assert hasattr(atmd, "preview")
    assert hasattr(atmd, "query")
    assert hasattr(atmd, "export")
    assert hasattr(atmd, "CORE_COLUMNS")
    assert hasattr(atmd, "ALL_COLUMNS")
    assert atmd.DEFAULT_TIMEZONE == "America/Denver"
    assert isinstance(atmd.CORE_COLUMNS, tuple)
    assert isinstance(atmd.ALL_COLUMNS, tuple)
    assert len(MANIFEST_COLUMNS) == 19
    assert len(PUBLIC_COLUMNS) == 20
    assert len(atmd.CORE_COLUMNS) == 9
    assert len(atmd.ALL_COLUMNS) == 22
    assert ("asset", "monitoring_location", *PUBLIC_COLUMNS) == atmd.ALL_COLUMNS
    assert "year" not in atmd.ALL_COLUMNS
    assert "month" not in atmd.ALL_COLUMNS
    assert {"year", "month"}.issubset(HIVE_PARTITION_COLUMNS)
    assert set(atmd.CORE_COLUMNS).issubset(atmd.ALL_COLUMNS)


def test_storage_backend_url_resolution(tmp_path: Path) -> None:
    s3 = StorageBackend(StorageConfig(backend="s3", bucket="test-bucket"))
    assert s3.manifest_url() == "s3://test-bucket/aqdx3_manifest.csv"
    assert (
        s3.resolve_path("aqdx3/asset=Methane/000.parquet")
        == "s3://test-bucket/aqdx3/asset=Methane/000.parquet"
    )

    https = StorageBackend(StorageConfig(backend="https", base_url="https://data.example.org/"))
    assert https.manifest_url() == "https://data.example.org/aqdx3_manifest.csv"

    local = StorageBackend(StorageConfig(backend="local", local_root=str(tmp_path)))
    assert local.manifest_url() == str(tmp_path.resolve() / "aqdx3_manifest.csv")


def test_storage_backend_validation() -> None:
    with pytest.raises(ATMDConfigError):
        StorageBackend(StorageConfig(backend="s3", bucket=None))


def test_query_plan_formatting() -> None:
    plan = QueryPlan(
        partition_count=2, file_count=2, estimated_rows=1468, estimated_bytes=2_097_152
    )
    assert plan.estimated_rows == 1468
    assert plan.estimated_mb == 2.0
    assert "estimated_rows=~1,500" in str(plan)
    assert "2.00 MB (full-file)" in str(plan)

    empty = QueryPlan(partition_count=0, file_count=0, estimated_rows=0, estimated_bytes=0)
    assert "estimated_rows=0" in str(empty)
