import os
import shutil
import subprocess
from pathlib import Path

import pytest

from scripts import backup_postgres, restore_postgres


def test_backup_requires_postgresql_url(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("sys.argv", ["backup_postgres", str(tmp_path / "backup.dump")])
    monkeypatch.delenv("CORA_DATABASE_URL", raising=False)

    with pytest.raises(SystemExit, match="PostgreSQL"):
        backup_postgres.main()


def test_restore_requires_explicit_confirmation(monkeypatch, tmp_path: Path) -> None:
    backup = tmp_path / "backup.dump"
    backup.write_bytes(b"not-a-real-backup")
    monkeypatch.setattr("sys.argv", ["restore_postgres", str(backup)])

    with pytest.raises(SystemExit, match="--confirm"):
        restore_postgres.main()


def test_connection_options_keep_password_out_of_command() -> None:
    command, environment = backup_postgres.connection_options(
        "postgresql+psycopg://cora:p%40ss@postgres:5432/cora?sslmode=verify-full&sslrootcert=/tls/ca.crt"
    )

    assert command == [
        "--dbname",
        "cora",
        "--host",
        "postgres",
        "--port",
        "5432",
        "--username",
        "cora",
    ]
    assert "p@ss" not in " ".join(command)
    assert environment["PGPASSWORD"] == "p@ss"
    assert environment["PGSSLMODE"] == "verify-full"
    assert environment["PGSSLROOTCERT"] == "/tls/ca.crt"


def test_backup_validates_custom_archive(monkeypatch, tmp_path: Path) -> None:
    calls: list[list[str]] = []
    output = tmp_path / "backup.dump"

    def run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        if command[0] == "pg_dump":
            output.write_bytes(b"custom archive")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(backup_postgres.subprocess, "run", run)

    backup_postgres.create_backup(output, "postgresql://cora:secret@postgres/cora")

    assert calls[0][0:4] == ["pg_dump", "--format=custom", "--no-owner", "--file"]
    assert "secret" not in " ".join(calls[0])
    assert calls[1] == ["pg_restore", "--list", str(output)]


def test_restore_rejects_invalid_archive_before_destructive_call(
    monkeypatch, tmp_path: Path
) -> None:
    backup = tmp_path / "invalid.dump"
    backup.write_bytes(b"invalid")
    calls: list[list[str]] = []

    def run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(backup_postgres.subprocess, "run", run)

    with pytest.raises(ValueError, match="valid PostgreSQL"):
        restore_postgres.restore_backup(backup, "postgresql://cora@postgres/cora")

    assert calls == [["pg_restore", "--list", str(backup)]]


@pytest.mark.skipif(
    not os.getenv("CORA_TEST_POSTGRES_URL")
    or not shutil.which("pg_dump")
    or not shutil.which("pg_restore"),
    reason="requires CORA_TEST_POSTGRES_URL and PostgreSQL client tools",
)
def test_live_postgres_backup_is_a_valid_archive(tmp_path: Path) -> None:
    output = tmp_path / "live.dump"

    backup_postgres.create_backup(output, os.environ["CORA_TEST_POSTGRES_URL"])

    assert output.stat().st_size > 0
    backup_postgres.validate_archive(output)