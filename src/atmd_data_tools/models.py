"""Data models and schema constants for the AQDx v3 data lake."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum
from typing import Literal

HIVE_DEFAULT_PARTITION = "__HIVE_DEFAULT_PARTITION__"
MANIFEST_FILENAME = "aqdx3_manifest.csv"

DEFAULT_MAX_MB_WARNING: float = 250.0
DEFAULT_MAX_MB: float = 500.0
DEFAULT_PREVIEW_ROWS: int = 20
MAX_PREVIEW_ROWS: int = 100
DEFAULT_TIMEZONE: str = "America/Denver"
"""Default IANA timezone (``"America/Denver"``) for returned timestamps and date bounds.

Applied to ``sample_datetime``, manifest date bounds, and timezone-naive date filters.
Override per call with ``timezone=...`` (for example, ``"UTC"`` or ``"Etc/GMT+7"`` for
fixed year-round MST), per client with ``ATMDClient(default_timezone=...)``, or via the
``ATMD_TIMEZONE`` environment variable.
"""

MANIFEST_COLUMNS: tuple[str, ...] = (
    "program",
    "asset",
    "monitoring_location",
    "year",
    "month",
    "min_sample_datetime",
    "max_sample_datetime",
    "parameter_codes",
    "min_latitude",
    "max_latitude",
    "min_longitude",
    "max_longitude",
    "record_count",
    "file_count",
    "total_size_bytes",
    "path_prefix",
    "file_names",
    "last_updated_utc",
    "dataset_id",
)

HIVE_PARTITION_COLUMNS: tuple[str, ...] = (
    "asset",
    "monitoring_location",
    "year",
    "month",
)

PUBLIC_COLUMNS: tuple[str, ...] = (
    "sample_datetime",
    "parameter_code",
    "parameter_value",
    "unit_code",
    "method_code",
    "sample_duration",
    "aggregation_code",
    "latitude",
    "longitude",
    "elevation",
    "data_steward_name",
    "device_id",
    "measurement_technology_code",
    "instrument_classification",
    "dataset_id",
    "validity_code",
    "calibration_code",
    "review_level_code",
    "detection_limit",
    "qualifier_codes",
)

ALL_COLUMNS: tuple[str, ...] = (
    "asset",
    "monitoring_location",
    *PUBLIC_COLUMNS,
)
"""All 22 columns returned by default (``columns="all"`` or ``columns=None``).

Includes the 9 ``CORE_COLUMNS`` plus 13 method, instrument, and quality-control fields:
``asset``, ``monitoring_location``, ``sample_datetime``, ``parameter_code``,
``parameter_value``, ``unit_code``, ``method_code``, ``sample_duration``,
``aggregation_code``, ``latitude``, ``longitude``, ``elevation``,
``data_steward_name``, ``device_id``, ``measurement_technology_code``,
``instrument_classification``, ``dataset_id``, ``validity_code``,
``calibration_code``, ``review_level_code``, ``detection_limit``, and
``qualifier_codes``.
"""

CORE_COLUMNS: tuple[str, ...] = (
    "asset",
    "monitoring_location",
    "sample_datetime",
    "parameter_code",
    "parameter_value",
    "unit_code",
    "latitude",
    "longitude",
    "dataset_id",
)
"""The 9 core analytical columns selected by ``columns="core"``.

Contains ``asset``, ``monitoring_location``, ``sample_datetime``, ``parameter_code``,
``parameter_value``, ``unit_code``, ``latitude``, ``longitude``, and ``dataset_id``.
Unpack ``[*atmd.CORE_COLUMNS, "validity_code", "qualifier_codes"]`` to combine core
fields with specific quality-control columns.
"""

BackendType = Literal["s3", "https", "local"]
OutputType = Literal["pandas", "arrow"]
ColumnPreset = Literal["core", "all"]
ColumnSelection = ColumnPreset | Sequence[str] | None


class UnsetType(Enum):
    TOKEN = 0


UNSET = UnsetType.TOKEN
LimitMB = float | None | Literal[UnsetType.TOKEN]


@dataclass(frozen=True)
class Credentials:
    """Resolved authentication credentials for S3 access."""

    access_key_id: str | None = None
    secret_access_key: str | None = None
    session_token: str | None = None
    region: str = "us-east-1"
    source: str = "anonymous"

    @property
    def is_authenticated(self) -> bool:
        return bool(self.access_key_id and self.secret_access_key)


@dataclass(frozen=True)
class StorageConfig:
    """Backend-agnostic storage config (S3 today, CloudFront/HTTPS later, local for tests)."""

    backend: BackendType = "s3"
    bucket: str | None = None
    base_url: str | None = None
    local_root: str | None = None
    region: str = "us-east-1"
    manifest_key: str = MANIFEST_FILENAME


def _round_sigfigs(value: int, sigfigs: int = 2) -> int:
    """Round an integer to the given number of significant figures."""
    if value == 0:
        return 0
    return int(float(f"{value:.{sigfigs}g}"))


@dataclass(frozen=True)
class QueryPlan:
    """Pre-download row and size estimate returned by ``atmd.plan()``.

    Inspect a ``QueryPlan`` with ``print(plan)`` or check ``plan.estimated_mb`` and
    ``plan.estimated_rows`` before passing it into ``atmd.query(plan=plan)`` or
    ``atmd.export("out.csv", plan=plan)``.

    Note:
        ``estimated_mb`` and ``estimated_rows`` reflect the full monthly data files
        that match your filters. Selecting ``columns="core"`` or a narrow date/site
        filter in ``query()`` typically downloads substantially fewer bytes.

    Examples:
        ```python
        import atmd_data_tools as atmd

        plan = atmd.plan(asset="coatts-metals", start_date="2025-01", end_date="2025-06")
        print(plan)
        print(plan.estimated_rows, plan.estimated_mb)

        df = atmd.query(plan=plan, columns="core")
        ```
    """

    partition_count: int
    """Number of monthly catalog dataset slices matching the filters."""

    file_count: int
    """Number of underlying data files covered by the plan."""

    estimated_rows: int
    """Total rows across all matching monthly slices (upper bound before row filtering)."""

    estimated_bytes: int
    """Total full-file size in bytes across all matching files."""

    file_urls: tuple[str, ...] = field(default_factory=tuple)
    """Resolved storage URIs for the matching data files (internal)."""

    preview_file_url: str | None = None
    """Resolved URI of the smallest matching file used by ``preview()`` (internal)."""

    parameter_codes: tuple[str, ...] | None = None
    """Normalized 5-digit AQDx parameter code filters applied to the query, if any."""

    start_date: str | None = None
    """Normalized inclusive start timestamp (ISO-8601 with timezone offset), if specified."""

    end_date: str | None = None
    """Normalized inclusive end timestamp (ISO-8601 with timezone offset), if specified."""

    bbox: tuple[float, float, float, float] | None = None
    """Spatial bounding box ``(min_lon, min_lat, max_lon, max_lat)`` in WGS84, if specified."""

    timezone: str | None = None
    """IANA timezone name used for the plan and returned timestamps (e.g., ``'America/Denver'``)."""

    is_filtered: bool = False
    """Whether at least one filter was supplied when creating the plan."""

    @property
    def estimated_mb(self) -> float:
        """Estimated full-file size in megabytes (before column selection)."""
        return round(self.estimated_bytes / (1024 * 1024), 3)

    def __str__(self) -> str:
        rounded_rows = _round_sigfigs(self.estimated_rows, sigfigs=2)
        rows_str = f"~{rounded_rows:,}" if rounded_rows > 0 else "0"
        return (
            f"QueryPlan(partitions={self.partition_count}, "
            f"files={self.file_count}, "
            f"estimated_rows={rows_str}, "
            f"estimated_size={self.estimated_mb:.2f} MB (full-file))"
        )

    def __repr__(self) -> str:
        return str(self)
