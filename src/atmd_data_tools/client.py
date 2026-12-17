"""Primary ATMDClient entrypoint tying auth, manifest discovery, and DuckDB queries together."""

from __future__ import annotations

import os
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow as pa

from atmd_data_tools.auth import (
    default_cache_dir,
    default_disk_cache_enabled,
    load_saved_config,
    resolve_credentials,
)
from atmd_data_tools.config import DEFAULT_BUCKET, DEFAULT_REGION, StorageBackend
from atmd_data_tools.exceptions import ATMDQueryLimitError
from atmd_data_tools.manifest import ManifestCatalog
from atmd_data_tools.models import (
    DEFAULT_MAX_MB,
    DEFAULT_MAX_MB_WARNING,
    DEFAULT_PREVIEW_ROWS,
    UNSET,
    BackendType,
    ColumnSelection,
    Credentials,
    LimitMB,
    OutputType,
    QueryPlan,
    StorageConfig,
)
from atmd_data_tools.query import UNFILTERED_QUERY_ERROR_MSG, QueryEngine, _validate_mb_limit


class ATMDClient:
    """Client for discovering and querying the ATMD AQDx v3 data lake."""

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
        default_max_mb: float | None = DEFAULT_MAX_MB,
        default_max_mb_warning: float | None = DEFAULT_MAX_MB_WARNING,
    ) -> None:
        _validate_mb_limit("default_max_mb", default_max_mb)
        _validate_mb_limit("default_max_mb_warning", default_max_mb_warning)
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
        self.engine.close()

    def list_programs(self, *, refresh: bool = False) -> list[str]:
        """Return sorted unique program identifiers in the catalog."""
        return self.catalog.list_programs(refresh=refresh)

    def list_assets(
        self,
        *,
        include_unassigned: bool = False,
        refresh: bool = False,
    ) -> list[str]:
        """Return sorted unique asset names in the catalog."""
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
        """Return sorted unique monitoring location codes, optionally filtered by asset."""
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
        """Return sorted unique AQDx parameter codes across matching partitions."""
        return self.catalog.list_parameters(
            asset=asset,
            monitoring_location=monitoring_location,
            refresh=refresh,
        )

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
        return self.catalog.search(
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
        refresh: bool = False,
    ) -> QueryPlan:
        """Build a reusable QueryPlan estimating partitions, files, rows, and size."""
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
            refresh=refresh,
        )
        return self.engine.plan(
            subset,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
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
    ) -> pd.DataFrame | pa.Table:
        """Read up to ``n`` sample rows from the smallest matching partition file.

        Unlike ``query()``, unfiltered calls are allowed and ``max_mb`` guardrails are
        bypassed because at most one Parquet file is sampled with ``LIMIT n``. Defaults
        to ``columns="all"`` for schema discovery; pass ``"core"`` or a sequence of
        column names to project a subset.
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
            allow_unfiltered=True,
        )
        return self.engine.preview_from_plan(
            resolved,
            n=n,
            columns=columns,
            as_type=as_type,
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
        max_mb: LimitMB = UNSET,
        max_mb_warning: LimitMB = UNSET,
    ) -> pd.DataFrame | pa.Table:
        """Execute a pruned query and return a Pandas DataFrame or PyArrow Table.

        Pass either a pre-computed ``plan`` from ``plan()`` or filter arguments directly.
        Pass ``columns="core"`` or a sequence of column names to reduce download bytes
        (defaults to all columns when ``columns=None`` or ``columns="all"``).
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
        )
        resolved_max, resolved_warn = self._resolve_limits(
            max_mb=max_mb,
            max_mb_warning=max_mb_warning,
        )
        return self.engine.query_from_plan(
            resolved,
            columns=columns,
            as_type=as_type,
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
        max_mb: LimitMB = UNSET,
        max_mb_warning: LimitMB = UNSET,
    ) -> duckdb.DuckDBPyRelation:
        """Return a lazy DuckDB relation over the pruned Parquet files.

        Pass ``columns="core"`` or a sequence of column names to project a subset
        (defaults to all columns when ``columns=None`` or ``columns="all"``).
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
        )
        resolved_max, resolved_warn = self._resolve_limits(
            max_mb=max_mb,
            max_mb_warning=max_mb_warning,
        )
        return self.engine.query_relation_from_plan(
            resolved,
            columns=columns,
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
        max_mb: LimitMB = UNSET,
        max_mb_warning: LimitMB = UNSET,
    ) -> Path:
        """Stream query results directly to a local ``.parquet`` or ``.csv`` file.

        Pass either a pre-computed ``plan`` from ``plan()`` or filter arguments directly.
        Pass ``columns="core"`` or a sequence of column names to reduce download bytes
        (defaults to all columns when ``columns=None`` or ``columns="all"``).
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
        )
        resolved_max, resolved_warn = self._resolve_limits(
            max_mb=max_mb,
            max_mb_warning=max_mb_warning,
        )
        return self.engine.export_from_plan(
            resolved,
            path,
            columns=columns,
            max_mb=resolved_max,
            max_mb_warning=resolved_warn,
        )
