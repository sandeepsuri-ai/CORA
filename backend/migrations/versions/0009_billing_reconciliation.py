"""Add provider invoice reconciliation records."""

from alembic import op
from app.database import Base

revision = "0009_billing_reconciliation"
down_revision = "0008_durable_queues"
branch_labels = None
depends_on = None

def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())

def downgrade() -> None:
    pass