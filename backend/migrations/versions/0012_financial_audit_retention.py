"""Use fixed-point USD values and add canonical audit chains."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "0012_financial_audit_retention"
down_revision = "0011_policy_evidence_integrity"
branch_labels = None
depends_on = None


MONEY_COLUMNS = (
    ("project_quotas", "monthly_cost_usd"),
    ("usage_meter", "estimated_cost_usd"),
    ("usage_meter", "baseline_cost_usd"),
    ("provider_invoice_items", "amount_usd"),
)


def upgrade() -> None:
    connection = op.get_bind()
    for table_name, column_name in MONEY_COLUMNS:
        column = next(
            item
            for item in inspect(connection).get_columns(table_name)
            if item["name"] == column_name
        )
        if not (
            isinstance(column["type"], sa.Numeric)
            and column["type"].precision == 20
            and column["type"].scale == 8
        ):
            with op.batch_alter_table(table_name) as batch_op:
                batch_op.alter_column(
                    column_name,
                    existing_type=column["type"],
                    type_=sa.Numeric(precision=20, scale=8),
                    existing_nullable=False,
                    postgresql_using=f"CAST({column_name} AS NUMERIC(20, 8))",
                )

    audit_columns = {column["name"] for column in inspect(connection).get_columns("audit_events")}
    audit_constraints = {
        constraint["name"]
        for constraint in inspect(connection).get_unique_constraints("audit_events")
    }
    audit_indexes = {index["name"] for index in inspect(connection).get_indexes("audit_events")}
    with op.batch_alter_table("audit_events") as batch_op:
        if "scope_key" not in audit_columns:
            batch_op.add_column(sa.Column("scope_key", sa.String(length=64), nullable=True))
        if "sequence" not in audit_columns:
            batch_op.add_column(sa.Column("sequence", sa.Integer(), nullable=True))
        if "previous_digest" not in audit_columns:
            batch_op.add_column(sa.Column("previous_digest", sa.String(length=64), nullable=True))
        if "event_digest" not in audit_columns:
            batch_op.add_column(sa.Column("event_digest", sa.String(length=64), nullable=True))
        if "chain_version" not in audit_columns:
            batch_op.add_column(
                sa.Column(
                    "chain_version",
                    sa.String(length=24),
                    nullable=False,
                    server_default="legacy-unverified",
                )
            )
        if "uq_audit_scope_sequence" not in audit_constraints:
            batch_op.create_unique_constraint("uq_audit_scope_sequence", ["scope_key", "sequence"])
        if "ix_audit_events_scope_key" not in audit_indexes:
            batch_op.create_index("ix_audit_events_scope_key", ["scope_key"], unique=False)

    if "audit_chain_heads" not in inspect(connection).get_table_names():
        op.create_table(
            "audit_chain_heads",
            sa.Column("scope_key", sa.String(length=64), primary_key=True),
            sa.Column("tenant_id", sa.String(length=36), nullable=False),
            sa.Column("project_id", sa.String(length=36), nullable=True),
            sa.Column("latest_sequence", sa.Integer(), nullable=False),
            sa.Column("latest_digest", sa.String(length=64), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_audit_chain_heads_tenant_id", "audit_chain_heads", ["tenant_id"])
        op.create_index("ix_audit_chain_heads_project_id", "audit_chain_heads", ["project_id"])


def downgrade() -> None:
    op.drop_table("audit_chain_heads")
    with op.batch_alter_table("audit_events") as batch_op:
        batch_op.drop_index("ix_audit_events_scope_key")
        batch_op.drop_constraint("uq_audit_scope_sequence", type_="unique")
        batch_op.drop_column("chain_version")
        batch_op.drop_column("event_digest")
        batch_op.drop_column("previous_digest")
        batch_op.drop_column("sequence")
        batch_op.drop_column("scope_key")
    for table_name, column_name in MONEY_COLUMNS:
        with op.batch_alter_table(table_name) as batch_op:
            batch_op.alter_column(
                column_name,
                existing_type=sa.Numeric(precision=20, scale=8),
                type_=sa.Float(),
                existing_nullable=False,
                postgresql_using=f"CAST({column_name} AS DOUBLE PRECISION)",
            )