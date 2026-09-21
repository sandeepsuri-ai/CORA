"""Add commercial governance and replay schema."""

from alembic import op
from sqlalchemy import inspect, text

from app.database import Base


revision = "0002_commercial_foundation"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    Base.metadata.create_all(bind=connection)
    columns = {column["name"] for column in inspect(connection).get_columns("runs")}
    if "tenant_id" not in columns:
        connection.execute(text("ALTER TABLE runs ADD COLUMN tenant_id VARCHAR(36) NOT NULL DEFAULT 'demo-tenant'"))
    if "project_id" not in columns:
        connection.execute(text("ALTER TABLE runs ADD COLUMN project_id VARCHAR(36) NOT NULL DEFAULT 'demo-project'"))
    if "cache_hit" not in columns:
        connection.execute(text("ALTER TABLE runs ADD COLUMN cache_hit BOOLEAN NOT NULL DEFAULT 0"))
    verification_columns = {column["name"] for column in inspect(connection).get_columns("verification_results")}
    if "evaluator_version" not in verification_columns:
        connection.execute(text("ALTER TABLE verification_results ADD COLUMN evaluator_version VARCHAR(24) NOT NULL DEFAULT '1.0'"))


def downgrade() -> None:
    # SQLite column removal is intentionally omitted; preserve run telemetry.
    pass
