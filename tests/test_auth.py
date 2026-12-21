"""Unit tests for credential resolution, configure(), and DuckDB auth/cache setup."""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Any

import pytest

import atmd_data_tools as atmd
from atmd_data_tools import auth
from atmd_data_tools.config import StorageBackend
from atmd_data_tools.exceptions import ATMDAuthError, ATMDQueryError
from atmd_data_tools.models import Credentials, StorageConfig


class _FakeConnection:
    """Minimal stand-in for duckdb.DuckDBPyConnection that records SQL statements."""

    def __init__(self, *, fail_on: dict[str, int] | None = None) -> None:
        self.statements: list[str] = []
        self.closed = False
        self._remaining_failures = dict(fail_on or {})

    def execute(self, sql: str) -> _FakeConnection:
        self.statements.append(sql)
        remaining = self._remaining_failures.get(sql, 0)
        if remaining > 0:
            self._remaining_failures[sql] = remaining - 1
            raise RuntimeError(f"Simulated DuckDB failure for: {sql}")
        return self

    def fetchone(self) -> tuple[int]:
        return (1,)

    def close(self) -> None:
        self.closed = True


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Clear ATMD/AWS env vars and redirect config paths into tmp_path."""
    for var in (
        "ATMD_ACCESS_KEY_ID",
        "ATMD_SECRET_ACCESS_KEY",
        "ATMD_SESSION_TOKEN",
        "ATMD_REGION",
        "ATMD_BUCKET",
        "ATMD_CACHE_DIR",
        "ATMD_DISK_CACHE",
        "ATMD_MAX_TEMP_SIZE",
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
        "AWS_REGION",
        "AWS_DEFAULT_REGION",
        "AWS_PROFILE",
    ):
        monkeypatch.delenv(var, raising=False)

    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(tmp_path / "aws_creds"))
    monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "aws_config"))
    monkeypatch.setattr(auth, "credentials_file_path", lambda: tmp_path / "credentials.toml")


def test_resolve_explicit_kwargs_highest_priority(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ATMD_ACCESS_KEY_ID", "env-key")
    monkeypatch.setenv("ATMD_SECRET_ACCESS_KEY", "env-secret")

    creds = auth.resolve_credentials(
        access_key="arg-key", secret_key="arg-secret", region="us-west-2"
    )
    assert creds.access_key_id == "arg-key"
    assert creds.secret_access_key == "arg-secret"
    assert creds.region == "us-west-2"
    assert creds.source == "explicit"


def test_resolve_partial_explicit_raises() -> None:
    with pytest.raises(ATMDAuthError, match="must be provided together"):
        auth.resolve_credentials(access_key="only-key")


def test_resolve_atmd_env_overrides_aws_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ATMD_ACCESS_KEY_ID", "atmd-key")
    monkeypatch.setenv("ATMD_SECRET_ACCESS_KEY", "atmd-secret")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "aws-key")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "aws-secret")

    creds = auth.resolve_credentials()
    assert creds.access_key_id == "atmd-key"
    assert creds.source == "atmd_env"


def test_resolve_from_credentials_toml(tmp_path: Path) -> None:
    toml_path = tmp_path / "credentials.toml"
    toml_path.write_text(
        'access_key_id = "file-key"\n'
        'secret_access_key = "file-secret"\n'
        'region = "us-west-1"\n'
        'bucket = "my-bucket"\n',
        encoding="utf-8",
    )

    creds = auth.resolve_credentials()
    assert creds.access_key_id == "file-key"
    assert creds.secret_access_key == "file-secret"
    assert creds.region == "us-west-1"
    assert creds.source == "atmd_file"


def test_resolve_from_aws_profile(tmp_path: Path) -> None:
    (tmp_path / "aws_creds").write_text(
        "[cdphe]\naws_access_key_id = prof-key\naws_secret_access_key = prof-secret\n",
        encoding="utf-8",
    )
    (tmp_path / "aws_config").write_text(
        "[profile cdphe]\nregion = us-east-2\n",
        encoding="utf-8",
    )

    creds = auth.resolve_credentials(profile="cdphe")
    assert creds.access_key_id == "prof-key"
    assert creds.secret_access_key == "prof-secret"
    assert creds.region == "us-east-2"
    assert creds.source == "aws_profile:cdphe"


def test_resolve_missing_aws_profile_raises() -> None:
    with pytest.raises(ATMDAuthError, match="not found"):
        auth.resolve_credentials(profile="nonexistent")


def test_resolve_from_aws_sso_profile(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / "aws_config").write_text(
        "[profile cdphe-sso]\nsso_session = cdphe\nregion = us-east-1\n",
        encoding="utf-8",
    )

    class _FakeCompletedProcess:
        returncode = 0
        stdout = (
            '{"Version": 1, "AccessKeyId": "sso-key", '
            '"SecretAccessKey": "sso-secret", "SessionToken": "sso-token"}'
        )
        stderr = ""

    monkeypatch.setattr(auth.shutil, "which", lambda _cmd: "aws")
    monkeypatch.setattr(auth.subprocess, "run", lambda *a, **kw: _FakeCompletedProcess())
    monkeypatch.setenv("AWS_PROFILE", "cdphe-sso")

    creds = auth.resolve_credentials()
    assert creds.access_key_id == "sso-key"
    assert creds.secret_access_key == "sso-secret"
    assert creds.session_token == "sso-token"
    assert creds.region == "us-east-1"
    assert creds.source == "aws_profile:cdphe-sso"


def test_resolve_expired_aws_sso_profile_raises(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "aws_config").write_text(
        "[profile cdphe-sso]\nsso_session = cdphe\n",
        encoding="utf-8",
    )

    class _FakeFailedProcess:
        returncode = 255
        stdout = ""
        stderr = "Error when retrieving token from sso: Token has expired"

    monkeypatch.setattr(auth.shutil, "which", lambda _cmd: "aws")
    monkeypatch.setattr(auth.subprocess, "run", lambda *a, **kw: _FakeFailedProcess())

    with pytest.raises(ATMDAuthError, match="aws sso login --profile cdphe-sso"):
        auth.resolve_credentials(profile="cdphe-sso")


def test_resolve_anonymous_fallback() -> None:
    creds = auth.resolve_credentials()
    assert not creds.is_authenticated
    assert creds.source == "anonymous"


def test_default_cache_dir_and_disk_cache_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    custom = tmp_path / "custom_cache"
    monkeypatch.setenv("ATMD_CACHE_DIR", str(custom))
    assert auth.default_cache_dir() == custom

    assert auth.default_disk_cache_enabled() is False
    for truthy in ("1", "true", "TRUE", "yes", "on"):
        monkeypatch.setenv("ATMD_DISK_CACHE", truthy)
        assert auth.default_disk_cache_enabled() is True
    for falsy in ("0", "false", "", "no"):
        monkeypatch.setenv("ATMD_DISK_CACHE", falsy)
        assert auth.default_disk_cache_enabled() is False


def test_configure_duckdb_connection_local_is_noop(tmp_path: Path) -> None:
    fake = _FakeConnection()
    storage = StorageBackend(StorageConfig(backend="local", local_root=str(tmp_path)))

    auth.configure_duckdb_connection(fake, storage, Credentials(source="anonymous"))  # type: ignore[arg-type]
    assert fake.statements == []


def test_configure_duckdb_connection_https_and_spill(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake = _FakeConnection()
    storage = StorageBackend(StorageConfig(backend="https", base_url="https://data.example.org"))
    spill_dir = tmp_path / "spill"

    auth.configure_duckdb_connection(
        fake,  # type: ignore[arg-type]
        storage,
        Credentials(source="anonymous"),
        enable_spill=True,
        temp_directory=spill_dir,
    )

    assert spill_dir.is_dir()
    assert "INSTALL httpfs;" in fake.statements
    assert "LOAD httpfs;" in fake.statements
    assert "SET enable_http_metadata_cache = true;" in fake.statements
    assert "SET enable_external_file_cache = true;" in fake.statements
    assert f"SET temp_directory = {auth._sql_literal(str(spill_dir))};" in fake.statements
    assert f"SET max_temp_directory_size = '{auth.DEFAULT_MAX_TEMP_SIZE}';" in fake.statements
    assert "SET external_file_cache_spill = true;" in fake.statements
    assert not any("cache_httpfs" in s for s in fake.statements)
    assert not any("CREATE OR REPLACE SECRET" in s for s in fake.statements)

    # ATMD_MAX_TEMP_SIZE overrides the default spill cap
    fake_env = _FakeConnection()
    monkeypatch.setenv("ATMD_MAX_TEMP_SIZE", "512MB")
    auth.configure_duckdb_connection(
        fake_env,  # type: ignore[arg-type]
        storage,
        Credentials(source="anonymous"),
        enable_spill=True,
        temp_directory=spill_dir,
    )
    assert "SET max_temp_directory_size = '512MB';" in fake_env.statements


def test_configure_duckdb_connection_s3_and_spill_disabled(tmp_path: Path) -> None:
    fake = _FakeConnection()
    storage = StorageBackend(StorageConfig(backend="s3", bucket="test-bucket"))
    creds = Credentials(
        access_key_id="k",
        secret_access_key="s",
        session_token="t",
        region="us-east-1",
        source="explicit",
    )

    auth.configure_duckdb_connection(
        fake,  # type: ignore[arg-type]
        storage,
        creds,
        enable_spill=False,
        temp_directory=tmp_path / "should_not_be_created",
    )

    assert not (tmp_path / "should_not_be_created").exists()
    assert "SET enable_http_metadata_cache = true;" in fake.statements
    assert "SET enable_external_file_cache = true;" in fake.statements
    assert not any("external_file_cache_spill" in s for s in fake.statements)
    assert not any("temp_directory" in s for s in fake.statements)
    assert any("CREATE OR REPLACE SECRET atmd_s3" in s for s in fake.statements)


def test_configure_duckdb_connection_skips_unwritable_spill_dir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake = _FakeConnection()
    storage = StorageBackend(StorageConfig(backend="https", base_url="https://data.example.org"))
    monkeypatch.setattr(auth.os, "access", lambda *_args: False)

    auth.configure_duckdb_connection(
        fake,  # type: ignore[arg-type]
        storage,
        Credentials(source="anonymous"),
        enable_spill=True,
        temp_directory=tmp_path / "readonly_spill",
    )

    assert "SET enable_http_metadata_cache = true;" in fake.statements
    assert "SET enable_external_file_cache = true;" in fake.statements
    assert not any("external_file_cache_spill" in s for s in fake.statements)


def test_configure_duckdb_connection_disk_cache_preinstalled_and_install_path(
    tmp_path: Path,
) -> None:
    storage = StorageBackend(StorageConfig(backend="https", base_url="https://data.example.org"))
    block_dir = tmp_path / "http_blocks"
    spill_dir = tmp_path / "spill"

    # Pre-installed extension (e.g., baked into Docker image): loads without INSTALL
    fake_pre = _FakeConnection()
    auth.configure_duckdb_connection(
        fake_pre,  # type: ignore[arg-type]
        storage,
        Credentials(source="anonymous"),
        enable_spill=True,
        enable_disk_cache=True,
        disk_cache_directory=block_dir,
        temp_directory=spill_dir,
    )
    assert block_dir.is_dir()
    assert not spill_dir.exists()
    assert "LOAD cache_httpfs;" in fake_pre.statements
    assert "INSTALL cache_httpfs FROM community;" not in fake_pre.statements
    assert (
        f"SET cache_httpfs_cache_directory = {auth._sql_literal(str(block_dir))};"
        in fake_pre.statements
    )
    assert "SET cache_httpfs_enable_cache_validation = true;" in fake_pre.statements
    # Mutually exclusive with DuckDB's built-in external_file_cache / spill
    assert not any("enable_external_file_cache" in s for s in fake_pre.statements)
    assert not any("external_file_cache_spill" in s for s in fake_pre.statements)

    # First-run path: initial LOAD fails, installs from community, then loads
    fake_install = _FakeConnection(fail_on={"LOAD cache_httpfs;": 1})
    auth.configure_duckdb_connection(
        fake_install,  # type: ignore[arg-type]
        storage,
        Credentials(source="anonymous"),
        enable_spill=True,
        enable_disk_cache=True,
        disk_cache_directory=block_dir,
        temp_directory=spill_dir,
    )
    assert "INSTALL cache_httpfs FROM community;" in fake_install.statements
    assert fake_install.statements.count("LOAD cache_httpfs;") == 2
    assert "SET cache_httpfs_enable_cache_validation = true;" in fake_install.statements


def test_configure_duckdb_connection_disk_cache_falls_back_on_error(tmp_path: Path) -> None:
    storage = StorageBackend(StorageConfig(backend="https", base_url="https://data.example.org"))
    block_dir = tmp_path / "http_blocks"
    spill_dir = tmp_path / "spill"

    fake = _FakeConnection(
        fail_on={
            "LOAD cache_httpfs;": 1,
            "INSTALL cache_httpfs FROM community;": 1,
        }
    )
    with pytest.warns(UserWarning, match="cache_httpfs"):
        auth.configure_duckdb_connection(
            fake,  # type: ignore[arg-type]
            storage,
            Credentials(source="anonymous"),
            enable_spill=True,
            enable_disk_cache=True,
            disk_cache_directory=block_dir,
            temp_directory=spill_dir,
        )

    assert spill_dir.is_dir()
    assert "SET enable_external_file_cache = true;" in fake.statements
    assert "SET external_file_cache_spill = true;" in fake.statements


def test_configure_duckdb_connection_disk_cache_unwritable_dir_falls_back(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    storage = StorageBackend(StorageConfig(backend="https", base_url="https://data.example.org"))
    fake = _FakeConnection()
    monkeypatch.setattr(auth.os, "access", lambda *_args: False)

    with pytest.warns(UserWarning, match="not writable"):
        auth.configure_duckdb_connection(
            fake,  # type: ignore[arg-type]
            storage,
            Credentials(source="anonymous"),
            enable_spill=True,
            enable_disk_cache=True,
            disk_cache_directory=tmp_path / "readonly_blocks",
            temp_directory=tmp_path / "readonly_spill",
        )

    assert not any("cache_httpfs" in s for s in fake.statements)
    assert "SET enable_external_file_cache = true;" in fake.statements
    assert not any("external_file_cache_spill" in s for s in fake.statements)


def test_verify_access_disables_spill_and_disk_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeConnection()
    seen_kwargs: list[dict[str, Any]] = []

    def fake_configure(con: Any, storage: Any, creds: Any, **kwargs: Any) -> None:
        seen_kwargs.append(kwargs)

    monkeypatch.setattr(auth.duckdb, "connect", lambda: fake)
    monkeypatch.setattr(auth, "configure_duckdb_connection", fake_configure)

    storage = StorageBackend(StorageConfig(backend="https", base_url="https://data.example.org"))
    auth.verify_access(storage, Credentials(source="anonymous"))

    assert seen_kwargs == [{"enable_spill": False, "enable_disk_cache": False}]
    assert fake.closed is True


def test_configure_writes_toml_and_permissions(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    verified: list[tuple[str | None, str | None]] = []
    monkeypatch.setattr(
        auth,
        "verify_access",
        lambda storage, creds: verified.append((storage.config.bucket, creds.access_key_id)),
    )

    path = auth.configure(
        access_key="my-key",
        secret_key='my-"quoted"-secret',
        bucket="cdphe-test-bucket",
        region="us-east-1",
        verify=True,
    )

    assert path == tmp_path / "credentials.toml"
    assert verified == [("cdphe-test-bucket", "my-key")]
    assert f"Saved credentials at: {path}" in capsys.readouterr().out

    saved = auth.load_saved_config(path)
    assert saved["access_key_id"] == "my-key"
    assert saved["secret_access_key"] == 'my-"quoted"-secret'
    assert saved["bucket"] == "cdphe-test-bucket"
    assert saved["region"] == "us-east-1"

    if os.name == "posix":
        mode = stat.S_IMODE(path.stat().st_mode)
        assert mode == 0o600


def test_configure_interactive_prompts_omit_session_token_and_default_bucket(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    inputs = iter(["prompt-key"])
    getpass_prompts: list[str] = []

    def fake_getpass(prompt: str = "") -> str:
        getpass_prompts.append(prompt)
        return "prompt-secret"

    monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs))
    monkeypatch.setattr(auth.getpass, "getpass", fake_getpass)

    path = auth.configure(verify=False)
    saved = auth.load_saved_config(path)
    assert saved["access_key_id"] == "prompt-key"
    assert saved["secret_access_key"] == "prompt-secret"
    assert "session_token" not in saved
    assert "bucket" not in saved
    assert "region" not in saved
    assert len(getpass_prompts) == 1
    assert f"Saved credentials at: {path}" in capsys.readouterr().out


def test_configure_interactive_dev_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    inputs = iter(["prompt-key"])
    secrets = iter(["prompt-secret"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs))
    monkeypatch.setattr(auth.getpass, "getpass", lambda _prompt="": next(secrets))

    path = auth.configure(bucket="dev-test-bucket", region="us-west-2", verify=False)
    saved = auth.load_saved_config(path)
    assert saved["bucket"] == "dev-test-bucket"
    assert saved["region"] == "us-west-2"


def test_configure_with_session_token(monkeypatch: pytest.MonkeyPatch) -> None:
    verified: list[tuple[str | None, str | None]] = []
    monkeypatch.setattr(
        auth,
        "verify_access",
        lambda _storage, creds: verified.append((creds.access_key_id, creds.session_token)),
    )

    path = auth.configure(
        access_key="temp-key",
        secret_key="temp-secret",
        session_token="temp-token",
        bucket="cdphe-test-bucket",
        region="us-east-1",
        verify=True,
    )

    assert verified == [("temp-key", "temp-token")]
    saved = auth.load_saved_config(path)
    assert saved["session_token"] == "temp-token"

    creds = auth.resolve_credentials()
    assert creds.session_token == "temp-token"
    assert creds.source == "atmd_file"


def test_configure_reuses_and_verifies_existing_credentials(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    toml_path = tmp_path / "credentials.toml"
    toml_path.write_text(
        'access_key_id = "saved-key"\nsecret_access_key = "saved-secret"\n',
        encoding="utf-8",
    )

    verified: list[tuple[str | None, str | None, str]] = []
    monkeypatch.setattr(
        auth,
        "verify_access",
        lambda storage, creds: verified.append(
            (storage.config.bucket, creds.access_key_id, creds.region)
        ),
    )
    monkeypatch.setattr("builtins.input", lambda _p="": pytest.fail("Should not prompt for key"))
    monkeypatch.setattr(
        auth.getpass, "getpass", lambda _p="": pytest.fail("Should not prompt for secret")
    )

    path = auth.configure()
    assert path == toml_path
    assert verified == [(auth.DEFAULT_BUCKET, "saved-key", auth.DEFAULT_REGION)]
    assert f"Using verified credentials at: {path}" in capsys.readouterr().out


def test_configure_existing_invalid_credentials_raises_without_prompting(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    toml_path = tmp_path / "credentials.toml"
    toml_path.write_text(
        'access_key_id = "stale-key"\nsecret_access_key = "stale-secret"\n',
        encoding="utf-8",
    )

    def fail_verify(_storage: Any, _creds: Any) -> None:
        raise ATMDAuthError("Access denied")

    monkeypatch.setattr(auth, "verify_access", fail_verify)
    monkeypatch.setattr("builtins.input", lambda _p="": pytest.fail("Should not prompt"))
    monkeypatch.setattr(auth.getpass, "getpass", lambda _p="": pytest.fail("Should not prompt"))

    with pytest.raises(
        ATMDAuthError,
        match=r"Saved credentials are no longer valid; run `atmd\.configure\(refresh=True\)`\.",
    ):
        auth.configure()


def test_configure_existing_network_error_propagates(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    toml_path = tmp_path / "credentials.toml"
    toml_path.write_text(
        'access_key_id = "good-key"\nsecret_access_key = "good-secret"\n',
        encoding="utf-8",
    )

    def fail_network(_storage: Any, _creds: Any) -> None:
        raise ATMDQueryError("Connection timed out")

    monkeypatch.setattr(auth, "verify_access", fail_network)

    with pytest.raises(ATMDQueryError, match="Connection timed out"):
        auth.configure()


def test_configure_existing_verify_false_skips_prompt_and_verification(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    toml_path = tmp_path / "credentials.toml"
    toml_path.write_text(
        'access_key_id = "saved-key"\nsecret_access_key = "saved-secret"\n',
        encoding="utf-8",
    )

    monkeypatch.setattr(
        auth, "verify_access", lambda *_a: pytest.fail("Should not verify when verify=False")
    )
    monkeypatch.setattr("builtins.input", lambda _p="": pytest.fail("Should not prompt"))
    monkeypatch.setattr(auth.getpass, "getpass", lambda _p="": pytest.fail("Should not prompt"))

    path = auth.configure(verify=False)
    assert path == toml_path
    assert f"Using saved credentials at: {path}" in capsys.readouterr().out


def test_configure_refresh_reprompts_and_clears_pinned_bucket_and_region(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    toml_path = tmp_path / "credentials.toml"
    toml_path.write_text(
        'access_key_id = "old-key"\n'
        'secret_access_key = "old-secret"\n'
        'bucket = "old-bucket"\n'
        'region = "us-west-2"\n',
        encoding="utf-8",
    )

    inputs = iter(["new-key"])
    secrets = iter(["new-secret"])
    monkeypatch.setattr("builtins.input", lambda _p="": next(inputs))
    monkeypatch.setattr(auth.getpass, "getpass", lambda _p="": next(secrets))

    path = auth.configure(refresh=True, verify=False)
    saved = auth.load_saved_config(path)
    assert saved["access_key_id"] == "new-key"
    assert saved["secret_access_key"] == "new-secret"
    assert "bucket" not in saved
    assert "region" not in saved
    assert f"Saved credentials at: {path}" in capsys.readouterr().out


def test_configure_refresh_overwrites_corrupt_file(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    toml_path = tmp_path / "credentials.toml"
    toml_path.write_text("not valid = [toml", encoding="utf-8")

    with pytest.raises(ATMDAuthError, match=r"refresh=True"):
        auth.configure(verify=False)

    inputs = iter(["recovered-key"])
    secrets = iter(["recovered-secret"])
    monkeypatch.setattr("builtins.input", lambda _p="": next(inputs))
    monkeypatch.setattr(auth.getpass, "getpass", lambda _p="": next(secrets))

    path = auth.configure(refresh=True, verify=False)
    saved = auth.load_saved_config(path)
    assert saved["access_key_id"] == "recovered-key"
    assert saved["secret_access_key"] == "recovered-secret"


def test_configure_bucket_override_reuses_saved_keys(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    toml_path = tmp_path / "credentials.toml"
    toml_path.write_text(
        'access_key_id = "saved-key"\nsecret_access_key = "saved-secret"\n',
        encoding="utf-8",
    )

    verified: list[tuple[str | None, str | None]] = []
    monkeypatch.setattr(
        auth,
        "verify_access",
        lambda storage, creds: verified.append((storage.config.bucket, creds.access_key_id)),
    )
    monkeypatch.setattr("builtins.input", lambda _p="": pytest.fail("Should not prompt"))
    monkeypatch.setattr(auth.getpass, "getpass", lambda _p="": pytest.fail("Should not prompt"))

    path = auth.configure(bucket="override-bucket")
    assert verified == [("override-bucket", "saved-key")]

    saved = auth.load_saved_config(path)
    assert saved["access_key_id"] == "saved-key"
    assert saved["secret_access_key"] == "saved-secret"
    assert saved["bucket"] == "override-bucket"
    assert "region" not in saved


def test_top_level_configure_forwards_refresh(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    seen: list[bool] = []
    reset_called: list[bool] = []

    def fake_configure(**kwargs: Any) -> Path:
        seen.append(bool(kwargs["refresh"]))
        return tmp_path / "credentials.toml"

    monkeypatch.setattr(auth, "configure", fake_configure)
    monkeypatch.setattr(atmd, "reset_default_client", lambda: reset_called.append(True))

    result = atmd.configure(refresh=True)
    assert result == tmp_path / "credentials.toml"
    assert seen == [True]
    assert reset_called == [True]


def test_translate_duckdb_auth_errors() -> None:
    storage = StorageBackend(StorageConfig(backend="s3", bucket="test-bucket"))

    anon_err = auth.translate_duckdb_error(
        RuntimeError("HTTP Error: HTTP GET error on '...' (HTTP 403)"),
        storage,
        Credentials(source="anonymous"),
    )
    assert isinstance(anon_err, ATMDAuthError)
    assert "atmd.configure()" in str(anon_err)

    other_err = auth.translate_duckdb_error(
        RuntimeError("Binder Error: column foo not found"),
        storage,
        Credentials(source="anonymous"),
    )
    assert isinstance(other_err, ATMDQueryError)


def test_prompt_secret_uses_asterisk_masking_on_py314_plus(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, str | None]] = []

    def fake_getpass(prompt: str = "", *, echo_char: str | None = None) -> str:
        calls.append((prompt, echo_char))
        return "masked-secret"

    monkeypatch.setattr(auth.sys, "version_info", (3, 14, 0, "final", 0))
    monkeypatch.setattr(auth.getpass, "getpass", fake_getpass)

    assert auth._prompt_secret() == "masked-secret"
    assert calls == [("ATMD AWS Secret Access Key: ", "*")]


def test_prompt_secret_falls_back_when_echo_char_unsupported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def legacy_getpass(prompt: str = "") -> str:
        calls.append(prompt)
        return "hidden-secret"

    monkeypatch.setattr(auth.sys, "version_info", (3, 14, 0, "final", 0))
    monkeypatch.setattr(auth.getpass, "getpass", legacy_getpass)

    assert auth._prompt_secret() == "hidden-secret"
    assert calls == ["ATMD AWS Secret Access Key (input hidden): "]
