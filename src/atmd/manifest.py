"""Manifest caching, catalog discovery, and partition pruning."""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd
from atmd.config import StorageBackend
from atmd.models import Credentials


class ManifestCatalog:
    """Loads, caches, and filters aqdx3_manifest.csv."""

    def __init__(self, backend: StorageBackend, credentials: Credentials) -> None:
        self.backend = backend
        self.credentials = credentials
        self._df: pd.DataFrame | None = None

    def load(self, *, refresh: bool = False) -> pd.DataFrame:
        raise NotImplementedError("Implemented in Phase 3 (Slice 2).")

    def search(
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
    ) -> pd.DataFrame:
        raise NotImplementedError("Implemented in Phase 3 (Slice 2).")
