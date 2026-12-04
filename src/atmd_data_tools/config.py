"""Storage backend resolution (S3, HTTPS/CloudFront, and local filesystem)."""

from __future__ import annotations

from pathlib import Path

from atmd_data_tools.exceptions import ATMDConfigError
from atmd_data_tools.models import StorageConfig

DEFAULT_REGION = "us-east-1"
DEFAULT_BUCKET = "cdphe-atmd-t-datalake-published-gwccdgre"


class StorageBackend:
    """Resolves relative manifest paths into DuckDB-readable URIs."""

    def __init__(self, config: StorageConfig) -> None:
        self.config = config
        self._validate()

    def _validate(self) -> None:
        if self.config.backend == "s3" and not self.config.bucket:
            raise ATMDConfigError(
                "S3 backend requires a bucket name. Pass bucket=... or set ATMD_BUCKET."
            )
        if self.config.backend == "https" and not self.config.base_url:
            raise ATMDConfigError("HTTPS backend requires base_url.")
        if self.config.backend == "local" and not self.config.local_root:
            raise ATMDConfigError("Local backend requires local_root.")

    def manifest_url(self) -> str:
        """Return the resolved URI for aqdx3_manifest.csv."""
        return self.resolve_path(self.config.manifest_key)

    def resolve_path(self, relative_path: str) -> str:
        """Join a relative path (e.g. path_prefix + file_name) onto the configured backend."""
        clean = relative_path.lstrip("/")
        if self.config.backend == "s3":
            return f"s3://{self.config.bucket}/{clean}"
        if self.config.backend == "https":
            base = (self.config.base_url or "").rstrip("/")
            return f"{base}/{clean}"
        return str(Path(self.config.local_root or ".").resolve() / clean)
