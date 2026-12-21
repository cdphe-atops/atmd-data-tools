"""DuckDB query builder, query planner, and out-of-core exporter."""

from __future__ import annotations

import warnings
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from atmd_data_tools.auth import configure_duckdb_connection, translate_duckdb_error
from atmd_data_tools.config import StorageBackend
from atmd_data_tools.exceptions import ATMDQueryError, ATMDQueryLimitError
from atmd_data_tools.manifest import (
    normalize_pandas_datetimes,
    parse_bound_timestamp,
    validate_timezone,
)
from atmd_data_tools.models import (
    ALL_COLUMNS,
    CORE_COLUMNS,
    DEFAULT_MAX_MB,
    DEFAULT_MAX_MB_WARNING,
    DEFAULT_PREVIEW_ROWS,
    DEFAULT_TIMEZONE,
    HIVE_DEFAULT_PARTITION,
    HIVE_PARTITION_COLUMNS,
    MAX_PREVIEW_ROWS,
    ColumnSelection,
    Credentials,
    OutputType,
    QueryPlan,
)

ALLOWED_COLUMNS: frozenset[str] = frozenset((*HIVE_PARTITION_COLUMNS, *ALL_COLUMNS))
DEFAULT_SELECT_COLUMNS: tuple[str, ...] = ALL_COLUMNS
_SENTINEL_COLUMNS: frozenset[str] = frozenset({"asset", "monitoring_location"})
_EXPORT_BATCH_SIZE: int = 65_536

UNFILTERED_QUERY_ERROR_MSG = (
    "Unfiltered queries are not allowed. Use preview() to inspect sample rows and "
    "column names, plan() to check lake-wide metadata, or specify at least one filter "
    "(program, asset, monitoring_location, dataset_id, parameter_codes, start_date, "
    "end_date, or bbox)."
)


def _sql_literal(value: str) -> str:
    """Escape single quotes for DuckDB SQL string literals."""
    return "'" + value.replace("'", "''") + "'"


def _validate_mb_limit(name: str, value: float | None) -> None:
    """Validate that a megabyte threshold is None or non-negative."""
    if value is not None and value < 0:
        raise ValueError(f"`{name}` must be >= 0 or None, got {value}.")


def _validate_preview_rows(n: int) -> int:
    """Validate that preview row count is an integer within [1, MAX_PREVIEW_ROWS]."""
    if isinstance(n, bool) or not isinstance(n, int):
        raise ValueError(f"`n` must be an integer between 1 and {MAX_PREVIEW_ROWS}, got {n!r}.")
    if n < 1 or n > MAX_PREVIEW_ROWS:
        raise ValueError(f"`n` must be between 1 and {MAX_PREVIEW_ROWS}, got {n}.")
    return n


def _set_duckdb_timezone(con: duckdb.DuckDBPyConnection, timezone: str) -> None:
    """Set DuckDB's session TimeZone, loading the icu extension if needed."""
    literal = _sql_literal(timezone)
    try:
        con.execute(f"SET TimeZone = {literal};")
    except duckdb.Error:
        con.execute("INSTALL icu; LOAD icu;")
        con.execute(f"SET TimeZone = {literal};")


def _empty_pandas_frame(columns: Sequence[str], timezone: str) -> pd.DataFrame:
    """Build an empty pandas DataFrame with ``datetime64[us, <timezone>]`` for sample_datetime."""
    data: dict[str, pd.Series] = {}
    for col in columns:
        if col == "sample_datetime":
            data[col] = pd.Series([], dtype=pd.DatetimeTZDtype(unit="us", tz=timezone))
        else:
            data[col] = pd.Series([], dtype="object")
    return pd.DataFrame(data)


def _empty_arrow_table(columns: Sequence[str], timezone: str) -> pa.Table:
    """Build an empty PyArrow Table with ``timestamp[us, tz=<timezone>]`` for sample_datetime."""
    arrays: dict[str, pa.Array] = {}
    for col in columns:
        if col == "sample_datetime":
            arrays[col] = pa.array([], type=pa.timestamp("us", tz=timezone))
        else:
            arrays[col] = pa.array([], type=pa.null())
    return pa.table(arrays)


def _arrow_schema_with_timezone(schema: pa.Schema, timezone: str) -> pa.Schema:
    """Return a PyArrow Schema where sample_datetime has type ``timestamp[us, tz=<timezone>]``."""
    idx = schema.get_field_index("sample_datetime")
    if idx == -1:
        return schema
    field = schema.field(idx)
    return schema.set(
        idx,
        pa.field("sample_datetime", pa.timestamp("us", tz=timezone), nullable=field.nullable),
    )


def normalize_arrow_datetimes(
    table: pa.Table,
    *,
    column: str = "sample_datetime",
    timezone: str = DEFAULT_TIMEZONE,
) -> pa.Table:
    """Ensure ``column`` has exact Arrow type ``timestamp[us, tz=<timezone>]``.

    Redshift Parquet UNLOAD writes UTC microseconds as naive ``timestamp[us]``.
    Reinterpreting the underlying UTC epoch buffers attaches ``tz=<timezone>``
    with zero copy while preserving exact instants.
    """
    resolved_tz = validate_timezone(timezone)
    idx = table.schema.get_field_index(column)
    if idx == -1:
        return table

    field = table.schema.field(idx)
    target_type = pa.timestamp("us", tz=resolved_tz)
    col = table.column(idx)

    if pa.types.is_null(field.type) or table.num_rows == 0:
        retyped = pa.chunked_array([pa.array([], type=target_type)], type=target_type)
    elif isinstance(field.type, pa.TimestampType):
        if field.type.unit == "us" and field.type.tz == resolved_tz:
            return table
        us_col = (
            col if field.type.unit == "us" else pc.cast(col, pa.timestamp("us", tz=field.type.tz))
        )
        chunks = [
            pa.Array.from_buffers(
                target_type,
                len(chunk),
                chunk.buffers(),
                chunk.null_count,
                chunk.offset,
            )
            for chunk in us_col.chunks
        ]
        retyped = pa.chunked_array(chunks, type=target_type)
    else:
        raise TypeError(f"Expected timestamp type for {column!r}, got {field.type}.")

    return table.set_column(
        idx,
        pa.field(column, target_type, nullable=field.nullable),
        retyped,
    )


def _enforce_guardrails(
    plan: QueryPlan,
    *,
    max_mb: float | None,
    max_mb_warning: float | None,
    stacklevel: int = 3,
) -> None:
    """Block unfiltered or oversized queries before DuckDB touches remote storage."""
    _validate_mb_limit("max_mb", max_mb)
    _validate_mb_limit("max_mb_warning", max_mb_warning)

    if not plan.is_filtered:
        raise ATMDQueryLimitError(UNFILTERED_QUERY_ERROR_MSG)

    if plan.file_count == 0:
        return

    if max_mb is not None and plan.estimated_mb > max_mb:
        raise ATMDQueryLimitError(
            f"{plan} exceeds max_mb={max_mb:.1f} MB (based on full-file sizes). "
            "Use preview() to inspect sample rows, narrow your filters, "
            "pass columns='core' or columns=[...] to reduce actual download bytes, "
            "or pass max_mb=None only if you need the full download."
        )

    if max_mb_warning is not None and plan.estimated_mb > max_mb_warning:
        warnings.warn(
            f"{plan} exceeds max_mb_warning={max_mb_warning:.1f} MB. "
            "Note: estimated_mb reflects full-file sizes; passing columns='core' or "
            "columns=[...] substantially reduces actual download bytes. "
            "Consider narrowing filters, inspecting with plan(), or streaming to disk "
            "with export().",
            UserWarning,
            stacklevel=stacklevel,
        )


def _normalize_parameter_codes(
    parameter_codes: str | int | Sequence[str | int] | None,
) -> tuple[str, ...] | None:
    """Normalize parameter_codes into a deduplicated tuple of stripped strings."""
    if parameter_codes is None:
        return None
    if isinstance(parameter_codes, str | int):
        cleaned = str(parameter_codes).strip()
        return (cleaned,) if cleaned else None
    codes = tuple(dict.fromkeys(str(c).strip() for c in parameter_codes if str(c).strip()))
    return codes or None


def _normalize_bbox(
    bbox: tuple[float, float, float, float] | None,
) -> tuple[float, float, float, float] | None:
    """Validate and normalize a spatial bounding box into a 4-tuple of floats."""
    if bbox is None:
        return None
    if len(bbox) != 4:
        raise ValueError("bbox must be a 4-tuple: (min_lon, min_lat, max_lon, max_lat).")
    min_lon, min_lat, max_lon, max_lat = (float(v) for v in bbox)
    if min_lon > max_lon or min_lat > max_lat:
        raise ValueError("Invalid bbox: expected min_lon <= max_lon and min_lat <= max_lat.")
    return (min_lon, min_lat, max_lon, max_lat)


def _resolve_manifest_urls(
    manifest_subset: pd.DataFrame,
    backend: StorageBackend,
) -> tuple[str, ...]:
    """Resolve exact Parquet file URIs from a manifest DataFrame."""
    if manifest_subset.empty:
        return ()

    urls: list[str] = []
    for raw_prefix, raw_file_names in zip(
        manifest_subset["path_prefix"],
        manifest_subset["file_names"],
        strict=True,
    ):
        prefix = str(raw_prefix).strip().rstrip("/")
        raw_files = str(raw_file_names).strip()
        if not prefix or not raw_files:
            continue
        for file_name in raw_files.split("|"):
            cleaned = file_name.strip().lstrip("/")
            if cleaned:
                urls.append(backend.resolve_path(f"{prefix}/{cleaned}"))
    return tuple(urls)


def _select_preview_url(
    manifest_subset: pd.DataFrame,
    backend: StorageBackend,
) -> str | None:
    """Return a single Parquet URI from the smallest non-empty partition."""
    if manifest_subset.empty:
        return None

    has_files = manifest_subset["path_prefix"].astype(str).str.strip().ne("") & manifest_subset[
        "file_names"
    ].astype(str).str.strip().ne("")
    candidates = manifest_subset.loc[has_files]
    if candidates.empty:
        return None

    non_empty = candidates.loc[candidates["record_count"] > 0]
    pool = non_empty if not non_empty.empty else candidates
    ordered = pool.sort_values(
        by=["total_size_bytes", "file_count"],
        ascending=[True, True],
        kind="mergesort",
    )

    for row in ordered.itertuples(index=False):
        prefix = str(row.path_prefix).strip().rstrip("/")
        for file_name in str(row.file_names).strip().split("|"):
            cleaned = file_name.strip().lstrip("/")
            if cleaned:
                return backend.resolve_path(f"{prefix}/{cleaned}")
    return None


def _validate_columns(columns: ColumnSelection) -> tuple[str, ...]:
    """Validate and deduplicate requested column presets or names against the AQDx v3 schema."""
    if columns is None:
        return DEFAULT_SELECT_COLUMNS

    if isinstance(columns, str):
        if columns == "all":
            return ALL_COLUMNS
        if columns == "core":
            return CORE_COLUMNS
        raise ValueError(
            f"Unknown column preset {columns!r}. "
            "Use 'core', 'all', or pass a sequence of column names "
            "(e.g., columns=['sample_datetime', 'parameter_value'])."
        )

    cleaned = tuple(dict.fromkeys(col.strip() for col in columns if col.strip()))
    if not cleaned:
        raise ValueError("`columns` must contain at least one column name.")

    invalid = [col for col in cleaned if col not in ALLOWED_COLUMNS]
    if invalid:
        raise ValueError(
            f"Unknown column(s): {', '.join(invalid)}. "
            f"Valid columns: {', '.join(sorted(ALLOWED_COLUMNS))}."
        )
    return cleaned


def _build_select_clause(
    columns: Sequence[str],
    *,
    project_timestamptz: bool = False,
) -> str:
    """Build the SELECT projection, normalizing Hive default sentinels back to NULL.

    When ``project_timestamptz=True`` (used for lazy ``DuckDBPyRelation`` outputs),
    naive-UTC ``sample_datetime`` columns from Redshift UNLOAD are projected as
    ``TIMESTAMPTZ`` so DuckDB materializes them in the active session timezone.
    """
    parts: list[str] = []
    for col in columns:
        if col in _SENTINEL_COLUMNS:
            parts.append(f"NULLIF({col}, '{HIVE_DEFAULT_PARTITION}') AS {col}")
        elif col == "sample_datetime" and project_timestamptz:
            parts.append("(sample_datetime AT TIME ZONE 'UTC') AS sample_datetime")
        else:
            parts.append(col)
    return ", ".join(parts)


def _to_naive_utc_datetime(ts: pd.Timestamp) -> datetime:
    """Convert a tz-aware Timestamp to naive UTC datetime for Parquet row-group pushdown."""
    return ts.tz_convert("UTC").tz_localize(None).to_pydatetime()


def _build_where_clause(
    *,
    parameter_codes: str | int | Sequence[str | int] | None = None,
    start_date: str | date | datetime | pd.Timestamp | None = None,
    end_date: str | date | datetime | pd.Timestamp | None = None,
    bbox: tuple[float, float, float, float] | None = None,
    timezone: str = DEFAULT_TIMEZONE,
) -> tuple[str, list[Any]]:
    """Build a parameterized WHERE clause and bound parameter list."""
    clauses: list[str] = []
    params: list[Any] = []

    codes = _normalize_parameter_codes(parameter_codes)
    if codes:
        placeholders = ", ".join("?" for _ in codes)
        clauses.append(f"TRIM(CAST(parameter_code AS VARCHAR)) IN ({placeholders})")
        params.extend(codes)

    if start_date is not None:
        start_ts = parse_bound_timestamp(start_date, is_end=False, timezone=timezone)
        clauses.append("sample_datetime >= ?")
        params.append(_to_naive_utc_datetime(start_ts))

    if end_date is not None:
        end_ts = parse_bound_timestamp(end_date, is_end=True, timezone=timezone)
        clauses.append("sample_datetime <= ?")
        params.append(_to_naive_utc_datetime(end_ts))

    resolved_bbox = _normalize_bbox(bbox)
    if resolved_bbox is not None:
        min_lon, min_lat, max_lon, max_lat = resolved_bbox
        clauses.append("longitude >= ? AND longitude <= ?")
        clauses.append("latitude >= ? AND latitude <= ?")
        params.extend([min_lon, max_lon, min_lat, max_lat])

    if not clauses:
        return "", params
    return "WHERE " + " AND ".join(clauses), params


def _build_query_sql(
    file_urls: Sequence[str],
    *,
    columns: ColumnSelection = None,
    parameter_codes: str | int | Sequence[str | int] | None = None,
    start_date: str | date | datetime | pd.Timestamp | None = None,
    end_date: str | date | datetime | pd.Timestamp | None = None,
    bbox: tuple[float, float, float, float] | None = None,
    timezone: str = DEFAULT_TIMEZONE,
    project_timestamptz: bool = False,
    limit: int | None = None,
) -> tuple[str, list[Any], tuple[str, ...]]:
    """Assemble the complete DuckDB SELECT statement and parameters."""
    selected = _validate_columns(columns)
    select_clause = _build_select_clause(selected, project_timestamptz=project_timestamptz)
    url_list = ", ".join(_sql_literal(url) for url in file_urls)
    where_clause, params = _build_where_clause(
        parameter_codes=parameter_codes,
        start_date=start_date,
        end_date=end_date,
        bbox=bbox,
        timezone=timezone,
    )
    limit_clause = f"LIMIT {limit}" if limit is not None else ""
    sql = " ".join(
        part
        for part in (
            f"SELECT {select_clause}",
            f"FROM read_parquet([{url_list}], hive_partitioning=true, union_by_name=true)",
            where_clause,
            limit_clause,
        )
        if part
    )
    return sql, params, selected


class QueryEngine:
    """Executes pruned AQDx v3 queries over DuckDB."""

    def __init__(
        self,
        backend: StorageBackend,
        credentials: Credentials,
        *,
        enable_disk_cache: bool = False,
        disk_cache_directory: str | Path | None = None,
        temp_directory: str | Path | None = None,
        max_temp_directory_size: str | None = None,
    ) -> None:
        self.backend = backend
        self.credentials = credentials
        self.enable_disk_cache = enable_disk_cache
        self.disk_cache_directory = (
            Path(disk_cache_directory) if disk_cache_directory is not None else None
        )
        self.temp_directory = Path(temp_directory) if temp_directory is not None else None
        self.max_temp_directory_size = max_temp_directory_size
        self._con: duckdb.DuckDBPyConnection | None = None

    def get_connection(self) -> duckdb.DuckDBPyConnection:
        """Return the lazily initialized, configured DuckDB connection for this engine."""
        if self._con is None:
            con = duckdb.connect()
            try:
                configure_duckdb_connection(
                    con,
                    self.backend,
                    self.credentials,
                    enable_spill=True,
                    enable_disk_cache=self.enable_disk_cache,
                    disk_cache_directory=self.disk_cache_directory,
                    temp_directory=self.temp_directory,
                    max_temp_directory_size=self.max_temp_directory_size,
                )
            except Exception as exc:
                con.close()
                raise translate_duckdb_error(exc, self.backend, self.credentials) from exc
            self._con = con
        return self._con

    def close(self) -> None:
        """Close the underlying DuckDB connection if open."""
        if self._con is not None:
            self._con.close()
            self._con = None

    def plan(
        self,
        manifest_subset: pd.DataFrame,
        *,
        parameter_codes: str | int | Sequence[str | int] | None = None,
        start_date: str | date | datetime | pd.Timestamp | None = None,
        end_date: str | date | datetime | pd.Timestamp | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        timezone: str = DEFAULT_TIMEZONE,
        is_filtered: bool | None = None,
    ) -> QueryPlan:
        """Build a reusable QueryPlan estimating partitions, files, rows, and size."""
        resolved_tz = validate_timezone(timezone)
        resolved_params = _normalize_parameter_codes(parameter_codes)
        resolved_start = (
            parse_bound_timestamp(start_date, is_end=False, timezone=resolved_tz).isoformat()
            if start_date is not None
            else None
        )
        resolved_end = (
            parse_bound_timestamp(end_date, is_end=True, timezone=resolved_tz).isoformat()
            if end_date is not None
            else None
        )
        resolved_bbox = _normalize_bbox(bbox)
        filtered = (
            is_filtered
            if is_filtered is not None
            else any(
                v is not None
                for v in (resolved_params, resolved_start, resolved_end, resolved_bbox)
            )
        )

        if manifest_subset.empty:
            return QueryPlan(
                partition_count=0,
                file_count=0,
                estimated_rows=0,
                estimated_bytes=0,
                file_urls=(),
                preview_file_url=None,
                parameter_codes=resolved_params,
                start_date=resolved_start,
                end_date=resolved_end,
                bbox=resolved_bbox,
                timezone=resolved_tz,
                is_filtered=filtered,
            )

        urls = _resolve_manifest_urls(manifest_subset, self.backend)
        return QueryPlan(
            partition_count=len(manifest_subset),
            file_count=len(urls),
            estimated_rows=int(manifest_subset["record_count"].to_numpy().sum()),
            estimated_bytes=int(manifest_subset["total_size_bytes"].to_numpy().sum()),
            file_urls=urls,
            preview_file_url=_select_preview_url(manifest_subset, self.backend),
            parameter_codes=resolved_params,
            start_date=resolved_start,
            end_date=resolved_end,
            bbox=resolved_bbox,
            timezone=resolved_tz,
            is_filtered=filtered,
        )

    def preview_from_plan(
        self,
        plan: QueryPlan,
        *,
        n: int = DEFAULT_PREVIEW_ROWS,
        columns: ColumnSelection = "all",
        as_type: OutputType = "pandas",
        timezone: str | None = None,
    ) -> pd.DataFrame | pa.Table:
        """Read up to ``n`` sample rows from a single Parquet file in ``plan``."""
        if as_type not in ("pandas", "arrow"):
            raise ValueError(f"Unsupported as_type={as_type!r}. Expected 'pandas' or 'arrow'.")

        resolved_tz = validate_timezone(timezone or plan.timezone or DEFAULT_TIMEZONE)
        row_limit = _validate_preview_rows(n)
        selected = _validate_columns(columns)
        target_url = plan.preview_file_url or (plan.file_urls[0] if plan.file_urls else None)

        if target_url is None:
            if as_type == "arrow":
                return _empty_arrow_table(selected, resolved_tz)
            return _empty_pandas_frame(selected, resolved_tz)

        sql, params, _ = _build_query_sql(
            (target_url,),
            columns=selected,
            parameter_codes=plan.parameter_codes,
            start_date=plan.start_date,
            end_date=plan.end_date,
            bbox=plan.bbox,
            timezone=resolved_tz,
            project_timestamptz=False,
            limit=row_limit,
        )
        con = self.get_connection()
        try:
            con.execute("SET TimeZone = 'UTC';")
            rel = con.sql(sql, params=params)
            if as_type == "arrow":
                return normalize_arrow_datetimes(rel.to_arrow_table(), timezone=resolved_tz)
            return normalize_pandas_datetimes(rel.df(), timezone=resolved_tz)
        except Exception as exc:
            raise translate_duckdb_error(exc, self.backend, self.credentials) from exc

    def preview(
        self,
        manifest_subset: pd.DataFrame,
        *,
        n: int = DEFAULT_PREVIEW_ROWS,
        columns: ColumnSelection = "all",
        parameter_codes: str | int | Sequence[str | int] | None = None,
        start_date: str | date | datetime | pd.Timestamp | None = None,
        end_date: str | date | datetime | pd.Timestamp | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        as_type: OutputType = "pandas",
        timezone: str = DEFAULT_TIMEZONE,
    ) -> pd.DataFrame | pa.Table:
        """Read up to ``n`` sample rows from the smallest matching Parquet file."""
        resolved_tz = validate_timezone(timezone)
        plan = self.plan(
            manifest_subset,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
            timezone=resolved_tz,
        )
        return self.preview_from_plan(
            plan,
            n=n,
            columns=columns,
            as_type=as_type,
            timezone=resolved_tz,
        )

    def query_relation_from_plan(
        self,
        plan: QueryPlan,
        *,
        columns: ColumnSelection = None,
        timezone: str | None = None,
        max_mb: float | None = DEFAULT_MAX_MB,
        max_mb_warning: float | None = DEFAULT_MAX_MB_WARNING,
    ) -> duckdb.DuckDBPyRelation:
        """Return a lazy DuckDB relation for an existing QueryPlan."""
        _enforce_guardrails(plan, max_mb=max_mb, max_mb_warning=max_mb_warning)
        resolved_tz = validate_timezone(timezone or plan.timezone or DEFAULT_TIMEZONE)
        selected = _validate_columns(columns)
        con = self.get_connection()

        try:
            _set_duckdb_timezone(con, resolved_tz)
            if plan.file_count == 0:
                null_cols = ", ".join(
                    "CAST(NULL AS TIMESTAMPTZ) AS sample_datetime"
                    if col == "sample_datetime"
                    else f"CAST(NULL AS VARCHAR) AS {col}"
                    for col in selected
                )
                return con.sql(f"SELECT {null_cols} WHERE FALSE")

            sql, params, _ = _build_query_sql(
                plan.file_urls,
                columns=selected,
                parameter_codes=plan.parameter_codes,
                start_date=plan.start_date,
                end_date=plan.end_date,
                bbox=plan.bbox,
                timezone=resolved_tz,
                project_timestamptz=True,
            )
            return con.sql(sql, params=params)
        except Exception as exc:
            raise translate_duckdb_error(exc, self.backend, self.credentials) from exc

    def query_relation(
        self,
        manifest_subset: pd.DataFrame,
        *,
        columns: ColumnSelection = None,
        parameter_codes: str | int | Sequence[str | int] | None = None,
        start_date: str | date | datetime | pd.Timestamp | None = None,
        end_date: str | date | datetime | pd.Timestamp | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        timezone: str = DEFAULT_TIMEZONE,
        max_mb: float | None = DEFAULT_MAX_MB,
        max_mb_warning: float | None = DEFAULT_MAX_MB_WARNING,
    ) -> duckdb.DuckDBPyRelation:
        """Return a lazy DuckDB relation over the pruned Parquet files."""
        resolved_tz = validate_timezone(timezone)
        plan = self.plan(
            manifest_subset,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
            timezone=resolved_tz,
        )
        return self.query_relation_from_plan(
            plan,
            columns=columns,
            timezone=resolved_tz,
            max_mb=max_mb,
            max_mb_warning=max_mb_warning,
        )

    def query_from_plan(
        self,
        plan: QueryPlan,
        *,
        columns: ColumnSelection = None,
        as_type: OutputType = "pandas",
        timezone: str | None = None,
        max_mb: float | None = DEFAULT_MAX_MB,
        max_mb_warning: float | None = DEFAULT_MAX_MB_WARNING,
    ) -> pd.DataFrame | pa.Table:
        """Execute an existing QueryPlan and materialize results as Pandas or PyArrow."""
        if as_type not in ("pandas", "arrow"):
            raise ValueError(f"Unsupported as_type={as_type!r}. Expected 'pandas' or 'arrow'.")

        resolved_tz = validate_timezone(timezone or plan.timezone or DEFAULT_TIMEZONE)
        selected = _validate_columns(columns)
        _enforce_guardrails(plan, max_mb=max_mb, max_mb_warning=max_mb_warning)

        if plan.file_count == 0:
            if as_type == "arrow":
                return _empty_arrow_table(selected, resolved_tz)
            return _empty_pandas_frame(selected, resolved_tz)

        sql, params, _ = _build_query_sql(
            plan.file_urls,
            columns=selected,
            parameter_codes=plan.parameter_codes,
            start_date=plan.start_date,
            end_date=plan.end_date,
            bbox=plan.bbox,
            timezone=resolved_tz,
            project_timestamptz=False,
        )
        con = self.get_connection()
        try:
            con.execute("SET TimeZone = 'UTC';")
            rel = con.sql(sql, params=params)
            if as_type == "arrow":
                return normalize_arrow_datetimes(rel.to_arrow_table(), timezone=resolved_tz)
            return normalize_pandas_datetimes(rel.df(), timezone=resolved_tz)
        except Exception as exc:
            raise translate_duckdb_error(exc, self.backend, self.credentials) from exc

    def query(
        self,
        manifest_subset: pd.DataFrame,
        *,
        columns: ColumnSelection = None,
        parameter_codes: str | int | Sequence[str | int] | None = None,
        start_date: str | date | datetime | pd.Timestamp | None = None,
        end_date: str | date | datetime | pd.Timestamp | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        as_type: OutputType = "pandas",
        timezone: str = DEFAULT_TIMEZONE,
        max_mb: float | None = DEFAULT_MAX_MB,
        max_mb_warning: float | None = DEFAULT_MAX_MB_WARNING,
    ) -> pd.DataFrame | pa.Table:
        """Execute a pruned query and materialize results as a DataFrame or PyArrow Table."""
        resolved_tz = validate_timezone(timezone)
        plan = self.plan(
            manifest_subset,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
            timezone=resolved_tz,
        )
        return self.query_from_plan(
            plan,
            columns=columns,
            as_type=as_type,
            timezone=resolved_tz,
            max_mb=max_mb,
            max_mb_warning=max_mb_warning,
        )

    def export_from_plan(
        self,
        plan: QueryPlan,
        path: str | Path,
        *,
        columns: ColumnSelection = None,
        timezone: str | None = None,
        max_mb: float | None = DEFAULT_MAX_MB,
        max_mb_warning: float | None = DEFAULT_MAX_MB_WARNING,
    ) -> Path:
        """Stream an existing QueryPlan directly to a local .parquet or .csv file."""
        out_path = Path(path)
        suffix = out_path.suffix.lower()
        if suffix not in (".parquet", ".csv"):
            raise ValueError(
                f"Unsupported export extension {suffix!r}. Use a '.parquet' or '.csv' path."
            )

        resolved_tz = validate_timezone(timezone or plan.timezone or DEFAULT_TIMEZONE)
        selected = _validate_columns(columns)
        _enforce_guardrails(plan, max_mb=max_mb, max_mb_warning=max_mb_warning)

        if plan.file_count == 0:
            raise ATMDQueryError("No partitions matched the query filters; nothing to export.")

        out_path.parent.mkdir(parents=True, exist_ok=True)
        sql, params, _ = _build_query_sql(
            plan.file_urls,
            columns=selected,
            parameter_codes=plan.parameter_codes,
            start_date=plan.start_date,
            end_date=plan.end_date,
            bbox=plan.bbox,
            timezone=resolved_tz,
            project_timestamptz=False,
        )
        con = self.get_connection()
        try:
            con.execute("SET TimeZone = 'UTC';")
            rel = con.sql(sql, params=params)
            reader: Any = (
                rel.to_arrow_reader(batch_size=_EXPORT_BATCH_SIZE)
                if hasattr(rel, "to_arrow_reader")
                else rel.fetch_arrow_reader(batch_size=_EXPORT_BATCH_SIZE)
            )
            try:
                if suffix == ".parquet":
                    target_schema = _arrow_schema_with_timezone(reader.schema, resolved_tz)
                    with pq.ParquetWriter(out_path, target_schema) as writer:
                        for batch in reader:
                            tbl = normalize_arrow_datetimes(
                                pa.Table.from_batches([batch], schema=reader.schema),
                                timezone=resolved_tz,
                            )
                            writer.write_table(tbl)
                else:
                    wrote_any = False
                    with out_path.open("w", encoding="utf-8", newline="") as fh:
                        for batch in reader:
                            tbl = normalize_arrow_datetimes(
                                pa.Table.from_batches([batch], schema=reader.schema),
                                timezone=resolved_tz,
                            )
                            chunk_df = normalize_pandas_datetimes(
                                tbl.to_pandas(), timezone=resolved_tz
                            )
                            chunk_df.to_csv(fh, index=False, header=not wrote_any)
                            wrote_any = True
                        if not wrote_any:
                            _empty_pandas_frame(selected, resolved_tz).to_csv(
                                fh, index=False, header=True
                            )
            finally:
                close_fn = getattr(reader, "close", None)
                if callable(close_fn):
                    close_fn()
        except Exception as exc:
            raise translate_duckdb_error(exc, self.backend, self.credentials) from exc
        return out_path

    def export(
        self,
        manifest_subset: pd.DataFrame,
        path: str | Path,
        *,
        columns: ColumnSelection = None,
        parameter_codes: str | int | Sequence[str | int] | None = None,
        start_date: str | date | datetime | pd.Timestamp | None = None,
        end_date: str | date | datetime | pd.Timestamp | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        timezone: str = DEFAULT_TIMEZONE,
        max_mb: float | None = DEFAULT_MAX_MB,
        max_mb_warning: float | None = DEFAULT_MAX_MB_WARNING,
    ) -> Path:
        """Stream query results directly to a local .parquet or .csv file."""
        resolved_tz = validate_timezone(timezone)
        plan = self.plan(
            manifest_subset,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
            timezone=resolved_tz,
        )
        return self.export_from_plan(
            plan,
            path,
            columns=columns,
            timezone=resolved_tz,
            max_mb=max_mb,
            max_mb_warning=max_mb_warning,
        )
