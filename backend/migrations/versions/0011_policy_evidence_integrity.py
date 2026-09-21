"""Add learned policy evidence integrity digest."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0011_policy_evidence_integrity"
down_revision = "0010_learned_routing"
branch_labels = None
depends_on = None

def upgrade() -> None:
    connection = op.get_bind()
    columns = {
        column["name"]
        for column in inspect(connection).get_columns("learned_routing_policies")
    }
    if "evidence_sha256" not in columns:
        op.add_column(
            "learned_routing_policies",
            sa.Column("evidence_sha256", sa.String(length=64), nullable=False, server_default=""),
        )

def downgrade() -> None:
    columns = {
        column["name"]
        for column in inspect(op.get_bind()).get_columns("learned_routing_policies")
    }
    if "evidence_sha256" in columns:
        op.drop_column("learned_routing_policies", "evidence_sha256")