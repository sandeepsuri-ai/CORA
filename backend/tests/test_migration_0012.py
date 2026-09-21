from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text


def test_alembic_accepts_percent_encoded_database_password() -> None:
    config = Config()
    database_url = "postgresql+psycopg://user:encoded%2Bvalue%3D@db/cora"
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))

    assert config.get_main_option("sqlalchemy.url") == database_url


def test_0012_upgrades_legacy_sqlite_money_and_audit_schema(tmp_path: Path) -> None:
    database_path = tmp_path / "legacy.db"
    database_url = f"sqlite:///{database_path.as_posix()}"
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)"))
        connection.execute(text("INSERT INTO alembic_version VALUES ('0011_policy_evidence_integrity')"))
        connection.execute(text("CREATE TABLE project_quotas (project_id VARCHAR(36) PRIMARY KEY, monthly_cost_usd FLOAT NOT NULL)"))
        connection.execute(text("CREATE TABLE usage_meter (id INTEGER PRIMARY KEY, estimated_cost_usd FLOAT NOT NULL, baseline_cost_usd FLOAT NOT NULL)"))
        connection.execute(text("CREATE TABLE provider_invoice_items (id VARCHAR(36) PRIMARY KEY, amount_usd FLOAT NOT NULL)"))
        connection.execute(text("CREATE TABLE audit_events (id VARCHAR(36) PRIMARY KEY, tenant_id VARCHAR(36) NOT NULL, project_id VARCHAR(36), actor VARCHAR(64) NOT NULL, event_type VARCHAR(64) NOT NULL, status VARCHAR(16) NOT NULL, details_json TEXT NOT NULL, created_at DATETIME NOT NULL)"))
        connection.execute(text("INSERT INTO project_quotas VALUES ('project', 0.1)"))
        connection.execute(text("INSERT INTO usage_meter VALUES (1, 0.1, 0.2)"))
        connection.execute(text("INSERT INTO provider_invoice_items VALUES ('item', 0.3)"))
        connection.execute(text("INSERT INTO audit_events VALUES ('legacy', 'tenant', 'project', 'actor', 'event', 'ok', '{}', '2026-09-18 00:00:00')"))

    backend_root = Path(__file__).parents[1]
    config = Config(str(backend_root / "alembic.ini"))
    config.set_main_option("script_location", str(backend_root / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")

    columns = {
        (table_name, column_name): next(
            column["type"]
            for column in inspect(engine).get_columns(table_name)
            if column["name"] == column_name
        )
        for table_name, column_name in (
            ("project_quotas", "monthly_cost_usd"),
            ("usage_meter", "estimated_cost_usd"),
            ("usage_meter", "baseline_cost_usd"),
            ("provider_invoice_items", "amount_usd"),
        )
    }
    assert all(column.precision == 20 and column.scale == 8 for column in columns.values())
    with engine.connect() as connection:
        quota = connection.execute(text("SELECT monthly_cost_usd FROM project_quotas")).scalar_one()
        usage = connection.execute(text("SELECT estimated_cost_usd, baseline_cost_usd FROM usage_meter")).one()
        invoice = connection.execute(text("SELECT amount_usd FROM provider_invoice_items")).scalar_one()
        legacy = connection.execute(text("SELECT chain_version, sequence, previous_digest, event_digest FROM audit_events WHERE id='legacy'")).one()
    assert Decimal(str(quota)) == Decimal("0.1")
    assert tuple(Decimal(str(value)) for value in usage) == (Decimal("0.1"), Decimal("0.2"))
    assert Decimal(str(invoice)) == Decimal("0.3")
    assert tuple(legacy) == ("legacy-unverified", None, None, None)
    assert "audit_chain_heads" in inspect(engine).get_table_names()