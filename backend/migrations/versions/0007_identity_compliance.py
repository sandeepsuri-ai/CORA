"""Add OIDC governance, rate-limit, and compliance persistence."""

from alembic import op
from app.database import Base

revision = "0007_identity_compliance"
down_revision = "0006_encrypted_reference_objects"
branch_labels = None
depends_on = None

def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())

def downgrade() -> None:
    pass