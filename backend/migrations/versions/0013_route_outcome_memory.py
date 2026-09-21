"""Add scoped route outcome memory."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "0013_route_outcome_memory"
down_revision = "0012_financial_audit_retention"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "route_outcomes" in inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        "route_outcomes",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("signature_hash", sa.String(length=64), nullable=False),
        sa.Column("behavior_version", sa.String(length=64), nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("attempt_ordinal", sa.Integer(), nullable=False),
        sa.Column("model_id", sa.String(length=80), nullable=False),
        sa.Column("tier", sa.String(length=16), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("deterministic_failure", sa.Boolean(), nullable=False),
        sa.Column("failed_evaluators_json", sa.Text(), nullable=False),
        sa.Column("context_variant", sa.String(length=32), nullable=False),
        sa.Column("estimated_cost_usd", sa.Numeric(precision=20, scale=8), nullable=False),
        sa.Column("expires_at_epoch", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("run_id", "attempt_ordinal", name="uq_route_outcome_attempt"),
    )
    op.create_index("ix_route_outcomes_tenant_id", "route_outcomes", ["tenant_id"])
    op.create_index("ix_route_outcomes_project_id", "route_outcomes", ["project_id"])
    op.create_index("ix_route_outcomes_signature_hash", "route_outcomes", ["signature_hash"])
    op.create_index("ix_route_outcomes_behavior_version", "route_outcomes", ["behavior_version"])
    op.create_index("ix_route_outcomes_run_id", "route_outcomes", ["run_id"])
    op.create_index("ix_route_outcomes_tier", "route_outcomes", ["tier"])
    op.create_index("ix_route_outcomes_expires_at_epoch", "route_outcomes", ["expires_at_epoch"])
    op.create_index(
        "ix_route_outcome_scope_signature",
        "route_outcomes",
        ["tenant_id", "project_id", "signature_hash", "behavior_version"],
    )


def downgrade() -> None:
    if "route_outcomes" in inspect(op.get_bind()).get_table_names():
        op.drop_table("route_outcomes")