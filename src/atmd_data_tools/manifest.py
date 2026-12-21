"""Manifest caching, catalog discovery, and partition pruning."""

from __future__ import annotations

import calendar
import hashlib
import json
import re
import time
from collections.abc import Callable, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import cast
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import duckdb
import pandas as pd

from atmd_data_tools.auth import (
    configure_duckdb_connection,
    default_cache_dir,
    translate_duckdb_error,
)
from atmd_data_tools.config import StorageBackend
from atmd_data_tools.exceptions import ATMDError, ATMDManifestError
from atmd_data_tools.models import (
    DEFAULT_TIMEZONE,
    HIVE_DEFAULT_PARTITION,
    MANIFEST_COLUMNS,
    Credentials,
)

DEFAULT_CACHE_TTL_SECONDS = 3600

_STRING_COLUMNS = (
    "program",
    "asset",
    "monitoring_location",
    "parameter_codes",
    "path_prefix",
    "file_names",
    "dataset_id",
)
_INT_COLUMNS = ("year", "month", "record_count", "file_count", "total_size_bytes")
_FLOAT_COLUMNS = ("min_latitude", "max_latitude", "min_longitude", "max_longitude")
_DATETIME_COLUMNS = ("min_sample_datetime", "max_sample_datetime", "last_updated_utc")
_SEARCH_LOCALIZED_DATETIME_COLUMNS = ("min_sample_datetime", "max_sample_datetime")


def _normalize_str_filter(value: str | int | Sequence[str | int] | None) -> set[str] | None:
    """Normalize a single value or sequence of values into a set of stripped strings."""
    if value is None:
        return None
    if isinstance(value, str | int):
        cleaned = str(value).strip()
        return {cleaned} if cleaned else set()
    return {str(v).strip() for v in value if str(v).strip()}


_YEAR_RE = re.compile(r"^\d{4}$")
_YEAR_MONTH_RE = re.compile(r"^\d{4}-\d{2}$")
_DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def validate_timezone(timezone: str) -> str:
    """Validate an IANA timezone name and return the stripped string."""
    if not isinstance(timezone, str) or not timezone.strip():
        raise ValueError(
            "timezone must be a non-empty IANA timezone name (e.g., 'America/Denver' or 'UTC')."
        )
    cleaned = timezone.strip()
    try:
        ZoneInfo(cleaned)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise ValueError(
            f"Unknown IANA timezone {timezone!r}. "
            "Use a valid IANA name such as 'America/Denver', 'UTC', or 'Etc/GMT+7'."
        ) from exc
    return cleaned


def normalize_pandas_datetimes(
    df: pd.DataFrame,
    columns: Sequence[str] = ("sample_datetime",),
    timezone: str = DEFAULT_TIMEZONE,
) -> pd.DataFrame:
    """Ensure datetime columns have exact dtype ``datetime64[us, <timezone>]``.

    Timezone-naive values are interpreted as UTC (matching Redshift Parquet UNLOAD
    output) before being converted to ``timezone``.
    """
    resolved_tz = validate_timezone(timezone)
    target_dtype = pd.DatetimeTZDtype(unit="us", tz=resolved_tz)
    out = df.copy()

    for col in columns:
        if col not in out.columns:
            continue
        if out.empty:
            out[col] = pd.Series([], index=out.index, dtype=target_dtype)
            continue
        series = cast(pd.Series, pd.to_datetime(out[col]))
        if series.dt.tz is None:
            series = series.dt.tz_localize("UTC")
        out[col] = series.dt.tz_convert(resolved_tz).dt.as_unit("us")

    return out


def parse_bound_timestamp(
    value: str | date | datetime | pd.Timestamp,
    *,
    is_end: bool = False,
    timezone: str = DEFAULT_TIMEZONE,
) -> pd.Timestamp:
    """Parse a date/datetime bound into a timezone-aware Timestamp in ``timezone``.

    Partial strings (``YYYY``, ``YYYY-MM``, ``YYYY-MM-DD``) and ``datetime.date`` objects
    passed as ``end_date`` are expanded to ``23:59:59.999999`` on that calendar date in
    ``timezone`` so ranges are inclusive across DST transitions. Timezone-aware inputs
    preserve their explicit instant and are converted to ``timezone``.
    """
    resolved_tz = validate_timezone(timezone)
    tz = ZoneInfo(resolved_tz)

    if isinstance(value, str):
        cleaned = value.strip()
        if _YEAR_RE.match(cleaned):
            year = int(cleaned)
            ts = (
                pd.Timestamp(year, 12, 31, 23, 59, 59, 999999, tz=tz)
                if is_end
                else pd.Timestamp(year, 1, 1, tz=tz)
            )
            return cast(pd.Timestamp, ts)

        if _YEAR_MONTH_RE.match(cleaned):
            year, month = int(cleaned[:4]), int(cleaned[5:7])
            if is_end:
                last_day = calendar.monthrange(year, month)[1]
                ts = pd.Timestamp(year, month, last_day, 23, 59, 59, 999999, tz=tz)
            else:
                ts = pd.Timestamp(year, month, 1, tz=tz)
            return cast(pd.Timestamp, ts)

    is_date_only = (isinstance(value, date) and not isinstance(value, datetime)) or (
        isinstance(value, str) and bool(_DATE_ONLY_RE.match(value.strip()))
    )

    ts = pd.Timestamp(value)
    if not isinstance(ts, pd.Timestamp) or pd.isna(ts):
        raise ValueError(f"Invalid date/timestamp value: {value!r}")

    if ts.tzinfo is None:
        if is_end and is_date_only:
            ts = ts.replace(hour=23, minute=59, second=59, microsecond=999999)
        ts = ts.tz_localize(
            tz,
            ambiguous=not is_end,
            nonexistent="shift_backward" if is_end else "shift_forward",
        )
    else:
        ts = ts.tz_convert(tz)

    return cast(pd.Timestamp, ts)


def _split_pipe_tokens(series: pd.Series) -> set[str]:
    """Extract all unique non-empty tokens from a pipe-delimited string Series."""
    tokens: set[str] = set()
    for raw in series.dropna():
        for part in str(raw).split("|"):
            cleaned = part.strip()
            if cleaned:
                tokens.add(cleaned)
    return tokens


def _normalize_manifest_df(df: pd.DataFrame) -> pd.DataFrame:
    """Validate required manifest columns and enforce consistent dtypes."""
    missing = [col for col in MANIFEST_COLUMNS if col not in df.columns]
    if missing:
        raise ATMDManifestError(f"Manifest is missing required columns: {', '.join(missing)}")

    out = df.loc[:, list(MANIFEST_COLUMNS)].copy()

    for col in _STRING_COLUMNS:
        out[col] = out[col].fillna("").astype(str).str.strip()

    for col in _INT_COLUMNS:
        numeric = cast(pd.Series, pd.to_numeric(out[col], errors="coerce"))
        out[col] = numeric.fillna(0).astype("int64")

    for col in _FLOAT_COLUMNS:
        numeric = cast(pd.Series, pd.to_numeric(out[col], errors="coerce"))
        out[col] = numeric.astype("float64")

    for col in _DATETIME_COLUMNS:
        parsed = cast(
            pd.Series,
            pd.to_datetime(out[col], utc=True, format="ISO8601", errors="coerce"),
        )
        out[col] = parsed.dt.as_unit("us")

    return out


class ManifestCatalog:
    """Loads, caches, and filters aqdx3_manifest.csv."""

    _SEARCH_OMITTED_COLUMNS: tuple[str, ...] = ("year", "month")

    def __init__(
        self,
        backend: StorageBackend,
        credentials: Credentials,
        *,
        cache_dir: str | Path | None = None,
        cache_ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS,
        connection_factory: Callable[[], duckdb.DuckDBPyConnection] | None = None,
    ) -> None:
        self.backend = backend
        self.credentials = credentials
        self.cache_dir = Path(cache_dir) if cache_dir is not None else default_cache_dir()
        self.cache_ttl_seconds = cache_ttl_seconds
        self._connection_factory = connection_factory
        self._df: pd.DataFrame | None = None

    def _cache_paths(self) -> tuple[Path, Path]:
        digest = hashlib.sha256(self.backend.manifest_url().encode("utf-8")).hexdigest()[:16]
        return (
            self.cache_dir / f"manifest_{digest}.csv",
            self.cache_dir / f"manifest_{digest}.meta.json",
        )

    def _read_disk_cache(self) -> pd.DataFrame | None:
        if self.backend.config.backend == "local" or self.cache_ttl_seconds <= 0:
            return None

        csv_path, meta_path = self._cache_paths()
        if not (csv_path.is_file() and meta_path.is_file()):
            return None

        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            fetched_at = float(meta.get("fetched_at", 0.0))
            if (time.time() - fetched_at) > self.cache_ttl_seconds:
                return None
            raw = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
            return _normalize_manifest_df(raw)
        except Exception:
            return None

    def _write_disk_cache(self, raw_df: pd.DataFrame) -> None:
        if self.backend.config.backend == "local" or self.cache_ttl_seconds <= 0:
            return

        csv_path, meta_path = self._cache_paths()
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            raw_df.to_csv(csv_path, index=False)
            meta_path.write_text(
                json.dumps(
                    {
                        "manifest_url": self.backend.manifest_url(),
                        "fetched_at": time.time(),
                    }
                ),
                encoding="utf-8",
            )
        except OSError:
            # Caching is best-effort; never fail a query if the cache dir is read-only.
            pass

    def _fetch_remote_manifest(self) -> pd.DataFrame:
        manifest_url = self.backend.manifest_url()
        if self.backend.config.backend == "local":
            path = Path(manifest_url)
            if not path.is_file():
                raise ATMDManifestError(f"Local manifest file not found: {path}")
            return pd.read_csv(path, dtype=str, keep_default_na=False)

        owns_connection = self._connection_factory is None
        con: duckdb.DuckDBPyConnection | None = None
        try:
            if self._connection_factory is not None:
                con = self._connection_factory()
            else:
                con = duckdb.connect()
                configure_duckdb_connection(
                    con,
                    self.backend,
                    self.credentials,
                    enable_spill=False,
                    enable_disk_cache=False,
                )
            escaped = manifest_url.replace("'", "''")
            return con.execute(f"SELECT * FROM read_csv_auto('{escaped}', all_varchar=true)").df()
        except ATMDError:
            raise
        except Exception as exc:
            raise translate_duckdb_error(exc, self.backend, self.credentials) from exc
        finally:
            if owns_connection and con is not None:
                con.close()

    def load(self, *, refresh: bool = False) -> pd.DataFrame:
        """Load the manifest DataFrame (from memory, disk cache, or remote storage)."""
        if self._df is not None and not refresh:
            return self._df.copy()

        if not refresh:
            cached = self._read_disk_cache()
            if cached is not None:
                self._df = cached
                return self._df.copy()

        raw_df = self._fetch_remote_manifest()
        normalized = _normalize_manifest_df(raw_df)
        self._write_disk_cache(raw_df)
        self._df = normalized
        return self._df.copy()

    def clear_cache(self) -> None:
        """Clear both in-memory and on-disk manifest caches."""
        self._df = None
        csv_path, meta_path = self._cache_paths()
        for path in (csv_path, meta_path):
            if path.is_file():
                path.unlink(missing_ok=True)

    def list_programs(self, *, refresh: bool = False) -> list[str]:
        """Return sorted unique program identifiers in the manifest."""
        df = self.load(refresh=refresh)
        return sorted(_split_pipe_tokens(cast(pd.Series, df["program"])))

    def list_assets(
        self,
        *,
        include_unassigned: bool = False,
        refresh: bool = False,
    ) -> list[str]:
        """Return sorted unique asset names."""
        df = self.load(refresh=refresh)
        values = {v for v in df["asset"].unique() if v}
        if not include_unassigned:
            values.discard(HIVE_DEFAULT_PARTITION)
        return sorted(values)

    def list_locations(
        self,
        *,
        asset: str | Sequence[str] | None = None,
        include_unassigned: bool = False,
        refresh: bool = False,
    ) -> list[str]:
        """Return sorted unique monitoring locations, optionally filtered by asset."""
        df = (
            self.search(asset=asset, refresh=refresh)
            if asset is not None
            else self.load(refresh=refresh)
        )
        values = {v for v in df["monitoring_location"].unique() if v}
        if not include_unassigned:
            values.discard(HIVE_DEFAULT_PARTITION)
        return sorted(values)

    def list_parameters(
        self,
        *,
        asset: str | Sequence[str] | None = None,
        monitoring_location: str | Sequence[str] | None = None,
        refresh: bool = False,
    ) -> list[str]:
        """Return sorted unique AQDx parameter codes across matching partitions."""
        if asset is not None or monitoring_location is not None:
            df = self.search(
                asset=asset,
                monitoring_location=monitoring_location,
                refresh=refresh,
            )
        else:
            df = self.load(refresh=refresh)
        return sorted(_split_pipe_tokens(cast(pd.Series, df["parameter_codes"])))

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
        timezone: str = DEFAULT_TIMEZONE,
        refresh: bool = False,
    ) -> pd.DataFrame:
        """Filter the manifest to partitions overlapping all specified criteria.

        Args:
            program: One or more program codes (e.g., ``"SAT"``).
            asset: One or more asset names (e.g., ``"coatts-metals"``).
            monitoring_location: One or more site codes (e.g., ``"cnco"``).
            dataset_id: One or more dataset UUIDs.
            parameter_codes: One or more AQDx parameter codes (e.g., ``"85102"``).
            start_date: Inclusive lower datetime/date bound (interpreted in ``timezone``
                if timezone-naive).
            end_date: Inclusive upper datetime/date bound (interpreted in ``timezone``
                if timezone-naive).
            bbox: Spatial bounding box ``(min_lon, min_lat, max_lon, max_lat)`` in EPSG:4326.
            timezone: IANA timezone name for interpreting naive date bounds and formatting
                ``min_sample_datetime`` / ``max_sample_datetime`` (default ``"America/Denver"``).
            refresh: Force re-fetching the manifest from remote storage.
        """
        resolved_tz = validate_timezone(timezone)
        df = self.load(refresh=refresh)
        if df.empty:
            empty = df.drop(columns=list(self._SEARCH_OMITTED_COLUMNS))
            return normalize_pandas_datetimes(
                empty,
                columns=_SEARCH_LOCALIZED_DATETIME_COLUMNS,
                timezone=resolved_tz,
            )

        mask = pd.Series(True, index=df.index)

        programs = _normalize_str_filter(program)
        if programs is not None:
            mask &= df["program"].apply(
                lambda raw: bool(programs.intersection(p.strip() for p in raw.split("|") if p))
            )

        assets = _normalize_str_filter(asset)
        if assets is not None:
            mask &= df["asset"].isin(list(assets))

        locations = _normalize_str_filter(monitoring_location)
        if locations is not None:
            mask &= df["monitoring_location"].isin(list(locations))

        datasets = _normalize_str_filter(dataset_id)
        if datasets is not None:
            mask &= df["dataset_id"].isin(list(datasets))

        params = _normalize_str_filter(parameter_codes)
        if params is not None:
            mask &= df["parameter_codes"].apply(
                lambda raw: bool(params.intersection(p.strip() for p in raw.split("|") if p))
            )

        if start_date is not None:
            start_ts = parse_bound_timestamp(
                start_date, is_end=False, timezone=resolved_tz
            ).tz_convert("UTC")
            mask &= df["max_sample_datetime"].notna() & (df["max_sample_datetime"] >= start_ts)

        if end_date is not None:
            end_ts = parse_bound_timestamp(end_date, is_end=True, timezone=resolved_tz).tz_convert(
                "UTC"
            )
            mask &= df["min_sample_datetime"].notna() & (df["min_sample_datetime"] <= end_ts)

        if bbox is not None:
            if len(bbox) != 4:
                raise ValueError("bbox must be a 4-tuple: (min_lon, min_lat, max_lon, max_lat).")
            min_lon, min_lat, max_lon, max_lat = bbox
            if min_lon > max_lon or min_lat > max_lat:
                raise ValueError(
                    "Invalid bbox: expected min_lon <= max_lon and min_lat <= max_lat."
                )
            mask &= (
                df["max_longitude"].notna()
                & df["min_longitude"].notna()
                & df["max_latitude"].notna()
                & df["min_latitude"].notna()
                & (df["max_longitude"] >= min_lon)
                & (df["min_longitude"] <= max_lon)
                & (df["max_latitude"] >= min_lat)
                & (df["min_latitude"] <= max_lat)
            )

        out = df.loc[mask].drop(columns=list(self._SEARCH_OMITTED_COLUMNS)).reset_index(drop=True)
        return normalize_pandas_datetimes(
            out,
            columns=_SEARCH_LOCALIZED_DATETIME_COLUMNS,
            timezone=resolved_tz,
        )

    def resolve_file_urls(self, manifest_subset: pd.DataFrame) -> tuple[str, ...]:
        """Resolve all Parquet file URIs for the given manifest rows."""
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
                    urls.append(self.backend.resolve_path(f"{prefix}/{cleaned}"))
        return tuple(urls)
