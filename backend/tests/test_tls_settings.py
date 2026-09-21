from pathlib import Path

import pytest

from app.settings import Settings


def test_local_development_does_not_require_database_tls() -> None:
    Settings(database_url="sqlite:///local.db").validate_operating_posture()


def test_production_posture_rejects_wildcard_allowed_hosts(tmp_path: Path) -> None:
    ca_path = tmp_path / "ca.crt"
    ca_path.write_text("test CA", encoding="ascii")
    with pytest.raises(RuntimeError, match="explicit allowed hosts"):
        Settings(
            production_posture=True,
            allowed_hosts="*",
            database_url=(
                "postgresql+psycopg://db/cora?sslmode=verify-full&sslrootcert="
                f"{ca_path.as_posix()}"
            ),
            database_tls_ca_path=ca_path.as_posix(),
        ).validate_operating_posture()


def test_production_posture_rejects_debug_mode(tmp_path: Path) -> None:
    ca_path = tmp_path / "ca.crt"
    ca_path.write_text("test CA", encoding="ascii")
    with pytest.raises(RuntimeError, match="CORA_DEBUG=false"):
        Settings(
            production_posture=True,
            debug=True,
            database_url=(
                "postgresql+psycopg://db/cora?sslmode=verify-full&sslrootcert="
                f"{ca_path.as_posix()}"
            ),
            database_tls_ca_path=ca_path.as_posix(),
        ).validate_operating_posture()


@pytest.mark.parametrize(
    ("database_url", "ca_path", "message"),
    [
        ("sqlite:///production.db", None, "requires PostgreSQL"),
        ("postgresql+psycopg://db/cora?sslmode=require", None, "sslmode=verify-full"),
        (
            "postgresql+psycopg://db/cora?sslmode=verify-full&sslrootcert=/wrong/ca.crt",
            "/configured/ca.crt",
            "sslrootcert must match",
        ),
    ],
)
def test_production_posture_rejects_incomplete_tls(
    database_url: str, ca_path: str | None, message: str
) -> None:
    with pytest.raises(RuntimeError, match=message):
        Settings(
            production_posture=True,
            database_url=database_url,
            database_tls_ca_path=ca_path,
        ).validate_operating_posture()


def test_production_posture_accepts_verify_full_with_existing_ca(tmp_path: Path) -> None:
    ca_path = tmp_path / "ca.crt"
    ca_path.write_text("test CA", encoding="ascii")
    Settings(
        production_posture=True,
        database_url=(
            "postgresql+psycopg://db/cora?sslmode=verify-full&sslrootcert="
            f"{ca_path.as_posix()}"
        ),
        database_tls_ca_path=ca_path.as_posix(),
    ).validate_operating_posture()