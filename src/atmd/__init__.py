"""ATMD Data Tools: lightweight discovery and query access for CDPHE AQDx v3 data."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

import pandas as pd

from atmd import auth as _auth
from atmd.client import ATMDClient
from atmd.exceptions import (
    ATMDAuthError,
    ATMDConfigError,
    ATMDError,
    ATMDManifestError,
    ATMDQueryError,
)
from atmd.models import QueryPlan

try:
    __version__ = version("atmd-data-tools")
except PackageNotFoundError:
    __version__ = "0.0.0.dev0"

_default_client: ATMDClient | None = None


def _get_client() -> ATMDClient:
    global _default_client
    if _default_client is None:
        _default_client = ATMDClient()
    return _default_client


def reset_default_client() -> None:
    """Close and clear the module-level default client."""
    global _default_client
    if _default_client is not None:
        _default_client.close()
        _default_client = None


def search(**filters: Any) -> pd.DataFrame:
    return _get_client().search(**filters)


def dry_run(**filters: Any) -> QueryPlan:
    return _get_client().dry_run(**filters)


def query(**kwargs: Any) -> Any:
    return _get_client().query(**kwargs)


def export(path: str | Path, **kwargs: Any) -> Path:
    return _get_client().export(path, **kwargs)


__all__ = [
    "ATMDAuthError",
    "ATMDClient",
    "ATMDConfigError",
    "ATMDError",
    "ATMDManifestError",
    "ATMDQueryError",
    "QueryPlan",
    "__version__",
    "configure",
    "dry_run",
    "export",
    "list_assets",
    "list_locations",
    "list_parameters",
    "list_programs",
    "query",
    "reset_default_client",
    "search",
]


def list_programs(*, refresh: bool = False) -> list[str]:
    return _get_client().list_programs(refresh=refresh)


def list_assets(*, include_unassigned: bool = False, refresh: bool = False) -> list[str]:
    return _get_client().list_assets(include_unassigned=include_unassigned, refresh=refresh)


def list_locations(
    *,
    asset: str | list[str] | None = None,
    include_unassigned: bool = False,
    refresh: bool = False,
) -> list[str]:
    return _get_client().list_locations(
        asset=asset,
        include_unassigned=include_unassigned,
        refresh=refresh,
    )


def list_parameters(
    *,
    asset: str | list[str] | None = None,
    monitoring_location: str | list[str] | None = None,
    refresh: bool = False,
) -> list[str]:
    return _get_client().list_parameters(
        asset=asset,
        monitoring_location=monitoring_location,
        refresh=refresh,
    )


# src/atmd/__init__.py


def configure(
    *,
    access_key: str | None = None,
    secret_key: str | None = None,
    session_token: str | None = None,
    bucket: str | None = None,
    region: str | None = None,
    verify: bool = True,
    config_path: Path | None = None,
) -> Path:
    """Prompt for, verify, and save ATMD credentials, then reset the default client."""
    path = _auth.configure(
        access_key=access_key,
        secret_key=secret_key,
        session_token=session_token,
        bucket=bucket,
        region=region,
        verify=verify,
        config_path=config_path,
    )
    reset_default_client()
    return path
