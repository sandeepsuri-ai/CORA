"""Add persistent tenant-scoped semantic cache."""

from alembic import op

from app.database import Base


revision = "0004_persistent_semantic_cache"
down_revision = "0003_context_optimization"
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    # Cache evidence is non-authoritative and expires; destructive cleanup is explicit.
    pass