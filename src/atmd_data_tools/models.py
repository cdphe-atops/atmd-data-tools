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
    """Pre-flight estimate and execution plan produced by plan() from manifest metadata alone."""

    partition_count: int
    file_count: int
    estimated_rows: int
    estimated_bytes: int
    file_urls: tuple[str, ...] = field(default_factory=tuple)
    preview_file_url: str | None = None
    parameter_codes: tuple[str, ...] | None = None
    start_date: str | None = None
    end_date: str | None = None
    bbox: tuple[float, float, float, float] | None = None
    is_filtered: bool = False

    @property
    def estimated_mb(self) -> float:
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
