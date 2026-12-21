"""Offline unit tests for ManifestCatalog discovery, pruning, and caching."""

from __future__ import annotations

import io
from datetime import timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from atmd_data_tools import manifest as manifest_mod
from atmd_data_tools.config import StorageBackend
from atmd_data_tools.exceptions import ATMDManifestError
from atmd_data_tools.manifest import ManifestCatalog, parse_bound_timestamp
from atmd_data_tools.models import HIVE_DEFAULT_PARTITION, Credentials, StorageConfig

SAMPLE_MANIFEST_CSV = """\
program,asset,monitoring_location,year,month,min_sample_datetime,max_sample_datetime,parameter_codes,min_latitude,max_latitude,min_longitude,max_longitude,record_count,file_count,total_size_bytes,path_prefix,file_names,last_updated_utc,dataset_id
SAT,Methane,CHCO,2025,12,2025-12-03T13:00:00+00:00,2025-12-27T13:00:00+00:00,43201,39.53449,39.53449,-105.07036,-105.07036,5,1,5871,aqdx3/asset=Methane/monitoring_location=CHCO/year=2025/month=12/dataset_id=ds-1/,000.parquet,2025-12-28T01:00:00+00:00,ds-1
SAT,VOCs,CNCO,2025,6,2025-06-01T07:00:00+00:00,2025-06-30T15:00:00+00:00,45201|45202|43201,39.82810,39.82810,-104.93647,-104.93647,219,2,14338,aqdx3/asset=VOCs/monitoring_location=CNCO/year=2025/month=06/dataset_id=ds-2/,000.parquet|001.parquet,2025-07-01T01:00:00+00:00,ds-2
MAT,__HIVE_DEFAULT_PARTITION__,__HIVE_DEFAULT_PARTITION__,2025,9,2025-09-10T00:00:00+00:00,2025-09-12T23:00:00+00:00,45201|42101,39.60000,40.10000,-105.20000,-104.80000,65760,1,815153,aqdx3/asset=__HIVE_DEFAULT_PARTITION__/monitoring_location=__HIVE_DEFAULT_PARTITION__/year=2025/month=09/dataset_id=ds-3/,000.parquet,2025-09-13T01:00:00+00:00,ds-3
"""


@pytest.fixture
def local_catalog(tmp_path: Path) -> ManifestCatalog:
    (tmp_path / "aqdx3_manifest.csv").write_text(SAMPLE_MANIFEST_CSV, encoding="utf-8")
    backend = StorageBackend(StorageConfig(backend="local", local_root=str(tmp_path)))
    return ManifestCatalog(backend, Credentials(source="anonymous"), cache_dir=tmp_path / "cache")


def test_discovery_helpers(local_catalog: ManifestCatalog) -> None:
    assert local_catalog.list_programs() == ["MAT", "SAT"]
    assert local_catalog.list_assets() == ["Methane", "VOCs"]
    assert local_catalog.list_assets(include_unassigned=True) == [
        "Methane",
        "VOCs",
        HIVE_DEFAULT_PARTITION,
    ]
    assert local_catalog.list_locations() == ["CHCO", "CNCO"]
    assert local_catalog.list_locations(asset="Methane") == ["CHCO"]
    assert local_catalog.list_parameters() == ["42101", "43201", "45201", "45202"]
    assert local_catalog.list_parameters(asset="Methane") == ["43201"]


def test_search_exact_and_parameter_filters(local_catalog: ManifestCatalog) -> None:
    by_program = local_catalog.search(program="MAT")
    assert list(by_program["dataset_id"]) == ["ds-3"]

    by_param_int = local_catalog.search(parameter_codes=43201)
    assert list(by_param_int["dataset_id"]) == ["ds-1", "ds-2"]

    by_param_list = local_catalog.search(parameter_codes=["42101", "45202"])
    assert list(by_param_list["dataset_id"]) == ["ds-2", "ds-3"]

    combined = local_catalog.search(asset=["Methane", "VOCs"], monitoring_location="CNCO")
    assert list(combined["dataset_id"]) == ["ds-2"]


def test_search_date_range_inclusive_end_date(local_catalog: ManifestCatalog) -> None:
    # Date-only end_date="2025-06-01" should include 2025-06-01T07:00:00+00:00 (01:00 MDT)
    result = local_catalog.search(start_date="2025-06-01", end_date="2025-06-01")
    assert list(result["dataset_id"]) == ["ds-2"]

    # Range covering Sept–Dec matches ds-1 and ds-3
    late_year = local_catalog.search(start_date="2025-09-01", end_date="2025-12-31")
    assert set(late_year["dataset_id"]) == {"ds-1", "ds-3"}


def test_search_timezone_dtypes_and_override(local_catalog: ManifestCatalog) -> None:
    default_df = local_catalog.search(asset="Methane")
    denver_dtype = pd.DatetimeTZDtype(unit="us", tz="America/Denver")
    utc_dtype = pd.DatetimeTZDtype(unit="us", tz="UTC")

    assert default_df["min_sample_datetime"].dtype == denver_dtype
    assert default_df["max_sample_datetime"].dtype == denver_dtype
    assert default_df["last_updated_utc"].dtype == utc_dtype
    # 2025-12-03T13:00:00Z -> 06:00:00-07:00 (MST)
    assert default_df.iloc[0]["min_sample_datetime"].hour == 6
    assert default_df.iloc[0]["min_sample_datetime"].utcoffset() == timedelta(hours=-7)

    utc_df = local_catalog.search(asset="Methane", timezone="UTC")
    assert utc_df["min_sample_datetime"].dtype == utc_dtype
    assert utc_df.iloc[0]["min_sample_datetime"].hour == 13

    empty_df = local_catalog.search(asset="DoesNotExist")
    assert empty_df["min_sample_datetime"].dtype == denver_dtype
    assert empty_df["max_sample_datetime"].dtype == denver_dtype


def test_search_spatial_bbox(local_catalog: ManifestCatalog) -> None:
    # Small box around CHCO (39.53449, -105.07036)
    near_chco = local_catalog.search(bbox=(-105.10, 39.50, -105.00, 39.58))
    assert list(near_chco["dataset_id"]) == ["ds-1"]

    # Box overlapping both CNCO and mobile MAT partition
    metro = local_catalog.search(bbox=(-105.00, 39.80, -104.90, 39.90))
    assert set(metro["dataset_id"]) == {"ds-2", "ds-3"}

    with pytest.raises(ValueError, match="min_lon <= max_lon"):
        local_catalog.search(bbox=(-104.0, 39.0, -105.0, 40.0))


def test_resolve_file_urls_single_and_multi_file(local_catalog: ManifestCatalog) -> None:
    subset = local_catalog.search(asset=["Methane", "VOCs"])
    urls = local_catalog.resolve_file_urls(subset)
    assert len(urls) == 3
    assert Path(urls[0]).as_posix().endswith("dataset_id=ds-1/000.parquet")
    assert Path(urls[1]).as_posix().endswith("dataset_id=ds-2/000.parquet")
    assert Path(urls[2]).as_posix().endswith("dataset_id=ds-2/001.parquet")


def test_missing_columns_raises_manifest_error(tmp_path: Path) -> None:
    (tmp_path / "aqdx3_manifest.csv").write_text("asset,year\nMethane,2025\n", encoding="utf-8")
    backend = StorageBackend(StorageConfig(backend="local", local_root=str(tmp_path)))
    catalog = ManifestCatalog(backend, Credentials(source="anonymous"))
    with pytest.raises(ATMDManifestError, match="missing required columns"):
        catalog.load()


def test_remote_disk_cache_hit_and_refresh(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    backend = StorageBackend(StorageConfig(backend="https", base_url="https://data.example.org"))
    catalog = ManifestCatalog(
        backend,
        Credentials(source="anonymous"),
        cache_dir=tmp_path / "cache",
        cache_ttl_seconds=3600,
    )

    sample_df = pd.read_csv(
        io.StringIO(SAMPLE_MANIFEST_CSV),
        dtype=str,
        keep_default_na=False,
    )
    fetch_count = 0

    def fake_fetch() -> pd.DataFrame:
        nonlocal fetch_count
        fetch_count += 1
        return sample_df.copy()

    monkeypatch.setattr(catalog, "_fetch_remote_manifest", fake_fetch)

    # First load hits remote and writes disk cache
    df1 = catalog.load()
    assert len(df1) == 3
    assert fetch_count == 1

    # New catalog instance pointing at same cache dir should hit disk cache (no remote fetch)
    catalog2 = ManifestCatalog(
        backend,
        Credentials(source="anonymous"),
        cache_dir=tmp_path / "cache",
        cache_ttl_seconds=3600,
    )
    monkeypatch.setattr(catalog2, "_fetch_remote_manifest", fake_fetch)
    df2 = catalog2.load()
    assert len(df2) == 3
    assert fetch_count == 1

    # refresh=True bypasses both memory and disk cache
    catalog2.load(refresh=True)
    assert fetch_count == 2


def test_manifest_catalog_respects_atmd_cache_dir_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    env_cache = tmp_path / "env_cache"
    monkeypatch.setenv("ATMD_CACHE_DIR", str(env_cache))
    backend = StorageBackend(StorageConfig(backend="https", base_url="https://data.example.org"))
    catalog = ManifestCatalog(backend, Credentials(source="anonymous"))
    assert catalog.cache_dir == env_cache


def test_fetch_remote_manifest_standalone_disables_spill_and_disk_cache(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sample_df = pd.read_csv(
        io.StringIO(SAMPLE_MANIFEST_CSV),
        dtype=str,
        keep_default_na=False,
    )
    seen_kwargs: list[dict[str, Any]] = []

    class _FakeResult:
        def df(self) -> pd.DataFrame:
            return sample_df.copy()

    class _FakeCon:
        def __init__(self) -> None:
            self.closed = False

        def execute(self, _sql: str) -> _FakeResult:
            return _FakeResult()

        def close(self) -> None:
            self.closed = True

    fake_con = _FakeCon()
    monkeypatch.setattr(manifest_mod.duckdb, "connect", lambda: fake_con)
    monkeypatch.setattr(
        manifest_mod,
        "configure_duckdb_connection",
        lambda _con, _backend, _creds, **kwargs: seen_kwargs.append(kwargs),
    )

    backend = StorageBackend(StorageConfig(backend="https", base_url="https://data.example.org"))
    catalog = ManifestCatalog(backend, Credentials(source="anonymous"), cache_ttl_seconds=0)
    df = catalog._fetch_remote_manifest()

    assert len(df) == 3
    assert seen_kwargs == [{"enable_spill": False, "enable_disk_cache": False}]
    assert fake_con.closed is True


def test_fetch_remote_manifest_reuses_shared_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    sample_df = pd.read_csv(
        io.StringIO(SAMPLE_MANIFEST_CSV),
        dtype=str,
        keep_default_na=False,
    )

    class _FakeResult:
        def df(self) -> pd.DataFrame:
            return sample_df.copy()

    class _SharedCon:
        def __init__(self) -> None:
            self.closed = False
            self.queries: list[str] = []

        def execute(self, sql: str) -> _FakeResult:
            self.queries.append(sql)
            return _FakeResult()

        def close(self) -> None:
            self.closed = True

    shared = _SharedCon()
    monkeypatch.setattr(
        manifest_mod.duckdb,
        "connect",
        lambda: pytest.fail("Should not open a new connection when connection_factory is set"),
    )

    backend = StorageBackend(StorageConfig(backend="https", base_url="https://data.example.org"))
    catalog = ManifestCatalog(
        backend,
        Credentials(source="anonymous"),
        cache_ttl_seconds=0,
        connection_factory=lambda: shared,  # type: ignore[arg-type,return-value]
    )
    df = catalog._fetch_remote_manifest()

    assert len(df) == 3
    assert len(shared.queries) == 1
    assert shared.closed is False


def test_parse_bound_timestamp_shorthand_and_dst() -> None:
    # Default timezone is America/Denver
    assert parse_bound_timestamp("2025-06") == pd.Timestamp(
        "2025-06-01T00:00:00", tz="America/Denver"
    )
    assert parse_bound_timestamp("2025-06", is_end=True) == pd.Timestamp(
        "2025-06-30T23:59:59.999999", tz="America/Denver"
    )

    # Fall-back Sunday (25-hour day in America/Denver) ends at 23:59:59.999999-07:00
    fall_back_end = parse_bound_timestamp("2025-11-02", is_end=True)
    assert fall_back_end.hour == 23 and fall_back_end.minute == 59
    assert fall_back_end.utcoffset() == timedelta(hours=-7)

    # Explicit UTC override
    assert parse_bound_timestamp("2025-06", timezone="UTC") == pd.Timestamp("2025-06-01T00:00:00Z")
    assert parse_bound_timestamp("2025-06", is_end=True, timezone="UTC") == pd.Timestamp(
        "2025-06-30T23:59:59.999999Z"
    )
    # Leap year vs. non-leap year February
    assert parse_bound_timestamp("2024-02", is_end=True, timezone="UTC") == pd.Timestamp(
        "2024-02-29T23:59:59.999999Z"
    )
    assert parse_bound_timestamp("2025-02", is_end=True, timezone="UTC") == pd.Timestamp(
        "2025-02-28T23:59:59.999999Z"
    )
    # Year-only shorthand
    assert parse_bound_timestamp("2025", timezone="UTC") == pd.Timestamp("2025-01-01T00:00:00Z")
    assert parse_bound_timestamp("2025", is_end=True, timezone="UTC") == pd.Timestamp(
        "2025-12-31T23:59:59.999999Z"
    )

    with pytest.raises(ValueError):
        parse_bound_timestamp("2025-13", is_end=True)

    with pytest.raises(ValueError, match="Unknown IANA timezone"):
        parse_bound_timestamp("2025-06-01", timezone="Mars/Olympus_Mons")


def test_search_year_month_shorthand(local_catalog: ManifestCatalog) -> None:
    # ds-1 spans Dec 3–27; end_date="2025-12" must include the entire month
    dec = local_catalog.search(start_date="2025-12", end_date="2025-12")
    assert list(dec["dataset_id"]) == ["ds-1"]

    full_year = local_catalog.search(start_date="2025", end_date="2025")
    assert set(full_year["dataset_id"]) == {"ds-1", "ds-2", "ds-3"}


def test_search_omits_year_and_month_columns(local_catalog: ManifestCatalog) -> None:
    result = local_catalog.search(asset="Methane")
    assert "year" not in result.columns
    assert "month" not in result.columns
    assert "asset" in result.columns
    assert "monitoring_location" in result.columns

    empty = local_catalog.search(asset="DoesNotExist")
    assert "year" not in empty.columns
    assert "month" not in empty.columns
