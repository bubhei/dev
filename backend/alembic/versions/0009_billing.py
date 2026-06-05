"""billing: plans, subscriptions, payments

Revision ID: 0009
Revises: 0008
Create Date: 2026-06-04
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)
RUNTIME_ROLE = "app_runtime"
_TENANT_TABLES = ["subscriptions", "payments"]


def _ts(col: str) -> sa.Column:
    return sa.Column(col, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False)


def _create_policy_sql(table: str) -> str:
    return f"""
    CREATE POLICY {table}_tenant_isolation ON {table}
    USING (
        current_setting('app.is_superuser', true) = 'on'
        OR school_id = nullif(current_setting('app.current_school_id', true), '')::uuid
    )
    WITH CHECK (
        current_setting('app.is_superuser', true) = 'on'
        OR school_id = nullif(current_setting('app.current_school_id', true), '')::uuid
    )
    """


def upgrade() -> None:
    # plans are platform-global (no tenant column, no RLS)
    op.create_table(
        "plans",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("price_kes", sa.Integer(), nullable=False),
        sa.Column("billing_period", sa.String(20), nullable=False, server_default="yearly"),
        sa.Column("student_limit", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("device_limit", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sms_quota", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("features", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        _ts("created_at"),
        _ts("updated_at"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("code", name="uq_plans_code"),
    )
    op.create_index("ix_plans_code", "plans", ["code"])

    op.create_table(
        "subscriptions",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("school_id", UUID, sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_id", UUID, sa.ForeignKey("plans.id"), nullable=False),
        sa.Column(
            "status",
            sa.Enum("pending", "active", "expired", "suspended", "cancelled", name="subscription_status"),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("created_by", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        _ts("created_at"),
        _ts("updated_at"),
    )
    op.create_index("ix_subscriptions_school_id", "subscriptions", ["school_id"])
    op.create_index("ix_subscriptions_plan_id", "subscriptions", ["plan_id"])

    op.create_table(
        "payments",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("school_id", UUID, sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "subscription_id",
            UUID,
            sa.ForeignKey("subscriptions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("amount_kes", sa.Integer(), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("method", sa.Enum("mpesa", name="payment_method"), nullable=False, server_default="mpesa"),
        sa.Column(
            "status",
            sa.Enum("pending", "completed", "failed", name="payment_status"),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("provider_ref", sa.String(80), nullable=True),
        sa.Column("mpesa_receipt", sa.String(40), nullable=True),
        sa.Column("failure_reason", sa.String(255), nullable=True),
        sa.Column("created_by", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        _ts("created_at"),
        _ts("updated_at"),
    )
    op.create_index("ix_payments_school_id", "payments", ["school_id"])
    op.create_index("ix_payments_provider_ref", "payments", ["provider_ref"])

    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{RUNTIME_ROLE}') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {RUNTIME_ROLE};
            END IF;
        END$$;
        """
    )

    for table in _TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(_create_policy_sql(table))


def downgrade() -> None:
    for table in reversed(_TENANT_TABLES):
        op.execute(f"DROP POLICY IF EXISTS {table}_tenant_isolation ON {table};")
    op.drop_table("payments")
    op.drop_table("subscriptions")
    op.drop_table("plans")
    for enum_name in ("payment_status", "payment_method", "subscription_status"):
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
