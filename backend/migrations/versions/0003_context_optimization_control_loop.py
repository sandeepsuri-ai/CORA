"""Add context optimization control-loop telemetry."""

from alembic import op

from app.database import Base


revision = "0003_context_optimization"
down_revision = "0002_commercial_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    # Preserve run evidence on downgrade; explicit destructive cleanup is not automatic.
    pass
