"""Add durable experiments and assignments."""

from alembic import op
from sqlalchemy import inspect, text

from app.database import Base


revision = "0005_durable_experiments"
down_revision = "0004_persistent_semantic_cache"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    Base.metadata.create_all(bind=connection)
    replay_columns = {
        column["name"] for column in inspect(connection).get_columns("replays")
    }
    if "tenant_id" not in replay_columns:
        connection.execute(text("ALTER TABLE replays ADD COLUMN tenant_id VARCHAR(36) NOT NULL DEFAULT 'demo-tenant'"))
    if "latency_delta_ms" not in replay_columns:
        connection.execute(text("ALTER TABLE replays ADD COLUMN latency_delta_ms INTEGER NOT NULL DEFAULT 0"))
    if "details_json" not in replay_columns:
        connection.execute(text("ALTER TABLE replays ADD COLUMN details_json TEXT NOT NULL DEFAULT '{}'"))


def downgrade() -> None:
    # Preserve experiment decisions and outcomes unless explicitly purged.
    pass