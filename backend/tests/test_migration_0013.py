from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


def test_0013_route_outcome_memory_upgrade_and_downgrade(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'route-outcome-migration.db').as_posix()}"
    backend_root = Path(__file__).parents[1]
    config = Config(str(backend_root / "alembic.ini"))
    config.set_main_option("script_location", str(backend_root / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url)

    command.upgrade(config, "head")

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "route_outcomes" in inspector.get_table_names()
    columns = {column["name"] for column in inspector.get_columns("route_outcomes")}
    assert {
        "tenant_id",
        "project_id",
        "signature_hash",
        "behavior_version",
        "deterministic_failure",
        "expires_at_epoch",
    }.issubset(columns)

    command.downgrade(config, "0012_financial_audit_retention")

    assert "route_outcomes" not in inspect(engine).get_table_names()