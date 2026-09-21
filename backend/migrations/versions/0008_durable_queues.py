"""Add durable webhook delivery and human review queues."""

from alembic import op
from app.database import Base

revision = "0008_durable_queues"
down_revision = "0007_identity_compliance"
branch_labels = None
depends_on = None

def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())

def downgrade() -> None:
    pass