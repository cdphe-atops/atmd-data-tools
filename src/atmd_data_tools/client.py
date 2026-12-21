"""Primary ATMDClient entrypoint tying auth, manifest discovery, and DuckDB queries together."""

from __future__ import annotations

import os
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow as pa

from atmd_data_tools._query import UNFILTERED_QUERY_ERROR_MSG, QueryEngine, _validate_mb_limit
from atmd_data_tools.auth import (
    default_cache_dir,
    default_disk_cache_enabled,
    load_saved_config,
    resolve_credentials,
)
from atmd_data_tools.config import DEFAULT_BUCKET, DEFAULT_REGION, StorageBackend
from atmd_data_tools.exceptions import ATMDQueryLimitError
from atmd_data_tools.manifest import ManifestCatalog, validate_timezone
from atmd_data_tools.models import (
    DEFAULT_MAX_MB,
    DEFAULT_MAX_MB_WARNING,
    DEFAULT_PREVIEW_ROWS,
    DEFAULT_TIMEZONE,
    UNSET,
    BackendType,
    ColumnSelection,
    Credentials,
    LimitMB,
    OutputType,
    QueryPlan,
    StorageConfig,
)


class ATMDClient:
    """Explicit client for custom size limits, local caching, timezones, or lazy aggregations.

    Most users can call the top-level functions (``atmd.search()``, ``atmd.query()``,
    ``atmd.export()``) directly without creating an ``ATMDClient``. Instantiate
    ``ATMDClient`` (ideally as a ``with`` context manager) when you need custom
    download size caps, a non-default timezone, persistent disk caching across Python
    sessions, custom credentials, or ``query_relation()``.

    Args:
        bucket: Optional storage bucket override (defaults to the published CDPHE
            ATMD data lake).
        base_url: Optional HTTPS base URL for public web mirrors (advanced).
        local_root: Optional local directory containing a downloaded mirror or test
            fixture (advanced).
        region: Optional cloud region override (defaults to ``"us-east-1"``).
        access_key: Optional explicit Access Key ID (overrides saved credentials).
        secret_key: Optional explicit Secret Access Key (overrides saved credentials).
        session_token: Optional temporary session token.
        profile: Optional named cloud CLI profile (advanced).
        cache_dir: Custom directory for local catalog and temporary query cache files.
        enable_disk_cache: Cache downloaded data blocks on disk so repeated queries
            over the same dates/sites reuse local data.
        default_timezone: Default IANA timezone name for returned timestamps and
            timezone-naive date bounds (defaults to ``ATMD_TIMEZONE`` env var or
            ``"America/Denver"``).
        default_max_mb: Default safety cap in MB for ``query()`` and ``export()`` on
            this client (defaults to ``500.0``; pass ``None`` to disable).
        default_max_mb_warning: Default warning threshold in MB on this client
            (defaults to ``250.0``; pass ``None`` to disable).

    Examples:
        ```python
        import atmd_data_tools as atmd

        with atmd.ATMDClient(default_max_mb=1000.0, enable_disk_cache=True) as client:
            df = client.query(asset="coatts-metals", start_date="2025", columns="core")
        ```
    """

    def __init__(
        self,
        *,
        bucket: str | None = None,
        base_url: str | None = None,
        local_root: str | Path | None = None,
        region: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
        session_token: str | None = None,
        profile: str | None = None,
        cache_dir: str | Path | None = None,
        enable_disk_cache: bool | None = None,
        default_timezone: str | None = None,
        default_max_mb: float | None = DEFAULT_MAX_MB,
        default_max_mb_warning: float | None = DEFAULT_MAX_MB_WARNING,
    ) -> None:
        _validate_mb_limit("default_max_mb", default_max_mb)
        _validate_mb_limit("default_max_mb_warning", default_max_mb_warning)
        raw_tz = (
            default_timezone
            if default_timezone is not None
            else (os.getenv("ATMD_TIMEZONE", "").strip() or DEFAULT_TIMEZONE)
        )
        self.default_timezone = validate_timezone(raw_tz)
        self.default_max_mb = default_max_mb
        self.default_max_mb_warning = default_max_mb_warning
        self.cache_dir = Path(cache_dir) if cache_dir is not None else default_cache_dir()
        self.enable_disk_cache = (
            default_disk_cache_enabled() if enable_disk_cache is None else enable_disk_cache
        )

        backend_type: BackendType
        if local_root is not None:
            backend_type = "local"
        elif base_url is not None:
            backend_type = "https"
        else:
            backend_type = "s3"

        saved = load_saved_config() if backend_type == "s3" else {}

        if backend_type == "s3":
            self.credentials = resolve_credentials(
                access_key=access_key,
                secret_key=secret_key,
                session_token=session_token,
                region=region,
                profile=profile,
            )
        else:
            self.credentials = Credentials(
                region=region or DEFAULT_REGION,
                source="anonymous",
            )

        resolved_bucket = (
            bucket or os.getenv("ATMD_BUCKET") or saved.get("bucket") or DEFAULT_BUCKET
        )

        self.storage = StorageBackend(
            StorageConfig(
                backend=backend_type,
                bucket=resolved_bucket,
                base_url=base_url,
                local_root=str(local_root) if local_root is not None else None,
                region=self.credentials.region,
            )
        )
        self.engine = QueryEngine(
            self.storage,
            self.credentials,
            enable_disk_cache=self.enable_disk_cache,
            disk_cache_directory=self.cache_dir / "http_blocks",
            temp_directory=self.cache_dir / "duckdb_spill",
        )
        self.catalog = ManifestCatalog(
            self.storage,
            self.credentials,
            cache_dir=self.cache_dir,
            connection_factory=self.engine.get_connection,
        )

    def __enter__(self) -> ATMDClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def close(self) -> None:
        """Close the client's underlying query engine connection and release resources."""
        self.engine.close()

    def list_programs(self, *, refresh: bool = False) -> list[str]:
        """Return sorted monitoring program codes available in the catalog.

        Args:
            refresh: Bypass the 1-hour local catalog cache and fetch the latest index.

        Returns:
            Sorted list of program codes (e.g., ``["MAT", "OMM", "SAT"]``).
        """
        return self.catalog.list_programs(refresh=refresh)

    def list_assets(
        self,
        *,
        include_unassigned: bool = False,
        refresh: bool = False,
    ) -> list[str]:
        """Return sorted monitoring asset or network names in the catalog.

        Args:
            include_unassigned: Include mobile or campaign datasets not tied to a
                single named asset.
            refresh: Bypass the 1-hour local catalog cache and fetch the latest index.

        Returns:
            Sorted list of asset names.
        """
        return self.catalog.list_assets(
            include_unassigned=include_unassigned,
            refresh=refresh,
        )

    def list_locations(
        self,
        *,
        asset: str | Sequence[str] | None = None,
        include_unassigned: bool = False,
        refresh: bool = False,
    ) -> list[str]:
        """Return sorted monitoring site codes, optionally filtered by asset.

        Args:
            asset: Filter sites to one asset name or a list of asset names.
            include_unassigned: Include datasets without a fixed monitoring site code.
            refresh: Bypass the 1-hour local catalog cache and fetch the latest index.

        Returns:
            Sorted list of monitoring location codes.
        """
        return self.catalog.list_locations(
            asset=asset,
            include_unassigned=include_unassigned,
            refresh=refresh,
        )

    def list_parameters(
        self,
        *,
        asset: str | Sequence[str] | None = None,
        monitoring_location: str | Sequence[str] | None = None,
        refresh: bool = False,
    ) -> list[str]:
        """Return sorted 5-digit AQDx parameter codes across matching datasets.

        Args:
            asset: Optional asset name or list of asset names to narrow results.
            monitoring_location: Optional site code or list of site codes to narrow results.
            refresh: Bypass the 1-hour local catalog cache and fetch the latest index.

        Returns:
            Sorted list of 5-digit AQDx parameter code strings.
        """
        return self.catalog.list_parameters(
            asset=asset,
            monitoring_location=monitoring_location,
            refresh=refresh,
        )

    def _resolve_timezone(
        self,
        timezone: str | None,
        *,
        plan: QueryPlan | None = None,
    ) -> str:
        if timezone is not None:
            return validate_timezone(timezone)
        if plan is not None and plan.timezone is not None:
            return validate_timezone(plan.timezone)
        return self.default_timezone

    def search(
        self,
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

        Args:
            program: Program code or list of codes (e.g., ``"SAT"``).
            asset: Asset name or list of names (e.g., ``"coatts-metals"``).
            monitoring_location: Site code or list of codes (e.g., ``"cnco"``).
            dataset_id: Specific dataset ID string or list of dataset IDs.
            parameter_codes: 5-digit AQDx parameter code or list of codes.
            start_date: Inclusive start date or timestamp (interpreted in ``timezone``
                if timezone-naive).
            end_date: Inclusive end date or timestamp (interpreted in ``timezone``
                if timezone-naive).
            bbox: Geographic bounding box ``(min_lon, min_lat, max_lon, max_lat)`` in
                decimal degrees (WGS84 / EPSG:4326).
            timezone: Override ``default_timezone`` for this call (e.g., ``"UTC"`` or
                ``"Etc/GMT+7"``).
            refresh: Bypass the 1-hour local catalog cache and fetch the latest index.

        Returns:
            A ``pandas.DataFrame`` summarizing matching monthly dataset slices.
        """
        return self.catalog.search(
            program=program,
            asset=asset,
            monitoring_location=monitoring_location,
            dataset_id=dataset_id,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
            timezone=self._resolve_timezone(timezone),
            refresh=refresh,
        )

    def plan(
        self,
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

        Args:
            program: Program code or list of codes (e.g., ``"SAT"``).
            asset: Asset name or list of names (e.g., ``"coatts-metals"``).
            monitoring_location: Site code or list of codes (e.g., ``"cnco"``).
            dataset_id: Specific dataset ID string or list of dataset IDs.
            parameter_codes: 5-digit AQDx parameter code or list of codes.
            start_date: Inclusive start date or timestamp (interpreted in ``timezone``
                if timezone-naive).
            end_date: Inclusive end date or timestamp (interpreted in ``timezone``
                if timezone-naive).
            bbox: Geographic bounding box ``(min_lon, min_lat, max_lon, max_lat)`` in
                decimal degrees (WGS84 / EPSG:4326).
            timezone: Override ``default_timezone`` for this plan (carried forward when
                passed into ``query(plan=...)`` or ``export(..., plan=...)``).
            refresh: Bypass the 1-hour local catalog cache and fetch the latest index.

        Returns:
            A reusable ``QueryPlan`` with file, row, and megabyte estimates.
        """
        resolved_tz = self._resolve_timezone(timezone)
        is_filtered = any(
            v is not None
            for v in (
                program,
                asset,
                monitoring_location,
                dataset_id,
                parameter_codes,
                start_date,
                end_date,
                bbox,
            )
        )
        subset = self.catalog.search(
            program=program,
            asset=asset,
            monitoring_location=monitoring_location,
            dataset_id=dataset_id,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
            timezone=resolved_tz,
            refresh=refresh,
        )
        return self.engine.plan(
            subset,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
            timezone=resolved_tz,
            is_filtered=is_filtered,
        )

    def _resolve_plan(
        self,
        *,
        plan: QueryPlan | None,
        program: str | Sequence[str] | None = None,
        asset: str | Sequence[str] | None = None,
        monitoring_location: str | Sequence[str] | None = None,
        dataset_id: str | Sequence[str] | None = None,
        parameter_codes: str | int | Sequence[str | int] | None = None,
        start_date: str | date | datetime | pd.Timestamp | None = None,
        end_date: str | date | datetime | pd.Timestamp | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        timezone: str | None = None,
        allow_unfiltered: bool = False,
    ) -> QueryPlan:
        filter_args: dict[str, object] = {
            "program": program,
            "asset": asset,
            "monitoring_location": monitoring_location,
            "dataset_id": dataset_id,
            "parameter_codes": parameter_codes,
            "start_date": start_date,
            "end_date": end_date,
            "bbox": bbox,
        }
        provided = [name for name, val in filter_args.items() if val is not None]

        if plan is not None:
            if not isinstance(plan, QueryPlan):
                raise TypeError(f"`plan` must be a QueryPlan, got {type(plan).__name__}.")
            if provided:
                raise ValueError(
                    f"Cannot combine `plan` with filter argument(s): {', '.join(provided)}. "
                    "Pass filters to `plan()` or directly to this method, not both."
                )
            return plan

        if not provided and not allow_unfiltered:
            raise ATMDQueryLimitError(UNFILTERED_QUERY_ERROR_MSG)

        return self.plan(
            program=program,
            asset=asset,
            monitoring_location=monitoring_location,
            dataset_id=dataset_id,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
            timezone=timezone,
        )

    def _resolve_limits(
        self,
        *,
        max_mb: LimitMB,
        max_mb_warning: LimitMB,
    ) -> tuple[float | None, float | None]:
        resolved_max = self.default_max_mb if max_mb is UNSET else max_mb
        resolved_warn = self.default_max_mb_warning if max_mb_warning is UNSET else max_mb_warning
        return resolved_max, resolved_warn

    def preview(
        self,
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
        """Fetch up to ``n`` sample measurement rows from a single small data file.

        Unfiltered calls are allowed and ``max_mb`` limits are bypassed because at
        most 100 rows are read from a single file.

        Args:
            n: Maximum number of sample rows to return (1 to 100; defaults to ``20``).
            plan: Optional ``QueryPlan`` from ``plan()`` (do not combine with filters).
            program: Program code or list of codes.
            asset: Asset name or list of names.
            monitoring_location: Site code or list of codes.
            dataset_id: Specific dataset ID string or list of dataset IDs.
            parameter_codes: 5-digit AQDx parameter code or list of codes.
            start_date: Inclusive start date or timestamp (interpreted in ``timezone``
                if timezone-naive).
            end_date: Inclusive end date or timestamp (interpreted in ``timezone``
                if timezone-naive).
            bbox: Geographic bounding box ``(min_lon, min_lat, max_lon, max_lat)``.
            columns: ``"all"`` (default, 22 columns), ``"core"`` (9 columns), or a
                list of column names.
            as_type: ``"pandas"`` (default) or ``"arrow"``.
            timezone: Override ``default_timezone`` (or ``plan.timezone``) for this call.

        Returns:
            A ``pandas.DataFrame`` or ``pyarrow.Table`` with up to ``n`` sample rows.
        """
        resolved = self._resolve_plan(
            plan=plan,
            program=program,
            asset=asset,
            monitoring_location=monitoring_location,
            dataset_id=dataset_id,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
            timezone=timezone,
            allow_unfiltered=True,
        )
        return self.engine.preview_from_plan(
            resolved,
            n=n,
            columns=columns,
            as_type=as_type,
            timezone=self._resolve_timezone(timezone, plan=resolved),
        )

    def query(
        self,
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
        """Download filtered air monitoring measurements into a DataFrame or Arrow Table.

        Args:
            plan: Optional ``QueryPlan`` from ``plan()`` (do not combine with filters).
            program: Program code or list of codes.
            asset: Asset name or list of names.
            monitoring_location: Site code or list of codes.
            dataset_id: Specific dataset ID string or list of dataset IDs.
            parameter_codes: 5-digit AQDx parameter code or list of codes.
            start_date: Inclusive start date or timestamp (interpreted in ``timezone``
                if timezone-naive).
            end_date: Inclusive end date or timestamp (interpreted in ``timezone``
                if timezone-naive).
            bbox: Geographic bounding box ``(min_lon, min_lat, max_lon, max_lat)``.
            columns: ``None``/``"all"`` (default, 22 columns), ``"core"`` (9 columns),
                or a list of column names.
            as_type: ``"pandas"`` (default) or ``"arrow"``.
            timezone: Override ``default_timezone`` (or ``plan.timezone``) for this call.
            max_mb: Override ``default_max_mb`` for this call (pass ``None`` to disable).
            max_mb_warning: Override ``default_max_mb_warning`` for this call.

        Returns:
            A ``pandas.DataFrame`` (default) or ``pyarrow.Table`` of matching records.
        """
        resolved = self._resolve_plan(
            plan=plan,
            program=program,
            asset=asset,
            monitoring_location=monitoring_location,
            dataset_id=dataset_id,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
            timezone=timezone,
        )
        resolved_max, resolved_warn = self._resolve_limits(
            max_mb=max_mb,
            max_mb_warning=max_mb_warning,
        )
        return self.engine.query_from_plan(
            resolved,
            columns=columns,
            as_type=as_type,
            timezone=self._resolve_timezone(timezone, plan=resolved),
            max_mb=resolved_max,
            max_mb_warning=resolved_warn,
        )

    def query_relation(
        self,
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
    ) -> duckdb.DuckDBPyRelation:
        """Return a lazy DuckDB relation for engine-side filtering or aggregation.

        Advanced method for summarizing large slices before converting the final
        result to pandas via ``.df()``. Keep the ``ATMDClient`` open until ``.df()``
        or ``.to_arrow_table()`` has been called.

        Args:
            plan: Optional ``QueryPlan`` from ``plan()`` (do not combine with filters).
            program: Program code or list of codes.
            asset: Asset name or list of names.
            monitoring_location: Site code or list of codes.
            dataset_id: Specific dataset ID string or list of dataset IDs.
            parameter_codes: 5-digit AQDx parameter code or list of codes.
            start_date: Inclusive start date or timestamp (interpreted in ``timezone``
                if timezone-naive).
            end_date: Inclusive end date or timestamp (interpreted in ``timezone``
                if timezone-naive).
            bbox: Geographic bounding box ``(min_lon, min_lat, max_lon, max_lat)``.
            columns: ``None``/``"all"`` (default, 22 columns), ``"core"`` (9 columns),
                or a list of column names.
            timezone: Override ``default_timezone`` (or ``plan.timezone``) for this call.
            max_mb: Override ``default_max_mb`` for this call (pass ``None`` to disable).
            max_mb_warning: Override ``default_max_mb_warning`` for this call.

        Returns:
            A lazy ``duckdb.DuckDBPyRelation`` ready for ``.filter()`` / ``.aggregate()``.
        """
        resolved = self._resolve_plan(
            plan=plan,
            program=program,
            asset=asset,
            monitoring_location=monitoring_location,
            dataset_id=dataset_id,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
            timezone=timezone,
        )
        resolved_max, resolved_warn = self._resolve_limits(
            max_mb=max_mb,
            max_mb_warning=max_mb_warning,
        )
        return self.engine.query_relation_from_plan(
            resolved,
            columns=columns,
            timezone=self._resolve_timezone(timezone, plan=resolved),
            max_mb=resolved_max,
            max_mb_warning=resolved_warn,
        )

    def export(
        self,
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

        Args:
            path: Output file path ending in ``.csv`` or ``.parquet``.
            plan: Optional ``QueryPlan`` from ``plan()`` (do not combine with filters).
            program: Program code or list of codes.
            asset: Asset name or list of names.
            monitoring_location: Site code or list of codes.
            dataset_id: Specific dataset ID string or list of dataset IDs.
            parameter_codes: 5-digit AQDx parameter code or list of codes.
            start_date: Inclusive start date or timestamp (interpreted in ``timezone``
                if timezone-naive).
            end_date: Inclusive end date or timestamp (interpreted in ``timezone``
                if timezone-naive).
            bbox: Geographic bounding box ``(min_lon, min_lat, max_lon, max_lat)``.
            columns: ``None``/``"all"`` (default, 22 columns), ``"core"`` (9 columns),
                or a list of column names.
            timezone: Override ``default_timezone`` (or ``plan.timezone``) for this call.
            max_mb: Override ``default_max_mb`` for this call (pass ``None`` to disable).
            max_mb_warning: Override ``default_max_mb_warning`` for this call.

        Returns:
            ``Path`` to the written ``.csv`` or ``.parquet`` file.
        """
        resolved = self._resolve_plan(
            plan=plan,
            program=program,
            asset=asset,
            monitoring_location=monitoring_location,
            dataset_id=dataset_id,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
            timezone=timezone,
        )
        resolved_max, resolved_warn = self._resolve_limits(
            max_mb=max_mb,
            max_mb_warning=max_mb_warning,
        )
        return self.engine.export_from_plan(
            resolved,
            path,
            columns=columns,
            timezone=self._resolve_timezone(timezone, plan=resolved),
            max_mb=resolved_max,
            max_mb_warning=resolved_warn,
        )
