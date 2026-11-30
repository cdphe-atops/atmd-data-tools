"""Primary ATMDClient entrypoint tying auth, manifest discovery, and DuckDB queries together."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

from atmd.auth import load_saved_config, resolve_credentials
from atmd.config import DEFAULT_REGION, StorageBackend
from atmd.manifest import ManifestCatalog
from atmd.models import BackendType, Credentials, StorageConfig
from atmd.query import QueryEngine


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
    ) -> None:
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

        resolved_bucket = bucket or os.getenv("ATMD_BUCKET") or saved.get("bucket") or None

        self.storage = StorageBackend(
            StorageConfig(
                backend=backend_type,
                bucket=resolved_bucket,
                base_url=base_url,
                local_root=str(local_root) if local_root is not None else None,
                region=self.credentials.region,
            )
        )
        self.catalog = ManifestCatalog(self.storage, self.credentials)
        self.engine = QueryEngine(self.storage, self.credentials)

    def list_programs(self, *, refresh: bool = False) -> list[str]:
        return self.catalog.list_programs(refresh=refresh)

    def list_assets(
        self,
        *,
        include_unassigned: bool = False,
        refresh: bool = False,
    ) -> list[str]:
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
        return self.catalog.list_parameters(
            asset=asset,
            monitoring_location=monitoring_location,
            refresh=refresh,
        )
