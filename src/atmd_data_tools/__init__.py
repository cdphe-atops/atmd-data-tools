"""ATMD Data Tools: lightweight discovery and query access for CDPHE AQDx v3 data."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import pandas as pd
import pyarrow as pa

from atmd_data_tools import auth as _auth
from atmd_data_tools.client import ATMDClient
from atmd_data_tools.exceptions import (
    ATMDAuthError,
    ATMDConfigError,
    ATMDError,
    ATMDManifestError,
    ATMDQueryError,
    ATMDQueryLimitError,
)
from atmd_data_tools.models import (
    ALL_COLUMNS,
    CORE_COLUMNS,
    DEFAULT_PREVIEW_ROWS,
    UNSET,
    ColumnSelection,
    LimitMB,
    OutputType,
    QueryPlan,
)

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
        asset: One or more asset names (e.g., ``"coatts-metals"``).
        monitoring_location: One or more site codes (e.g., ``"cnco"``).
        dataset_id: One or more dataset UUIDs.
        parameter_codes: One or more AQDx parameter codes (e.g., ``"85102"``).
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


def plan(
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
    """Build a reusable QueryPlan estimating partitions, files, rows, and size."""
    return _get_client().plan(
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


def preview(
    *,
    n: int = DEFAULT_PREVIEW_ROWS,
    plan: QueryPlan | None = None,
    program: str | Sequence[str] | None = None,
    asset: str | Sequence[str] | None = None,
    monitoring_location: str | Sequence[str] | None = None,
    dataset_id: str | Sequence[str] | None = None,
    parameter_codes: str | int | Sequence[str | int] | None = None,
    start_date: str | date | datetime | pd.Timestamp | None = None,
    end_date: str | date | datetime | pd.Timestamp | None = None,
    bbox: tuple[float, float, float, float] | None = None,
    columns: ColumnSelection = "all",
    as_type: OutputType = "pandas",
) -> pd.DataFrame | pa.Table:
    """Read up to ``n`` sample rows from the smallest matching partition file.

    Pass either a pre-computed ``plan`` from ``plan()`` or optional filter arguments.
    Defaults to ``columns="all"`` for schema discovery; pass ``"core"`` or a sequence
    of column names to project a subset.
    """
    return _get_client().preview(
        n=n,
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
    columns: ColumnSelection = None,
    as_type: OutputType = "pandas",
    max_mb: LimitMB = UNSET,
    max_mb_warning: LimitMB = UNSET,
) -> pd.DataFrame | pa.Table:
    """Execute a pruned query and return a Pandas DataFrame or PyArrow Table.

    Pass either a pre-computed ``plan`` from ``plan()`` or filter arguments directly.
    Pass ``columns="core"`` or a sequence of column names to reduce download bytes
    (defaults to all columns when ``columns=None`` or ``columns="all"``).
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
        max_mb=max_mb,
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
    columns: ColumnSelection = None,
    max_mb: LimitMB = UNSET,
    max_mb_warning: LimitMB = UNSET,
) -> Path:
    """Stream query results directly to a local ``.parquet`` or ``.csv`` file.

    Pass either a pre-computed ``plan`` from ``plan()`` or filter arguments directly.
    Pass ``columns="core"`` or a sequence of column names to reduce download bytes
    (defaults to all columns when ``columns=None`` or ``columns="all"``).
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
        max_mb=max_mb,
        max_mb_warning=max_mb_warning,
    )


__all__ = [
    "ALL_COLUMNS",
    "ATMDAuthError",
    "ATMDClient",
    "ATMDConfigError",
    "ATMDError",
    "ATMDManifestError",
    "ATMDQueryError",
    "ATMDQueryLimitError",
    "CORE_COLUMNS",
    "QueryPlan",
    "__version__",
    "configure",
    "export",
    "list_assets",
    "list_locations",
    "list_parameters",
    "list_programs",
    "plan",
    "preview",
    "query",
    "reset_default_client",
    "search",
]


def list_programs(*, refresh: bool = False) -> list[str]:
    """Return sorted unique program identifiers in the catalog."""
    return _get_client().list_programs(refresh=refresh)


def list_assets(*, include_unassigned: bool = False, refresh: bool = False) -> list[str]:
    """Return sorted unique asset names in the catalog."""
    return _get_client().list_assets(include_unassigned=include_unassigned, refresh=refresh)


def list_locations(
    *,
    asset: str | Sequence[str] | None = None,
    include_unassigned: bool = False,
    refresh: bool = False,
) -> list[str]:
    """Return sorted unique monitoring location codes, optionally filtered by asset."""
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
    """Return sorted unique AQDx parameter codes across matching partitions."""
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
    refresh: bool = False,
    config_path: Path | None = None,
) -> Path:
    """Ensure valid ATMD credentials are saved, then reset the default client.

    Reuses and verifies existing saved credentials without prompting unless
    ``refresh=True`` or explicit overrides are provided.
    """
    path = _auth.configure(
        access_key=access_key,
        secret_key=secret_key,
        session_token=session_token,
        bucket=bucket,
        region=region,
        verify=verify,
        refresh=refresh,
        config_path=config_path,
    )
    reset_default_client()
    return path
