"""Add governed learned routing policy versions."""

from alembic import op
from app.database import Base

revision = "0010_learned_routing"
down_revision = "0009_billing_reconciliation"
branch_labels = None
depends_on = None

def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())

def downgrade() -> None:
    op.drop_table("learned_routing_policies")