"""Unit tests for credential resolution, configure(), and DuckDB error translation."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from atmd_data_tools import auth
from atmd_data_tools.config import StorageBackend
from atmd_data_tools.exceptions import ATMDAuthError, ATMDQueryError
from atmd_data_tools.models import Credentials, StorageConfig


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Clear ATMD/AWS env vars and redirect config paths into tmp_path."""
    for var in (
        "ATMD_ACCESS_KEY_ID",
        "ATMD_SECRET_ACCESS_KEY",
        "ATMD_SESSION_TOKEN",
        "ATMD_REGION",
        "ATMD_BUCKET",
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


def test_configure_writes_toml_and_permissions(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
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

    saved = auth.load_saved_config(path)
    assert saved["access_key_id"] == "my-key"
    assert saved["secret_access_key"] == 'my-"quoted"-secret'
    assert saved["bucket"] == "cdphe-test-bucket"

    if os.name == "posix":
        mode = stat.S_IMODE(path.stat().st_mode)
        assert mode == 0o600


def test_configure_interactive_prompts(monkeypatch: pytest.MonkeyPatch) -> None:
    inputs = iter(["prompt-key"])
    secrets = iter(["prompt-secret", ""])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs))
    monkeypatch.setattr(auth.getpass, "getpass", lambda _prompt="": next(secrets))

    path = auth.configure(verify=False)
    saved = auth.load_saved_config(path)
    assert saved["access_key_id"] == "prompt-key"
    assert saved["secret_access_key"] == "prompt-secret"
    assert "session_token" not in saved
    assert saved["bucket"] == auth.DEFAULT_BUCKET
    assert saved["region"] == auth.DEFAULT_REGION


def test_configure_interactive_dev_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    inputs = iter(["prompt-key"])
    secrets = iter(["prompt-secret", ""])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs))
    monkeypatch.setattr(auth.getpass, "getpass", lambda _prompt="": next(secrets))

    path = auth.configure(bucket="dev-test-bucket", region="us-west-2", verify=False)
    saved = auth.load_saved_config(path)
    assert saved["bucket"] == "dev-test-bucket"
    assert saved["region"] == "us-west-2"


def test_configure_with_session_token(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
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
