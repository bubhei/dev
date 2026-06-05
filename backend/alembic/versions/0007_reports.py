"""reports: report runs with stored files

Revision ID: 0007
Revises: 0006
Create Date: 2026-06-04
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)
RUNTIME_ROLE = "app_runtime"


def _ts(col: str) -> sa.Column:
    return sa.Column(col, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False)


def upgrade() -> None:
    op.create_table(
        "reports",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("school_id", UUID, sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "report_type",
            sa.Enum(
                "daily_attendance",
                "absence",
                "late",
                "school_summary",
                "device_activity",
                name="report_type",
            ),
            nullable=False,
        ),
        sa.Column("fmt", sa.Enum("csv", "xlsx", "json", name="report_format"), nullable=False),
        sa.Column("params", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column(
            "status",
            sa.Enum("pending", "ready", "failed", name="report_status"),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("filename", sa.String(255), nullable=True),
        sa.Column("content_type", sa.String(120), nullable=True),
        sa.Column("content", sa.LargeBinary(), nullable=True),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error", sa.String(255), nullable=True),
        sa.Column("created_by", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        _ts("created_at"),
        _ts("updated_at"),
    )
    op.create_index("ix_reports_school_id", "reports", ["school_id"])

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
    op.execute("ALTER TABLE reports ENABLE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY reports_tenant_isolation ON reports
        USING (
            current_setting('app.is_superuser', true) = 'on'
            OR school_id = nullif(current_setting('app.current_school_id', true), '')::uuid
        )
        WITH CHECK (
            current_setting('app.is_superuser', true) = 'on'
            OR school_id = nullif(current_setting('app.current_school_id', true), '')::uuid
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS reports_tenant_isolation ON reports;")
    op.drop_table("reports")
    for enum_name in ("report_status", "report_format", "report_type"):
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
