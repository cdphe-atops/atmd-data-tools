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
    DEFAULT_TIMEZONE,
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
    """Save and verify your ATMD access credentials for future sessions.

    Most users only need to call ``atmd.configure()`` with no arguments once and
    follow the interactive prompts. Saved credentials are automatically reused on
    later runs unless ``refresh=True`` is passed.

    Note:
        Skip ``atmd.configure()`` when using environment variables in Docker,
        CI, or scripts. Top-level functions like ``atmd.query()`` resolve
        credentials automatically without writing to disk:

        - ``ATMD_ACCESS_KEY_ID`` and ``ATMD_SECRET_ACCESS_KEY`` (preferred)
        - ``AWS_ACCESS_KEY_ID`` and ``AWS_SECRET_ACCESS_KEY``

    Args:
        access_key: ATMD Access Key ID. If omitted, you are prompted interactively
            when no saved credentials exist.
        secret_key: ATMD Secret Access Key. If omitted, you are prompted securely
            (input is hidden) when no saved credentials exist.
        session_token: Optional temporary session token (advanced; omit for standard
            ATMD keys).
        bucket: Optional storage bucket override (advanced; defaults to the public
            CDPHE ATMD data lake).
        region: Optional cloud region override (advanced; defaults to ``"us-east-1"``).
        verify: Check that the credentials can reach the data catalog before saving.
        refresh: Prompt for new keys and overwrite any previously saved credentials.
        config_path: Optional custom file path for ``credentials.toml``.

    Returns:
        Path to the saved ``credentials.toml`` configuration file.

    Raises:
        ATMDAuthError: If credentials are incomplete or rejected during verification.

    Examples:
        ```python
        import atmd_data_tools as atmd

        # Interactive one-time setup
        atmd.configure()

        # Replace expired or rotated keys later
        atmd.configure(refresh=True)
        ```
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


def list_programs(*, refresh: bool = False) -> list[str]:
    """Return sorted monitoring program codes available in the catalog.

    Reads only the lightweight catalog index without downloading measurement files.

    Args:
        refresh: Bypass the 1-hour local catalog cache and fetch the latest index.

    Returns:
        Sorted list of program codes (for example, ``["MAT", "OMM", "SAT"]``).

    Examples:
        ```python
        import atmd_data_tools as atmd

        atmd.list_programs()
        ```
    """
    return _get_client().list_programs(refresh=refresh)


def list_assets(*, include_unassigned: bool = False, refresh: bool = False) -> list[str]:
    """Return sorted monitoring asset or network names in the catalog.

    Args:
        include_unassigned: Include mobile or campaign datasets that are not tied to
            a single named asset.
        refresh: Bypass the 1-hour local catalog cache and fetch the latest index.

    Returns:
        Sorted list of asset names (for example, ``["coatts-metals", ...]``).

    Examples:
        ```python
        import atmd_data_tools as atmd

        atmd.list_assets()
        ```
    """
    return _get_client().list_assets(include_unassigned=include_unassigned, refresh=refresh)


def list_locations(
    *,
    asset: str | Sequence[str] | None = None,
    include_unassigned: bool = False,
    refresh: bool = False,
) -> list[str]:
    """Return sorted monitoring site codes, optionally filtered to one or more assets.

    Args:
        asset: Filter sites to a single asset name (e.g., ``"coatts-metals"``) or a
            list of asset names.
        include_unassigned: Include datasets without a fixed monitoring site code
            (such as mobile monitoring campaigns).
        refresh: Bypass the 1-hour local catalog cache and fetch the latest index.

    Returns:
        Sorted list of monitoring location codes (for example, ``["chco", "cnco"]``).

    Examples:
        ```python
        import atmd_data_tools as atmd

        atmd.list_locations(asset="coatts-metals")
        ```
    """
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
    """Return sorted 5-digit AQDx parameter codes available in the catalog.

    Args:
        asset: Optional asset name or list of asset names to narrow results.
        monitoring_location: Optional site code or list of site codes to narrow results.
        refresh: Bypass the 1-hour local catalog cache and fetch the latest index.

    Returns:
        Sorted list of 5-digit AQDx/AQS parameter code strings (e.g., ``"85102"``).

    Examples:
        ```python
        import atmd_data_tools as atmd

        atmd.list_parameters(asset="coatts-metals", monitoring_location="cnco")
        ```
    """
    return _get_client().list_parameters(
        asset=asset,
        monitoring_location=monitoring_location,
        refresh=refresh,
    )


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
    timezone: str | None = None,
    refresh: bool = False,
) -> pd.DataFrame:
    """Find available catalog datasets matching your filters without downloading data.

    Each row in the returned ``pandas.DataFrame`` summarizes a monthly dataset slice,
    including its program, asset, site, date range, available parameter codes, record
    count, and file size in bytes.

    Args:
        program: Program code or list of codes (e.g., ``"SAT"`` or ``["SAT", "MAT"]``).
        asset: Asset name or list of names (e.g., ``"coatts-metals"``).
        monitoring_location: Site code or list of codes (e.g., ``"cnco"``).
        dataset_id: Specific dataset ID string or list of dataset IDs.
        parameter_codes: 5-digit AQDx parameter code or list of codes as strings or
            integers (e.g., ``"85102"`` or ``["45201", "45202"]``).
        start_date: Inclusive start date or timestamp (interpreted in ``timezone`` if
            timezone-naive). Accepts shorthand strings like ``"2025"``, ``"2025-06"``,
            or ``"2025-06-15"``, as well as Python ``date``/``datetime`` or
            ``pandas.Timestamp``.
        end_date: Inclusive end date or timestamp (interpreted in ``timezone`` if
            timezone-naive). Partial dates expand to the end of that period (e.g.,
            ``"2025-06"`` includes all of June 2025).
        bbox: Geographic bounding box ``(min_lon, min_lat, max_lon, max_lat)`` in
            decimal degrees (WGS84 / EPSG:4326).
        timezone: IANA timezone name for interpreting naive date bounds and formatting
            ``min_sample_datetime`` / ``max_sample_datetime`` (defaults to
            ``ATMD_TIMEZONE`` or ``"America/Denver"``).
        refresh: Bypass the 1-hour local catalog cache and fetch the latest index.

    Returns:
        A ``pandas.DataFrame`` of matching catalog slices (empty if none match).

    Raises:
        ValueError: If ``start_date``/``end_date`` cannot be parsed, ``timezone`` is
            not a valid IANA name, or ``bbox`` coordinates are invalid.

    Examples:
        ```python
        import atmd_data_tools as atmd

        matches = atmd.search(
            asset="coatts-metals",
            monitoring_location="cnco",
            start_date="2025",
        )
        matches[["asset", "monitoring_location", "min_sample_datetime", "record_count"]]
        ```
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
        timezone=timezone,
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
    timezone: str | None = None,
) -> pd.DataFrame | pa.Table:
    """Fetch up to ``n`` sample measurement rows to inspect columns, units, and values.

    Safe to call with or without filters: ``preview()`` reads at most 100 rows from a
    single small data file and returns all 22 columns by default.

    Args:
        n: Maximum number of sample rows to return (1 to 100; defaults to ``20``).
        plan: Optional ``QueryPlan`` from ``atmd.plan()``. Do not combine ``plan``
            with separate filter arguments in the same call.
        program: Program code or list of codes (e.g., ``"SAT"``).
        asset: Asset name or list of names (e.g., ``"coatts-metals"``).
        monitoring_location: Site code or list of codes (e.g., ``"cnco"``).
        dataset_id: Specific dataset ID string or list of dataset IDs.
        parameter_codes: 5-digit AQDx parameter code or list of codes.
        start_date: Inclusive start date or timestamp (interpreted in ``timezone`` if
            timezone-naive, e.g., ``"2025-01"``).
        end_date: Inclusive end date or timestamp (interpreted in ``timezone`` if
            timezone-naive, e.g., ``"2025-06"``).
        bbox: Geographic bounding box ``(min_lon, min_lat, max_lon, max_lat)`` in
            decimal degrees (WGS84 / EPSG:4326).
        columns: Which columns to return: ``"all"`` (default, 22 columns), ``"core"``
            (9 core analytical columns), or a list of column names.
        as_type: Return format: ``"pandas"`` (default, ``pandas.DataFrame``) or
            ``"arrow"`` (``pyarrow.Table``).
        timezone: IANA timezone name for ``sample_datetime`` and naive date bounds
            (defaults to ``plan.timezone``, ``ATMD_TIMEZONE``, or ``"America/Denver"``).

    Returns:
        A ``pandas.DataFrame`` (default) or ``pyarrow.Table`` with up to ``n`` rows.

    Raises:
        ValueError: If ``n`` is outside ``1..100``, ``columns`` contains an unknown
            column name, ``timezone`` is invalid, or ``plan`` is combined with filter
            arguments.

    Examples:
        ```python
        import atmd_data_tools as atmd

        # Quick schema check with no filters needed
        sample = atmd.preview(n=5)

        # Peek at a specific asset and site
        metals = atmd.preview(asset="coatts-metals", monitoring_location="cnco", n=10)
        ```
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
        timezone=timezone,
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
    timezone: str | None = None,
    refresh: bool = False,
) -> QueryPlan:
    """Estimate row count and full-file download size before running a query.

    Checks only the catalog index (no measurement data downloaded) and returns a
    reusable ``QueryPlan`` that can be passed directly into ``atmd.query(plan=...)``
    or ``atmd.export(..., plan=...)``.

    Args:
        program: Program code or list of codes (e.g., ``"SAT"``).
        asset: Asset name or list of names (e.g., ``"coatts-metals"``).
        monitoring_location: Site code or list of codes (e.g., ``"cnco"``).
        dataset_id: Specific dataset ID string or list of dataset IDs.
        parameter_codes: 5-digit AQDx parameter code or list of codes.
        start_date: Inclusive start date or timestamp (interpreted in ``timezone`` if
            timezone-naive, e.g., ``"2025-01"``).
        end_date: Inclusive end date or timestamp (interpreted in ``timezone`` if
            timezone-naive, e.g., ``"2025-06"``).
        bbox: Geographic bounding box ``(min_lon, min_lat, max_lon, max_lat)`` in
            decimal degrees (WGS84 / EPSG:4326).
        timezone: IANA timezone name for naive date bounds and carried forward into
            ``atmd.query(plan=...)`` / ``atmd.export(..., plan=...)`` (defaults to
            ``ATMD_TIMEZONE`` or ``"America/Denver"``).
        refresh: Bypass the 1-hour local catalog cache and fetch the latest index.

    Returns:
        A ``QueryPlan`` summarizing matching files, estimated rows, and estimated MB.

    Examples:
        ```python
        import atmd_data_tools as atmd

        p = atmd.plan(asset="coatts-metals", start_date="2025-01", end_date="2025-06")
        print(p)
        df = atmd.query(plan=p, columns="core")
        ```
    """
    return _get_client().plan(
        program=program,
        asset=asset,
        monitoring_location=monitoring_location,
        dataset_id=dataset_id,
        parameter_codes=parameter_codes,
        start_date=start_date,
        end_date=end_date,
        bbox=bbox,
        timezone=timezone,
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
    columns: ColumnSelection = None,
    as_type: OutputType = "pandas",
    timezone: str | None = None,
    max_mb: LimitMB = UNSET,
    max_mb_warning: LimitMB = UNSET,
) -> pd.DataFrame | pa.Table:
    """Download filtered air monitoring measurements into a pandas DataFrame.

    Pass either a ``QueryPlan`` from ``atmd.plan()`` or at least one filter argument.
    Choosing ``columns="core"`` or a custom column list downloads only those columns,
    making queries faster and smaller in memory.

    Args:
        plan: Optional ``QueryPlan`` from ``atmd.plan()``. Do not combine ``plan``
            with separate filter arguments in the same call.
        program: Program code or list of codes (e.g., ``"SAT"``).
        asset: Asset name or list of names (e.g., ``"coatts-metals"``).
        monitoring_location: Site code or list of codes (e.g., ``"cnco"``).
        dataset_id: Specific dataset ID string or list of dataset IDs.
        parameter_codes: 5-digit AQDx parameter code or list of codes (e.g.,
            ``"85102"`` or ``["45201", "45202"]``).
        start_date: Inclusive start date or timestamp (interpreted in ``timezone`` if
            timezone-naive, e.g., ``"2025-01"``).
        end_date: Inclusive end date or timestamp (interpreted in ``timezone`` if
            timezone-naive, e.g., ``"2025-06"``).
        bbox: Geographic bounding box ``(min_lon, min_lat, max_lon, max_lat)`` in
            decimal degrees (WGS84 / EPSG:4326).
        columns: Columns to download. Defaults to all 22 columns when ``None`` or
            ``"all"``. Pass ``"core"`` for the 9 core analytical columns
            (``atmd.CORE_COLUMNS``) or pass a list of specific column names.
        as_type: Return format: ``"pandas"`` (default, ``pandas.DataFrame``) or
            ``"arrow"`` (``pyarrow.Table``).
        timezone: IANA timezone name for ``sample_datetime`` and naive date bounds
            (defaults to ``plan.timezone``, ``ATMD_TIMEZONE``, or ``"America/Denver"``).
            Pass ``"UTC"`` or ``"Etc/GMT+7"`` (year-round MST) to override.
        max_mb: Safety cap on estimated full-file download size in megabytes
            (defaults to ``500.0`` MB). Pass a larger float (e.g., ``1500.0``) or
            ``None`` to allow bigger downloads.
        max_mb_warning: Estimated full-file size in megabytes above which a warning
            is shown (defaults to ``250.0`` MB). Pass ``None`` to silence warnings.

    Returns:
        A ``pandas.DataFrame`` (default) or ``pyarrow.Table`` of matching records.

    Raises:
        ATMDQueryLimitError: If no filters are provided or the estimated full-file
            size exceeds ``max_mb``.
        ValueError: If ``columns`` contains an unknown column name, ``timezone`` is
            invalid, or ``plan`` is combined with filter arguments.

    Examples:
        ```python
        import atmd_data_tools as atmd

        # Core 9 analytical columns plus quality-control flags
        df = atmd.query(
            asset="coatts-metals",
            monitoring_location="cnco",
            start_date="2025-01",
            end_date="2025-06",
            columns=[*atmd.CORE_COLUMNS, "validity_code", "qualifier_codes"],
        )
        ```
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
        timezone=timezone,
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
    timezone: str | None = None,
    max_mb: LimitMB = UNSET,
    max_mb_warning: LimitMB = UNSET,
) -> Path:
    """Save filtered air monitoring measurements directly to a ``.csv`` or ``.parquet`` file.

    Streams results straight to disk without loading the entire dataset into a
    ``pandas.DataFrame``, making it ideal for multi-month or multi-site downloads.

    Args:
        path: Output file path ending in ``.csv`` or ``.parquet``. Parent folders
            are created automatically if they do not exist.
        plan: Optional ``QueryPlan`` from ``atmd.plan()``. Do not combine ``plan``
            with separate filter arguments in the same call.
        program: Program code or list of codes (e.g., ``"SAT"``).
        asset: Asset name or list of names (e.g., ``"coatts-metals"``).
        monitoring_location: Site code or list of codes (e.g., ``"cnco"``).
        dataset_id: Specific dataset ID string or list of dataset IDs.
        parameter_codes: 5-digit AQDx parameter code or list of codes.
        start_date: Inclusive start date or timestamp (interpreted in ``timezone`` if
            timezone-naive, e.g., ``"2025"``).
        end_date: Inclusive end date or timestamp (interpreted in ``timezone`` if
            timezone-naive, e.g., ``"2025"``).
        bbox: Geographic bounding box ``(min_lon, min_lat, max_lon, max_lat)`` in
            decimal degrees (WGS84 / EPSG:4326).
        columns: Columns to export. Defaults to all 22 columns when ``None`` or
            ``"all"``. Pass ``"core"`` for the 9 core analytical columns or a list
            of specific column names.
        timezone: IANA timezone name for ``sample_datetime`` and naive date bounds
            (defaults to ``plan.timezone``, ``ATMD_TIMEZONE``, or ``"America/Denver"``).
        max_mb: Safety cap on estimated full-file download size in megabytes
            (defaults to ``500.0`` MB). Pass a larger float (e.g., ``1500.0``) or
            ``None`` for larger exports.
        max_mb_warning: Estimated full-file size in megabytes above which a warning
            is shown (defaults to ``250.0`` MB). Pass ``None`` to silence warnings.

    Returns:
        ``Path`` to the written ``.csv`` or ``.parquet`` file.

    Raises:
        ATMDQueryLimitError: If no filters are provided or estimated size exceeds
            ``max_mb``.
        ATMDQueryError: If no data matches the filters (nothing to export).
        ValueError: If ``path`` does not end in ``.csv`` or ``.parquet`` or
            ``timezone`` is invalid.

    Examples:
        ```python
        import atmd_data_tools as atmd

        atmd.export(
            "coatts_metals_2025.csv",
            asset="coatts-metals",
            start_date="2025",
            end_date="2025",
            columns="core",
        )
        ```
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
        timezone=timezone,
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
    "DEFAULT_TIMEZONE",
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
