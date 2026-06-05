"""audit logs: append-only audit trail

Revision ID: 0008
Revises: 0007
Create Date: 2026-06-04
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)
RUNTIME_ROLE = "app_runtime"


def upgrade() -> None:
    op.create_table(
        "audit_logs",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("school_id", UUID, sa.ForeignKey("schools.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_user_id", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_label", sa.String(320), nullable=False, server_default=""),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("entity_type", sa.String(50), nullable=True),
        sa.Column("entity_id", sa.String(64), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("user_agent", sa.String(255), nullable=True),
        sa.Column("details", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_audit_logs_school_id", "audit_logs", ["school_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])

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

    # Append-only: block UPDATE/DELETE at the DB level (grant-independent),
    # so the trail cannot be rewritten from application code.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION audit_logs_immutable() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'audit_logs is append-only';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER audit_logs_no_mutate
        BEFORE UPDATE OR DELETE ON audit_logs
        FOR EACH ROW EXECUTE FUNCTION audit_logs_immutable();
        """
    )

    # Tenant isolation: like users, allow platform (NULL school) rows on the
    # platform host and the school's rows on a school host; super admin sees all.
    op.execute("ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY audit_logs_tenant_isolation ON audit_logs
        USING (
            current_setting('app.is_superuser', true) = 'on'
            OR (
                nullif(current_setting('app.current_school_id', true), '') IS NOT NULL
                AND school_id = nullif(current_setting('app.current_school_id', true), '')::uuid
            )
            OR (
                nullif(current_setting('app.current_school_id', true), '') IS NULL
                AND school_id IS NULL
            )
        )
        WITH CHECK (
            current_setting('app.is_superuser', true) = 'on'
            OR (
                nullif(current_setting('app.current_school_id', true), '') IS NOT NULL
                AND school_id = nullif(current_setting('app.current_school_id', true), '')::uuid
            )
            OR (
                nullif(current_setting('app.current_school_id', true), '') IS NULL
                AND school_id IS NULL
            )
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS audit_logs_tenant_isolation ON audit_logs;")
    op.execute("DROP TRIGGER IF EXISTS audit_logs_no_mutate ON audit_logs;")
    op.execute("DROP FUNCTION IF EXISTS audit_logs_immutable();")
    op.drop_table("audit_logs")
