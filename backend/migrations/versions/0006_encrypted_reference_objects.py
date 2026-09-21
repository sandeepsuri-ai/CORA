"""Add encrypted reference object metadata."""

from alembic import op
from app.database import Base

revision = "0006_encrypted_reference_objects"
down_revision = "0005_durable_experiments"
branch_labels = None
depends_on = None

def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())

def downgrade() -> None:
    pass