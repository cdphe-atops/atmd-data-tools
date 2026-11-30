"""Layered credential resolution and beginner-friendly interactive configuration."""

from __future__ import annotations

from pathlib import Path

from atmd.models import Credentials
from platformdirs import user_config_dir

CREDENTIALS_FILENAME = "credentials.toml"


def credentials_file_path() -> Path:
    """Return the platform-appropriate path to ~/.config/atmd/credentials.toml."""
    return Path(user_config_dir("atmd", appauthor=False)) / CREDENTIALS_FILENAME


def resolve_credentials(
    *,
    access_key: str | None = None,
    secret_key: str | None = None,
    session_token: str | None = None,
    region: str | None = None,
    profile: str | None = None,
) -> Credentials:
    """Resolve credentials across kwargs, ATMD_* env vars, credentials.toml, and AWS chain."""
    raise NotImplementedError("Implemented in Phase 3 (Slice 1).")


def configure(
    *,
    access_key: str | None = None,
    secret_key: str | None = None,
    bucket: str | None = None,
    region: str = "us-east-1",
    verify: bool = True,
) -> Path:
    """Interactively prompt for and save ATMD credentials with 0600 permissions."""
    raise NotImplementedError("Implemented in Phase 3 (Slice 1).")
