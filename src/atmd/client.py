"""Primary ATMDClient entrypoint tying auth, manifest discovery, and DuckDB queries together."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pandas as pd
from atmd.auth import resolve_credentials
from atmd.config import DEFAULT_BUCKET, DEFAULT_REGION, StorageBackend
from atmd.manifest import ManifestCatalog
from atmd.models import BackendType, OutputType, QueryPlan, StorageConfig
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

        self.credentials = resolve_credentials(
            access_key=access_key,
            secret_key=secret_key,
            session_token=session_token,
            region=region or DEFAULT_REGION,
            profile=profile,
        )
        self.storage = StorageBackend(
            StorageConfig(
                backend=backend_type,
                bucket=bucket or DEFAULT_BUCKET or None,
                base_url=base_url,
                local_root=str(local_root) if local_root is not None else None,
                region=self.credentials.region,
            )
        )
        self.catalog = ManifestCatalog(self.storage, self.credentials)
        self.engine = QueryEngine(self.storage, self.credentials)

    def __enter__(self) -> ATMDClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def close(self) -> None:
        self.engine.close()

    def search(self, **filters: Any) -> pd.DataFrame:
        return self.catalog.search(**filters)

    def dry_run(self, **filters: Any) -> QueryPlan:
        subset = self.catalog.search(**filters)
        return self.engine.dry_run(subset)

    def query(
        self,
        *,
        program: str | Sequence[str] | None = None,
        asset: str | Sequence[str] | None = None,
        monitoring_location: str | Sequence[str] | None = None,
        dataset_id: str | Sequence[str] | None = None,
        parameter_codes: str | Sequence[str] | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        columns: Sequence[str] | None = None,
        as_type: OutputType = "pandas",
        max_mb_warning: float | None = 500.0,
    ) -> Any:
        subset = self.catalog.search(
            program=program,
            asset=asset,
            monitoring_location=monitoring_location,
            dataset_id=dataset_id,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
        )
        return self.engine.query(
            subset,
            columns=columns,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
            as_type=as_type,
            max_mb_warning=max_mb_warning,
        )

    def export(
        self,
        path: str | Path,
        *,
        program: str | Sequence[str] | None = None,
        asset: str | Sequence[str] | None = None,
        monitoring_location: str | Sequence[str] | None = None,
        dataset_id: str | Sequence[str] | None = None,
        parameter_codes: str | Sequence[str] | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        columns: Sequence[str] | None = None,
    ) -> Path:
        subset = self.catalog.search(
            program=program,
            asset=asset,
            monitoring_location=monitoring_location,
            dataset_id=dataset_id,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
        )
        return self.engine.export(
            subset,
            path,
            columns=columns,
            parameter_codes=parameter_codes,
            start_date=start_date,
            end_date=end_date,
            bbox=bbox,
        )
