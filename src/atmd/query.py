"""DuckDB query builder, dry-run planner, and out-of-core exporter."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from atmd.config import StorageBackend
from atmd.models import Credentials, OutputType, QueryPlan


class QueryEngine:
    """Executes pruned AQDx v3 queries over DuckDB."""

    def __init__(self, backend: StorageBackend, credentials: Credentials) -> None:
        self.backend = backend
        self.credentials = credentials
        self._con: duckdb.DuckDBPyConnection | None = None

    def close(self) -> None:
        if self._con is not None:
            self._con.close()
            self._con = None

    def dry_run(self, manifest_subset: pd.DataFrame) -> QueryPlan:
        raise NotImplementedError("Implemented in Phase 3 (Slice 3).")

    def query(
        self,
        manifest_subset: pd.DataFrame,
        *,
        columns: Sequence[str] | None = None,
        parameter_codes: str | Sequence[str] | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        bbox: tuple[float, float, float, float] | None = None,
        as_type: OutputType = "pandas",
        max_mb_warning: float | None = 500.0,
    ) -> Any:
        raise NotImplementedError("Implemented in Phase 3 (Slice 3).")

    def export(
        self,
        manifest_subset: pd.DataFrame,
        path: str | Path,
        *,
        columns: Sequence[str] | None = None,
        parameter_codes: str | Sequence[str] | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        bbox: tuple[float, float, float, float] | None = None,
    ) -> Path:
        raise NotImplementedError("Implemented in Phase 3 (Slice 3).")
