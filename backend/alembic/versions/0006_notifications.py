"""notifications: sms_batches, notifications

Revision ID: 0006
Revises: 0005
Create Date: 2026-06-04
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)
RUNTIME_ROLE = "app_runtime"
_TENANT_TABLES = ["sms_batches", "notifications"]


def _ts(col: str) -> sa.Column:
    return sa.Column(col, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False)


def _school_fk() -> sa.Column:
    return sa.Column(
        "school_id", UUID, sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=False
    )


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
    op.create_table(
        "sms_batches",
        sa.Column("id", UUID, primary_key=True),
        _school_fk(),
        sa.Column("count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("provider", sa.String(50), nullable=False, server_default=""),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        _ts("created_at"),
        _ts("updated_at"),
    )
    op.create_index("ix_sms_batches_school_id", "sms_batches", ["school_id"])

    op.create_table(
        "notifications",
        sa.Column("id", UUID, primary_key=True),
        _school_fk(),
        sa.Column("student_id", UUID, sa.ForeignKey("students.id", ondelete="SET NULL"), nullable=True),
        sa.Column(
            "guardian_id", UUID, sa.ForeignKey("guardians.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column(
            "channel", sa.Enum("sms", "email", name="notification_channel"), nullable=False
        ),
        sa.Column(
            "trigger",
            sa.Enum("arrival", "departure", "late_arrival", "absence", name="notification_trigger"),
            nullable=False,
        ),
        sa.Column("recipient", sa.String(320), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("pending", "sent", "delivered", "failed", name="notification_status"),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error", sa.String(255), nullable=True),
        sa.Column("provider_message_id", sa.String(128), nullable=True),
        sa.Column(
            "sms_batch_id", UUID, sa.ForeignKey("sms_batches.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        _ts("created_at"),
        _ts("updated_at"),
    )
    op.create_index("ix_notifications_school_id", "notifications", ["school_id"])
    op.create_index("ix_notifications_student_id", "notifications", ["student_id"])
    op.create_index("ix_notifications_status", "notifications", ["status"])
    op.create_index(
        "ix_notifications_provider_message_id", "notifications", ["provider_message_id"]
    )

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
    op.drop_table("notifications")
    op.drop_table("sms_batches")
    for enum_name in (
        "notification_status",
        "notification_trigger",
        "notification_channel",
    ):
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
