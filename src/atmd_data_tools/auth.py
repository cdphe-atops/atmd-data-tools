"""Layered credential resolution, interactive configuration, and DuckDB auth setup."""

from __future__ import annotations

import configparser
import getpass
import json
import os
import shutil
import stat
import subprocess
import sys
import tomllib
import warnings
from pathlib import Path
from typing import Any

import duckdb
from platformdirs import user_cache_dir, user_config_dir

from atmd_data_tools.config import DEFAULT_BUCKET, DEFAULT_REGION, StorageBackend
from atmd_data_tools.exceptions import ATMDAuthError, ATMDError, ATMDQueryError
from atmd_data_tools.models import Credentials, StorageConfig

CREDENTIALS_FILENAME = "credentials.toml"
DEFAULT_MAX_TEMP_SIZE = "2GB"

_TRUTHY_ENV_VALUES = frozenset({"1", "true", "yes", "on"})

_AUTH_ERROR_MARKERS = (
    "403",
    "forbidden",
    "access denied",
    "accessdenied",
    "invalidaccesskeyid",
    "signaturedoesnotmatch",
    "expiredtoken",
    "no credentials",
    "unable to locate credentials",
)

_DYNAMIC_PROFILE_KEYS = (
    "sso_session",
    "sso_start_url",
    "role_arn",
    "credential_process",
    "source_profile",
)


def credentials_file_path() -> Path:
    """Return the platform-appropriate path to the ATMD credentials file."""
    return Path(user_config_dir("atmd", appauthor=False)) / CREDENTIALS_FILENAME


def default_cache_dir() -> Path:
    """Return the base cache directory (ATMD_CACHE_DIR or platform user cache dir)."""
    env_dir = os.getenv("ATMD_CACHE_DIR", "").strip()
    if env_dir:
        return Path(env_dir)
    return Path(user_cache_dir("atmd", appauthor=False))


def default_disk_cache_enabled() -> bool:
    """Return whether opt-in persistent disk caching is enabled via ATMD_DISK_CACHE."""
    return os.getenv("ATMD_DISK_CACHE", "").strip().lower() in _TRUTHY_ENV_VALUES


def load_saved_config(path: Path | None = None) -> dict[str, str]:
    """Read saved key/value settings from credentials.toml if it exists."""
    target = path or credentials_file_path()
    if not target.is_file():
        return {}
    try:
        with target.open("rb") as fh:
            raw: dict[str, Any] = tomllib.load(fh)
    except Exception as exc:
        raise ATMDAuthError(
            f"Could not parse ATMD credentials file at {target}: {exc}. "
            "Run `atmd.configure(refresh=True)` to regenerate it."
        ) from exc
    return {k: str(v).strip() for k, v in raw.items() if v is not None and str(v).strip()}


def _export_aws_cli_credentials(
    profile: str,
) -> tuple[str | None, str | None, str | None]:
    """Resolve dynamic AWS CLI profile credentials (SSO, role_arn, etc.) via AWS CLI."""
    aws_bin = shutil.which("aws")
    if aws_bin is None:
        raise ATMDAuthError(
            f"AWS profile '{profile}' requires the AWS CLI to resolve SSO/dynamic credentials, "
            "but `aws` was not found on PATH."
        )

    try:
        proc = subprocess.run(
            [
                aws_bin,
                "configure",
                "export-credentials",
                "--profile",
                profile,
                "--format",
                "process",
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ATMDAuthError(
            f"Timed out resolving AWS credentials for profile '{profile}'."
        ) from exc

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise ATMDAuthError(
            f"Could not resolve AWS credentials for profile '{profile}': {detail}. "
            f"If using SSO, run `aws sso login --profile {profile}`."
        )

    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise ATMDAuthError(
            f"Unexpected output from `aws configure export-credentials` for profile '{profile}'."
        ) from exc

    return (
        payload.get("AccessKeyId"),
        payload.get("SecretAccessKey"),
        payload.get("SessionToken"),
    )


def _load_aws_profile(
    profile: str,
) -> tuple[str | None, str | None, str | None, str | None]:
    """Read credentials and region for an AWS CLI profile (static keys or SSO/dynamic)."""
    creds_path = Path(
        os.getenv("AWS_SHARED_CREDENTIALS_FILE", str(Path.home() / ".aws" / "credentials"))
    )
    config_path = Path(os.getenv("AWS_CONFIG_FILE", str(Path.home() / ".aws" / "config")))

    access_key: str | None = None
    secret_key: str | None = None
    session_token: str | None = None
    profile_region: str | None = None
    is_dynamic_profile = False

    if creds_path.is_file():
        parser = configparser.ConfigParser()
        parser.read(creds_path, encoding="utf-8")
        if parser.has_section(profile):
            section = parser[profile]
            access_key = section.get("aws_access_key_id")
            secret_key = section.get("aws_secret_access_key")
            session_token = section.get("aws_session_token")
            profile_region = section.get("region")

    if config_path.is_file():
        parser = configparser.ConfigParser()
        parser.read(config_path, encoding="utf-8")
        section_name = profile if profile == "default" else f"profile {profile}"
        if parser.has_section(section_name):
            section = parser[section_name]
            profile_region = profile_region or section.get("region")
            if not access_key and not secret_key:
                access_key = section.get("aws_access_key_id")
                secret_key = section.get("aws_secret_access_key")
                session_token = section.get("aws_session_token")
            if not (access_key and secret_key):
                is_dynamic_profile = any(section.get(k) for k in _DYNAMIC_PROFILE_KEYS)

    if not (access_key and secret_key) and is_dynamic_profile:
        access_key, secret_key, session_token = _export_aws_cli_credentials(profile)

    return access_key, secret_key, session_token, profile_region


def resolve_credentials(
    *,
    access_key: str | None = None,
    secret_key: str | None = None,
    session_token: str | None = None,
    region: str | None = None,
    profile: str | None = None,
    config_path: Path | None = None,
) -> Credentials:
    """Resolve S3 credentials across kwargs, ATMD_* env, credentials.toml, and AWS chain."""
    # 1. Explicit keyword arguments
    if access_key or secret_key:
        if not (access_key and secret_key):
            raise ATMDAuthError("Both `access_key` and `secret_key` must be provided together.")
        return Credentials(
            access_key_id=access_key.strip(),
            secret_access_key=secret_key.strip(),
            session_token=session_token.strip() if session_token else None,
            region=region or os.getenv("ATMD_REGION") or DEFAULT_REGION,
            source="explicit",
        )

    # 2. Explicit AWS profile (developer shortcut — bypasses ATMD env/file)
    if profile:
        key, secret, token, prof_region = _load_aws_profile(profile)
        if not (key and secret):
            raise ATMDAuthError(
                f"AWS profile '{profile}' was not found or is missing credentials "
                "in ~/.aws/credentials."
            )
        return Credentials(
            access_key_id=key,
            secret_access_key=secret,
            session_token=token,
            region=region or prof_region or DEFAULT_REGION,
            source=f"aws_profile:{profile}",
        )

    # 3. Package-specific environment variables
    atmd_key = os.getenv("ATMD_ACCESS_KEY_ID")
    atmd_secret = os.getenv("ATMD_SECRET_ACCESS_KEY")
    if atmd_key or atmd_secret:
        if not (atmd_key and atmd_secret):
            raise ATMDAuthError(
                "Incomplete ATMD environment credentials: set both "
                "`ATMD_ACCESS_KEY_ID` and `ATMD_SECRET_ACCESS_KEY`."
            )
        return Credentials(
            access_key_id=atmd_key.strip(),
            secret_access_key=atmd_secret.strip(),
            session_token=os.getenv("ATMD_SESSION_TOKEN"),
            region=region or os.getenv("ATMD_REGION") or DEFAULT_REGION,
            source="atmd_env",
        )

    # 4. Saved ~/.config/atmd/credentials.toml
    saved = load_saved_config(config_path)
    if saved.get("access_key_id") and saved.get("secret_access_key"):
        return Credentials(
            access_key_id=saved["access_key_id"],
            secret_access_key=saved["secret_access_key"],
            session_token=saved.get("session_token"),
            region=region or saved.get("region") or DEFAULT_REGION,
            source="atmd_file",
        )

    # 5. Standard AWS environment variables
    aws_key = os.getenv("AWS_ACCESS_KEY_ID")
    aws_secret = os.getenv("AWS_SECRET_ACCESS_KEY")
    if aws_key and aws_secret:
        return Credentials(
            access_key_id=aws_key.strip(),
            secret_access_key=aws_secret.strip(),
            session_token=os.getenv("AWS_SESSION_TOKEN"),
            region=(
                region
                or os.getenv("AWS_REGION")
                or os.getenv("AWS_DEFAULT_REGION")
                or DEFAULT_REGION
            ),
            source="aws_env",
        )

    # 6. Standard AWS shared credentials file (AWS_PROFILE or default)
    default_profile = os.getenv("AWS_PROFILE", "default")
    key, secret, token, prof_region = _load_aws_profile(default_profile)
    if key and secret:
        return Credentials(
            access_key_id=key,
            secret_access_key=secret,
            session_token=token,
            region=region or prof_region or DEFAULT_REGION,
            source=f"aws_profile:{default_profile}",
        )

    # 7. Anonymous fallback (public HTTP/CloudFront or local tests)
    return Credentials(
        region=region or saved.get("region") or DEFAULT_REGION,
        source="anonymous",
    )


def _sql_literal(value: str) -> str:
    """Escape single quotes for DuckDB SQL string literals."""
    return "'" + value.replace("'", "''") + "'"


def _configure_spill(
    con: duckdb.DuckDBPyConnection,
    *,
    temp_directory: str | Path | None = None,
    max_temp_directory_size: str | None = None,
) -> None:
    """Enable DuckDB remote-cache disk spilling into a writable, size-capped directory."""
    spill_dir = (
        Path(temp_directory) if temp_directory is not None else default_cache_dir() / "duckdb_spill"
    )
    try:
        spill_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        return
    if not os.access(spill_dir, os.W_OK):
        return

    con.execute(f"SET temp_directory = {_sql_literal(str(spill_dir))};")

    resolved_max = (
        max_temp_directory_size.strip()
        if max_temp_directory_size is not None
        else os.getenv("ATMD_MAX_TEMP_SIZE", "").strip() or DEFAULT_MAX_TEMP_SIZE
    )
    if resolved_max:
        con.execute(f"SET max_temp_directory_size = {_sql_literal(resolved_max)};")

    con.execute("SET external_file_cache_spill = true;")


def _configure_disk_cache(
    con: duckdb.DuckDBPyConnection,
    *,
    cache_directory: str | Path | None = None,
) -> bool:
    """Enable persistent block caching via DuckDB's cache_httpfs community extension.

    Returns True when cache_httpfs was loaded and configured, or False if the cache
    directory is unwritable or the extension is unavailable on this platform/network.
    """
    block_dir = (
        Path(cache_directory)
        if cache_directory is not None
        else default_cache_dir() / "http_blocks"
    )
    try:
        block_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        warnings.warn(
            f"Could not create disk cache directory '{block_dir}': {exc}. "
            "Falling back to native DuckDB httpfs caching.",
            UserWarning,
            stacklevel=3,
        )
        return False

    if not os.access(block_dir, os.W_OK):
        warnings.warn(
            f"Disk cache directory '{block_dir}' is not writable. "
            "Falling back to native DuckDB httpfs caching.",
            UserWarning,
            stacklevel=3,
        )
        return False

    try:
        try:
            con.execute("LOAD cache_httpfs;")
        except Exception:
            con.execute("INSTALL cache_httpfs FROM community;")
            con.execute("LOAD cache_httpfs;")
        con.execute(f"SET cache_httpfs_cache_directory = {_sql_literal(str(block_dir))};")
        con.execute("SET cache_httpfs_enable_cache_validation = true;")
    except Exception as exc:
        warnings.warn(
            f"Could not enable persistent disk cache (cache_httpfs): {exc}. "
            "Falling back to native DuckDB httpfs caching.",
            UserWarning,
            stacklevel=3,
        )
        return False
    return True


def configure_duckdb_connection(
    con: duckdb.DuckDBPyConnection,
    storage: StorageBackend,
    credentials: Credentials,
    *,
    enable_spill: bool = True,
    enable_disk_cache: bool = False,
    disk_cache_directory: str | Path | None = None,
    temp_directory: str | Path | None = None,
    max_temp_directory_size: str | None = None,
) -> None:
    """Configure httpfs, remote caching, and S3 secrets on a DuckDB connection."""
    if storage.config.backend == "local":
        return

    con.execute("INSTALL httpfs;")
    con.execute("LOAD httpfs;")
    con.execute("SET enable_http_metadata_cache = true;")

    disk_cache_active = (
        _configure_disk_cache(con, cache_directory=disk_cache_directory)
        if enable_disk_cache
        else False
    )

    if not disk_cache_active:
        con.execute("SET enable_external_file_cache = true;")
        if enable_spill:
            _configure_spill(
                con,
                temp_directory=temp_directory,
                max_temp_directory_size=max_temp_directory_size,
            )

    if storage.config.backend == "s3":
        secret_parts = [
            "TYPE S3",
            f"REGION {_sql_literal(credentials.region)}",
        ]
        if credentials.is_authenticated:
            secret_parts.append(f"KEY_ID {_sql_literal(credentials.access_key_id or '')}")
            secret_parts.append(f"SECRET {_sql_literal(credentials.secret_access_key or '')}")
            if credentials.session_token:
                secret_parts.append(f"SESSION_TOKEN {_sql_literal(credentials.session_token)}")
        secret_sql = ",\n    ".join(secret_parts)
        con.execute(f"CREATE OR REPLACE SECRET atmd_s3 (\n    {secret_sql}\n);")


def translate_duckdb_error(
    exc: Exception,
    storage: StorageBackend,
    credentials: Credentials,
) -> ATMDError:
    """Convert raw DuckDB/HTTP exceptions into actionable ATMD errors."""
    msg = str(exc)
    lowered = msg.lower()
    if any(marker in lowered for marker in _AUTH_ERROR_MARKERS):
        if not credentials.is_authenticated and storage.config.backend == "s3":
            return ATMDAuthError(
                "Access denied reading from S3 without credentials. "
                "Run `atmd.configure()` in Python or set `ATMD_ACCESS_KEY_ID` and "
                "`ATMD_SECRET_ACCESS_KEY`."
            )
        return ATMDAuthError(
            f"AWS credentials (source={credentials.source}) were rejected by S3: {msg}. "
            "Verify your keys or re-run `atmd.configure(refresh=True)`."
        )
    return ATMDQueryError(f"DuckDB query failed: {msg}")


def verify_access(storage: StorageBackend, credentials: Credentials) -> None:
    """Verify read access to aqdx3_manifest.csv using the provided backend and credentials."""
    con = duckdb.connect()
    try:
        configure_duckdb_connection(
            con,
            storage,
            credentials,
            enable_spill=False,
            enable_disk_cache=False,
        )
        manifest_url = storage.manifest_url()
        con.execute(f"SELECT 1 FROM read_csv_auto({_sql_literal(manifest_url)}) LIMIT 1").fetchone()
    except Exception as exc:
        raise translate_duckdb_error(exc, storage, credentials) from exc
    finally:
        con.close()


def _write_credentials_toml(target: Path, data: dict[str, str]) -> None:
    """Write a flat TOML file with restrictive 0600 permissions on POSIX systems."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "posix" and target.parent.resolve() == credentials_file_path().parent.resolve():
        os.chmod(target.parent, stat.S_IRWXU)

    lines = ["# ATMD Data Tools credentials (generated by atmd.configure())"]
    for key, value in data.items():
        if value:
            lines.append(f"{key} = {json.dumps(value)}")
    content = "\n".join(lines) + "\n"

    target.write_text(content, encoding="utf-8")
    if os.name == "posix":
        os.chmod(target, stat.S_IRUSR | stat.S_IWUSR)


def _prompt_secret(prompt: str = "ATMD AWS Secret Access Key: ") -> str:
    """Prompt for a secret with '*' masking on Python 3.14+, falling back to hidden input."""
    if sys.version_info >= (3, 14):
        try:
            return getpass.getpass(prompt, echo_char="*")
        except TypeError:
            pass
    return getpass.getpass(f"{prompt.rstrip(': ')} (input hidden): ")


def configure(
    *,
    access_key: str | None = None,
    secret_key: str | None = None,
    session_token: str | None = None,
    bucket: str | None = None,
    region: str | None = None,
    verify: bool = True,
    refresh: bool = False,
    config_path: Path | None = None,
) -> Path:
    """Ensure valid ATMD credentials are saved in credentials.toml.

    When a credentials file already exists and ``refresh=False`` with no explicit
    overrides, the saved credentials are verified (unless ``verify=False``) and
    reused without prompting. Pass ``refresh=True`` to re-enter credentials.
    """
    target = config_path or credentials_file_path()
    existing: dict[str, str] = {} if refresh else load_saved_config(config_path)

    has_existing_keys = bool(existing.get("access_key_id") and existing.get("secret_access_key"))
    has_explicit_creds = any(v is not None for v in (access_key, secret_key, session_token))
    has_explicit_target = bucket is not None or region is not None

    explicit_bucket = bucket.strip() if bucket is not None else ""
    explicit_region = region.strip() if region is not None else ""

    verify_bucket = (
        explicit_bucket
        or os.getenv("ATMD_BUCKET", "").strip()
        or existing.get("bucket", "")
        or DEFAULT_BUCKET
    )
    verify_region = (
        explicit_region
        or os.getenv("ATMD_REGION", "").strip()
        or existing.get("region", "")
        or DEFAULT_REGION
    )

    # Reuse existing file without prompting when refresh=False and no overrides are passed
    if has_existing_keys and not refresh and not has_explicit_creds and not has_explicit_target:
        if verify:
            saved_creds = Credentials(
                access_key_id=existing["access_key_id"],
                secret_access_key=existing["secret_access_key"],
                session_token=existing.get("session_token"),
                region=verify_region,
                source="atmd_file",
            )
            storage = StorageBackend(
                StorageConfig(backend="s3", bucket=verify_bucket, region=verify_region)
            )
            try:
                verify_access(storage, saved_creds)
            except ATMDAuthError as exc:
                raise ATMDAuthError(
                    "Saved credentials are no longer valid; run `atmd.configure(refresh=True)`."
                ) from exc
            print(f"Using verified credentials at: {target}")
        else:
            print(f"Using saved credentials at: {target}")
        return target

    reusing_existing_keys = has_existing_keys and not refresh and not has_explicit_creds

    if reusing_existing_keys:
        resolved_key = existing["access_key_id"]
        resolved_secret = existing["secret_access_key"]
        resolved_token: str | None = existing.get("session_token")
    else:
        resolved_key = (access_key or input("ATMD AWS Access Key ID: ")).strip()
        resolved_secret = (secret_key or _prompt_secret()).strip()
        resolved_token = session_token.strip() or None if session_token is not None else None

    if not (resolved_key and resolved_secret):
        raise ATMDAuthError("Both Access Key ID and Secret Access Key are required.")

    creds = Credentials(
        access_key_id=resolved_key,
        secret_access_key=resolved_secret,
        session_token=resolved_token,
        region=verify_region,
        source="configure",
    )

    if verify:
        if not verify_bucket:
            raise ATMDAuthError(
                "Cannot verify credentials without a bucket name. "
                "Provide `bucket=...` or pass `verify=False`."
            )
        storage = StorageBackend(
            StorageConfig(backend="s3", bucket=verify_bucket, region=verify_region)
        )
        verify_access(storage, creds)

    persisted_bucket = explicit_bucket or (
        existing.get("bucket", "") if reusing_existing_keys else ""
    )
    persisted_region = explicit_region or (
        existing.get("region", "") if reusing_existing_keys else ""
    )

    payload: dict[str, str] = {
        "access_key_id": resolved_key,
        "secret_access_key": resolved_secret,
    }
    if resolved_token:
        payload["session_token"] = resolved_token
    if persisted_bucket:
        payload["bucket"] = persisted_bucket
    if persisted_region:
        payload["region"] = persisted_region

    _write_credentials_toml(target, payload)
    print(f"Saved credentials at: {target}")
    return target
