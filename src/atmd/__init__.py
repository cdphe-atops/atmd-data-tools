"""ATMD Data Tools: lightweight discovery and query access for CDPHE AQDx v3 data."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import pandas as pd
import pyarrow as pa

from atmd import auth as _auth
from atmd.client import ATMDClient
from atmd.exceptions import (
    ATMDAuthError,
    ATMDConfigError,
    ATMDError,
    ATMDManifestError,
    ATMDQueryError,
)
from atmd.models import OutputType, QueryPlan

try:
    __version__ = version("atmd-data-tools")
except PackageNotFoundError:
    __version__ = "0.0.0.dev0"

_default_client: ATMDClient | None = None


def _get_client() -> ATMDClient:
    global _default_client
    if _default_client is None:
        _default_client = ATMDClient()
    return _default_client


def reset_default_client() -> None:
    """Close and clear the module-level default client."""
    global _default_client
    if _default_client is not None:
        _default_client.close()
        _default_client = None


def search(
    *,
    program: str | Sequence[str] | None = None,
    asset: str | Sequence[str] | None = None,
    monitoring_location: str | Sequence[str] | None = None,
    dataset_id: str | Sequence[str] | None = None,
    parameter_codes: str | int | Sequence[str | int] | None = None,
    start_date: str | date | datetime | pd.Timestamp | None = None,
    end_date: str | date | datetime | pd.Timestamp | None = None,
    bbox: tuple[float, float, float, float] | None = None,
    refresh: bool = False,
) -> pd.DataFrame:
    """Filter the manifest to partitions overlapping all specified criteria.

    Args:
        program: One or more program codes (e.g., ``"SAT"``).
        asset: One or more asset names (e.g., ``"Methane"``).
        monitoring_location: One or more site codes (e.g., ``"CHCO"``).
        dataset_id: One or more dataset UUIDs.
        parameter_codes: One or more AQDx parameter codes (e.g., ``"43201"``).
        start_date: Inclusive lower datetime/date bound (UTC if timezone-naive).
        end_date: Inclusive upper datetime/date bound (UTC if timezone-naive).
        bbox: Spatial bounding box ``(min_lon, min_lat, max_lon, max_lat)`` in EPSG:4326.
        refresh: Force re-fetching the manifest from remote storage.
    """
    return _get_client().search(
        program=program,
        asset=asset,
        monitoring_location=monitoring_location,
        dataset_id=dataset_id,
        parameter_codes=parameter_codes,
        start_date=start_date,
        end_date=end_date,
        bbox=bbox,
        refresh=refresh,
    )


def dry_run(
    *,
    program: str | Sequence[str] | None = None,
    asset: str | Sequence[str] | None = None,
    monitoring_location: str | Sequence[str] | None = None,
    dataset_id: str | Sequence[str] | None = None,
    parameter_codes: str | int | Sequence[str | int] | None = None,
    start_date: str | date | datetime | pd.Timestamp | None = None,
    end_date: str | date | datetime | pd.Timestamp | None = None,
    bbox: tuple[float, float, float, float] | None = None,
    refresh: bool = False,
) -> QueryPlan:
    """Estimate partitions, files, rows, and size from manifest metadata alone."""
    return _get_client().dry_run(
        program=program,
        asset=asset,
        monitoring_location=monitoring_location,
        dataset_id=dataset_id,
        parameter_codes=parameter_codes,
        start_date=start_date,
        end_date=end_date,
        bbox=bbox,
        refresh=refresh,
    )


def query(
    *,
    plan: QueryPlan | None = None,
    program: str | Sequence[str] | None = None,
    asset: str | Sequence[str] | None = None,
    monitoring_location: str | Sequence[str] | None = None,
    dataset_id: str | Sequence[str] | None = None,
    parameter_codes: str | int | Sequence[str | int] | None = None,
    start_date: str | date | datetime | pd.Timestamp | None = None,
    end_date: str | date | datetime | pd.Timestamp | None = None,
    bbox: tuple[float, float, float, float] | None = None,
    columns: Sequence[str] | None = None,
    as_type: OutputType = "pandas",
    max_mb_warning: float | None = 500.0,
) -> pd.DataFrame | pa.Table:
    """Execute a pruned query and return a Pandas DataFrame or PyArrow Table.

    Pass either a pre-computed ``plan`` from ``dry_run()`` or filter arguments directly.
    """
    return _get_client().query(
        plan=plan,
        program=program,
        asset=asset,
        monitoring_location=monitoring_location,
        dataset_id=dataset_id,
        parameter_codes=parameter_codes,
        start_date=start_date,
        end_date=end_date,
        bbox=bbox,
        columns=columns,
        as_type=as_type,
        max_mb_warning=max_mb_warning,
    )


def export(
    path: str | Path,
    *,
    plan: QueryPlan | None = None,
    program: str | Sequence[str] | None = None,
    asset: str | Sequence[str] | None = None,
    monitoring_location: str | Sequence[str] | None = None,
    dataset_id: str | Sequence[str] | None = None,
    parameter_codes: str | int | Sequence[str | int] | None = None,
    start_date: str | date | datetime | pd.Timestamp | None = None,
    end_date: str | date | datetime | pd.Timestamp | None = None,
    bbox: tuple[float, float, float, float] | None = None,
    columns: Sequence[str] | None = None,
) -> Path:
    """Stream query results directly to a local ``.parquet`` or ``.csv`` file.

    Pass either a pre-computed ``plan`` from ``dry_run()`` or filter arguments directly.
    """
    return _get_client().export(
        path,
        plan=plan,
        program=program,
        asset=asset,
        monitoring_location=monitoring_location,
        dataset_id=dataset_id,
        parameter_codes=parameter_codes,
        start_date=start_date,
        end_date=end_date,
        bbox=bbox,
        columns=columns,
    )


__all__ = [
    "ATMDAuthError",
    "ATMDClient",
    "ATMDConfigError",
    "ATMDError",
    "ATMDManifestError",
    "ATMDQueryError",
    "QueryPlan",
    "__version__",
    "configure",
    "dry_run",
    "export",
    "list_assets",
    "list_locations",
    "list_parameters",
    "list_programs",
    "query",
    "reset_default_client",
    "search",
]


def list_programs(*, refresh: bool = False) -> list[str]:
    return _get_client().list_programs(refresh=refresh)


def list_assets(*, include_unassigned: bool = False, refresh: bool = False) -> list[str]:
    return _get_client().list_assets(include_unassigned=include_unassigned, refresh=refresh)


def list_locations(
    *,
    asset: str | Sequence[str] | None = None,
    include_unassigned: bool = False,
    refresh: bool = False,
) -> list[str]:
    return _get_client().list_locations(
        asset=asset,
        include_unassigned=include_unassigned,
        refresh=refresh,
    )


def list_parameters(
    *,
    asset: str | Sequence[str] | None = None,
    monitoring_location: str | Sequence[str] | None = None,
    refresh: bool = False,
) -> list[str]:
    return _get_client().list_parameters(
        asset=asset,
        monitoring_location=monitoring_location,
        refresh=refresh,
    )


def configure(
    *,
    access_key: str | None = None,
    secret_key: str | None = None,
    session_token: str | None = None,
    bucket: str | None = None,
    region: str | None = None,
    verify: bool = True,
    config_path: Path | None = None,
) -> Path:
    """Prompt for, verify, and save ATMD credentials, then reset the default client."""
    path = _auth.configure(
        access_key=access_key,
        secret_key=secret_key,
        session_token=session_token,
        bucket=bucket,
        region=region,
        verify=verify,
        config_path=config_path,
    )
    reset_default_client()
    return path
